"""Stage 08: verdicts, cores and the variants of design note §7.4 (oracle extraction).

The variants change the extracted input in a way that predicts a different
verdict. A pipeline that merely reproduced the running example would fail
the variants in which a conflict must disappear.
"""

import copy
from pathlib import Path

import pytest

from rag4c.pipeline.stages.alignment import AlignmentConfig, align
from rag4c.pipeline.stages.graph_reading import read_graph
from rag4c.pipeline.stages.normalisation import normalise
from rag4c.pipeline.stages.relations import build_relations
from rag4c.pipeline.stages.smt_check import SmtConfig, check, render_text, write_report
from rag4c.pipeline.stages.units import analyse_units
from rag4c.pipeline.utils.embeddings import EmbeddingCache

FIXTURES = Path(__file__).parent / "fixtures" / "x4"
RUNS = ["final", "v2_run1", "v2_run2", "v2_run3"]

CONFLICT_1 = ["ALIAS-fcs__drone_all_up_weight-sys__drone_take_off_mass", "ERS-01", "FCS-01", "FCS-01-agg",
              "FCS-01_R1", "MRS-01", "PRS-01", "PRS-02", "SD-mass-sys__drone_take_off_mass", "SYS-01"]
CONFLICT_2 = ["DEF-mean-PRS-03-TST-01", "DEF-rot-TST-01", "PRS-03", "TST-01"]
PAYLOAD = "payload_on_board"
TEST = "endurance_test_at_full_throttle"


@pytest.fixture(scope="module")
def cache():
    return EmbeddingCache(FIXTURES / "embeddings.json", "text-embedding-3-small")


def pipeline(reading, cache, convert_units=True, **smt):
    units = analyse_units(reading)
    alignment = align(reading, units, cache, AlignmentConfig())
    norm = normalise(reading, units, alignment, convert_units=convert_units)
    rels = build_relations(reading, units, alignment, norm)
    return check(reading, units, norm, rels, SmtConfig(**smt))


def verdicts(report):
    return {c["scenario"]: c["result"] for c in report.checks}


def cores(report, scenario):
    c = next(x for x in report.checks if x["scenario"] == scenario)
    return [core["labels"] for core in c.get("cores", [])]


def patched(run="final", then=None, when_text=None, parts_complete=None):
    """The fixture's extraction with requirement formulas or conditions changed."""
    reading = copy.deepcopy(read_graph(FIXTURES / run))
    for r in reading.requirements:
        if then and r["id"] in then:
            old, new = then[r["id"]]
            assert old in r["then"]["formula"], (r["id"], r["then"]["formula"])
            r["then"]["formula"] = r["then"]["formula"].replace(old, new)
        if when_text and r["id"] in when_text:
            r["when_text"] = when_text[r["id"]]
    for s in reading.systems:
        if parts_complete and s["id"] in parts_complete:
            s["parts_complete"] = parts_complete[s["id"]]
    return reading


# ---------------------------------------------------------------- the running example


@pytest.mark.parametrize("run", RUNS)
def test_running_example(cache, run):
    report = pipeline(read_graph(FIXTURES / run), cache)
    assert verdicts(report) == {None: "sat", PAYLOAD: "unsat", TEST: "unsat"}
    assert cores(report, PAYLOAD) == [CONFLICT_1]
    test_cores = [[l.replace("revolutions_duration", "revolution_duration") for l in c] for c in cores(report, TEST)]
    assert test_cores == [CONFLICT_2]
    assert report.not_encoded == [] and report.issues == []


def test_conflict_1_depends_on_the_synonym_decision(cache):
    report = pipeline(read_graph(FIXTURES / "final"), cache)
    (core,) = next(c for c in report.checks if c["scenario"] == PAYLOAD)["cores"]
    assert core["aliases"] == ["ALIAS-fcs__drone_all_up_weight-sys__drone_take_off_mass"]
    assert core["depends_on_synonym_decision"] is True
    assert next(c for c in report.checks if c["scenario"] == PAYLOAD)["conditional"] is True


def test_witness_in_si_and_as_written(cache):
    report = pipeline(read_graph(FIXTURES / "final"), cache)
    w = report.checks[0]["witness"]
    assert w["mrs__airframe_mass"]["si_unit"] == "kg" and "as_written" in w["mrs__airframe_mass"]
    assert w["sys__payload_mass"]["si"] == "3/2"


def test_report_files(cache, tmp_path):
    report = pipeline(read_graph(FIXTURES / "final"), cache)
    paths = write_report(report, tmp_path)
    assert "check-sat-assuming" in paths["smt2"].read_text()
    text = render_text(report)
    assert "Without the synonym decision(s)" in text and "disappears" in text


# ---------------------------------------------------------------- variants of §7.4


def test_stronger_motors_remove_conflict_1(cache):
    # PRS-02 = 2.0 kgf: T <= 78.4532 N >= 75.1446 N needed.
    report = pipeline(patched(then={"PRS-02": ("1.8[kgf]", "2.0[kgf]")}), cache)
    assert verdicts(report) == {None: "sat", PAYLOAD: "sat", TEST: "unsat"}


def test_speed_limit_only_in_cruise_removes_conflict_2(cache):
    report = pipeline(patched(when_text={"PRS-03": "In cruise flight"}), cache)
    v = verdicts(report)
    assert v[TEST] == "sat" and v["cruise_flight"] == "sat" and v[PAYLOAD] == "unsat"


def test_open_parts_list_keeps_conflict_1(cache):
    # Without "no other components" the composition is a lower bound; the conflict needs only that.
    report = pipeline(patched(parts_complete={"des:x4_delivery_quadcopter": "unknown"}), cache)
    assert verdicts(report)[PAYLOAD] == "unsat"
    assert cores(report, PAYLOAD) == [CONFLICT_1]


def test_other_units_give_the_same_verdicts_and_cores(cache):
    report = pipeline(patched(then={"MRS-01": ("1000[g]", "1[kg]"), "ERS-01": ("0.85[kg]", "850[g]"),
                                    "PRS-02": ("1.8[kgf]", "17.65197[N]")}), cache)
    assert verdicts(report) == {None: "sat", PAYLOAD: "unsat", TEST: "unsat"}
    assert cores(report, PAYLOAD) == [CONFLICT_1]


def test_lighter_payload_removes_conflict_1(cache):
    # 1.0 kg payload: m_to >= 3.33 kg, thrust needed 65.33 N <= 70.61 N.
    report = pipeline(patched(then={"SYS-01": ("1.5[kg]", "1.0[kg]")}), cache)
    assert verdicts(report)[PAYLOAD] == "sat"


# ---------------------------------------------------------------- ablations


def test_ablation_units_off_gives_the_false_positive(cache):
    # 1000 (g) + 0.85 (kg) + 4 * 120 (g) + 1.5 (kg) = 1482.35 > 4: SYS-02 "violated".
    report = pipeline(read_graph(FIXTURES / "final"), cache, convert_units=False)
    assert verdicts(report)[None] == "unsat"
    assert "SYS-02" in cores(report, None)[0]


def test_ablation_relations_off_misses_both_conflicts(cache):
    report = pipeline(read_graph(FIXTURES / "final"), cache,
                      exclude_relation_types=("compositional", "aggregation", "definitional"))
    assert verdicts(report) == {None: "sat", PAYLOAD: "sat", TEST: "sat"}


def test_ablation_without_synonym_equalities_misses_conflict_1(cache):
    report = pipeline(read_graph(FIXTURES / "final"), cache, exclude_aliases=True)
    assert verdicts(report) == {None: "sat", PAYLOAD: "sat", TEST: "unsat"}
