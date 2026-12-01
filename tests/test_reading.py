"""Stage 03 (new): reading the records of prompts/extract_graph_implicit.txt.

The fixtures are recorded GPT-6 Luna extractions of the drone benchmark:
``drone`` (key: value) and ``slips`` (an earlier prompt with key=value, in which
the model wrote ``definition>`` twice).
"""

import json
from pathlib import Path

import pandas as pd
import pytest

from rag4c.pipeline.stages.merging import merge_documents
from rag4c.pipeline.stages.reading import parse_attributes, parse_text, read, write_reading

FIXTURES = Path(__file__).parent / "fixtures" / "new"
OBS = ("definition", "unit")
REQ = ("when", "then", "evidence")


# ---------------------------------------------------------------- attributes

def test_first_colon_only_and_evidence_takes_the_rest():
    a, issues = parse_attributes("when: none ; then: x = 5[kg] ; evidence: AB-01: one; then: two", REQ)
    assert a == {"when": "none", "then": "x = 5[kg]", "evidence": "AB-01: one; then: two"}
    assert issues == []


def test_semicolon_in_a_value_is_kept():
    assert parse_attributes("definition: a; b ; unit: kg", OBS) == ({"definition": "a; b", "unit": "kg"}, [])


def test_equals_is_accepted_and_greater_is_repaired():
    assert parse_attributes("definition=Mass ; unit=kg", OBS) == ({"definition": "Mass", "unit": "kg"}, [])
    a, issues = parse_attributes("definition>Mass ; unit: kg", OBS)
    assert a == {"definition": "Mass", "unit": "kg"} and issues == ["repaired: definition> read as definition:"]


def test_definition_without_key():
    a, issues = parse_attributes("Mass of the lid ; unit: kg", OBS)
    assert a == {"definition": "Mass of the lid", "unit": "kg"}
    assert issues == ["repaired: definition without its key"]


def test_stray_parenthesis():
    a, issues = parse_attributes("definition: Mass (empty) ; unit: kg)", OBS)
    assert a["unit"] == "kg" and issues == ["repaired: stray ) at the end"]
    assert parse_attributes("definition: Mass ; unit: kg/(m*s)", OBS)[1] == []


@pytest.mark.parametrize("text,expected", [
    ("Mass of the lid [kg]", {"definition": "Mass of the lid", "unit": "kg"}),
    ("Flow (also: air flow) [m^3/s].", {"definition": "Flow (also: air flow)", "unit": "m^3/s"}),
    ("Share [of 2] parts [1]", {"definition": "Share [of 2] parts", "unit": "1"}),
    ("definition: Mass ; unit: kg", {"definition": "Mass", "unit": "kg"}),
    ("Mass ; unit: kg", {"definition": "Mass", "unit": "kg"})])
def test_text_with_unit(text, expected):
    assert parse_text(text, unit=True)[0] == expected


def test_text_without_unit():
    assert parse_text("Mass of the lid", unit=True) == ({"definition": "Mass of the lid"}, ["no unit in brackets"])
    assert parse_text("Lid of the kiln [old]", unit=False) == ({"definition": "Lid of the kiln [old]"}, [])
    assert parse_text("Mass [kg])", unit=True) == ({"definition": "Mass", "unit": "kg"}, ["repaired: stray ) at the end"])


def test_missing_and_unreadable_text_is_reported():
    assert parse_attributes("then: x > 1", REQ)[1] == ["missing keys: evidence"]
    assert "unreadable text 'foo'" in parse_attributes("foo ; then: x > 1", REQ)[1]
    assert parse_attributes("", ()) == ({}, [])


# ---------------------------------------------------------------- recorded extractions

def test_drone():
    r = read(FIXTURES / "drone")
    assert r.issues == []
    assert {q.id: q.file for q in r.requirements} == {
        "ERS-01": "ers.txt", "FCS-01": "fcs.txt", "MRS-01": "mrs.txt", "PRS-01": "prs.txt", "PRS-02": "prs.txt",
        "PRS-03": "prs.txt", "SYS-01": "sys.txt", "SYS-02": "sys.txt", "TST-01": "tst.txt"}
    assert {q.id: q.scenario for q in r.requirements if q.scenario} == {
        "FCS-01": "With the payload on board", "TST-01": "In the endurance test at full throttle"}
    mass = next(x for x in r.relations if "4 * propulsion_unit_mass" in str(x.expression))
    assert mass.origin == "implicit" and mass.bindings["payload_mass"] == "merged:payload_mass"
    assert ("merged:drone", "merged:propulsion_unit", 4) in {(p.whole, p.part, p.multiplicity) for p in r.parts}
    assert [(x.carrier, x.item) for x in r.loads] == [("merged:payload_bay", "merged:payload")]
    owner = {o.name: o.owners for o in r.observables}
    assert owner["rotational_speed"] == ["merged:propeller"]
    assert all(owner.values())


