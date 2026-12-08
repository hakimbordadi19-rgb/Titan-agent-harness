"""Deterministic verification helpers for engineering calculations."""

import math
from decimal import Decimal, DecimalException


def _decimal(value: float) -> Decimal:
    """Convert numeric input without importing binary float artifacts."""
    if isinstance(value, bool):
        raise ValueError("Boolean values are not valid measurements")

    try:
        result = Decimal(str(value))
    except (DecimalException, TypeError, ValueError):
        raise ValueError("Input must be a valid finite number") from None

    if not result.is_finite():
        raise ValueError("Input must be finite")

    return result


def _to_float(value: Decimal) -> float:
    """Return a compatible float result and reject overflow."""
    try:
        result = float(value)
    except (OverflowError, ValueError):
        raise ValueError("Result is outside the supported numeric range") from None

    if not math.isfinite(result):
        raise ValueError("Result is outside the supported numeric range")

    return result


def check_calculation(operation: str, a: float, b: float) -> float:
    """Execute a supported arithmetic operation using decimal arithmetic."""
    left = _decimal(a)
    right = _decimal(b)

    operations = {
        "add": lambda: left + right,
        "subtract": lambda: left - right,
        "multiply": lambda: left * right,
        "divide": lambda: left / right,
    }

    if operation not in operations:
        raise ValueError(f"Unsupported operation: {operation}")

    if operation == "divide" and right == 0:
        raise ZeroDivisionError("division by zero")

    try:
        result = operations[operation]()
    except DecimalException:
        raise ValueError("Invalid arithmetic operation") from None

    return _to_float(result)


_UNIT_GROUPS = {
    "length": {
        "m": Decimal("1"),
        "cm": Decimal("0.01"),
        "mm": Decimal("0.001"),
        "km": Decimal("1000"),
    },
    "mass": {
        "kg": Decimal("1"),
        "g": Decimal("0.001"),
        "mg": Decimal("0.000001"),
    },
    "time": {
        "s": Decimal("1"),
        "min": Decimal("60"),
        "h": Decimal("3600"),
    },
    "force": {
        "N": Decimal("1"),
        "kN": Decimal("1000"),
    },
    "pressure": {
        "Pa": Decimal("1"),
        "kPa": Decimal("1000"),
        "MPa": Decimal("1000000"),
    },
}


def convert_units(value: float, from_unit: str, to_unit: str) -> float:
    """Convert between supported units of the same physical dimension."""
    if not isinstance(from_unit, str) or not isinstance(to_unit, str):
        raise ValueError("Units must be strings")

    source_group = None
    target_group = None

    for group in _UNIT_GROUPS.values():
        if from_unit in group:
            source_group = group
        if to_unit in group:
            target_group = group

    if source_group is None or target_group is None:
        raise ValueError("Unsupported unit")

    if source_group is not target_group:
        raise ValueError("Incompatible unit dimensions")

    number = _decimal(value)
    result = number * source_group[from_unit] / target_group[to_unit]

    return _to_float(result)


def compare_values(
    actual: float,
    expected: float,
    tolerance: float = 1e-6,
) -> bool:
    """Compare finite values using decimal relative and absolute tolerance."""
    actual_value = _decimal(actual)
    expected_value = _decimal(expected)
    allowed_error = _decimal(tolerance)

    if allowed_error < 0:
        raise ValueError("Tolerance must be non-negative")

    difference = abs(actual_value - expected_value)
    scale = max(abs(actual_value), abs(expected_value))

    return difference <= max(allowed_error, allowed_error * scale)


_PI = Decimal("3.141592653589793238462643383279502884")


def _non_negative(value, name):
    number = _decimal(value)
    if number < 0:
        raise ValueError(f"{name} must be non-negative")
    return number


def _positive(value, name):
    number = _decimal(value)
    if number <= 0:
        raise ValueError(f"{name} must be positive")
    return number


def rectangle_area(length, width):
    return _to_float(
        _non_negative(length, "length") *
        _non_negative(width, "width")
    )


def triangle_area(base, height):
    return _to_float(
        _non_negative(base, "base") *
        _non_negative(height, "height") / Decimal("2")
    )


def circle_area(radius):
    r = _non_negative(radius, "radius")
    return _to_float(_PI * r * r)


def box_volume(length, width, height):
    return _to_float(
        _non_negative(length, "length") *
        _non_negative(width, "width") *
        _non_negative(height, "height")
    )


def cylinder_volume(radius, height):
    r = _non_negative(radius, "radius")
    h = _non_negative(height, "height")
    return _to_float(_PI * r * r * h)


def calculate_force(mass, acceleration):
    m = _non_negative(mass, "mass")
    a = _decimal(acceleration)
    return _to_float(m * a)


def calculate_pressure(force, area):
    f = _non_negative(force, "force")
    a = _positive(area, "area")
    return _to_float(f / a)


def calculate_density(mass, volume):
    m = _non_negative(mass, "mass")
    v = _positive(volume, "volume")
    return _to_float(m / v)


def calculate_stress(force, area):
    return calculate_pressure(force, area)


def kinetic_energy(mass, velocity):
    m = _non_negative(mass, "mass")
    v = _decimal(velocity)
    return _to_float(m * v * v / Decimal("2"))


def potential_energy(mass, height, gravity=9.80665):
    m = _non_negative(mass, "mass")
    h = _decimal(height)
    g = _non_negative(gravity, "gravity")
    return _to_float(m * g * h)
