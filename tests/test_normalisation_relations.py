"""Stages 06 (variables, SI normalisation) and 07 (relations)."""

import re
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from raw_helpers import ent, obs, rel, relation, req
from rag4c.pipeline.stages.alignment import AlignmentConfig, align
from rag4c.pipeline.stages.graph_reading import build_graph_reading, read_graph
from rag4c.pipeline.stages.normalisation import normalise, number_value, scenario_name, si_number
from rag4c.pipeline.stages.relations import build_relations, write_relations
from rag4c.pipeline.stages.units import analyse_units
from rag4c.pipeline.utils.embeddings import EmbeddingCache

FIXTURES = Path(__file__).parent / "fixtures" / "x4"
RUNS = ["final", "v2_run1", "v2_run2", "v2_run3"]


def _stages(reading, cache, **cfg):
    units = analyse_units(reading)
    alignment = align(reading, units, cache, AlignmentConfig(**cfg))
    norm = normalise(reading, units, alignment)
    return norm, build_relations(reading, units, alignment, norm)


@pytest.fixture(scope="module")
def cache():
    return EmbeddingCache(FIXTURES / "embeddings.json", "text-embedding-3-small")


@pytest.fixture(scope="module")
def final(cache):
    return _stages(read_graph(FIXTURES / "final"), cache)


# ---------------------------------------------------------------- helpers


@pytest.mark.parametrize("value, text", [
    (Fraction(17, 20), "0.85"), (Fraction(1765197, 100000), "17.65197"), (Fraction(150), "150"),
    (Fraction(-3, 2), "-1.5"), (Fraction(1, 1000), "0.001"), (Fraction(1, 60), "1 / 60"), (Fraction(0), "0"),
])
def test_exact_numbers(value, text):
    e = si_number(value)
    assert str(e) == text and number_value(e) == value


@pytest.mark.parametrize("text, name", [
    ("With the payload on board", "payload_on_board"),
    ("In the endurance test at full throttle", "endurance_test_at_full_throttle"),
    ("during cruise flight,", "cruise_flight"),
])
def test_scenario_names(text, name):
    assert scenario_name(text) == name


# ---------------------------------------------------------------- stage 06 on the example


def test_variables_and_alias(final):
    norm, _ = final
    assert len([v for v in norm.variables.values() if v.sort == "real"]) == 12
    assert {v.name: v.enum_values for v in norm.variables.values() if v.sort == "enum"} == {
        "tst__test": ["ENDURANCE"], "tst__throttle": ["FULL"]}
    # The medium-confidence merge keeps two variables and a named equality.
    (alias,) = norm.aliases
    assert alias["id"] == "ALIAS-fcs__drone_all_up_weight-sys__drone_take_off_mass"
    assert alias["formula"] == "fcs__drone_all_up_weight = sys__drone_take_off_mass"
    assert alias["confidence"] == "medium"


def test_literals_in_si(final):
    norm, _ = final
    then = {r["id"]: r["then"]["formula"] for r in norm.requirements}
    assert then == {
        "MRS-01": "mrs__airframe_mass >= 1",
        "ERS-01": "ers__battery_pack_mass = 0.85",
        "PRS-01": "prs__propulsion_unit_mass = 0.12",
        "PRS-02": "prs__propulsion_unit_maximum_static_thrust <= 17.65197",
        "PRS-03": "prs__propeller_rotational_speed <= 150",
        "SYS-01": "sys__payload_mass = 1.5",
        "SYS-02": "sys__drone_take_off_mass < 4",
        "FCS-01": "fcs__drone_thrust_to_weight_ratio >= 2",
        "TST-01": "tst__propeller_revolutions = 2400 AND tst__propeller_revolution_duration = 15",
    }
    prs02 = next(r for r in norm.requirements if r["id"] == "PRS-02")
    assert prs02["then"]["literals"] == [{"as_written": "1.8[kgf]", "si": "17.65197"}]


def test_guards_and_scenarios(final):
    norm, _ = final
    guards = {r["id"]: r["guard"] for r in norm.requirements}
    assert guards["FCS-01"]["scenarios"] == ["payload_on_board"] and guards["FCS-01"]["formula"] is None
    assert guards["TST-01"]["formula"] == "tst__test = ENDURANCE AND tst__throttle = FULL"
    assert norm.scenarios == {"payload_on_board": {"name": "payload_on_board",
                                                   "texts": ["With the payload on board"],
                                                   "statements": ["FCS-01"]}}
    (r1,) = norm.relations
    assert r1["expression"]["formula"] == ("fcs__drone_thrust_to_weight_ratio = "
                                           "fcs__drone_propulsion_unit_total_maximum_static_thrust / "
                                           "(fcs__drone_all_up_weight * 9.81)")
    assert norm.issues == []


