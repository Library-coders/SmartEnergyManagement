"""FastAPI application for the Smart City Energy Management System."""

from datetime import date, datetime
import json
from typing import Any
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

try:
	import aco as aco_module
	import config
	import demand as demand_module
	import fitness as fitness_module
	import generators as generators_module
	import optimizer as optimizer_module
	import pso as pso_module
except ImportError:  # pragma: no cover - fallback for package-style imports
	from backend import aco as aco_module
	from backend import config
	from backend import demand as demand_module
	from backend import fitness as fitness_module
	from backend import generators as generators_module
	from backend import optimizer as optimizer_module
	from backend import pso as pso_module


app = FastAPI(title="Smart City Energy Management System")

app.add_middleware(
	CORSMiddleware,
	allow_origins=["*"],
	allow_credentials=True,
	allow_methods=["*"],
	allow_headers=["*"],
)


_PENDING_CONFIG_OVERRIDE: dict[str, Any] = {}
_LAST_OPTIMIZER_RESULT: dict[str, Any] | None = None


def numpy_to_python(obj: Any) -> Any:
	"""Recursively convert numpy values into JSON-serializable Python values."""
	if isinstance(obj, np.ndarray):
		return [numpy_to_python(item) for item in obj.tolist()]
	if isinstance(obj, np.generic):
		return obj.item()
	if isinstance(obj, dict):
		return {key: numpy_to_python(value) for key, value in obj.items()}
	if isinstance(obj, (list, tuple)):
		return [numpy_to_python(item) for item in obj]
	return obj


def _sse_payload(data: dict[str, Any]) -> str:
	return f"data: {json.dumps(numpy_to_python(data))}\n\n"


def _drain_generator(stream):
	"""Exhaust a generator and return its final value."""
	while True:
		try:
			next(stream)
		except StopIteration as exc:
			return exc.value


def _compute_convergence_from_history(history: Any) -> int:
	if history is None:
		return 0
	if isinstance(history, (list, tuple, np.ndarray)):
		return len(history)
	return 1


def _compute_dashboard_stats(result: dict[str, Any], demand_profile: dict[str, Any]) -> dict[str, Any]:
	total_demand = float(np.sum(np.asarray(demand_profile.get("total", []), dtype=float)))
	reliability = float(result.get("best_reliability", 0.0))
	total_cost = float(result.get("best_cost", 0.0))
	active_generators = int(len(generators_module.get_generators()))
	carbon_score = float(np.clip(100.0 - (total_cost / max(total_demand, 1.0)) * 10.0, 0.0, 100.0))
	return {
		"totalCost": round(total_cost, 2),
		"reliability": round(reliability, 2),
		"generators": active_generators,
		"carbonScore": round(carbon_score, 2),
	}


def _run_optimizer_with_cache(config_override: dict[str, Any] | None = None):
	global _LAST_OPTIMIZER_RESULT
	stream = optimizer_module.run_optimizer(config_override=config_override)
	while True:
		try:
			progress = next(stream)
			yield progress
		except StopIteration as exc:
			_LAST_OPTIMIZER_RESULT = exc.value
			return exc.value


def _run_random_only_result(demand_profile):
	baseline = optimizer_module.run_random_baseline(demand_profile)
	return {
		"stage": "complete",
		"best_cost": baseline["best_cost"],
		"best_reliability": baseline["best_reliability"],
		"convergence_history": [baseline["best_cost"]],
		"best_chromosome": None,
		"best_power_flow": None,
		"demand_profile": numpy_to_python(demand_profile),
		"generations_run": 0,
		"unmet_mwh": 0.0,
	}


def _get_latest_optimizer_result():
	global _LAST_OPTIMIZER_RESULT
	if _LAST_OPTIMIZER_RESULT is None:
		stream = optimizer_module.run_optimizer(config_override=_PENDING_CONFIG_OVERRIDE or None)
		_LAST_OPTIMIZER_RESULT = _drain_generator(stream)
	return _LAST_OPTIMIZER_RESULT


@app.get("/api/health")
def health():
	return {"status": "ok"}


@app.get("/api/demand")
def get_demand():
	return numpy_to_python(demand_module.generate_demand_profile())


@app.get("/api/generators")
def get_generators():
	return numpy_to_python(generators_module.get_generators())


