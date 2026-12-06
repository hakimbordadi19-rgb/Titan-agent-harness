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
