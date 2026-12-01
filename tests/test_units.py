"""Stage 04: units, kinds of quantity and dimensions."""

from fractions import Fraction
from pathlib import Path

import pytest

from raw_helpers import obs, relation, req
from rag4c.pipeline.stages.graph_reading import build_graph_reading, read_graph
from rag4c.pipeline.stages.units import analyse_units, dim_text, parse_unit, write_units

FIXTURES = Path(__file__).parent / "fixtures" / "x4"
RUNS = ["final", "v2_run1", "v2_run2", "v2_run3"]


# ---------------------------------------------------------------- units


@pytest.mark.parametrize(
    "text, dim, factor, offset, hint",
    [
        ("g", "M", Fraction(1, 1000), 0, None),
        ("kg", "M", 1, 0, None),
        ("kgf", "L M T^-2", Fraction("9.80665"), 0, None),
        ("rpm", "T^-1", Fraction(1, 60), 0, "rotational frequency"),  # 9000 rpm = 150 s^-1
        ("km/h", "L T^-1", Fraction(5, 18), 0, None),
        ("m/s^2", "L T^-2", 1, 0, None),
        ("N·m", "L^2 M T^-2", 1, 0, "torque"),
        ("mA*h", "T I", Fraction(18, 5), 0, None),
        ("degC", "Θ", 1, Fraction("273.15"), None),
        ("%", "1", Fraction(1, 100), 0, "ratio"),
        ("ms", "T", Fraction(1, 1000), 0, None),
    ],
)
def test_units_are_exact(text, dim, factor, offset, hint):
    u = parse_unit(text)
    assert u.error is None
    assert (dim_text(u.dimension), u.factor, u.offset, u.kind_hint) == (dim, factor, offset, hint)


def test_unparseable_unit_is_reported():
    u = parse_unit("blorbs")
    assert u.dimension is None and "Pint cannot parse unit 'blorbs'" in u.error


# ---------------------------------------------------------------- running example


@pytest.fixture(scope="module")
def final():
    return analyse_units(read_graph(FIXTURES / "final"))


def test_kinds_and_dimensions(final):
    got = {o.id: (o.kind, o.to_dict()["dimension_text"], o.si_unit) for o in final.occurrences.values()}
    assert got == {
        "mrs:airframe_mass": ("mass", "M", "kg"),
        "ers:battery_pack_mass": ("mass", "M", "kg"),
        "prs:propulsion_unit_mass": ("mass", "M", "kg"),
        "prs:propulsion_unit_maximum_static_thrust": ("force", "L M T^-2", "N"),
        "prs:propeller_rotational_speed": ("rotational frequency", "T^-1", "1/s"),
        "sys:payload_mass": ("mass", "M", "kg"),
        "sys:drone_take_off_mass": ("mass", "M", "kg"),
        "fcs:drone_thrust_to_weight_ratio": ("ratio", "1", "1"),
        "fcs:drone_propulsion_unit_total_maximum_static_thrust": ("force", "L M T^-2", "N"),
        "fcs:drone_all_up_weight": ("mass", "M", "kg"),
        "tst:propeller_revolutions": ("number of revolutions", "1", "1"),
        "tst:propeller_revolution_duration": ("duration", "T", "s"),
        "tst:test": ("enumeration", None, None),
        "tst:throttle": ("enumeration", None, None),
    }


def test_all_up_weight_is_inferred_as_mass(final):
    auw = final.occurrences["fcs:drone_all_up_weight"]
    assert auw.kind_text == "weight"  # ambiguous: mass or force
    assert auw.dimension_source == "inferred from FCS-01_R1 expression"
    assert auw.kind_source == "kind + inferred dimension"
    (eq,) = [e for e in final.equations if e["source"] == "FCS-01_R1 expression"]
    assert eq["status"] == "consistent" and eq["infers"] == ["fcs:drone_all_up_weight"]


def test_every_equation_is_consistent(final):
    assert {e["status"] for e in final.equations} == {"consistent"}
    assert len(final.equations) == 11  # 10 comparisons in requirements, 1 relation