def test_slips_are_repaired_and_reported():
    r = read(FIXTURES / "slips")
    definition = {o.name: o.definition for o in r.observables} | {s.name: s.definition for s in r.systems}
    assert definition["propeller_endurance_test_rotational_speed"].startswith("Rotational speed of each propeller")
    assert definition["speed_controller"].startswith("Electronic controller")
    assert r.issues == [
        "merged: SPEED_CONTROLLER: repaired: definition> read as definition:",
        "merged: PROPELLER_ENDURANCE_TEST_ROTATIONAL_SPEED: repaired: definition> read as definition:",
        "merged: R_2: evidence is not verbatim", "merged: R_4: evidence is not verbatim"]


def test_written_as_json(tmp_path):
    d = json.loads(write_reading(read(FIXTURES / "drone"), tmp_path).read_text(encoding="utf-8"))
    assert next(q for q in d["requirements"] if q["id"] == "MRS-01")["then"] == "airframe_mass >= 1000[g]"


# ---------------------------------------------------------------- records by hand

SYS = [("pump", "SYSTEM", "definition: A pump"), ("valve", "SYSTEM", "definition: A valve")]
PRESSURE = ("pressure", "OBSERVABLE", "definition: Pressure ; unit: Pa")
HAS = ("pump", "pressure", "HAS_OBSERVABLE:")


def graph(tmp_path, ents, rels, docs=(("a.txt", "The pressure is 2 bar."),), merged=False):
    """A GraphRAG output directory; ents and rels of unit k carry k as optional fourth field."""
    files = [("merged.txt", merge_documents(docs))] if merged else list(docs)
    pd.DataFrame({"id": [f"d{i}" for i in range(len(files))], "title": [f for f, _ in files],
                  "text": [t for _, t in files]}).to_parquet(tmp_path / "documents.parquet")
    pd.DataFrame({"id": [f"t{i}" for i in range(len(files))], "text": [t for _, t in files],
                  "document_id": [f"d{i}" for i in range(len(files))]}).to_parquet(tmp_path / "text_units.parquet")

    def rows(records):
        return [(a, b, c, f"t{(k or [0])[0]}") for a, b, c, *k in records]

    pd.DataFrame([{"title": a.upper(), "type": b, "description": [c], "text_unit_ids": [t]}
                  for a, b, c, t in rows(ents)]).to_parquet(tmp_path / "raw_entities.parquet")
    pd.DataFrame([{"source": a.upper(), "target": b.upper(), "description": [c], "text_unit_ids": [t]}
                  for a, b, c, t in rows(rels)]).to_parquet(tmp_path / "raw_relationships.parquet")
    return read(tmp_path)


def req(when, then="pressure <= 2[bar]", name="AB-01"):
    return name, "REQUIREMENT", f"when: {when} ; then: {then} ; evidence: The pressure is 2 bar."


def test_when_is_a_formula_a_scenario_or_nothing(tmp_path):
    def one(when):
        r = graph(tmp_path, [*SYS, PRESSURE, req(when)], [HAS])
        q = r.requirements[0]
        return (None if q.condition is None else str(q.condition)), q.scenario, r.issues

    assert one("none") == (None, None, [])
    assert one("") == (None, None, [])
    assert one("During the trial run") == (None, "During the trial run", [])
    assert one("idle") == (None, "idle", [])
    assert one("pressure > 1[bar]") == ("pressure > 1[bar]", None, [])
    assert one("flow > 1") == (None, "flow > 1", ["a: AB-01: when: flow has no OBSERVABLE record; read as a scenario"])


def test_a_statement_without_a_numerical_constraint(tmp_path):
    r = graph(tmp_path, [*SYS, PRESSURE, req("none", "none"), req("none", "pressure <", name="AB-02")], [HAS])
    assert [(q.then, q.unreadable) for q in r.requirements] == [(None, False), (None, True)]
    assert len(r.issues) == 1 and "AB-02: then:" in r.issues[0]


def test_a_missing_when_means_always(tmp_path):
    r = graph(tmp_path, [*SYS, PRESSURE, ("AB-01", "REQUIREMENT", "then: pressure <= 2[bar] ; evidence: none")], [HAS])
    assert (r.requirements[0].condition, r.requirements[0].scenario, r.issues) == (None, None, [])


