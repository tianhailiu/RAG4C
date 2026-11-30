"""Regression: X4 runs with the glossary, offline.

- ``fixtures/x4_gls``: GraphRAG on ``x4_gls/input`` with the open kind wording
  of the prompt; the glossary still says "an aircraft with four rotors",
  which the structure check reports.
- ``fixtures/x4_v3``: the current input and prompt (closed kind list).
"""

from pathlib import Path

import pytest

from rag4c.pipeline.stages.alignment import AlignmentConfig, align
from rag4c.pipeline.stages.glossary import separate_glossary
from rag4c.pipeline.stages.graph_reading import read_graph
from rag4c.pipeline.stages.normalisation import normalise
from rag4c.pipeline.stages.relations import build_relations
from rag4c.pipeline.stages.smt_check import SmtConfig, check
from rag4c.pipeline.stages.units import analyse_units
from rag4c.pipeline.utils.embeddings import EmbeddingCache

FIXTURES = Path(__file__).parent / "fixtures"
FIX = FIXTURES / "x4_gls"
CACHE = EmbeddingCache(FIX / "embeddings.json", "text-embedding-3-small")
V3 = FIXTURES / "x4_v3"
CACHE_V3 = EmbeddingCache(V3 / "embeddings.json", "text-embedding-3-small")

CONFLICT_1 = ["ERS-01", "FCS-01", "FCS-01-agg", "FCS-01_R1", "GLOSS-take_off_mass-sys__drone_take_off_mass",
              "MRS-01", "PRS-01", "PRS-02", "SD-mass-sys__drone_take_off_mass", "SYS-01"]
CONFLICT_2 = ["DEF-mean-PRS-03-TST-01", "DEF-rot-TST-01", "PRS-03", "TST-01"]


def _run(run, use_glossary=True, fix=FIX, cache=CACHE):
    reading, gls = separate_glossary(read_graph(fix / run), ["gls.txt"])
    g = gls if use_glossary else None
    units = analyse_units(reading, g.kind_hints() if g else None)
    al = align(reading, units, cache, AlignmentConfig(system_descriptions=["des.txt"]), glossary=g)
    norm = normalise(reading, units, al, glossary=g)
    rels = build_relations(reading, units, al, norm)
    return gls, units, al, check(reading, units, norm, rels, SmtConfig(max_cores=1))


def _verdicts(report):
    return {c["scenario"] or "all": (c["result"], c["cores"][0]["labels"] if c["result"] == "unsat" else None)
            for c in report.checks}


@pytest.mark.parametrize("run, conflict_2", [
    # run1: tst.txt writes kind "count of revolutions"; found by the count pattern since step 4.
    ("run1", ("unsat", CONFLICT_2)),
    ("run2", ("unsat", CONFLICT_2)),
    ("run3", ("unsat", CONFLICT_2)),
])
def test_verdicts_and_cores(run, conflict_2):
    *_, report = _run(run)
    assert _verdicts(report) == {"all": ("sat", None), "payload_on_board": ("unsat", CONFLICT_1),
                                 "endurance_test_at_full_throttle": conflict_2}


@pytest.mark.parametrize("run", ["run1", "run2", "run3"])
def test_glossary_checks(run):
    gls, _, al, _ = _run(run)
    assert al.glossary_links["fcs:drone_take_off_mass"] == al.glossary_links["sys:drone_take_off_mass"] \
        == "gls:drone_take_off_mass"
    assert any("glossary formula 'TWR = T / W' dropped" in i for i in gls.issues)
    assert any(i.startswith("system rotor (gls:rotor) maps to no anchor") for i in al.issues)


def test_without_glossary_the_merge_is_a_synonym_decision():
    *_, report = _run("run2", use_glossary=False)
    (core,) = [c for c in report.checks if c["scenario"] == "payload_on_board"][0]["cores"]
    assert core["aliases"] == ["ALIAS-fcs__drone_take_off_mass-sys__drone_take_off_mass"]
    assert core["depends_on_synonym_decision"] is True


@pytest.mark.parametrize("run", ["run1", "run2", "run3"])
@pytest.mark.parametrize("use_glossary", [True, False])
def test_current_input_and_prompt(run, use_glossary):
    gls, units, al, report = _run(run, use_glossary, fix=V3, cache=CACHE_V3)
    alias = "ALIAS-fcs__drone_take_off_mass-sys__drone_take_off_mass"
    c1 = CONFLICT_1 if use_glossary else sorted(
        [x for x in CONFLICT_1 if not x.startswith("GLOSS-")] + [alias])
    assert _verdicts(report) == {"all": ("sat", None), "payload_on_board": ("unsat", c1),
                                 "endurance_test_at_full_throttle": ("unsat", CONFLICT_2)}
    # Closed kind list: every kind word is a kind name of the table.
    assert {o.kind_rule for o in units.occurrences.values() if o.kind_text} == {"table"}
    assert not any("maps to no anchor" in i for i in al.issues)
