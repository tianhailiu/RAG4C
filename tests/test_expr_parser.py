from pathlib import Path

import pytest

from rag4c.pipeline.stages.graph_reading import read_raw_graph
from rag4c.pipeline.utils.expr_parser import (
    BOOL,
    TERM,
    Arith,
    Compare,
    Logic,
    Name,
    Neg,
    Not,
    Num,
    ParseError,
    conjuncts,
    literals,
    names,
    parse_formula,
)

FIXTURES = Path(__file__).parent / "fixtures" / "x4"
RUNS = ["final", "v2_run1", "v2_run2", "v2_run3"]


# ---------------------------------------------------------------- unit cases


def test_number_with_unit_as_written():
    e = parse_formula("airframe_mass >= 1000[g]", BOOL)
    assert e == Compare(">=", Name("airframe_mass"), Num("1000", "g"))


@pytest.mark.parametrize("unit", ["m/s^2", "N·m", "km/h", "kgf", "rpm", "s"])
def test_units_are_kept_verbatim(unit):
    e = parse_formula(f"x = 1.5[{unit}]")
    assert literals(e) == [Num("1.5", unit)]


def test_numbers_keep_their_spelling():
    assert literals(parse_formula("x = 0.850 + 1e3 + .5")) == [Num("0.850"), Num("1e3"), Num(".5")]


def test_conjunction_is_not_truncated():
    # The old parser split at the first logical operator and dropped the rest.
    e = parse_formula("a = 2400 AND b <= 15[s] AND c > 0", BOOL)
    assert [str(c) for c in conjuncts(e)] == ["a = 2400", "b <= 15[s]", "c > 0"]


def test_precedence_and_associativity():
    e = parse_formula("p = 1 AND q = 1 OR r = 1 IMPLIES s = 1 IMPLIES t = 1")
    assert isinstance(e, Logic) and e.op == "IMPLIES"
    assert isinstance(e.left, Logic) and e.left.op == "OR"
    assert isinstance(e.right, Logic) and e.right.op == "IMPLIES"  # right-associative
    assert parse_formula("a - b - c") == Arith("-", Arith("-", Name("a"), Name("b")), Name("c"))
    assert parse_formula("a ^ b ^ c") == Arith("^", Name("a"), Arith("^", Name("b"), Name("c")))
    assert parse_formula("-a ^ 2") == Neg(Arith("^", Name("a"), Num("2")))
    assert parse_formula("-2[kg]") == Num("-2", "kg")


def test_relation_with_division():
    e = parse_formula("TWR = T/(m*g)", BOOL)
    assert e == Compare("=", Name("TWR"), Arith("/", Name("T"), Arith("*", Name("m"), Name("g"))))
    assert names(e) == {"TWR", "T", "m", "g"}


def test_enum_condition_and_not():
    e = parse_formula("NOT (test = ENDURANCE) OR throttle != FULL", BOOL)
    assert isinstance(e, Logic) and isinstance(e.left, Not)
    assert names(e) == {"test", "ENDURANCE", "throttle", "FULL"}


@pytest.mark.parametrize("alias, op", [("≤", "<="), ("≥", ">="), ("≠", "!="), ("==", "=")])
def test_operator_aliases(alias, op):
    assert parse_formula(f"x {alias} 1") == Compare(op, Name("x"), Num("1"))


@pytest.mark.parametrize(
    "text",
    [
        "a = 2400 AND b <= 15[s]",
        "TWR = T / (m * g)",
        "(a = 1 OR b = 2) AND NOT c = 3",
        "a = 1 IMPLIES b = 1",
        "(a = 1 IMPLIES b = 1) IMPLIES c = 1",
        "x = (a + b) * c - d / (e ^ 2)",
        "x >= 1 IFF y < 2",
    ],
)
def test_round_trip(text):
    e = parse_formula(text)
    assert parse_formula(str(e)) == e


@pytest.mark.parametrize(
    "text, message",
    [
        ("", "empty formula"),
        ("x >=", "formula ends too early"),
        ("x = 1 AND", "formula ends too early"),
        ("(x = 1", "missing ')'"),
        ("x = 1)", "unexpected ')'"),
        ("1 <= x <= 2", "chained comparison"),
        ("x AND y", "AND needs a comparison or logical formula"),
        ("x = 1 + (y = 2)", "needs a number or arithmetic term"),
        ("x = [kg]", "a unit in brackets must follow a number directly"),
        ("x = 2 [kg]", "a unit in brackets must follow a number directly"),
        ("x = 2[]", "empty unit"),
        ("x = 2 kg", "unexpected 'kg'"),
        ("x and y", "unexpected 'and'"),
        ("x = 1; y = 2", "unexpected character ';'"),
        ("x = total = 4 * y", "chained comparison"),
    ],
)
def test_errors_are_reported(text, message):
    with pytest.raises(ParseError) as err:
        parse_formula(text)
    assert message in err.value.message


def test_sort_check():
    assert parse_formula("T / (m * g)", TERM).sort == TERM
    with pytest.raises(ParseError):
        parse_formula("T / (m * g)", BOOL)


# ---------------------------------------------------------------- fixtures


def _formulas(run):
    for rec in read_raw_graph(FIXTURES / run):
        if rec.kind != "entity":
            continue
        keys = {"REQUIREMENT": ("when", "then"), "RELATION": ("when", "expression")}.get(rec.type, ())
        for key in keys:
            value = rec.attributes.get(key, "none")
            if value.lower() != "none":
                yield rec.name, key, value


@pytest.mark.parametrize("run", RUNS)
def test_every_fixture_formula_parses(run):
    found = list(_formulas(run))
    assert len(found) >= 11  # 9 requirements (then), TST-01 when, FCS-01_R1 expression
    for name, key, text in found:
        e = parse_formula(text, BOOL)
        assert parse_formula(str(e)) == e, (name, key, text)


@pytest.mark.parametrize("run", RUNS)
def test_fixture_formulas_keep_units_and_conjuncts(run):
    f = {(n, k): parse_formula(t) for n, k, t in _formulas(run)}
    assert literals(f[("MRS-01", "then")]) == [Num("1000", "g")]
    assert literals(f[("PRS-02", "then")]) == [Num("1.8", "kgf")]
    assert literals(f[("PRS-03", "then")]) == [Num("9000", "rpm")]
    tst = conjuncts(f[("TST-01", "then")])
    assert [lit for c in tst for lit in literals(c)] == [Num("2400"), Num("15", "s")]
    assert len(conjuncts(f[("TST-01", "when")])) == 2
    assert names(f[("FCS-01_R1", "expression")]) == {"TWR", "T", "m", "g"}


def test_thousands_separators():
    assert str(parse_formula("n = 3,060 AND m <= 2,160,000.5[kg]")) == "n = 3060 AND m <= 2160000.5[kg]"
    for bad in ("n = 3,06", "n = 1234,567", "n = 3,"):
        with pytest.raises(ParseError):
            parse_formula(bad)
