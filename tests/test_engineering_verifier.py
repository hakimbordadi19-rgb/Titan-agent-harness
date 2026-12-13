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


def test_rectangle_area():
    from agent.engineering_verifier import rectangle_area
    assert rectangle_area(2, 3) == 6


def test_triangle_area():
    from agent.engineering_verifier import triangle_area
    assert triangle_area(10, 4) == 20


def test_circle_area():
    from agent.engineering_verifier import circle_area
    assert circle_area(1) == pytest.approx(3.141592653589793)


def test_box_volume():
    from agent.engineering_verifier import box_volume
    assert box_volume(2, 3, 4) == 24


def test_cylinder_volume():
    from agent.engineering_verifier import cylinder_volume
    assert cylinder_volume(1, 2) == pytest.approx(6.283185307179586)


def test_calculate_force():
    from agent.engineering_verifier import calculate_force
    assert calculate_force(10, 9.8) == 98


def test_calculate_pressure():
    from agent.engineering_verifier import calculate_pressure
    assert calculate_pressure(100, 5) == 20


def test_calculate_density():
    from agent.engineering_verifier import calculate_density
    assert calculate_density(100, 20) == 5


def test_calculate_stress():
    from agent.engineering_verifier import calculate_stress
    assert calculate_stress(200, 10) == 20


def test_kinetic_energy():
    from agent.engineering_verifier import kinetic_energy
    assert kinetic_energy(2, 3) == 9


def test_potential_energy():
    from agent.engineering_verifier import potential_energy
    assert potential_energy(2, 10, 9.8) == 196


def test_rectangle_area_rejects_negative():
    from agent.engineering_verifier import rectangle_area
    with pytest.raises(ValueError):
        rectangle_area(-2, 3)


def test_triangle_area_rejects_negative():
    from agent.engineering_verifier import triangle_area
    with pytest.raises(ValueError):
        triangle_area(2, -3)


def test_circle_area_zero_radius():
    from agent.engineering_verifier import circle_area
    assert circle_area(0) == 0


def test_box_volume_zero_dimension():
    from agent.engineering_verifier import box_volume
    assert box_volume(2, 3, 0) == 0


def test_cylinder_volume_negative_radius():
    from agent.engineering_verifier import cylinder_volume
    with pytest.raises(ValueError):
        cylinder_volume(-1, 2)


def test_pressure_rejects_zero_area():
    from agent.engineering_verifier import calculate_pressure
    with pytest.raises(ValueError):
        calculate_pressure(100, 0)


def test_density_rejects_zero_volume():
    from agent.engineering_verifier import calculate_density
    with pytest.raises(ValueError):
        calculate_density(10, 0)


def test_stress_rejects_zero_area():
    from agent.engineering_verifier import calculate_stress
    with pytest.raises(ValueError):
        calculate_stress(100, 0)


def test_kinetic_energy_negative_velocity():
    from agent.engineering_verifier import kinetic_energy
    assert kinetic_energy(2, -3) == 9


def test_potential_energy_negative_height():
    from agent.engineering_verifier import potential_energy
    assert potential_energy(2, -10, 9.8) == -196


def test_force_negative_acceleration():
    from agent.engineering_verifier import calculate_force
    assert calculate_force(10, -2) == -20


def test_force_rejects_negative_mass():
    from agent.engineering_verifier import calculate_force
    with pytest.raises(ValueError):
        calculate_force(-1, 2)


def test_density_rejects_negative_mass():
    from agent.engineering_verifier import calculate_density
    with pytest.raises(ValueError):
        calculate_density(-1, 2)


def test_kinetic_energy_rejects_negative_mass():
    from agent.engineering_verifier import kinetic_energy
    with pytest.raises(ValueError):
        kinetic_energy(-1, 2)


def test_potential_energy_rejects_negative_mass():
    from agent.engineering_verifier import potential_energy
    with pytest.raises(ValueError):
        potential_energy(-1, 2)


def test_potential_energy_zero_gravity():
    from agent.engineering_verifier import potential_energy
    assert potential_energy(2, 10, 0) == 0


def test_rectangle_area_decimal_precision():
    from agent.engineering_verifier import rectangle_area
    assert rectangle_area(0.1, 0.2) == 0.02


def test_box_volume_decimal_precision():
    from agent.engineering_verifier import box_volume
    assert box_volume(0.1, 0.2, 0.3) == 0.006


def test_force_rejects_nan_mass():
    from agent.engineering_verifier import calculate_force
    with pytest.raises(ValueError):
        calculate_force(float("nan"), 2)


def test_pressure_rejects_infinite_force():
    from agent.engineering_verifier import calculate_pressure
    with pytest.raises(ValueError):
        calculate_pressure(float("inf"), 2)


def test_circle_area_rejects_infinite_radius():
    from agent.engineering_verifier import circle_area
    with pytest.raises(ValueError):
        circle_area(float("inf"))


def test_cylinder_volume_rejects_nan_height():
    from agent.engineering_verifier import cylinder_volume
    with pytest.raises(ValueError):
        cylinder_volume(2, float("nan"))


def test_energy_rejects_infinite_velocity():
    from agent.engineering_verifier import kinetic_energy
    with pytest.raises(ValueError):
        kinetic_energy(2, float("inf"))


def test_stress_matches_pressure():
    from agent.engineering_verifier import calculate_pressure, calculate_stress
    assert calculate_stress(500, 25) == calculate_pressure(500, 25)


def test_rectangle_area_large_values_reject_overflow():
    from agent.engineering_verifier import rectangle_area
    with pytest.raises(ValueError):
        rectangle_area(1e308, 1e308)


def test_volume_large_values_reject_overflow():
    from agent.engineering_verifier import box_volume
    with pytest.raises(ValueError):
        box_volume(1e308, 1e308, 1e308)


def test_force_large_values_reject_overflow():
    from agent.engineering_verifier import calculate_force
    with pytest.raises(ValueError):
        calculate_force(1e308, 1e308)


def test_energy_large_values_reject_overflow():
    from agent.engineering_verifier import kinetic_energy
    with pytest.raises(ValueError):
        kinetic_energy(1e308, 1e308)


def test_convert_kn_to_newtons():
    assert convert_units(1, "kN", "N") == 1000


def test_convert_mpa_to_kpa():
    assert convert_units(1, "MPa", "kPa") == 1000


def test_convert_mpa_to_pa():
    assert convert_units(2.5, "MPa", "Pa") == 2500000
