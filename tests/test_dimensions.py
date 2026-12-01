"""Stage 04 (new): dimensions and exact SI conversion."""

from fractions import Fraction
from pathlib import Path

import pytest

from rag4c.pipeline.stages.dimensions import (
    DimensionError, analyse, dim_text, dimension, parse_unit, si_number, to_si)
from rag4c.pipeline.stages.reading import Observable, Reading, Relation, Requirement, read
from rag4c.pipeline.utils.expr_parser import parse_formula

FIXTURES = Path(__file__).parent / "fixtures" / "new"


@pytest.mark.parametrize("unit,factor,dim", [
    ("kg", 1, "M"), ("g", Fraction(1, 1000), "M"), ("lb", Fraction(45359237, 100000000), "M"),
    ("kgf", Fraction(980665, 100000), "L M T^-2"), ("rpm", Fraction(1, 60), "T^-1"), ("s^-1", 1, "T^-1"),
    ("1", 1, "1"), ("revolutions", 1, "1"), ("cycles", 1, "1"), ("%", Fraction(1, 100), "1"),
    ("m3", 1, "L^3"), ("m/s²", 1, "L T^-2"), ("W·h", 3600, "L^2 M T^-2"), ("A·h", 3600, "T I"),
    ("kWh", 3600000, "L^2 M T^-2"), ("m^3/s", 1, "L^3 T^-1")])
def test_units(unit, factor, dim):
    u = parse_unit(unit)
    assert (u.factor, dim_text(u.dimension), u.offset) == (factor, dim, 0)


def test_unknown_unit():
    with pytest.raises(ValueError, match="'widgets' is unknown"):
        parse_unit("widgets")


@pytest.mark.parametrize("value,text", [
    (Fraction(1, 3), "1 / 3"), (Fraction(3, 25), "0.12"), (Fraction(1000), "1000"), (Fraction(-5, 2), "-2.5")])
def test_exact_numbers(value, text):
    assert str(si_number(value)) == text


@pytest.mark.parametrize("formula,si", [
    ("m >= 1000[g]", "m >= 1"), ("f <= 1.8[kgf]", "f <= 17.65197"), ("n <= 9000[rpm]", "n <= 150"),
    ("t <= 25[°C]", "t <= 298.15"), ("t >= -40[°C]", "t >= 233.15"), ("x = 2", "x = 2"),
    ("a = 2[lb] AND b > 1[min]", "a = 0.90718474 AND b > 60")])
def test_conversion_is_exact(formula, si):
    assert str(to_si(parse_formula(formula))) == si


def test_offset_unit_inside_arithmetic():
    with pytest.raises(DimensionError, match="offset"):
        to_si(parse_formula("t = s + 5[°C]"))


DIMS = {"m": parse_unit("kg").dimension, "g": parse_unit("m/s^2").dimension, "f": parse_unit("N").dimension,
        "r": parse_unit("1").dimension, "t": parse_unit("s").dimension}


@pytest.mark.parametrize("formula", [
    "r = f / (m * 9.81[m/s^2])", "f = m * g", "m >= 0", "f = 4 * f", "m = m + 3 * m", "t ^ 2 > 1[s^2]",
    "m > 1[kg] AND NOT t > 2[min]", "m = 2[lb] + 3[g]", "m = 0 * m"])
def test_consistent(formula):
    dimension(parse_formula(formula), DIMS.get)


@pytest.mark.parametrize("formula,reason", [
    ("m = f", "m has dimension M, but f has"), ("m <= 5", "but 5 has 1"), ("m = m + t", "t has T"),
    ("m > 1[s] OR m > 1[kg]", "1\\[s\\] has T"), ("q > 1", "dimension of q is unknown"),
    ("m > 1[widgets]", "'widgets' is unknown"), ("m ^ r > 1", "exponent")])
def test_inconsistent(formula, reason):
    with pytest.raises(DimensionError, match=reason):
        dimension(parse_formula(formula), DIMS.get)


# ---------------------------------------------------------------- stage