def test_a_bad_formula_is_reported_and_the_requirement_kept(tmp_path):
    r = graph(tmp_path, [*SYS, PRESSURE, req("none", "pressure <= <= 2")], [HAS])
    assert r.requirements[0].then is None and len(r.issues) == 1 and "AB-01: then:" in r.issues[0]


def test_unknown_names_types_and_numbers_are_reported(tmp_path):
    r = graph(tmp_path, [*SYS, PRESSURE, req("none", "pressure <= flow"), ("x", "THING", "definition: y"),
                         ("R_1", "RELATION", "expression: pressure + pressure ; origin: implicit ; evidence: none")],
              [HAS, ("pump", "valve", "CONTAINS: multiplicity: several"), ("pump", "ghost", "CARRIES:"),
               ("pump", "valve", "FEEDS:")])
    text = "\n".join(r.issues)
    assert [o.name for o in r.observables if o.created] == ["flow"]
    for expected in ("flow has no OBSERVABLE record; created", "unknown entity type THING", "multiplicity 'several'",
                     "GHOST has no SYSTEM record", "unknown relationship type in 'FEEDS:'", "R_1: expression"):
        assert expected in text
    assert r.parts[0].multiplicity is None


@pytest.mark.parametrize("text,number", [("4", 4), ("ten", 10), ("none", None)])
def test_multiplicity(tmp_path, text, number):
    r = graph(tmp_path, [*SYS, PRESSURE], [HAS, ("pump", "valve", f"CONTAINS: multiplicity: {text}")])
    assert r.parts[0].multiplicity == number and r.issues == []


def test_observable_without_system_is_reported(tmp_path):
    r = graph(tmp_path, [*SYS, PRESSURE], [("pump", "valve", "CARRIES:")])
    assert r.issues == ["a:pressure: no system has this observable"]


def test_text_units_stay_separate(tmp_path):
    docs = (("a.txt", "AB-01: The pressure is 2 bar."), ("b.txt", "CD-01: The pressure is 2 bar."))
    r = graph(tmp_path, [*SYS, PRESSURE, req("none"), (*SYS[0], 1), (*PRESSURE, 1), (*req("none", name="CD-01"), 1)],
              [HAS, (*HAS, 1)], docs)
    assert r.issues == []
    assert [o.id for o in r.observables] == ["a:pressure", "b:pressure"]
    assert r.requirements[1].bindings == {"pressure": "b:pressure"} and r.requirements[1].file == "b.txt"


def test_merged_records_go_back_to_their_files(tmp_path):
    docs = (("a.txt", "The plant has a pump."), ("b.txt", "AB-01: The pressure is 2 bar."))
    r = graph(tmp_path, [*SYS, PRESSURE, req("none")], [HAS], docs, merged=True)
    assert r.requirements[0].file == "b.txt" and r.observables[0].files == ["b.txt"]
    assert r.systems[0].files == ["a.txt"]


def test_the_same_requirement_twice(tmp_path):
    docs = (("a.txt", "AB-01: The pressure is 2 bar."), ("b.txt", "AB-01: The pressure is 2 bar."))
    r = graph(tmp_path, [*SYS, PRESSURE, req("none"), (*SYS[0], 1), (*PRESSURE, 1), (*req("none", "pressure <= 3[bar]"), 1)],
              [HAS, (*HAS, 1)], docs)
    assert len(r.requirements) == 1
    assert r.issues == ["b: AB-01: requirement written twice, first record kept; the records differ"]


def test_statements_without_a_record_are_reported(tmp_path):
    docs = (("a.txt", "AB-01: The pressure is 2 bar.\nAB-02: The pump is blue.\nAB-03: At most 3 bar.\nAB-04: Ok.\n"
                      "The text mentions AB-09 here."),)
    r = graph(tmp_path, [*SYS, PRESSURE, req("none"), req("none", name="AB-04")], [HAS], docs)
    assert r.missing == ["AB-02", "AB-03"]
    assert r.issues[-1] == "2 of 4 statements have no REQUIREMENT record, 1 of them with a number in their text: AB-03"


def test_a_cut_off_answer_is_suspected(tmp_path):
    docs = (("a.txt", "AB-01: The pressure is 2 bar.\nAB-02: Ok."),)
    r = graph(tmp_path, [*SYS, PRESSURE, req("none")], [HAS], docs)
    assert r.issues[-1] == "the last statement AB-02 is missing: the answer may be cut off"


def test_a_piece_of_the_delimiter_after_evidence(tmp_path):
    r = graph(tmp_path, [*SYS, PRESSURE, ("AB-01", "REQUIREMENT",
                                          "when: none ; then: none ; evidence: The pressure is 2 bar.>")], [HAS])
    assert r.requirements[0].evidence == "The pressure is 2 bar." and r.issues == []
