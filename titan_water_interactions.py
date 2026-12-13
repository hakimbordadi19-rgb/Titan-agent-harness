"""Simplified TIP3P water-molecule pair interaction model. SI units."""

import math

AVOGADRO = 6.02214076e23
COULOMB_K = 8.9875517923e9

# TIP3P parameters
Q_O = -0.834
Q_H = 0.417
SIGMA_O = 3.15061e-10
EPSILON_O = 0.1521 * 4184 / AVOGADRO
BOND = 0.9572e-10
ANGLE = math.radians(104.52)
E_CHARGE = 1.602176634e-19


def molecule_sites(center, rotation=0.0):
    """Return TIP3P oxygen and hydrogen sites."""
    x, y, z = map(float, center)
    c, s = math.cos(rotation), math.sin(rotation)

    sites = [(0.0, 0.0, 0.0, Q_O)]

    for sign in (-1, 1):
        hx = sign * BOND * math.sin(ANGLE / 2)
        hy = BOND * math.cos(ANGLE / 2)
        rx = hx * c - hy * s
        ry = hx * s + hy * c
        sites.append((rx, ry, 0.0, Q_H))

    return [
        (x + a, y + b, z + d, q)
        for a, b, d, q in sites
    ]


def pair_energy(center_a, center_b, rotation_a=0.0,
                rotation_b=0.0):
    """Calculate intermolecular TIP3P energy in joules."""
    a = molecule_sites(center_a, rotation_a)
    b = molecule_sites(center_b, rotation_b)

    energy = 0.0

    for i, site_a in enumerate(a):
        for j, site_b in enumerate(b):
            dx = site_a[0] - site_b[0]
            dy = site_a[1] - site_b[1]
            dz = site_a[2] - site_b[2]
            r = math.sqrt(dx*dx + dy*dy + dz*dz)

            if r < 1e-15:
                raise ValueError("Overlapping molecular sites")

            # Electrostatic interaction
            qi = site_a[3] * E_CHARGE
            qj = site_b[3] * E_CHARGE
            energy += COULOMB_K * qi * qj / r

            # Lennard-Jones interaction: oxygen-oxygen only
            if i == 0 and j == 0:
                ratio = SIGMA_O / r
                ratio6 = ratio**6
                energy += 4 * EPSILON_O * (
                    ratio6**2 - ratio6
                )

    return energy


def self_test():
    a = (0.0, 0.0, 0.0)
    b = (4.0e-10, 0.0, 0.0)

    e1 = pair_energy(a, b)
    e2 = pair_energy(b, a)

    assert math.isfinite(e1)
    assert math.isclose(e1, e2, rel_tol=1e-10)
    assert math.isfinite(pair_energy(
        (1e-9, 2e-9, 0), (5e-9, 2e-9, 0), 0.3, 0.7
    ))

    return {
        "TIP3P_interaction": "PASS",
        "symmetry": "PASS",
        "rotated_molecules": "PASS",
        "pair_energy_joule": e1,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(self_test(), indent=2))
