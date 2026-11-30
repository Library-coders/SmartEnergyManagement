"""Renewable generation forecasts for Ranchi, India."""

import requests


OPEN_METEO_URL = (
	"https://api.open-meteo.com/v1/forecast"
	"?latitude=23.73&longitude=85.31"
	"&hourly=shortwave_radiation,wind_speed_10m"
	"&forecast_days=1&timezone=Asia%2FKolkata"
)

PANEL_COUNT = 50
PANEL_RATED_W = 400
PANEL_EFFICIENCY = 0.18
WIND_TURBINE_COUNT = 2
WIND_TURBINE_RATED_KW = 100
WIND_CUT_IN_M_S = 3
WIND_RATED_M_S = 12
WIND_CUT_OUT_M_S = 25
HOURS_PER_DAY = 24


def _solar_output_mw(irradiance_w_m2: float) -> float:
	"""Estimate panel output, using 1000 W/m² as standard test irradiance."""
	panel_area_m2 = PANEL_RATED_W / (1000 * PANEL_EFFICIENCY)
	output_w = min(
		irradiance_w_m2 * panel_area_m2 * PANEL_EFFICIENCY * PANEL_COUNT,
		PANEL_COUNT * PANEL_RATED_W,
	)
	return output_w / 1_000_000


def _wind_output_mw(wind_speed_m_s: float) -> float:
	"""Estimate turbine output with a cubic curve between cut-in and rated speed."""
	if wind_speed_m_s < WIND_CUT_IN_M_S or wind_speed_m_s >= WIND_CUT_OUT_M_S:
		return 0.0
	speed_ratio = min(wind_speed_m_s / WIND_RATED_M_S, 1.0)
	output_kw = WIND_TURBINE_COUNT * WIND_TURBINE_RATED_KW * speed_ratio**3
	return output_kw / 1000


def get_renewable_forecast() -> dict[str, list[str] | list[float]]:
	"""Fetch and convert the next 24 hours of solar and wind resource data."""
	response = requests.get(OPEN_METEO_URL, timeout=15)
	response.raise_for_status()
	hourly = response.json().get("hourly", {})

	timestamps = hourly.get("time", [])
	irradiance = hourly.get("shortwave_radiation", [])
	wind_speeds = hourly.get("wind_speed_10m", [])
	if not all(len(values) == HOURS_PER_DAY for values in (timestamps, irradiance, wind_speeds)):
		raise ValueError("Open-Meteo response must contain 24 hourly values for each forecast field")

	hours = [timestamp.rsplit("T", 1)[-1] for timestamp in timestamps]
	solar_mw = [_solar_output_mw(float(value)) for value in irradiance]
	wind_mw = [_wind_output_mw(float(value)) for value in wind_speeds]
	total_renewable_mw = [solar + wind for solar, wind in zip(solar_mw, wind_mw)]
	return {
		"hours": hours,
		"solar_mw": solar_mw,
		"wind_mw": wind_mw,
		"total_renewable_mw": total_renewable_mw,
	}