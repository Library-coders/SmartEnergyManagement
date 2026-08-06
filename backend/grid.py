"""Transmission cost and loss matrices for the Smart City Energy Management System."""

import numpy as np


# -----------------------------------------------------------------------------
# Generator-to-zone transmission cost matrix ($/MWh)
# Rows: Coal, Gas Turbine 1, Gas Turbine 2, Hydro, Diesel Peaker
# Columns: Residential, Industrial, Hospital
# -----------------------------------------------------------------------------
_TRANSMISSION_COST_MATRIX = np.array(
	[
		[2.1, 3.5, 4.2],
		[1.8, 2.2, 3.1],
		[1.9, 2.4, 3.3],
		[3.2, 4.1, 2.8],
		[2.5, 3.0, 1.9],
	],
	dtype=float,
)


# -----------------------------------------------------------------------------
# Generator-to-zone transmission loss matrix (fraction of power lost)
# -----------------------------------------------------------------------------
_TRANSMISSION_LOSS_MATRIX = np.array(
	[
		[0.02, 0.03, 0.04],
		[0.02, 0.03, 0.05],
		[0.02, 0.03, 0.05],
		[0.03, 0.04, 0.02],
		[0.03, 0.04, 0.05],
	],
	dtype=float,
)


def get_transmission_cost_matrix():
	"""Return the 5x3 generator-to-zone transmission cost matrix."""
	return _TRANSMISSION_COST_MATRIX


def get_transmission_loss_matrix():
	"""Return the 5x3 generator-to-zone transmission loss matrix."""
	return _TRANSMISSION_LOSS_MATRIX


def compute_transmission_cost(power_flow_matrix):
	"""Compute total transmission cost for a 5x3 MW flow matrix."""
	power_flow_matrix = np.asarray(power_flow_matrix, dtype=float)
	if power_flow_matrix.shape != _TRANSMISSION_COST_MATRIX.shape:
		raise ValueError("power_flow_matrix must have shape (5, 3)")
	return float(np.sum(power_flow_matrix * _TRANSMISSION_COST_MATRIX))