def reading(units, then=(), relations=()):
    r = Reading(observables=[Observable(n, n, None, u) for n, u in units.items()])
    for i, t in enumerate(then, 1):
        r.requirements.append(Requirement(f"AB-{i:02}", "a", None, None, parse_formula(t),
                                          {n: n for n in units}, None, "a.txt"))
    for i, t in enumerate(relations, 1):
        r.relations.append(Relation(f"a:R_{i}", "a", parse_formula(t), "implicit", {n: n for n in units}, None, "a.txt"))
    return r


def test_drone():
    d = analyse(read(FIXTURES / "drone"))
    assert d.issues == [] and d.rejected == {}
    assert {k.split(":")[1]: dim_text(v) for k, v in d.of.items() if k.endswith(("thrust", "ratio", "speed"))} == {
        "maximum_static_thrust": "L M T^-2", "total_maximum_static_thrust": "L M T^-2",
        "thrust_to_weight_ratio": "1", "rotational_speed": "T^-1"}


def test_written_unit_wins_and_is_reported():
    d = analyse(reading({"v": "N"}, ["v <= 90[L]"]))
    assert dim_text(d.of["v"]) == "L^3" and d.rejected == {}
    assert d.issues == ["v: SI unit N has dimension L M T^-2, but AB-01 uses L (L^3); the written unit counts"]


def test_si_unit_need_not_be_coherent():
    assert dim_text(analyse(reading({"p": "kW"})).of["p"]) == "L^2 M T^-3"


def test_inconsistent_statements_are_rejected():
    d = analyse(reading({"m": "kg", "n": "kg"}, ["m <= 5[kg]", "m >= 2[s]", "n <= 3"], ["m = n * n", "m >= n"]))
    assert set(d.rejected) == {"AB-02", "AB-03", "a:R_1"}
    assert sum("not checked" in i for i in d.issues) == 3


def test_turns_and_angles_are_not_mixed():
    d = analyse(reading({"n": "1/s"}, ["n <= 9000[rpm]", "n >= 800[rad/s]"]))
    assert set(d.rejected) == {"AB-01", "AB-02"}
    assert set(analyse(reading({"n": "1/s"}, ["n <= 5[Hz]", "n >= 3[rad/s]"])).rejected) == {"AB-01", "AB-02"}
    assert analyse(reading({"n": "rad/s"}, ["n <= 9000[rpm]"])).rejected == {}


def test_missing_or_unknown_si_unit():
    d = analyse(reading({"a": None, "b": "widgets", "c": None}, ["a <= 5[kg]"], ["b >= a"]))
    assert dim_text(d.of["a"]) == dim_text(d.of["b"]) == "M" and "c" not in d.of
    assert d.rejected == {}
    assert d.issues == ["b: unit 'widgets' is unknown (UndefinedUnitError)", "a: no SI unit; dimension M",
                        "c: no SI unit"]


def test_dimensions_are_inferred_from_formulas():
    d = analyse(reading({"n": "1", "t": "s", "rate": None, "x": None, "y": None, "z": None, "p": None, "q": None},
                        relations=["n = rate * t", "x + y = z", "z <= 3[MB] + 2[kB]", "p = q * 2"]))
    assert {k: dim_text(v) for k, v in d.of.items()} == {
        "n": "1", "t": "T", "rate": "T^-1", "x": "1", "y": "1", "z": "1"}
    assert "rate: no SI unit; dimension T^-1 from a:R_1" in d.issues
    assert list(d.rejected) == ["a:R_4"]  # p and q stay unknown
    d = analyse(reading({"v": None, "s": "m", "t": "s"}, relations=["s = v ^ 2 * t"]))
    assert dim_text(d.of["v"]) == "L^1/2 T^-1/2"


def test_a_contradiction_in_inferred_dimensions_is_rejected():
    d = analyse(reading({"x": None}, ["x <= 5[kg]", "x >= 2[s]"]))
    assert dim_text(d.of["x"]) == "M" and set(d.rejected) == {"AB-02"}
