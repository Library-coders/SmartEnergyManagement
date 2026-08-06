"""Ant Colony Optimization for transmission routing."""

import numpy as np

try:
	import config
	import generators as generators_module
	import grid as grid_module
except ImportError:  # pragma: no cover - fallback for package-style imports
	from backend import config
	from backend import generators as generators_module
	from backend import grid as grid_module


GENERATOR_FLEET = generators_module.get_generators()


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def initialize_pheromones(n_generators=5, n_zones=3):
	"""Return the initial 5x3 pheromone matrix."""
	return np.ones((n_generators, n_zones), dtype=float)


def compute_heuristic(transmission_cost_matrix):
	"""Return inverse transmission cost as the routing heuristic."""
	transmission_cost_matrix = np.asarray(transmission_cost_matrix, dtype=float)
	return 1.0 / np.maximum(transmission_cost_matrix, 1e-9)


def _extract_zone_demand(demand_hour):
	"""Normalize an hourly demand value into a 3-element zone demand vector."""
	if isinstance(demand_hour, dict):
		return np.array(
			[
				float(demand_hour.get("residential", 0.0)),
				float(demand_hour.get("industrial", 0.0)),
				float(demand_hour.get("hospital", 0.0)),
			],
			dtype=float,
		)
	zone_demand = np.asarray(demand_hour, dtype=float)
	if zone_demand.shape == ():
		return np.array([float(zone_demand) / 3.0] * 3, dtype=float)
	if zone_demand.shape != (3,):
		raise ValueError("demand_hour must be a scalar, a length-3 vector, or a zone-demand dict")
	return zone_demand


def _dispatch_generator_outputs(chromosome_hour, total_demand):
	"""Compute per-generator outputs for one hour using the minimum-output rule."""
	hour_state = np.asarray(chromosome_hour, dtype=int)
	outputs = np.zeros(len(GENERATOR_FLEET), dtype=float)
	active_indices = np.flatnonzero(hour_state)
	if active_indices.size == 0:
		return outputs

	active_generators = [GENERATOR_FLEET[index] for index in active_indices]
	capacities = np.array([generator["capacity_mw"] for generator in active_generators], dtype=float)
	minimum_outputs = np.array([generator["min_output_mw"] for generator in active_generators], dtype=float)

	if total_demand <= float(np.sum(minimum_outputs)):
		active_outputs = minimum_outputs
	else:
		served_demand = min(float(total_demand), float(np.sum(capacities)))
		remaining_demand = served_demand - float(np.sum(minimum_outputs))
		flex_capacity = capacities - minimum_outputs
		flex_total = float(np.sum(flex_capacity))
		if flex_total > 0:
			active_outputs = minimum_outputs + remaining_demand * (flex_capacity / flex_total)
		else:
			active_outputs = minimum_outputs.copy()
		active_outputs = np.minimum(active_outputs, capacities)

	for local_index, generator_index in enumerate(active_indices):
		outputs[generator_index] = active_outputs[local_index]
	return outputs


def _balance_flow_matrix(base_weights, row_targets, col_targets, max_iterations=200):
	"""Iteratively scale a 5x3 matrix to match row and column targets."""
	flow = np.asarray(base_weights, dtype=float).copy()
	row_targets = np.asarray(row_targets, dtype=float)
	col_targets = np.asarray(col_targets, dtype=float)

	for _ in range(max_iterations):
		row_sums = flow.sum(axis=1)
		for row_index, target in enumerate(row_targets):
			if target <= 0.0:
				flow[row_index, :] = 0.0
				continue
			current = row_sums[row_index]
			if current > 0.0:
				flow[row_index, :] *= target / current

		col_sums = flow.sum(axis=0)
		for col_index, target in enumerate(col_targets):
			if target <= 0.0:
				flow[:, col_index] = 0.0
				continue
			current = col_sums[col_index]
			if current > 0.0:
				flow[:, col_index] *= target / current

	return flow


def construct_solution(pheromones, heuristic, chromosome_hour, demand_hour, generators_list):
	"""Construct a 5x3 hourly power flow matrix for the given generator state."""
	pheromones = np.asarray(pheromones, dtype=float)
	heuristic = np.asarray(heuristic, dtype=float)
	runtime_rng = getattr(construct_solution, "_rng", np.random.default_rng())
	alpha = float(getattr(construct_solution, "_alpha", config.ACO_CONFIG["alpha"]))
	beta = float(getattr(construct_solution, "_beta", config.ACO_CONFIG["beta"]))
	zone_demand = _extract_zone_demand(demand_hour)
	row_targets = _dispatch_generator_outputs(chromosome_hour, float(np.sum(zone_demand)))
	total_generation = float(np.sum(row_targets))
	total_demand = float(np.sum(zone_demand))

	if total_demand > 0.0:
		if total_generation >= total_demand:
			col_targets = zone_demand + (total_generation - total_demand) * (zone_demand / total_demand)
		else:
			col_targets = zone_demand * (total_generation / total_demand)
	else:
		col_targets = np.zeros(3, dtype=float)

	base_weights = np.zeros((len(generators_list), 3), dtype=float)
	hour_state = np.asarray(chromosome_hour, dtype=int)
	for generator_index, generator in enumerate(generators_list):
		if hour_state[generator_index] == 1 and row_targets[generator_index] > 0.0:
			base_weights[generator_index, :] = (pheromones[generator_index, :] ** alpha) * (heuristic[generator_index, :] ** beta)

	base_weights *= runtime_rng.uniform(0.95, 1.05, size=base_weights.shape)

	row_sum = float(np.sum(row_targets))
	col_sum = float(np.sum(col_targets))
	if row_sum > 0.0 and col_sum > 0.0:
		if not np.isclose(row_sum, col_sum):
			col_targets = col_targets * (row_sum / col_sum)

	flow = _balance_flow_matrix(base_weights, row_targets, col_targets)
	return flow


