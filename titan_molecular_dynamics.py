"""TITAN molecular dynamics: numerical forces and Velocity Verlet."""

import math
from titan_water_interactions import pair_energy

WATER_MOLECULE_MASS = 18.01528e-3 / 6.02214076e23


def force_between(a, b, rotation_a=0.0, rotation_b=0.0):
    """Force on molecule B, using a central energy gradient."""
    h = 1e-14
    force = []

    for axis in range(3):
        plus = list(b)
        minus = list(b)
        plus[axis] += h
        minus[axis] -= h

        ep = pair_energy(a, plus, rotation_a, rotation_b)
        em = pair_energy(a, minus, rotation_a, rotation_b)

        component = -(ep - em) / (2 * h)
        if not math.isfinite(component):
            raise ArithmeticError("Non-finite force")
        force.append(component)

    return tuple(force)


def acceleration(force, mass=WATER_MOLECULE_MASS):
    if not math.isfinite(mass) or mass <= 0:
        raise ValueError("Mass must be finite and positive")
    return tuple(float(f) / mass for f in force)


class MolecularPair:
    """Two rigid water molecules with translational motion."""

    def __init__(self, position_a, position_b,
                 velocity_a=(0.0, 0.0, 0.0),
                 velocity_b=(0.0, 0.0, 0.0),
                 mass=WATER_MOLECULE_MASS):
        self.a = list(map(float, position_a))
        self.b = list(map(float, position_b))
        self.va = list(map(float, velocity_a))
        self.vb = list(map(float, velocity_b))
        self.mass = float(mass)

        if self.mass <= 0 or not math.isfinite(self.mass):
            raise ValueError("Invalid mass")

    def energy(self):
        kinetic = 0.5 * self.mass * sum(
            v*v for v in self.va + self.vb
        )
        potential = pair_energy(self.a, self.b)
        return kinetic + potential

    def step(self, dt):
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError("Time step must be positive and finite")

        f0 = force_between(self.a, self.b)
        aa0 = [-f / self.mass for f in f0]
        ab0 = [f / self.mass for f in f0]

        for i in range(3):
            self.a[i] += self.va[i]*dt + 0.5*aa0[i]*dt*dt
            self.b[i] += self.vb[i]*dt + 0.5*ab0[i]*dt*dt

        f1 = force_between(self.a, self.b)

        for i in range(3):
            aa1 = -f1[i] / self.mass
            ab1 = f1[i] / self.mass
            self.va[i] += 0.5 * (aa0[i] + aa1) * dt
            self.vb[i] += 0.5 * (ab0[i] + ab1) * dt

        return {
            "position_a_m": tuple(self.a),
            "position_b_m": tuple(self.b),
            "total_energy_j": self.energy(),
        }


def self_test():
    a = (0.0, 0.0, 0.0)
    b = (4.0e-10, 0.0, 0.0)

    f = force_between(a, b)
    assert len(f) == 3
    assert all(math.isfinite(x) for x in f)

    acc = acceleration(f)
    assert all(math.isfinite(x) for x in acc)

    system = MolecularPair(
        a, b,
        velocity_a=(0.0, 0.0, 0.0),
        velocity_b=(0.0, 0.0, 0.0),
    )
    before = system.energy()
    state = system.step(1e-16)
    after = state["total_energy_j"]

    assert math.isfinite(before)
    assert math.isfinite(after)
    assert all(math.isfinite(x) for x in state["position_b_m"])

    return {
        "molecular_force": "PASS",
        "newton_acceleration": "PASS",
        "velocity_verlet_step": "PASS",
        "energy_finite": "PASS",
        "initial_energy_j": before,
        "final_energy_j": after,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(self_test(), indent=2))