@pytest.mark.parametrize("run", RUNS)
def test_no_issues(run):
    assert analyse_units(read_graph(FIXTURES / run)).issues() == []


def test_write(final, tmp_path):
    assert write_units(final, tmp_path).name == "04_units.json"


# ---------------------------------------------------------------- reported problems


def _units(*records):
    return analyse_units(build_graph_reading(list(records)))


def test_literal_with_wrong_dimension_is_a_conflict():
    r = _units(obs("box_mass"), req("R-1", "box_mass <= 2[N]"))
    assert r.issues() == ["R-1: R-1 then: dimensions differ in 'box_mass <= 2[N]' "
                          "(left minus right is L^-1 T^2)"]


def test_bare_number_compared_with_a_mass_is_a_conflict():
    r = _units(obs("box_mass"), req("R-1", "box_mass <= 2"))
    assert r.issues() == ["R-1: R-1 then: dimensions differ in 'box_mass <= 2' (left minus right is M)"]


def test_kind_and_unit_disagree():
    r = _units(obs("box_mass", kind="mass", unit="N"))
    assert r.issues() == ["a:box_mass: dimension L M T^-2 (unit) does not fit kind 'mass' (mass: M)"]
    assert r.occurrences["a:box_mass"].kind == "force"  # the unit wins; the report says so


def test_unknown_kind_text_uses_unit():
    r = _units(obs("box_heft", kind="heft", unit="kg"))
    o = r.occurrences["a:box_heft"]
    assert (o.kind, o.kind_source) == ("mass", "default for M")
    assert r.issues() == ["a:box_heft: kind 'heft' is not in the kind table"]


def test_weight_without_unit_or_formula_stays_unknown():
    r = _units(obs("box_weight", kind="weight", unit="none"))
    assert r.occurrences["a:box_weight"].dimension is None
    assert r.issues() == ["a:box_weight: dimension unknown: no unit, no kind with a dimension, "
                          "and no formula that determines it"]


def test_weight_with_newton_is_a_force():
    r = _units(obs("box_weight", kind="weight", unit="N"))
    assert (r.occurrences["a:box_weight"].kind, r.issues()) == ("force", [])


def test_unparseable_unit_of_an_occurrence():
    r = _units(obs("box_mass", kind="mass", unit="blorbs"))
    # The kind still gives the dimension; the unit is reported.
    assert r.occurrences["a:box_mass"].dimension_source == "kind"
    assert len(r.issues()) == 1 and r.issues()[0].startswith("unit 'blorbs': Pint cannot parse")


def test_inference_through_products_and_powers():
    # E = 0.5 * m * v^2 with only E and v known: m must be a mass.
    r = _units(
        obs("energy", kind="energy", unit="J"),
        obs("load", kind="weight", unit="none"),
        obs("speed", kind="speed", unit="m/s"),
        relation("R_R1", "E = 0.5 * m * v^2", "E:energy, m:load, v:speed"),
    )
    assert (r.occurrences["a:load"].kind, r.issues()) == ("mass", [])


def test_inference_from_a_literal():
    r = _units(obs("pull", kind="weight", unit="none"), req("R-1", "pull <= 20[N]"))
    o = r.occurrences["a:pull"]
    assert (o.kind, o.dimension_source) == ("force", "inferred from R-1 then")


def test_constant_in_symbol_table():
    # v = omega * r with r = 0.15 m: omega is a rate (T^-1).
    r = _units(
        obs("cart_speed", kind="speed", unit="km/h"),
        obs("wheel_rate", kind="angular velocity", unit="none"),
        relation("R_R1", "v = omega * r", "v:cart_speed, omega:wheel_rate, r:0.15[m]"),
    )
    assert r.issues() == []
    assert r.occurrences["a:wheel_rate"].to_dict()["dimension_text"] == "T^-1"


def test_conflicting_relation_is_reported():
    r = _units(
        obs("t", kind="force", unit="N"),
        obs("mass", kind="mass", unit="kg"),
        relation("R_R1", "t = mass", "t:t, mass:mass"),
    )
    assert r.issues() == ["R_R1: R_R1 expression: dimensions differ in 't = mass' "
                          "(left minus right is L T^-2)"]


