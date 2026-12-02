"""Stage 06 (new): SMT check with scenarios and joined observables."""

import json
import sys
from pathlib import Path

import pytest
import yaml
from test_align import Fake

from rag4c.pipeline.stages.align import align_observables, align_systems
from rag4c.pipeline.stages.dimensions import analyse
from rag4c.pipeline.stages.reading import Observable, Part, Reading, Relation, Requirement, System, read
from rag4c.pipeline.stages.relation_checks import check_relations
from rag4c.pipeline.stages.solve import Checker, build, render, report, scenario_name, write_report
from rag4c.pipeline.utils.expr_parser import names, parse_formula

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures" / "new"


def solve(r, fake=Fake()):
    d = analyse(r)
    s = align_systems(r, fake)
    c = check_relations(r, d, s)
    obs = align_observables(r, d, s, [x.relation.bindings for x in c.accepted], fake, 0.35)
    p = build(r, d, c, obs)
    return p, {x.scenario: x for x in Checker(p).run()}


# one machine with two pumps, each with four blades
OBS = {"v": ("machine", "m/s"), "s": ("machine", "m"), "t": ("machine", "s"), "m": ("machine", "kg"),
       "m_pump": ("pump", "kg"), "P_total": ("machine", "W"), "P": ("pump", "W"), "E": ("machine", "J"),
       "r": ("machine", "1"), "q": ("machine", "kg*s/m"), "T": ("machine", "K"), "a_speed": ("machine", "m/s"), "b_speed": ("machine", "m/s")}


def reading(requirements, relations=()):
    """requirements: id -> formula or (when, formula); ``when`` with an operator is a formula."""
    r = Reading(systems=[System(n, n, None, []) for n in ("machine", "pump", "blade")],
                parts=[Part("machine", "pump", 2), Part("pump", "blade", 4)],
                observables=[Observable(n, n, None, u, [o]) for n, (o, u) in OBS.items()])
    for i, spec in requirements.items():
        when, then = spec if isinstance(spec, tuple) else (None, spec)
        formula = when and any(op in when for op in "<>=")
        cond, e = parse_formula(when) if formula else None, parse_formula(then)
        b = {n: n for n in names(e) | (names(cond) if cond else set())}
        r.requirements.append(Requirement(i, "u", cond, None if formula else when, e, b, "quote", "a.txt"))
    for k, e in enumerate(relations, 1):
        e = parse_formula(e)
        r.relations.append(Relation(f"u:R_{k}", "u", e, "implicit", {n: n for n in names(e)}, "quote", "a.txt", True))
    return r


def core(check):
    assert check.result == "unsat" and check.minimal
    return set(check.core)


@pytest.mark.parametrize("when,name", [
    ("With the payload on board", "payload_on_board"), ("In the load test,", "load_test"), ("idle", "idle")])
def test_scenario_names(when, name):
    assert scenario_name(when) == name


def test_units_are_compared_exactly():
    _, c = solve(reading({"A": "m <= 1[lb]", "B": "m >= 453.59237[g]"}))
    assert c[None].result == "sat"
    _, c = solve(reading({"A": "m < 1[lb]", "B": "m >= 453.59237[g]", "C": "t > 2[s]"}))
    assert core(c[None]) == {"A", "B"}


def test_scenarios_are_checked_one_by_one():
    _, c = solve(reading({"A": "v <= 2[m/s]", "B": ("In the test", "v >= 3[m/s]"), "C": ("During the trip", "v >= 1[m/s]"),
                          "D": ("in test", "t > 1[s]"), "E": ("At night", "v <= 0.5[m/s]")}))
    assert {n: x.result for n, x in c.items()} == {None: "sat", "test": "unsat", "trip": "sat", "night": "sat"}
    assert core(c["test"]) == {"A", "B"}


def test_condition_as_formula():
    _, c = solve(reading({"A": "v <= 2[m/s]", "B": ("m > 5[kg]", "v >= 3[m/s]"), "C": ("v > 9[m/s]", "t > 1[s]")}))
    assert c[None].result == "sat"  # the condition need not occur
    assert core(c["machine__m > 5"]) == {"A", "B"}
    assert c["machine__v > 9"].result == "unreachable"