def update_pheromones(pheromones, all_solutions, all_costs, evaporation):
	"""Evaporate pheromones and reinforce the best solution."""
	pheromones = np.asarray(pheromones, dtype=float)
	updated = pheromones * (1.0 - float(evaporation))

	if not all_solutions:
		return np.clip(updated, 0.001, 20.0)

	best_index = int(np.argmin(np.asarray(all_costs, dtype=float)))
	best_solution = np.asarray(all_solutions[best_index], dtype=float)
	best_cost = float(all_costs[best_index])
	deposit = float(getattr(update_pheromones, "_q", config.ACO_CONFIG["Q"])) / max(best_cost, 1e-9)
	aggregated_flow = np.sum(best_solution, axis=0)
	total_flow = float(np.sum(aggregated_flow))
	if total_flow > 0.0:
		updated += deposit * (aggregated_flow / total_flow)

	return np.clip(updated, 0.001, 20.0)


def _stack_hourly_solution(hourly_flows):
	"""Stack a list of hourly 5x3 flows into a 24x5x3 array."""
	return np.asarray(hourly_flows, dtype=float)


# -----------------------------------------------------------------------------
# ACO runner
# -----------------------------------------------------------------------------
def run_aco(best_chromosome, demand_profile, config_override=None):
	"""Run ACO as a generator that yields streaming routing progress."""
	aco_config = dict(config.ACO_CONFIG)
	if config_override:
		aco_config.update(config_override)

	n_ants = int(aco_config["n_ants"])
	n_iterations = int(aco_config["n_iterations"])
	alpha = float(aco_config["alpha"])
	beta = float(aco_config["beta"])
	evaporation = float(aco_config["evaporation"])

	pheromones = initialize_pheromones(len(GENERATOR_FLEET), len(config.ZONES))
	heuristic = compute_heuristic(grid_module.get_transmission_cost_matrix())
	best_power_flow = None
	best_routing_cost = float("inf")
	phero_history = []
	rng = np.random.default_rng(42)
	construct_solution._rng = rng
	construct_solution._alpha = alpha
	construct_solution._beta = beta
	update_pheromones._q = float(aco_config["Q"])
	best_chromosome = np.asarray(best_chromosome, dtype=int)
	residential = np.asarray(demand_profile["residential"], dtype=float)
	industrial = np.asarray(demand_profile["industrial"], dtype=float)
	hospital = np.asarray(demand_profile["hospital"], dtype=float)
	zone_demands = np.stack([residential, industrial, hospital], axis=1)

	for iteration in range(1, n_iterations + 1):
		all_solutions = []
		all_costs = []
		for _ in range(n_ants):
			hourly_flows = []
			for hour in range(config.PLANNING_HORIZON):
				hour_solution = construct_solution(
					pheromones,
					heuristic,
					best_chromosome[hour],
					zone_demands[hour],
					GENERATOR_FLEET,
				)
				hourly_flows.append(hour_solution)
			ant_solution = _stack_hourly_solution(hourly_flows)
			ant_cost = float(sum(grid_module.compute_transmission_cost(ant_solution[hour]) for hour in range(config.PLANNING_HORIZON)))
			all_solutions.append(ant_solution)
			all_costs.append(ant_cost)

		iteration_best_index = int(np.argmin(np.asarray(all_costs, dtype=float)))
		iteration_best_cost = float(all_costs[iteration_best_index])
		if iteration_best_cost < best_routing_cost:
			best_routing_cost = iteration_best_cost
			best_power_flow = np.asarray(all_solutions[iteration_best_index], dtype=float).copy()

		pheromones = update_pheromones(pheromones, all_solutions, all_costs, evaporation)
		phero_history.append(pheromones.copy())
		yield {
			"iteration": iteration,
			"best_routing_cost": best_routing_cost,
			"pheromone_matrix": pheromones.tolist(),
		}

	return {
		"best_power_flow": best_power_flow,
		"best_routing_cost": float(best_routing_cost),
		"pheromone_history": [matrix.tolist() for matrix in phero_history],
	}
