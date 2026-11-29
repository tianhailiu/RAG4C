"""Reading GraphRAG's raw snapshot (first part of stage 03) on the fixtures."""

from collections import Counter
from pathlib import Path

import pytest

from rag4c.pipeline.stages.graph_reading import parse_attributes, read_raw_graph

FIXTURES = Path(__file__).parent / "fixtures" / "x4"
RUNS = ["final", "v2_run1", "v2_run2", "v2_run3"]
FILES = {"des.txt", "ers.txt", "fcs.txt", "mrs.txt", "prs.txt", "sys.txt", "tst.txt"}


def test_parse_attributes_evidence_takes_rest():
    a = parse_attributes("stated=no ; evidence=In normal mode; the cart speed")
    assert a == {"stated": "no", "evidence": "In normal mode; the cart speed"}


def test_parse_attributes_keeps_semicolon_inside_value():
    a = parse_attributes("definition=a; b ; parts_complete=yes ; evidence=x")
    assert a == {"definition": "a; b", "parts_complete": "yes", "evidence": "x"}


@pytest.mark.parametrize("run", RUNS)
def test_every_record_maps_to_a_file(run):
    recs = read_raw_graph(FIXTURES / run)
    assert {r.file for r in recs} == FILES
    counts = Counter(r.type for r in recs if r.kind == "entity")
    assert counts["REQUIREMENT"] == 9
    assert counts["RELATION"] == 1


@pytest.mark.parametrize("run", RUNS)
def test_issues_are_reported_not_guessed(run):
    issues = [(r.file, r.name, i) for r in read_raw_graph(FIXTURES / run) for i in r.issues]
    if run == "v2_run1":
        # The LLM wrote the drone record of fcs.txt without its last two keys.
        assert issues == [("fcs.txt", "DRONE", "missing keys: parts_complete, evidence")]
    else:
        assert issues == []


@pytest.mark.parametrize("run", RUNS)
def test_evidence_is_located(run):
    for r in read_raw_graph(FIXTURES / run):
        if "evidence" in r.attributes:
            assert r.evidence_span is not None, (r.file, r.name or (r.source, r.target))