def test_sum_and_total():
    _, c = solve(reading({"A": "m <= 10[kg]", "B": "m_pump = 6[kg]"}, ["m >= 2 * m_pump"]))
    assert core(c[None]) == {"A", "B", "R_1"}
    _, c = solve(reading({"A": "P_total >= 9[kW]", "B": "P <= 4[kW]"}, ["P_total = 2 * P"]))
    assert core(c[None]) == {"A", "B", "R_1"}


def test_parts_without_a_value_are_not_negative():
    _, c = solve(reading({"A": "m <= -1[kg]"}))
    assert core(c[None]) == {"A"}


def test_summands_of_other_quantities_may_be_negative():
    r = reading({"A": "a_speed <= -1[m/s]"}, ["v >= a_speed + b_speed"])
    assert solve(r)[1][None].result == "sat"


RATE = ["s = v * t"]
TEST = ("In the test", "s = 40[m] AND t = 10[s]")


@pytest.mark.parametrize("law", ["s = v * t", "v = s / t", "t = s / v"])
def test_a_bound_on_a_rate(law):
    _, c = solve(reading({"A": "v <= 3[m/s]", "B": TEST}, [law]))
    assert core(c["test"]) == {"A", "B", "R_1"}
    _, c = solve(reading({"A": "v <= 5[m/s]", "B": TEST}, [law]))
    assert c["test"].result == "sat"


def test_a_bound_of_the_scenario_on_a_rate():
    _, c = solve(reading({"A": ("In the test", "v <= 3[m/s]"), "B": TEST, "C": ("In the rain", "v <= 1[m/s]")}, RATE))
    assert core(c["test"]) == {"A", "B", "R_1"}


def test_one_value_per_check():
    # also for a rate: 4 m/s on average and 6 m/s or 1 m/s is a conflict
    _, c = solve(reading({"A": ("In the test", "v = 6[m/s] OR v = 1[m/s]"), "B": TEST}, RATE))
    assert core(c["test"]) == {"A", "B", "R_1"}


def test_non_linear_chain():
    # 40 m in 10 s are 4 m/s; v = m / r with m = 6 kg, r = 2 kg s/m is 3 m/s
    r = reading({"A": "m = 6[kg]", "B": "q = 2[kg*s/m]", "C": TEST}, ["v = m / q", "s = v * t"])
    _, c = solve(r)
    assert c[None].result == "sat" and core(c["test"]) == {"A", "B", "C", "R_1", "R_2"}
    assert solve(reading({"A": "v ^ 2 = 2[m^2/s^2]"}))[1][None].witness["machine__v"].lstrip("-").startswith("1.41421")


def test_the_rate_of_a_total_is_bounded_by_its_items():
    r = reading({"A": "P <= 4[kW]", "B": ("In the test", "E = 2.5[kWh] AND t = 15[min]")},
                ["P_total = 2 * P", "E = P_total * t"])
    _, c = solve(r)  # 10 kW on average, at most 8 kW
    assert core(c["test"]) == {"A", "B", "R_1", "R_2"}
    r = reading({"A": "P <= 4[kW]", "B": ("In the test", "E = 1.5[kWh] AND t = 15[min]")},
                ["P_total = 2 * P", "E = P_total * t"])
    assert solve(r)[1]["test"].result == "sat"


SIMILAR = Fake(("a speed", "b speed"))


def test_joined_observables_are_one_variable_and_listed_in_the_report():
    r = reading({"A": "a_speed <= 2[m/s]", "B": ("In the test", "b_speed >= 3[m/s]"), "C": "m <= 3[kg]",
                 "D": ("At night", "m >= 4[kg]")})
    p, c = solve(r, SIMILAR)
    assert core(c["test"]) == {"A", "B"} and core(c["night"]) == {"C", "D"}
    joined = {x["scenario"]: x["cores"][0]["joined"] for x in report(p, list(c.values()))["checks"] if "cores" in x}
    assert joined == {"test": {"machine__a_speed": ["a_speed", "b_speed"]}, "night": {}}
    assert "machine__a_speed joins a_speed, b_speed" in render(p, list(c.values()))
    assert solve(r)[1]["test"].result == "sat"


