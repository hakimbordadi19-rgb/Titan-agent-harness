"""TITAN Scientific Engine: quantum, molecular water and droplet physics."""

from dataclasses import dataclass
import math

# Physical constants (SI)
H = 6.62607015e-34
HBAR = H / (2 * math.pi)
K_B = 1.380649e-23
WATER_DENSITY = 997.0
WATER_SURFACE_TENSION = 0.072
WATER_MOLAR_MASS = 0.01801528
AVOGADRO = 6.02214076e23
GRAVITY = 9.80665


def positive(value, name):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return value


@dataclass(frozen=True)
class WaterMolecule:
    bond_length_m: float = 0.09584e-9
    bond_angle_deg: float = 104.5

    def geometry(self):
        r = positive(self.bond_length_m, "bond length")
        angle = math.radians(self.bond_angle_deg)
        if not 0 < self.bond_angle_deg < 180:
            raise ValueError("Invalid bond angle")

        # Oxygen at origin; two hydrogen atoms in the molecular plane.
        return {
            "oxygen_m": (0.0, 0.0, 0.0),
            "hydrogen_1_m": (
                r * math.sin(angle / 2),
                r * math.cos(angle / 2), 0.0),
            "hydrogen_2_m": (
                -r * math.sin(angle / 2),
                r * math.cos(angle / 2), 0.0),
            "bond_angle_deg": self.bond_angle_deg,
        }


@dataclass(frozen=True)
class WaterDroplet:
    radius_m: float
    density: float = WATER_DENSITY
    surface_tension: float = WATER_SURFACE_TENSION

    def properties(self):
        r = positive(self.radius_m, "radius")
        rho = positive(self.density, "density")
        gamma = positive(self.surface_tension, "surface tension")

        volume = (4 / 3) * math.pi * r**3
        area = 4 * math.pi * r**2
        mass = rho * volume

        return {
            "radius_m": r,
            "volume_m3": volume,
            "surface_area_m2": area,
            "mass_kg": mass,
            "molecules_approx": (
                mass / WATER_MOLAR_MASS * AVOGADRO),
            "laplace_pressure_pa": 2 * gamma / r,
        }


@dataclass
class PointParticle:
    """A point-like droplet marker moving under constant acceleration."""
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0

    def step(self, dt, ax=0.0, ay=-GRAVITY):
        dt = float(dt)
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError("dt must be finite and positive")

        self.x += self.vx * dt + 0.5 * ax * dt**2
        self.y += self.vy * dt + 0.5 * ay * dt**2
        self.vx += ax * dt
        self.vy += ay * dt
        return self.x, self.y, self.vx, self.vy


class QuantumWell:
    """One-dimensional infinite potential well."""

    def __init__(self, width_m, particle_mass_kg):
        self.width = positive(width_m, "well width")
        self.mass = positive(particle_mass_kg, "particle mass")

    def energy_joule(self, n):
        if not isinstance(n, int) or n < 1:
            raise ValueError("Quantum number n must be a positive integer")
        return n**2 * H**2 / (8 * self.mass * self.width**2)

    def probability_density(self, n, x_m):
        if not isinstance(n, int) or n < 1:
            raise ValueError("Quantum number n must be a positive integer")
        x = float(x_m)
        if not math.isfinite(x) or not 0 <= x <= self.width:
            raise ValueError("Position outside quantum well")
        return (2 / self.width) * math.sin(
            n * math.pi * x / self.width
        )**2

    def thermal_energy_scale(self, temperature_k):
        t = positive(temperature_k, "temperature")
        return K_B * t


def run_self_tests():
    water = WaterMolecule().geometry()
    assert math.isclose(water["bond_angle_deg"], 104.5)

    droplet = WaterDroplet(1e-3).properties()
    assert droplet["volume_m3"] > 0
    assert droplet["mass_kg"] > 0
    assert droplet["laplace_pressure_pa"] > 0

    particle = PointParticle()
    particle.step(0.1)
    assert particle.y < 0

    electron_mass = 9.1093837139e-31
    well = QuantumWell(1e-9, electron_mass)
    assert well.energy_joule(2) > well.energy_joule(1)
    assert well.probability_density(1, 0) == 0

    return {
        "water_molecule": "PASS",
        "water_droplet": "PASS",
        "point_particle": "PASS",
        "quantum_well": "PASS",
    }


if __name__ == "__main__":
    import json
    print(json.dumps(run_self_tests(), indent=2))
