"""Particle Swarm Optimization for generator dispatch fine-tuning."""

import numpy as np

try:
	import config
	import demand as demand_module
	import fitness as fitness_module
	import generators as generators_module
	import grid as grid_module
except ImportError:  # pragma: no cover - fallback for package-style imports
	from backend import config
	from backend import demand as demand_module
	from backend import fitness as fitness_module
	from backend import generators as generators_module
	from backend import grid as grid_module


GENERATOR_FLEET = generators_module.get_generators()


# -----------------------------------------------------------------------------
# Particle helpers
# -----------------------------------------------------------------------------
def _get_particle_bounds(generators_list, chromosome):
	"""Return lower and upper bounds for each flattened particle element."""
	chromosome = np.asarray(chromosome, dtype=int)
	lower_bounds = np.zeros(chromosome.size, dtype=float)
	upper_bounds = np.zeros(chromosome.size, dtype=float)
	for hour in range(chromosome.shape[0]):
		for generator_index, generator in enumerate(generators_list):
			flat_index = hour * chromosome.shape[1] + generator_index
			if chromosome[hour, generator_index] == 1:
				lower_bounds[flat_index] = float(generator["min_output_mw"])
				upper_bounds[flat_index] = float(generator["capacity_mw"])
			else:
				lower_bounds[flat_index] = 0.0
				upper_bounds[flat_index] = 0.0
	return lower_bounds, upper_bounds


def _repair_hourly_outputs(hour_outputs, hour_state, generators_list):
	"""Project one hour of outputs into the feasible range."""
	hour_outputs = np.asarray(hour_outputs, dtype=float).copy()
	hour_state = np.asarray(hour_state, dtype=int)
	active_indices = np.flatnonzero(hour_state)
	if active_indices.size == 0:
		hour_outputs[:] = 0.0
		return hour_outputs

	for generator_index, generator in enumerate(generators_list):
		if hour_state[generator_index] == 1:
			hour_outputs[generator_index] = float(np.clip(hour_outputs[generator_index], generator["min_output_mw"], generator["capacity_mw"]))
		else:
			hour_outputs[generator_index] = 0.0

	return hour_outputs


def _base_dispatch_from_demand(chromosome, demand_profile, generators_list):
	"""Create a feasible 24x5 starting point from hourly demand."""
	chromosome = np.asarray(chromosome, dtype=int)
	total_demand = np.asarray(demand_profile["total"], dtype=float)
	base = np.zeros_like(chromosome, dtype=float)
	for hour in range(chromosome.shape[0]):
		hour_state = chromosome[hour]
		active_indices = np.flatnonzero(hour_state)
		if active_indices.size == 0:
			continue
		capacities = np.array([generators_list[index]["capacity_mw"] for index in active_indices], dtype=float)
		minimums = np.array([generators_list[index]["min_output_mw"] for index in active_indices], dtype=float)
		available = float(np.sum(capacities))
		minimum_total = float(np.sum(minimums))
		if total_demand[hour] <= minimum_total:
			outputs = minimums
		else:
			served_demand = min(float(total_demand[hour]), available)
			remaining = served_demand - minimum_total
			flex_capacity = capacities - minimums
			flex_total = float(np.sum(flex_capacity))
			if flex_total > 0.0:
				outputs = minimums + remaining * (flex_capacity / flex_total)
			else:
				outputs = minimums.copy()
			outputs = np.minimum(outputs, capacities)
		for local_index, generator_index in enumerate(active_indices):
			base[hour, generator_index] = outputs[local_index]
	return base


def _initial_velocity_scale(generators_list, chromosome):
	"""Return per-gene velocity bounds based on capacity range."""
	chromosome = np.asarray(chromosome, dtype=int)
	scales = np.zeros(chromosome.size, dtype=float)
	for hour in range(chromosome.shape[0]):
		for generator_index, generator in enumerate(generators_list):
			flat_index = hour * chromosome.shape[1] + generator_index
			if chromosome[hour, generator_index] == 1:
				range_width = float(generator["capacity_mw"] - generator["min_output_mw"])
				scales[flat_index] = 0.2 * range_width
	return scales


