"""Genetic Algorithm for energy schedule optimization."""

import numpy as np

try:
	import config
	import fitness as fitness_module
except ImportError:  # pragma: no cover - fallback for package-style imports
	from backend import config
	from backend import fitness as fitness_module


# -----------------------------------------------------------------------------
# Chromosome helpers
# -----------------------------------------------------------------------------
def _repair_chromosome(chromosome, rng):
	"""Ensure every hour has at least one generator online."""
	chromosome = np.asarray(chromosome, dtype=int).copy()
	for hour in range(chromosome.shape[0]):
		if not np.any(chromosome[hour]):
			chromosome[hour, rng.integers(0, chromosome.shape[1])] = 1
	return chromosome


def initialize_population(pop_size, n_hours=24, n_generators=5):
	"""Create a feasible random population of binary schedules."""
	rng = np.random.default_rng()
	population = []
	for _ in range(pop_size):
		chromosome = rng.integers(0, 2, size=(n_hours, n_generators), dtype=int)
		population.append(_repair_chromosome(chromosome, rng))
	return population


def tournament_selection(population, fitness_scores, tournament_size=3):
	"""Select the best individual from a random tournament."""
	rng = np.random.default_rng()
	population_size = len(population)
	tournament_size = min(tournament_size, population_size)
	contestants = rng.choice(population_size, size=tournament_size, replace=False)
	best_index = min(contestants, key=lambda index: fitness_scores[index])
	return population[best_index].copy()


def crossover(parent1, parent2, crossover_rate):
	"""Single-point crossover on flattened chromosomes."""
	rng = np.random.default_rng()
	parent1 = np.asarray(parent1, dtype=int)
	parent2 = np.asarray(parent2, dtype=int)
	if rng.random() >= crossover_rate:
		return parent1.copy(), parent2.copy()

	flat1 = parent1.flatten()
	flat2 = parent2.flatten()
	if flat1.size < 2:
		return parent1.copy(), parent2.copy()
	crossover_point = rng.integers(1, flat1.size)
	child1 = np.concatenate([flat1[:crossover_point], flat2[crossover_point:]]).reshape(parent1.shape)
	child2 = np.concatenate([flat2[:crossover_point], flat1[crossover_point:]]).reshape(parent2.shape)
	return child1, child2


def mutate(chromosome, mutation_rate):
	"""Flip random bits and repair feasibility."""
	rng = np.random.default_rng()
	chromosome = np.asarray(chromosome, dtype=int).copy()
	mutation_mask = rng.random(chromosome.shape) < mutation_rate
	chromosome[mutation_mask] = 1 - chromosome[mutation_mask]
	return _repair_chromosome(chromosome, rng)


# -----------------------------------------------------------------------------
# GA runner
# -----------------------------------------------------------------------------
def run_ga(demand_profile, config_override=None):
	"""Run the full GA and yield generation-level progress dictionaries."""
	ga_config = dict(config.GA_CONFIG)
	if config_override:
		ga_config.update(config_override)

	population_size = int(ga_config["population"])
	generations = int(ga_config["generations"])
	crossover_rate = float(ga_config["crossover_rate"])
	mutation_rate = float(ga_config["mutation_rate"])
	elite_size = int(ga_config["elite_size"])

	population = initialize_population(population_size, config.PLANNING_HORIZON, len(fitness_module.GENERATOR_FLEET))
	best_chromosome = None
	best_fitness = float("inf")
	convergence_history = []

	for generation in range(1, generations + 1):
		fitness_results = [fitness_module.evaluate_fitness(chromosome, demand_profile) for chromosome in population]
		fitness_scores = [result["total_cost"] for result in fitness_results]
		reliabilities = [result["reliability_pct"] for result in fitness_results]

		order = np.argsort(fitness_scores)
		elite = [population[index].copy() for index in order[:elite_size]]

		generation_best_index = int(order[0])
		generation_best_cost = float(fitness_scores[generation_best_index])
		generation_best_reliability = float(reliabilities[generation_best_index])
		convergence_history.append(generation_best_cost)

		if generation_best_cost < best_fitness:
			best_fitness = generation_best_cost
			best_chromosome = population[generation_best_index].copy()

		avg_cost = float(np.mean(fitness_scores))
		progress = {
			"generation": generation,
			"best_cost": generation_best_cost,
			"avg_cost": avg_cost,
			"best_reliability": generation_best_reliability,
		}
		yield progress

		if generation == generations:
			break

		new_population = elite[:]
		while len(new_population) < population_size:
			parent1 = tournament_selection(population, fitness_scores)
			parent2 = tournament_selection(population, fitness_scores)
			child1, child2 = crossover(parent1, parent2, crossover_rate)
			child1 = mutate(child1, mutation_rate)
			child2 = mutate(child2, mutation_rate)
			new_population.append(child1)
			if len(new_population) < population_size:
				new_population.append(child2)
		population = new_population

	return {
		"best_chromosome": best_chromosome,
		"best_fitness": float(best_fitness),
		"convergence_history": convergence_history,
		"generations_run": generations,
	}