def test_rates_of_merged_observables():
    r = reading({"A": "a_speed <= 3[m/s]", "B": TEST}, ["s = b_speed * t"])
    _, c = solve(r, SIMILAR)
    assert core(c["test"]) == {"A", "B", "R_1"}


def test_what_is_not_checked_is_listed():
    r = reading({"A": "m <= 5", "B": "v <= 2[m/s]"}, ["m = v * t", "s = v * t", "t * v = s"])
    r.requirements.append(Requirement("C", "u", None, None, None, {}, None, "a.txt", unreadable=True))
    r.requirements.append(Requirement("D", "u", None, None, parse_formula("ghost > 1"), {}, None, "a.txt"))
    p, c = solve(r)
    r.requirements.append(Requirement("F", "u", None, None, None, {}, None, "a.txt"))
    assert "F" not in solve(r)[0].not_checked  # no numerical constraint
    assert set(p.not_checked) == {"A", "C", "D", "u:R_1"}
    assert p.issues == ["u:R_3: the same relation as u:R_2"]
    assert c[None].result == "sat" and "not checked: A" in render(p, list(c.values()))


def test_a_consistent_result_says_if_it_is_not_complete():
    r = reading({"A": "v <= 2[m/s]", "B": ("In the test", "m <= 5")}, ["m = v * t"])
    p, c = solve(r)
    assert c[None].summary == "sat" and c[None].gaps == []  # a refuted relation is no gap
    assert c["test"].summary == "sat (not fully checked)" and c["test"].gaps == ["B"]
    r.missing_numeric = ["X-1"]
    p, c = solve(r)
    assert c[None].gaps == ["X-1"] and c["test"].gaps == ["B", "X-1"]
    assert "not extracted, with a number in the text: X-1" in render(p, list(c.values()))


def test_a_relation_that_cannot_be_judged_is_a_gap():
    r = reading({"A": "v <= 2[m/s]"}, ["s = v * t"])
    for o in r.observables:
        if o.name in ("s", "t"):
            o.unit = None  # two unknown dimensions: nothing follows
    assert solve(r)[1][None].gaps == ["u:R_1"]


def test_drone_end_to_end(tmp_path):
    p, c = solve(read(FIXTURES / "drone"))
    assert c[None].result == "sat"
    assert core(c["endurance_test_at_full_throttle"]) == {"PRS-03", "TST-01", "R_6"}
    assert "take_off_mass" in report(p, list(c.values()))["labels"]["SYS-02"]["formula"]
    write_report(p, list(c.values()), tmp_path)
    sys.path.insert(0, str(ROOT / "scripts"))
    from score_benchmark import score_run

    # The recorded extraction is from before the test report moved into prs.txt (TST-01 is now PRS-04).
    text = (ROOT / "benchmarks" / "drone_x4" / "ground_truth.yaml").read_text(encoding="utf-8")
    gt = yaml.safe_load(text.replace("PRS-04", "TST-01"))
    score = score_run(gt, json.loads((tmp_path / "08_smt" / "report.json").read_text(encoding="utf-8")))
    assert {k: v["status"] for k, v in score["conflicts"].items()} == {"C1": "found", "C2": "found"}
    assert score["false_positives"] == [] and score["decoys"] == {"D1": "passed"}


def test_relation_forms_can_be_left_out():
    r = reading({"A": "m <= 10[kg]", "B": "m_pump = 6[kg]"}, ["m >= 2 * m_pump"])
    d = analyse(r)
    s = align_systems(r, Fake())
    c = check_relations(r, d, s)
    obs = align_observables(r, d, s, [x.relation.bindings for x in c.accepted], Fake(), 0.35)
    assert {x.result for x in Checker(build(r, d, c, obs)).run()} == {"unsat"}
    assert {x.result for x in Checker(build(r, d, c, obs, exclude_forms=["sum", "total"])).run()} == {"sat"}


def test_units_can_be_ignored():
    r = reading({"A": "m <= 1[lb]", "B": "m >= 453.59237[g]"})
    d = analyse(r)
    s = align_systems(r, Fake())
    c = check_relations(r, d, s)
    obs = align_observables(r, d, s, [], Fake(), 0.35)
    assert Checker(build(r, d, c, obs)).run()[0].result == "sat"
    assert Checker(build(r, d, c, obs, convert_units=False)).run()[0].result == "unsat"  # 453.6 > 1