def _project_hour_to_demand(hour_outputs, hour_state, demand_mw, generators_list):
	"""Redistribute an hour's outputs so total generation matches demand when possible."""
	hour_outputs = np.asarray(hour_outputs, dtype=float).copy()
	hour_state = np.asarray(hour_state, dtype=int)
	active_indices = np.flatnonzero(hour_state)
	if active_indices.size == 0:
		return hour_outputs

	capacities = np.array([generators_list[index]["capacity_mw"] for index in active_indices], dtype=float)
	minimums = np.array([generators_list[index]["min_output_mw"] for index in active_indices], dtype=float)
	minimum_total = float(np.sum(minimums))
	available_total = float(np.sum(capacities))
	target_demand = float(np.clip(demand_mw, minimum_total, available_total))
	if target_demand <= minimum_total + 1e-9:
		projected = minimums
	else:
		remaining = target_demand - minimum_total
		weights = np.maximum(hour_outputs[active_indices] - minimums, 0.0)
		if float(np.sum(weights)) <= 0.0:
			weights = capacities - minimums
		if float(np.sum(weights)) <= 0.0:
			weights = np.ones_like(weights)
		projected = minimums + remaining * (weights / float(np.sum(weights)))
		projected = np.minimum(projected, capacities)
		slack = target_demand - float(np.sum(projected))
		if slack > 1e-9:
			room = capacities - projected
			room_total = float(np.sum(room))
			if room_total > 0.0:
				projected += slack * (room / room_total)

	for local_index, generator_index in enumerate(active_indices):
		hour_outputs[generator_index] = projected[local_index]
	for generator_index in np.flatnonzero(1 - hour_state):
		hour_outputs[generator_index] = 0.0
	return hour_outputs


def initialize_particles(chromosome, generators_list, n_particles=50):
	"""Initialize particle positions and velocities for the given chromosome."""
	chromosome = np.asarray(chromosome, dtype=int)
	rng = np.random.default_rng(42)
	base_position = _base_dispatch_from_demand(chromosome, demand_module.generate_demand_profile(), generators_list).reshape(-1)
	lower_bounds, upper_bounds = _get_particle_bounds(generators_list, chromosome)
	velocity_scale = _initial_velocity_scale(generators_list, chromosome)

	positions = np.zeros((n_particles, chromosome.size), dtype=float)
	velocities = np.zeros((n_particles, chromosome.size), dtype=float)

	for particle_index in range(n_particles):
		if particle_index == 0:
			position = base_position.copy()
		else:
			position = np.zeros(chromosome.size, dtype=float)
			for hour in range(chromosome.shape[0]):
				for generator_index, generator in enumerate(generators_list):
					flat_index = hour * chromosome.shape[1] + generator_index
					if chromosome[hour, generator_index] == 1:
						position[flat_index] = rng.uniform(generator["min_output_mw"], generator["capacity_mw"])
					else:
						position[flat_index] = 0.0
		position = np.clip(position, lower_bounds, upper_bounds)
		positions[particle_index] = position
		velocities[particle_index] = rng.uniform(-1.0, 1.0, size=chromosome.size) * np.where(velocity_scale > 0.0, velocity_scale, 0.05)

	return positions, velocities


def clip_to_feasible(position, chromosome, generators_list):
	"""Clip a particle to the generator/hour feasibility bounds."""
	chromosome = np.asarray(chromosome, dtype=int)
	original_shape = np.asarray(position).shape
	position = np.asarray(position, dtype=float).reshape(chromosome.shape)
	repaired = np.zeros_like(position)
	for hour in range(chromosome.shape[0]):
		repaired[hour] = _repair_hourly_outputs(position[hour], chromosome[hour], generators_list)
	return repaired.reshape(original_shape)


def evaluate_particle(position, chromosome, demand_profile, power_flow_matrix):
	"""Evaluate a particle using the same cost components as the fitness model."""
	chromosome = np.asarray(chromosome, dtype=int)
	position = np.asarray(position, dtype=float).reshape(chromosome.shape)
	total_demand = np.asarray(demand_profile["total"], dtype=float)

	generation_cost = 0.0
	startup_cost = 0.0
	unmet_mwh = 0.0
	hours_fully_met = 0
	previous_hour = np.zeros(chromosome.shape[1], dtype=int)

	for hour in range(chromosome.shape[0]):
		hour_state = chromosome[hour]
		hour_outputs = _repair_hourly_outputs(position[hour], hour_state, GENERATOR_FLEET)
		hour_generation = float(np.sum(hour_outputs))
		generation_cost += float(np.sum(hour_outputs * np.array([generator["cost_per_mwh"] for generator in GENERATOR_FLEET], dtype=float)))
		unmet_mwh += max(0.0, float(total_demand[hour]) - hour_generation)
		if hour_generation >= float(total_demand[hour]) - 1e-9:
			hours_fully_met += 1
		startup_mask = (hour_state == 1) & (previous_hour == 0)
		for generator_index in np.flatnonzero(startup_mask):
			startup_cost += GENERATOR_FLEET[generator_index]["startup_cost"]
		previous_hour = hour_state.copy()

	transmission_cost = 0.0
	if power_flow_matrix is not None:
		power_flow_matrix = np.asarray(power_flow_matrix, dtype=float)
		if power_flow_matrix.ndim == 3:
			transmission_cost = float(sum(grid_module.compute_transmission_cost(power_flow_matrix[hour]) for hour in range(power_flow_matrix.shape[0])))
		else:
			transmission_cost = grid_module.compute_transmission_cost(power_flow_matrix)

	unmet_penalty = unmet_mwh * config.UNMET_DEMAND_PENALTY
	total_cost = generation_cost + startup_cost + transmission_cost + unmet_penalty
	reliability_pct = (hours_fully_met / config.PLANNING_HORIZON) * 100.0
	return float(total_cost), float(reliability_pct)


