"""24-hour demand profile generation for the Smart City Energy Management System."""

import numpy as np


# -----------------------------------------------------------------------------
# Base demand shapes before noise is applied
# -----------------------------------------------------------------------------
_RESIDENTIAL_BASE = np.array(
	[80, 78, 76, 76, 78, 90, 135, 180, 180, 160, 135, 115, 105, 105, 115, 130, 150, 180, 205, 220, 215, 190, 140, 100],
	dtype=float,
)

_INDUSTRIAL_BASE = np.array(
	[120, 120, 120, 120, 120, 120, 120, 120, 250, 250, 250, 250, 250, 250, 250, 250, 250, 250, 120, 120, 120, 120, 120, 120],
	dtype=float,
)

_HOSPITAL_BASE = np.array(
	[50, 50, 50, 50, 50, 55, 58, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 58, 55, 52, 50],
	dtype=float,
)


def _apply_noise(base_profile, rng):
	"""Apply small multiplicative noise to a base demand profile."""
	noise = rng.uniform(-0.05, 0.05, size=base_profile.shape)
	return base_profile * (1.0 + noise)


def generate_demand_profile():
	"""Generate a noisy 24-hour duck curve demand profile for the three zones."""
	rng = np.random.default_rng(42)

	residential = _apply_noise(_RESIDENTIAL_BASE, rng)
	industrial = _apply_noise(_INDUSTRIAL_BASE, rng)
	hospital = _apply_noise(_HOSPITAL_BASE, rng)
	total = residential + industrial + hospital

	return {
		"residential": residential,
		"industrial": industrial,
		"hospital": hospital,
		"total": total,
	}