# ---------------------------------------------------------------- stage 07 on the example


EXPECTED_RELATIONS = {
    "FCS-01_R1": ("stated", "fcs__drone_thrust_to_weight_ratio = fcs__drone_propulsion_unit_total_maximum_static_thrust"
                            " / (fcs__drone_all_up_weight * 9.81)"),
    "FCS-01-agg": ("aggregation", "fcs__drone_propulsion_unit_total_maximum_static_thrust = "
                                  "4 * prs__propulsion_unit_maximum_static_thrust"),
    "SD-mass-sys__drone_take_off_mass": ("compositional", "sys__drone_take_off_mass = mrs__airframe_mass + "
                                         "ers__battery_pack_mass + 4 * prs__propulsion_unit_mass + sys__payload_mass"),
    "SD-mass-fcs__drone_all_up_weight": ("compositional", "fcs__drone_all_up_weight >= mrs__airframe_mass + "
                                         "ers__battery_pack_mass + 4 * prs__propulsion_unit_mass"),
    "DEF-rot-TST-01": ("definitional", "mean__prs__propeller_rotational_speed__TST_01 * "
                                       "tst__propeller_revolution_duration = tst__propeller_revolutions"),
    "DEF-mean-PRS-03-TST-01": ("definitional", "mean__prs__propeller_rotational_speed__TST_01 <= 150"),
}


def _duration_neutral(formula):
    # The LLM names the test duration differently per run (..._duration, ..._revolutions_duration).
    return re.sub(r"tst__propeller\w*_duration", "tst__propeller_revolution_duration", formula)


@pytest.mark.parametrize("run", RUNS)
def test_relations(cache, run):
    norm, rels = _stages(read_graph(FIXTURES / run), cache)
    got = {r["id"]: (r["type"], _duration_neutral(r["formula"])) for r in rels.relations}
    assert got == EXPECTED_RELATIONS
    assert rels.issues == [] and norm.issues == []


def test_guards_requires_and_assumptions(final):
    _, rels = final
    r = {x["id"]: x for x in rels.relations}
    tst_guard = "tst__test = ENDURANCE AND tst__throttle = FULL"
    assert r["DEF-rot-TST-01"]["guard"]["formula"] == tst_guard
    assert r["DEF-mean-PRS-03-TST-01"]["guard"]["formula"] == tst_guard
    assert r["DEF-mean-PRS-03-TST-01"]["requires"] == ["PRS-03"]
    assert r["SD-mass-sys__drone_take_off_mass"]["assumptions"] == [
        "parts of x4_delivery_quadcopter complete (des:x4_delivery_quadcopter)",
        "scope +payload: carried load included"]
    assert "lower bound" in r["SD-mass-fcs__drone_all_up_weight"]["assumptions"][1]
    assert r["FCS-01-agg"]["assumptions"] == ["4 identical propulsion_unit (des.txt: four identical propulsion units)"]
    assert [d["name"] for d in rels.derived] == ["mean__prs__propeller_rotational_speed__TST_01"]


def test_domain_axioms(final):
    _, rels = final
    ax = {a["id"]: a["formula"] for a in rels.axioms}
    assert ax["DOM-pos-fcs__drone_all_up_weight"] == "fcs__drone_all_up_weight > 0"  # divisor in FCS-01_R1
    assert ax["DOM-pos-tst__propeller_revolution_duration"] == "tst__propeller_revolution_duration > 0"
    assert ax["DOM-nonneg-sys__payload_mass"] == "sys__payload_mass >= 0"
    assert len(ax) == 10


def test_write(final, tmp_path):
    assert write_relations(final[1], tmp_path).name == "07_relations.json"


# ---------------------------------------------------------------- small inputs


def _fake(texts):
    return [np.ones(4, dtype=np.float32) for _ in texts]


def _run(records):
    reading = build_graph_reading(list(records))
    return _stages(reading, EmbeddingCache(None, "fake", _fake), system_descriptions=["sd.txt"])


def _sys(file, name, complete="unknown"):
    return ent(file, name, "SYSTEM", f"definition={name} ; parts_complete={complete} ; evidence=e")


def _owned(file, system, name, **kw):
    return [_sys(file, system), obs(name, file=file, **kw),
            rel(file, system, name, "HAS_OBSERVABLE", "stated=yes ; evidence=e")]


def _sd(complete="yes", mult="4", identical="yes", carries=True):
    out = [_sys("sd.txt", "cart", complete), _sys("sd.txt", "wheel"), _sys("sd.txt", "frame"),
           rel("sd.txt", "cart", "wheel", "CONTAINS", f"multiplicity={mult} ; identical={identical} ; evidence=e"),
           rel("sd.txt", "cart", "frame", "CONTAINS", "multiplicity=1 ; identical=unknown ; evidence=e")]
    if carries:
        out += [_sys("sd.txt", "load"), rel("sd.txt", "frame", "load", "CARRIES", "evidence=e")]
    return out