def run_pso(best_chromosome, best_power_flow, demand_profile, config_override=None):
	"""Run PSO as a streaming generator and return the final best schedule."""
	pso_config = dict(config.PSO_CONFIG)
	if config_override:
		pso_config.update(config_override)

	n_particles = int(pso_config["n_particles"])
	n_iterations = int(pso_config["n_iterations"])
	w = float(pso_config["w"])
	c1 = float(pso_config["c1"])
	c2 = float(pso_config["c2"])

	chromosome = np.asarray(best_chromosome, dtype=int)
	positions, velocities = initialize_particles(chromosome, GENERATOR_FLEET, n_particles=n_particles)

	seed_position = np.asarray(best_power_flow, dtype=float)
	if seed_position.ndim == 3:
		seed_position = np.sum(seed_position, axis=2)
	if seed_position.shape == chromosome.shape:
		positions[0] = clip_to_feasible(seed_position.reshape(-1), chromosome, GENERATOR_FLEET)

	total_demand = np.asarray(demand_profile["total"], dtype=float)
	for hour in range(chromosome.shape[0]):
		positions[0].reshape(chromosome.shape)[hour] = _project_hour_to_demand(
			positions[0].reshape(chromosome.shape)[hour],
			chromosome[hour],
			total_demand[hour],
			GENERATOR_FLEET,
		)
	positions[0] = positions[0].reshape(-1)

	position_bounds = _initial_velocity_scale(GENERATOR_FLEET, chromosome)
	velocity_limits = np.where(position_bounds > 0.0, position_bounds, 0.05)

	pbest_positions = positions.copy()
	pbest_costs = np.full(n_particles, np.inf, dtype=float)
	pbest_reliabilities = np.zeros(n_particles, dtype=float)
	gbest_position = None
	gbest_cost = float("inf")
	gbest_reliability = 0.0
	convergence_history = []
	rng = np.random.default_rng(42)

	for iteration in range(1, n_iterations + 1):
		particle_costs = np.zeros(n_particles, dtype=float)
		particle_reliabilities = np.zeros(n_particles, dtype=float)

		for particle_index in range(n_particles):
			positions[particle_index] = clip_to_feasible(positions[particle_index], chromosome, GENERATOR_FLEET)
			cost, reliability = evaluate_particle(positions[particle_index], chromosome, demand_profile, best_power_flow)
			particle_costs[particle_index] = cost
			particle_reliabilities[particle_index] = reliability
			if cost < pbest_costs[particle_index]:
				pbest_costs[particle_index] = cost
				pbest_positions[particle_index] = positions[particle_index].copy()
				pbest_reliabilities[particle_index] = reliability
			if cost < gbest_cost:
				gbest_cost = cost
				gbest_position = positions[particle_index].copy()
				gbest_reliability = reliability

		convergence_history.append(float(gbest_cost))
		avg_cost = float(np.mean(particle_costs))
		best_reliability = float(gbest_reliability)
		yield {
			"iteration": iteration,
			"best_cost": float(gbest_cost),
			"avg_cost": avg_cost,
			"best_reliability": best_reliability,
			"best_position": None if gbest_position is None else gbest_position.tolist(),
		}

		if iteration == n_iterations:
			break

		for particle_index in range(n_particles):
			r1 = rng.random(chromosome.size)
			r2 = rng.random(chromosome.size)
			velocities[particle_index] = (
				w * velocities[particle_index]
				+ c1 * r1 * (pbest_positions[particle_index] - positions[particle_index])
				+ c2 * r2 * (gbest_position - positions[particle_index])
			)
			velocities[particle_index] = np.clip(velocities[particle_index], -velocity_limits, velocity_limits)
			positions[particle_index] = positions[particle_index] + velocities[particle_index]
			positions[particle_index] = clip_to_feasible(positions[particle_index], chromosome, GENERATOR_FLEET)
			position_matrix = positions[particle_index].reshape(chromosome.shape)
			for hour in range(chromosome.shape[0]):
				position_matrix[hour] = _project_hour_to_demand(
					position_matrix[hour],
					chromosome[hour],
					total_demand[hour],
					GENERATOR_FLEET,
				)
			positions[particle_index] = position_matrix.reshape(-1)

	return {
		"best_position": None if gbest_position is None else gbest_position.copy(),
		"best_cost": float(gbest_cost),
		"best_reliability": float(gbest_reliability),
		"convergence_history": convergence_history,
		"iterations_run": n_iterations,
	}
