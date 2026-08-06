"""End-to-end optimizer pipeline for the Smart City Energy Management System."""

import numpy as np

try:
	import aco as aco_module
	import config
	import demand as demand_module
	import fitness as fitness_module
	import ga as ga_module
	import pso as pso_module
except ImportError:  # pragma: no cover - fallback for package-style imports
	from backend import aco as aco_module
	from backend import config
	from backend import demand as demand_module
	from backend import fitness as fitness_module
	from backend import ga as ga_module
	from backend import pso as pso_module


def _stage_override(config_override, stage_name):
	"""Resolve either a flat override dict or a nested stage-specific override."""
	if not config_override:
		return None
	stage_value = config_override.get(stage_name)
	if isinstance(stage_value, dict):
		return stage_value
	return config_override


def _drain_generator(stream):
	"""Exhaust a generator and return its final value."""
	while True:
		try:
			next(stream)
		except StopIteration as exc:
			return exc.value


def _compute_unmet_mwh(position_matrix, demand_profile, chromosome):
	"""Compute unmet demand from a 24x5 dispatch matrix and demand profile."""
	position_matrix = np.asarray(position_matrix, dtype=float)
	total_demand = np.asarray(demand_profile["total"], dtype=float)
	chromosome = np.asarray(chromosome, dtype=int)
	unmet_mwh = 0.0
	for hour in range(config.PLANNING_HORIZON):
		active_generation = float(np.sum(position_matrix[hour] * chromosome[hour]))
		unmet_mwh += max(0.0, float(total_demand[hour]) - active_generation)
	return float(unmet_mwh)


def run_random_baseline(demand_profile):
	"""Return a random feasible baseline score for benchmark comparisons."""
	rng = np.random.default_rng(42)
	chromosome = rng.integers(0, 2, size=(config.PLANNING_HORIZON, len(fitness_module.GENERATOR_FLEET)), dtype=int)
	for hour in range(chromosome.shape[0]):
		if not np.any(chromosome[hour]):
			chromosome[hour, rng.integers(0, chromosome.shape[1])] = 1
	result = fitness_module.evaluate_fitness(chromosome, demand_profile)
	return {
		"best_cost": float(result["total_cost"]),
		"best_reliability": float(result["reliability_pct"]),
	}


def run_single_ga(demand_profile):
	"""Run GA only and return the best score for benchmark comparisons."""
	ga_result = _drain_generator(ga_module.run_ga(demand_profile))
	return {
		"best_cost": float(ga_result["best_fitness"]),
		"best_reliability": float(fitness_module.evaluate_fitness(ga_result["best_chromosome"], demand_profile)["reliability_pct"]),
	}


def _run_ga_to_completion(demand_profile, config_override=None):
	"""Run GA, streaming progress and returning the final GA result."""
	ga_stream = ga_module.run_ga(demand_profile, config_override=config_override)
	while True:
		try:
			progress = next(ga_stream)
			yield {**progress, "stage": "ga"}
		except StopIteration as exc:
			return exc.value


def _run_aco_to_completion(best_chromosome, demand_profile, config_override=None):
	"""Run ACO, streaming progress and returning the final ACO result."""
	aco_stream = aco_module.run_aco(best_chromosome, demand_profile, config_override=config_override)
	while True:
		try:
			progress = next(aco_stream)
			yield {**progress, "stage": "aco"}
		except StopIteration as exc:
			return exc.value


def _run_pso_to_completion(best_chromosome, best_power_flow, demand_profile, config_override=None):
	"""Run PSO, streaming progress and returning the final PSO result."""
	pso_stream = pso_module.run_pso(best_chromosome, best_power_flow, demand_profile, config_override=config_override)
	while True:
		try:
			progress = next(pso_stream)
			yield {**progress, "stage": "pso"}
		except StopIteration as exc:
			return exc.value


def run_optimizer(config_override=None):
	"""Run the full GA -> ACO -> PSO pipeline as a streaming generator."""
	config_override = config_override or {}
	demand_profile = demand_module.generate_demand_profile()

	ga_result = yield from _run_ga_to_completion(demand_profile, _stage_override(config_override, "ga"))
	best_chromosome = ga_result["best_chromosome"]

	aco_result = yield from _run_aco_to_completion(best_chromosome, demand_profile, _stage_override(config_override, "aco"))
	best_power_flow = aco_result["best_power_flow"]

	pso_result = yield from _run_pso_to_completion(best_chromosome, best_power_flow, demand_profile, _stage_override(config_override, "pso"))
	best_position = pso_result["best_position"]
	best_position_matrix = None if best_position is None else np.asarray(best_position, dtype=float).reshape(config.PLANNING_HORIZON, len(fitness_module.GENERATOR_FLEET))
	unmet_mwh = 0.0 if best_position_matrix is None else _compute_unmet_mwh(best_position_matrix, demand_profile, best_chromosome)

	return {
		"stage": "complete",
		"best_cost": float(pso_result["best_cost"]),
		"best_reliability": float(pso_result["best_reliability"]),
		"convergence_history": list(pso_result["convergence_history"]),
		"best_chromosome": np.asarray(best_chromosome, dtype=int).tolist(),
		"best_power_flow": None if best_position_matrix is None else best_position_matrix.tolist(),
		"demand_profile": {key: np.asarray(value, dtype=float).tolist() for key, value in demand_profile.items()},
		"generations_run": int(ga_result["generations_run"]),
		"unmet_mwh": float(unmet_mwh),
	}