# ---------------------------------------------------------------- kind words not in the table


@pytest.mark.parametrize("text, kinds, rule", [
    ("mass", ["mass"], "table"),
    ("Other: Electric Currents", ["electric current"], "table"),  # the prompt's escape, plural
    ("count of revolutions", ["number of revolutions"], "pattern"),
    ("revolution count", ["number of revolutions"], "pattern"),
    ("count of propeller revolutions", ["number of revolutions"], "pattern"),  # head inside the pattern
    ("number of cycles", ["count"], "pattern"),  # a count of something that is no kind
    ("motor current", ["electric current"], "head"),
    ("flight time", ["duration"], "head"),
    ("battery capacity", ["electric charge", "energy", "volume"], "head"),  # ambiguous: the dimension decides
])
def test_kind_text_rules(text, kinds, rule):
    from rag4c.pipeline.stages.units import resolve_kind_text
    r = resolve_kind_text(text)
    assert (r.candidates, r.rule) == (kinds, rule)


@pytest.mark.parametrize("text", ["thrust", "heft", "", None])
def test_kind_text_without_a_rule(text):
    from rag4c.pipeline.stages.units import resolve_kind_text
    assert resolve_kind_text(text) is None


def _kind_embedder(near):
    """Fake embeddings: the query text is close to the kind names in ``near`` (name -> similarity)."""
    import numpy as np
    from rag4c.pipeline.utils.embeddings import EmbeddingCache

    def backend(texts):
        out = []
        for t in texts:
            if t in near or t not in ("heft", "oomph"):
                v = np.zeros(32, dtype=np.float32)
                v[0] = near.get(t, 0.0)
                v[1 + abs(hash(t)) % 30] = (1 - v[0] ** 2) ** 0.5
            else:
                v = np.zeros(32, dtype=np.float32)
                v[0] = 1.0
            out.append(v)
        return out
    return EmbeddingCache(None, "fake", backend)


def test_kind_text_by_embedding_needs_a_margin():
    from rag4c.pipeline.stages.units import resolve_kind_text
    r = resolve_kind_text("heft", _kind_embedder({"mass": 0.9, "force": 0.6}))
    assert (r.candidates, r.rule) == (["mass"], "embedding") and "next 'force'" in r.note
    assert resolve_kind_text("heft", _kind_embedder({"mass": 0.9, "force": 0.88})) is None


def test_embedding_rule_in_stage_04_is_reported_and_checked_against_the_unit():
    r = analyse_units(build_graph_reading([obs("box_heft", kind="heft", unit="kg")]),
                      embedder=_kind_embedder({"mass": 0.9, "force": 0.6}))
    o = r.occurrences["a:box_heft"]
    assert (o.kind, o.kind_rule, r.issues()) == ("mass", "embedding", [])
    r = analyse_units(build_graph_reading([obs("box_heft", kind="heft", unit="N")]),
                      embedder=_kind_embedder({"mass": 0.9, "force": 0.6}))
    assert r.occurrences["a:box_heft"].kind == "force"  # the unit wins over the guess, and it is reported
    assert any("does not fit kind 'heft'" in i for i in r.issues())


@pytest.mark.parametrize("text, dim, factor", [
    ("m/s2", "L T^-2", "1"),          # exponent written as a digit
    ("cd/m2", "L^-2 J", "1"),
    ("cm3/min", "L^3 T^-1", "1/60000000"),
    ("1/s", "T^-1", "1"),             # a leading digit is no exponent
])
def test_digit_exponents(text, dim, factor):
    u = parse_unit(text)
    assert u.error is None and dim_text(u.dimension) == dim and str(u.factor) == factor


@pytest.mark.parametrize("text, dim, factor, kind", [
    ("fps", "T^-1", "1", "frequency"),    # Pint: foot per second
    ("px", "1", "1", "count"),            # Pint: typographic length
    ("mcd", "J", "1/1000", None),         # Pint: micro-day
])
def test_spellings_pint_reads_otherwise(text, dim, factor, kind):
    u = parse_unit(text)
    assert dim_text(u.dimension) == dim and str(u.factor) == factor and u.kind_hint == kind
