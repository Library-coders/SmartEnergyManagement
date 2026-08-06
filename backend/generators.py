"""Generator fleet definitions and helper utilities."""

try:
	from config import GENERATORS as GENERATOR_SPECS
except ImportError:  # pragma: no cover - fallback for package-style imports
	from backend.config import GENERATORS as GENERATOR_SPECS


GENERATORS = [
	{
		"id": index + 1,
		"name": spec["name"],
		"capacity_mw": spec["capacity_mw"],
		"min_output_mw": spec["capacity_mw"] * 0.3,
		"cost_per_mwh": spec["cost_per_mwh"],
		"startup_cost": spec["startup_cost"],
		"co2_per_mwh": spec["co2_kg_per_mwh"],
		"ramp_rate_mw_per_hour": spec["capacity_mw"] * 0.2,
	}
	for index, spec in enumerate(GENERATOR_SPECS)
]


def get_generators():
	"""Return the configured generator fleet."""
	return GENERATORS


def compute_generation_cost(generator, mw_output):
	"""Compute generation cost for a given output level."""
	return mw_output * generator["cost_per_mwh"]
