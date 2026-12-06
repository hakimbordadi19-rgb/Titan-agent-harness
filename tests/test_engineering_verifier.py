import pytest

from agent.engineering_verifier import (
    check_calculation,
    convert_units,
    compare_values,
)


def test_check_calculation_addition():
    result = check_calculation("add", 12, 8)
    assert result == 20


def test_check_calculation_multiplication():
    result = check_calculation("multiply", 6, 7)
    assert result == 42


def test_check_calculation_division_by_zero():
    with pytest.raises(ZeroDivisionError):
        check_calculation("divide", 10, 0)


def test_check_calculation_unknown_operation():
    with pytest.raises(ValueError):
        check_calculation("unknown", 2, 3)


def test_convert_units_meters_to_centimeters():
    assert convert_units(2, "m", "cm") == 200


def test_convert_units_kilometers_to_meters():
    assert convert_units(1.5, "km", "m") == 1500


def test_convert_units_incompatible():
    with pytest.raises(ValueError):
        convert_units(1, "kg", "m")


def test_compare_values_within_tolerance():
    assert compare_values(100, 100.01, tolerance=0.001)


def test_compare_values_outside_tolerance():
    assert not compare_values(100, 105, tolerance=0.001)


def test_calculation_rejects_non_finite_result():
    with pytest.raises(ValueError):
        check_calculation("multiply", 1e308, 1e308)


def test_calculation_rejects_unknown_operation():
    with pytest.raises(ValueError):
        check_calculation("power", 2, 3)


def test_convert_units_same_unit():
    assert convert_units(12.5, "m", "m") == 12.5


def test_convert_units_rejects_unknown_unit():
    with pytest.raises(ValueError):
        convert_units(10, "mile", "m")


def test_compare_values_rejects_negative_tolerance():
    with pytest.raises(ValueError):
        compare_values(1, 1, tolerance=-0.1)


def test_compare_values_rejects_nan():
    with pytest.raises(ValueError):
        compare_values(float("nan"), 1)


def test_decimal_addition_preserves_decimal_precision():
    result = check_calculation("add", 0.1, 0.2)
    assert str(result) == "0.3"


def test_convert_units_rejects_non_string_units():
    with pytest.raises(ValueError, match="Units must be strings"):
        convert_units(1, [], "m")


def test_calculation_rejects_boolean_input():
    with pytest.raises(ValueError, match="Boolean values"):
        check_calculation("add", True, 2)


def test_calculation_rejects_infinity():
    with pytest.raises(ValueError, match="finite"):
        check_calculation("add", float("inf"), 2)


def test_unit_conversion_rejects_overflow():
    with pytest.raises(ValueError, match="numeric range"):
        convert_units(1e308, "km", "mm")
