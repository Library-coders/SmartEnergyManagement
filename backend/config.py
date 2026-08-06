"""Configuration for the Smart City Energy Management System."""

# -----------------------------------------------------------------------------
# Generator fleet
# -----------------------------------------------------------------------------
GENERATORS = [
	{
		"name": "Coal",
		"capacity_mw": 200,
		"cost_per_mwh": 18,
		"startup_cost": 500,
		"co2_kg_per_mwh": 0.9,
	},
	{
		"name": "Gas Turbine 1",
		"capacity_mw": 150,
		"cost_per_mwh": 25,
		"startup_cost": 300,
		"co2_kg_per_mwh": 0.5,
	},
	{
		"name": "Gas Turbine 2",
		"capacity_mw": 150,
		"cost_per_mwh": 25,
		"startup_cost": 300,
		"co2_kg_per_mwh": 0.5,
	},
	{
		"name": "Hydro",
		"capacity_mw": 100,
		"cost_per_mwh": 5,
		"startup_cost": 100,
		"co2_kg_per_mwh": 0.0,
	},
	{
		"name": "Diesel Peaker",
		"capacity_mw": 80,
		"cost_per_mwh": 45,
		"startup_cost": 800,
		"co2_kg_per_mwh": 1.2,
	},
]

# -----------------------------------------------------------------------------
# Demand zones
# -----------------------------------------------------------------------------
ZONES = ["Residential", "Industrial", "Hospital"]

# -----------------------------------------------------------------------------
# Genetic Algorithm hyperparameters
# -----------------------------------------------------------------------------
GA_CONFIG = {
	"population": 100,
	"generations": 80,
	"crossover_rate": 0.85,
	"mutation_rate": 0.02,
	"elite_size": 5,
}

# -----------------------------------------------------------------------------
# Ant Colony Optimization hyperparameters
# -----------------------------------------------------------------------------
ACO_CONFIG = {
	"n_ants": 30,
	"n_iterations": 50,
	"alpha": 1.0,
	"beta": 2.0,
	"evaporation": 0.3,
	"Q": 100,
}

# -----------------------------------------------------------------------------
# Particle Swarm Optimization hyperparameters
# -----------------------------------------------------------------------------
PSO_CONFIG = {
	"n_particles": 50,
	"n_iterations": 60,
	"w": 0.7,
	"c1": 1.5,
	"c2": 1.5,
}

# -----------------------------------------------------------------------------
# Planning and optimization targets
# -----------------------------------------------------------------------------
UNMET_DEMAND_PENALTY = 1000  # per MWh unmet
PLANNING_HORIZON = 24  # hours
TARGET_COST = 86466
TARGET_GENERATIONS = 58