def _cart_mass(scope="none"):
    return _owned("a.txt", "cart", "cart_mass", scope=scope) + [req("A-1", "cart_mass <= 50[kg]", file="a.txt")]


def _rel(rels, prefix):
    return [r for r in rels.relations if r["id"].startswith(prefix)]


def test_composition_with_fresh_part_and_scope():
    _, rels = _run(_sd() + _cart_mass("+load") + _owned("b.txt", "wheel", "wheel_mass")
                   + _owned("c.txt", "load", "load_mass"))
    (comp,) = _rel(rels, "SD-mass")
    # The frame has no mass observable: a fresh variable >= 0 stands in for it.
    assert comp["formula"] == "a__cart_mass = fresh__frame__mass + 4 * b__wheel_mass + c__load_mass"
    assert "DOM-nonneg-fresh__frame__mass" in {a["id"] for a in rels.axioms}


def test_composition_is_a_lower_bound_when_parts_are_open():
    _, rels = _run(_sd(complete="unknown") + _cart_mass("+load") + _owned("b.txt", "wheel", "wheel_mass"))
    (comp,) = _rel(rels, "SD-mass")
    assert " >= " in comp["formula"]


def test_composition_excludes_a_load_the_scope_excludes():
    _, rels = _run(_sd() + _cart_mass("-load") + _owned("b.txt", "wheel", "wheel_mass"))
    (comp,) = _rel(rels, "SD-mass")
    assert comp["formula"] == "a__cart_mass = fresh__frame__mass + 4 * b__wheel_mass"


def test_composition_of_fresh_variables_only_is_left_out():
    _, rels = _run(_sd() + _cart_mass("+load"))
    assert _rel(rels, "SD-mass") == [] and rels.derived == []


def test_aggregation_needs_identical_parts():
    total = _owned("a.txt", "cart", "wheels_load", kind="force", unit="N", aggregation="total", over="wheel")
    total += [_sys("a.txt", "wheel"), req("A-1", "wheels_load <= 100[N]", file="a.txt")]
    item = _owned("b.txt", "wheel", "wheel_load", kind="force", unit="N")
    _, rels = _run(_sd() + total + item)
    assert [r["formula"] for r in _rel(rels, "A-1-agg")] == ["a__wheels_load = 4 * b__wheel_load"]
    _, rels = _run(_sd(identical="unknown") + total + item)
    assert _rel(rels, "A-1-agg") == []
    assert rels.issues == ["A-1-agg: the 4 parts E:wheel are not stated to be identical; aggregation skipped"]


def test_aggregation_with_unknown_kind_is_skipped_and_reported():
    # Kind text not in the table, no unit, no formula: the kind stays unknown.
    total = _owned("a.txt", "cart", "wheels_heft", kind="heft", unit="none", aggregation="total", over="wheel")
    total += [_sys("a.txt", "wheel")]
    item = _owned("b.txt", "wheel", "wheel_load", kind="force", unit="N")
    _, rels = _run(_sd() + total + item)
    assert [r for r in rels.relations if r["type"] == "aggregation"] == []
    assert any("kind of a__wheels_heft unknown" in i and "aggregation skipped" in i for i in rels.issues)


def test_bound_transfer_only_from_unconditional_bounds():
    def records(bound_when):
        return _sd() + [
            *_owned("p.txt", "wheel", "wheel_speed", kind="rotational frequency", unit="rpm"),
            req("P-1", "wheel_speed <= 600[rpm]", when=bound_when, file="p.txt"),
            *_owned("t.txt", "wheel", "wheel_revolutions", kind="number of revolutions", unit="none"),
            obs("test_duration", kind="duration", unit="s", file="t.txt"),
            rel("t.txt", "wheel", "test_duration", "HAS_OBSERVABLE", "stated=yes ; evidence=e"),
            req("T-1", "wheel_revolutions = 200 AND test_duration = 10[s]", modality="test", file="t.txt"),
        ]

    _, rels = _run(records("none"))
    r = {x["id"]: x for x in rels.relations}
    assert r["DEF-rot-T-1"]["formula"] == "mean__p__wheel_speed__T_1 * t__test_duration = t__wheel_revolutions"
    assert r["DEF-mean-P-1-T-1"]["formula"] == "mean__p__wheel_speed__T_1 <= 10"  # 600 rpm = 10 per second
    assert r["DEF-mean-P-1-T-1"]["requires"] == ["P-1"]


