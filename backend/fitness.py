"""Fitness evaluation for energy optimization schedules."""

import numpy as np

try:
	import config
	import demand as demand_module
	import generators as generators_module
	import grid as grid_module
except ImportError:  # pragma: no cover - fallback for package-style imports
	from backend import config
	from backend import demand as demand_module
	from backend import generators as generators_module
	from backend import grid as grid_module


GENERATOR_FLEET = generators_module.get_generators()


# -----------------------------------------------------------------------------
# Internal helpers
# -----------------------------------------------------------------------------
def _validate_inputs(chromosome, demand_profile):
	"""Validate the schedule shape and demand profile length."""
	chromosome = np.asarray(chromosome, dtype=int)
	if chromosome.shape != (config.PLANNING_HORIZON, len(GENERATOR_FLEET)):
		raise ValueError("chromosome must have shape (24, 5)")

	if "total" not in demand_profile:
		raise KeyError("demand_profile must contain a 'total' key")

	total_demand = np.asarray(demand_profile["total"], dtype=float)
	if total_demand.shape != (config.PLANNING_HORIZON,):
		raise ValueError("demand_profile['total'] must have length 24")

	return chromosome, total_demand


def _dispatch_hour(active_generators, demand_mw):
	"""Allocate demand across active generators while respecting minimum output."""
	if not active_generators:
		return np.zeros(len(GENERATOR_FLEET), dtype=float), 0.0

	capacities = np.array([generator["capacity_mw"] for generator in active_generators], dtype=float)
	minimum_outputs = np.array([generator["min_output_mw"] for generator in active_generators], dtype=float)
	available_capacity = float(np.sum(capacities))
	minimum_total = float(np.sum(minimum_outputs))

	if demand_mw <= minimum_total:
		outputs = minimum_outputs
	else:
		served_demand = min(demand_mw, available_capacity)
		remaining_demand = served_demand - minimum_total
		flex_capacity = capacities - minimum_outputs
		flex_total = float(np.sum(flex_capacity))
		if flex_total > 0:
			outputs = minimum_outputs + remaining_demand * (flex_capacity / flex_total)
		else:
			outputs = minimum_outputs.copy()
		outputs = np.minimum(outputs, capacities)

	return outputs, available_capacity


# -----------------------------------------------------------------------------
# Public fitness API
# -----------------------------------------------------------------------------
def evaluate_fitness(chromosome, demand_profile, power_flow_matrix=None):
	"""Evaluate a 24x5 binary chromosome against the demand profile."""
	chromosome, total_demand = _validate_inputs(chromosome, demand_profile)

	generation_cost = 0.0
	startup_cost = 0.0
	unmet_mwh = 0.0
	hours_fully_met = 0
	previous_hour = np.zeros(len(GENERATOR_FLEET), dtype=int)

	for hour in range(config.PLANNING_HORIZON):
		hour_state = chromosome[hour]
		active_indices = np.flatnonzero(hour_state)
		active_generators = [GENERATOR_FLEET[index] for index in active_indices]
		hour_demand = float(total_demand[hour])

		outputs = np.zeros(len(GENERATOR_FLEET), dtype=float)
		if active_generators:
			active_outputs, available_capacity = _dispatch_hour(active_generators, hour_demand)
			for local_index, generator_index in enumerate(active_indices):
				outputs[generator_index] = active_outputs[local_index]
		else:
			available_capacity = 0.0

		hour_generation = float(np.sum(outputs))
		generation_cost += float(np.sum(outputs * np.array([generator["cost_per_mwh"] for generator in GENERATOR_FLEET], dtype=float)))
		unmet_mwh += max(0.0, hour_demand - hour_generation)
		if hour_generation >= hour_demand - 1e-9:
			hours_fully_met += 1

		startup_mask = (hour_state == 1) & (previous_hour == 0)
		for generator_index in np.flatnonzero(startup_mask):
			startup_cost += GENERATOR_FLEET[generator_index]["startup_cost"]

		previous_hour = hour_state.copy()

	transmission_cost = 0.0
	if power_flow_matrix is not None:
		transmission_cost = grid_module.compute_transmission_cost(power_flow_matrix)

	unmet_penalty = unmet_mwh * config.UNMET_DEMAND_PENALTY
	total_cost = generation_cost + startup_cost + transmission_cost + unmet_penalty
	reliability_pct = (hours_fully_met / config.PLANNING_HORIZON) * 100.0

	return {
		"total_cost": float(total_cost),
		"generation_cost": float(generation_cost),
		"startup_cost": float(startup_cost),
		"transmission_cost": float(transmission_cost),
		"unmet_penalty": float(unmet_penalty),
		"unmet_mwh": float(unmet_mwh),
		"reliability_pct": float(reliability_pct),
	}


def is_feasible(chromosome):
	"""Return True when every hour has at least one generator online."""
	chromosome = np.asarray(chromosome, dtype=int)
	if chromosome.shape != (config.PLANNING_HORIZON, len(GENERATOR_FLEET)):
		return False
	return bool(np.all(np.sum(chromosome, axis=1) >= 1))