@app.get("/stream/optimize")
def stream_optimize(random: bool = Query(default=False)):
	demand_profile = demand_module.generate_demand_profile()

	def event_stream():
		global _LAST_OPTIMIZER_RESULT
		if random:
			result = _run_random_only_result(demand_profile)
			_LAST_OPTIMIZER_RESULT = result
			yield _sse_payload(result)
			return

		stream = _run_optimizer_with_cache(_PENDING_CONFIG_OVERRIDE or None)
		while True:
			try:
				payload = next(stream)
				yield _sse_payload(payload)
			except StopIteration as exc:
				result = exc.value
				yield _sse_payload(result)
				return

	return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post("/api/optimize/config")
def set_optimize_config(payload: dict[str, Any]):
	global _PENDING_CONFIG_OVERRIDE
	_PENDING_CONFIG_OVERRIDE = numpy_to_python(payload)
	return {"status": "stored", "config": _PENDING_CONFIG_OVERRIDE}


@app.get("/api/benchmark")
def benchmark():
	global _LAST_OPTIMIZER_RESULT
	demand_profile = demand_module.generate_demand_profile()
	random_result = optimizer_module.run_random_baseline(demand_profile)
	single_ga_result = optimizer_module.run_single_ga(demand_profile)
	if _LAST_OPTIMIZER_RESULT is None:
		optimizer_stream = optimizer_module.run_optimizer(config_override=_PENDING_CONFIG_OVERRIDE or None)
		_LAST_OPTIMIZER_RESULT = _drain_generator(optimizer_stream)
	hybrid_result = _LAST_OPTIMIZER_RESULT

	return {
		"random": {
			"cost": float(random_result["best_cost"]),
			"reliability": float(random_result["best_reliability"]),
			"convergence": 1,
		},
		"single_ga": {
			"cost": float(single_ga_result["best_cost"]),
			"reliability": float(single_ga_result["best_reliability"]),
			"convergence": int(config.GA_CONFIG["generations"]),
		},
		"hybrid": {
			"cost": float(hybrid_result["best_cost"]),
			"reliability": float(hybrid_result["best_reliability"]),
			"convergence": _compute_convergence_from_history(hybrid_result.get("convergence_history")),
		},
	}


@app.get("/api/stats")
def get_stats():
	demand_profile = demand_module.generate_demand_profile()
	result = _get_latest_optimizer_result()
	return _compute_dashboard_stats(result, demand_profile)


@app.post("/api/optimize")
def optimize(payload: dict[str, Any] | None = None):
	global _LAST_OPTIMIZER_RESULT
	stream = optimizer_module.run_optimizer(config_override=numpy_to_python(payload or {}) or None)
	result = _drain_generator(stream)
	_LAST_OPTIMIZER_RESULT = result
	return {
		"status": "complete",
		"stats": _compute_dashboard_stats(result, demand_module.generate_demand_profile()),
		"result": numpy_to_python(result),
	}


def _fetch_open_meteo(city_name: str, lat: float, lon: float):
	"""Fetch today's Open-Meteo hourly solar and wind data."""
	today = date.today().isoformat()
	params = {
		"latitude": lat,
		"longitude": lon,
		"hourly": "direct_normal_irradiance,wind_speed_10m",
		"timezone": "Asia/Kolkata",
		"start_date": today,
		"end_date": today,
	}
	url = f"https://api.open-meteo.com/v1/forecast?{urlencode(params)}"
	with urlopen(url, timeout=15) as response:
		payload = json.loads(response.read().decode("utf-8"))
	hourly = payload.get("hourly", {})
	return {
		"city": city_name,
		"latitude": lat,
		"longitude": lon,
		"date": today,
		"solar_irradiance": hourly.get("direct_normal_irradiance", []),
		"wind_speed": hourly.get("wind_speed_10m", []),
	}


@app.get("/api/renewable")
def renewable(city: str = "New Delhi", lat: float = 28.6, lon: float = 77.2):
	try:
		return numpy_to_python(_fetch_open_meteo(city, lat, lon))
	except Exception as exc:  # pragma: no cover - network failure path
		raise HTTPException(status_code=502, detail=f"Failed to fetch renewable data: {exc}") from exc


if __name__ == "__main__":
	import uvicorn
	uvicorn.run(app, host="0.0.0.0", port=8000)