def test_no_definitional_relation_across_owners():
    records = _sd() + [
        *_owned("p.txt", "wheel", "wheel_speed", kind="rotational frequency", unit="rpm"),
        req("P-1", "wheel_speed <= 600[rpm]", file="p.txt"),
        *_owned("t.txt", "frame", "frame_revolutions", kind="number of revolutions", unit="none"),
        obs("test_duration", kind="duration", unit="s", file="t.txt"),
        req("T-1", "frame_revolutions = 200 AND test_duration = 10[s]", modality="test", file="t.txt"),
    ]
    _, rels = _run(records)
    assert _rel(rels, "DEF-") == []


def test_kind_mismatch_and_offset_units_are_reported():
    records = _sd() + [
        *_owned("a.txt", "wheel", "wheel_speed", kind="rotational frequency", unit="rpm"),
        req("A-1", "wheel_speed <= 100[rad/s]", file="a.txt"),
        *_owned("b.txt", "frame", "frame_temperature", kind="temperature", unit="degC"),
        req("B-1", "frame_temperature <= 40[degC]", file="b.txt"),
        req("B-2", "frame_temperature <= 2 * 40[degC]", file="b.txt"),
    ]
    norm, _ = _run(records)
    then = {r["id"]: r["then"]["formula"] for r in norm.requirements}
    assert then["B-1"] == "b__frame_temperature <= 313.15"
    assert norm.issues == [
        "A-1 then: 100[rad/s] is a angular velocity, but a__wheel_speed is a rotational frequency; not converted",
        "B-2 then: 40[degC] has an offset unit inside arithmetic; not converted",
    ]


def test_high_confidence_group_is_one_variable():
    records = _sd() + _owned("a.txt", "cart", "cart_mass") + _owned("b.txt", "cart", "vehicle_mass") + [
        req("A-1", "cart_mass <= 50[kg]", file="a.txt"), req("B-1", "vehicle_mass >= 10[kg]", file="b.txt")]
    norm, _ = _run(records)
    assert norm.aliases == []
    then = {r["id"]: r["then"]["formula"] for r in norm.requirements}
    assert then == {"A-1": "a__cart_mass <= 50", "B-1": "a__cart_mass >= 10"}


def test_composition_reaches_parts_of_parts():
    # The wheel has no mass observable but parts of its own: its fresh variable
    # is the sum of them, so the hub mass reaches the cart mass.
    records = [_sys("sd.txt", "cart", "yes"), _sys("sd.txt", "wheel", "yes"), _sys("sd.txt", "hub"),
               rel("sd.txt", "cart", "wheel", "CONTAINS", "multiplicity=4 ; identical=yes ; evidence=e"),
               rel("sd.txt", "wheel", "hub", "CONTAINS", "multiplicity=2 ; identical=yes ; evidence=e")]
    records += _cart_mass() + _owned("b.txt", "hub", "hub_mass")
    _, rels = _run(records)
    r = {x["id"]: x["formula"] for x in _rel(rels, "SD-mass")}
    assert r == {"SD-mass-a__cart_mass": "a__cart_mass = 4 * fresh__wheel__mass",
                 "SD-mass-fresh__wheel__mass": "fresh__wheel__mass = 2 * b__hub_mass"}


def test_totals_over_different_parts_stay_apart():
    # Same owner and kind, identical embeddings: only CL9 keeps them apart.
    records = _sd() + [_sys("a.txt", "wheel"), _sys("a.txt", "frame")]
    records += _owned("a.txt", "cart", "wheels_load", kind="force", unit="N", aggregation="total", over="wheel")
    records += _owned("a.txt", "cart", "frames_load", kind="force", unit="N", aggregation="total", over="frame")
    records += [req("A-1", "wheels_load <= 100[N] AND frames_load <= 50[N]", file="a.txt")]
    norm, _ = _run(records)
    assert {"a__wheels_load", "a__frames_load"} <= set(norm.variables)


def test_a_total_is_no_candidate_rate_of_its_owner():
    records = _sd() + [
        *_owned("e.txt", "cart", "cart_power", kind="power", unit="W"),
        req("E-1", "cart_power <= 100[W]", file="e.txt"),
        *_owned("s.txt", "cart", "wheels_power", kind="power", unit="W", aggregation="total", over="wheel"),
        _sys("s.txt", "wheel"),
        req("S-1", "wheels_power >= 10[W]", file="s.txt"),
        *_owned("t.txt", "cart", "cart_energy", kind="energy", unit="J"),
        obs("test_duration", kind="duration", unit="s", file="t.txt"),
        req("T-1", "cart_energy = 2000[J] AND test_duration = 10[s]", modality="test", file="t.txt"),
    ]
    _, rels = _run(records)
    r = {x["id"]: x["formula"] for x in _rel(rels, "DEF-")}
    assert r["DEF-power-T-1"] == "mean__e__cart_power__T_1 * t__test_duration = t__cart_energy"
