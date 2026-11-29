"""Stage 03: occurrences, system structure and statements."""

import json
import re
from pathlib import Path

import pytest

from rag4c.pipeline.stages.graph_reading import (
    RawRecord,
    build_graph_reading,
    parse_attributes,
    read_graph,
    write_graph_reading,
)

FIXTURES = Path(__file__).parent / "fixtures" / "x4"
RUNS = ["final", "v2_run1", "v2_run2", "v2_run3"]


@pytest.fixture(scope="module")
def final():
    return read_graph(FIXTURES / "final")


def _occ(g):
    return {o["id"]: o for o in g.occurrences}


def _owners(o):
    return [(e["system"], e["stated"]) for e in o["owner_edges"]]


# ---------------------------------------------------------------- final run


def test_occurrences_and_owners(final):
    """Owners as the text states them, before alignment (§7.1 of the note)."""
    occ = _occ(final)
    expected = {
        "mrs:airframe_mass": "mrs:airframe",
        "ers:battery_pack_mass": "ers:battery_pack",
        "prs:propulsion_unit_mass": "prs:propulsion_unit",
        "prs:propulsion_unit_maximum_static_thrust": "prs:propulsion_unit",
        "prs:propeller_rotational_speed": "prs:propeller",
        "sys:payload_mass": "sys:payload",
        "sys:drone_take_off_mass": "sys:drone",
        "fcs:drone_thrust_to_weight_ratio": "fcs:drone",
        "fcs:drone_propulsion_unit_total_maximum_static_thrust": "fcs:drone",
        "fcs:drone_all_up_weight": "fcs:drone",
        "tst:propeller_revolutions": "tst:propeller",
        "tst:propeller_revolution_duration": "tst:propeller",
    }
    for oid, owner in expected.items():
        assert _owners(occ[oid]) == [(owner, "yes")], oid
    # The enumerated observables of the test scenario have no owner.
    assert _owners(occ["tst:test"]) == [] and _owners(occ["tst:throttle"]) == []
    assert len(occ) == 14


def test_signature_attributes(final):
    occ = _occ(final)
    t = occ["fcs:drone_propulsion_unit_total_maximum_static_thrust"]
    assert (t["kind"], t["statistic"], t["aggregation"], t["over"], t["symbol"]) == (
        "force", "max", "total", "fcs:propulsion_unit", "T")
    t_pu = occ["prs:propulsion_unit_maximum_static_thrust"]
    assert (t_pu["statistic"], t_pu["aggregation"], t_pu["unit_as_written"]) == ("max", "per_instance", "kgf")
    m_to = occ["sys:drone_take_off_mass"]
    assert m_to["state"] == "take-off" and m_to["scope"] == [{"sign": "+", "item": "payload"}]
    auw = occ["fcs:drone_all_up_weight"]
    assert (auw["kind"], auw["state"], auw["symbol"], auw["unit_as_written"]) == ("weight", "all-up", "m", None)
    assert occ["tst:test"]["enum_type"] == "tst:test_type"


def test_structure(final):
    contains = {(c["whole"], c["part"]): (c["multiplicity"], c["identical"]) for c in final.contains}
    assert contains[("des:x4_delivery_quadcopter", "des:propulsion_unit")] == (4, "yes")
    for part in ("airframe", "battery_pack"):
        assert contains[("des:x4_delivery_quadcopter", f"des:{part}")][0] == 1
    for part in ("motor", "propeller", "speed_controller"):
        assert ("des:propulsion_unit", f"des:{part}") in contains
    assert ("des:airframe", "des:payload_bay") in contains
    systems = {s["id"]: s for s in final.systems}
    assert systems["des:x4_delivery_quadcopter"]["parts_complete"] == "yes"
    carries = {(c["carrier"], c["load"]) for c in final.carries}
    assert ("des:payload_bay", "des:payload") in carries


def test_requirements(final):
    reqs = {r["id"]: r for r in final.requirements}
    assert sorted(reqs) == ["ERS-01", "FCS-01", "MRS-01", "PRS-01", "PRS-02", "PRS-03",
                            "SYS-01", "SYS-02", "TST-01"]
    assert {r: reqs[r]["modality"] for r in ("ERS-01", "PRS-01", "TST-01", "FCS-01")} == {
        "ERS-01": "fact", "PRS-01": "fact", "TST-01": "test", "FCS-01": "shall"}
    assert reqs["PRS-02"]["then"]["formula"] == "propulsion_unit_maximum_static_thrust <= 1.8[kgf]"
    fcs = reqs["FCS-01"]
    assert fcs["when"] is None and fcs["when_text"] == "With the payload on board"
    tst = reqs["TST-01"]
    assert tst["then"]["formula"] == ("propeller_revolutions = 2400 AND "
                                      "propeller_revolution_duration = 15[s]")
    b = tst["when"]["bindings"]
    assert b["test"] == {"kind": "occurrence", "target": "tst:test"}
    assert b["ENDURANCE"]["kind"] == "enum_value" and b["ENDURANCE"]["enum_types"] == ["tst:test_type"]


def test_stated_relation(final):
    (rel,) = final.relations
    assert rel["id"] == "FCS-01_R1" and rel["requirement"] == "FCS-01"
    assert rel["expression"]["formula"] == "TWR = T / (m * g)"
    b = rel["expression"]["bindings"]
    assert b["TWR"] == {"kind": "occurrence", "target": "fcs:drone_thrust_to_weight_ratio"}
    assert b["T"] == {"kind": "occurrence", "target": "fcs:drone_propulsion_unit_total_maximum_static_thrust"}
    assert b["m"] == {"kind": "occurrence", "target": "fcs:drone_all_up_weight"}
    assert b["g"] == {"kind": "constant", "value": "9.81", "unit": "m/s^2"}


def test_write_outputs(final, tmp_path):
    paths = write_graph_reading(final, tmp_path)
    assert {p.name for p in paths.values()} == {
        "03_structure.json", "03_occurrences.json", "03_statements.json"}
    data = json.loads(paths["statements"].read_text(encoding="utf-8"))
    assert len(data["requirements"]) == 9 and len(data["relations"]) == 1


# ---------------------------------------------------------------- all runs


def _signature(g):
    """What must not depend on the run: everything except observable names."""
    occ = _occ(g)

    def osig(o):
        return (o["id"].split(":")[0], tuple(_owners(o)[:1] and [_owners(o)[0][0]]), o["kind"],
                o["statistic"], o["aggregation"], o["over"], o["unit_as_written"], o["symbol"],
                o["enum_type"])

    def anonymise(part):
        if part is None:
            return None
        f = part["formula"]
        for n, b in sorted(part["bindings"].items(), key=lambda x: -len(x[0])):
            if b["kind"] == "occurrence":
                f = re.sub(rf"\b{re.escape(n)}\b", "<%s>" % "|".join(map(str, osig(occ[b["target"]]))), f)
        return f

    return (
        sorted(osig(o) for o in occ.values()),
        sorted((r["id"], r["modality"], anonymise(r["then"]), anonymise(r["when"]), r["when_text"])
               for r in g.requirements),
        sorted((c["whole"], c["part"], c["multiplicity"], c["identical"]) for c in g.contains),
        sorted((c["carrier"], c["load"]) for c in g.carries),
        [anonymise(r["expression"]) for r in g.relations],
    )


@pytest.mark.parametrize("run", ["v2_run1", "v2_run2", "v2_run3"])
def test_runs_agree_except_for_names(final, run):
    assert _signature(read_graph(FIXTURES / run)) == _signature(final)


@pytest.mark.parametrize("run", RUNS)
def test_no_issues_except_known_record(run):
    issues = read_graph(FIXTURES / run).issues()
    expected = ["fcs:drone: missing keys: parts_complete, evidence"] if run == "v2_run1" else []
    assert issues == expected


# ---------------------------------------------------------------- reported problems


def _ent(file, name, type_, attrs, unit="tu1"):
    r = RawRecord(kind="entity", file=file, text_unit_id=unit, name=name.upper(), type=type_,
                  description=attrs)
    r.attributes = parse_attributes(attrs)
    return r


def _rel(file, src, dst, type_, attrs, unit="tu1"):
    r = RawRecord(kind="relationship", file=file, text_unit_id=unit, source=src.upper(),
                  target=dst.upper(), type=type_, description=f"{type_}: {attrs}")
    r.attributes = parse_attributes(attrs)
    return r


OBS = ("term=x ; kind=mass ; statistic=none ; aggregation=none ; over=none ; state=none ; "
       "scope=none ; symbol=none ; unit_as_written=kg ; enum_type=none ; definition=none ; evidence=e")


def _issues(records):
    return build_graph_reading(records).issues()


def test_unresolved_name_is_reported():
    issues = _issues([
        _ent("a.txt", "box_mass", "OBSERVABLE", OBS),
        _ent("a.txt", "R-1", "REQUIREMENT",
             "modality=shall ; when=none ; when_text=none ; then=crate_mass <= 2[kg] ; evidence=e"),
    ])
    assert issues == ["R-1: then: name 'crate_mass' is unresolved"]


def test_parse_error_is_reported():
    issues = _issues([
        _ent("a.txt", "R-1", "REQUIREMENT",
             "modality=shall ; when=none ; when_text=none ; then=x <= 2 kg ; evidence=e"),
    ])
    assert len(issues) == 1 and issues[0].startswith("R-1: then: unexpected 'kg'")


def test_wrong_enum_value_is_reported():
    mode = OBS.replace("kind=mass", "kind=enumeration").replace("enum_type=none", "enum_type=mode_type")
    speed = OBS.replace("kind=mass", "kind=speed")
    issues = _issues([
        _ent("a.txt", "mode", "OBSERVABLE", mode),
        _ent("a.txt", "speed", "OBSERVABLE", speed),
        _ent("a.txt", "mode_type", "ENUMTYPE", "values=NORMAL ; evidence=e"),
        _ent("a.txt", "other_type", "ENUMTYPE", "values=FAST ; evidence=e"),
        _ent("a.txt", "R-1", "REQUIREMENT",
             "modality=shall ; when=mode = FAST ; when_text=In fast mode ; then=speed <= 2 ; evidence=e"),
    ])
    assert issues == ["R-1: when: FAST is not a value of the enumeration of mode"]


def test_bad_structure_and_owner_are_reported():
    total = OBS.replace("aggregation=none ; over=none", "aggregation=total ; over=wheel")
    issues = _issues([
        _ent("a.txt", "cart", "SYSTEM", "definition=c ; parts_complete=maybe ; evidence=e"),
        _ent("a.txt", "total_mass", "OBSERVABLE", total),
        _rel("a.txt", "chassis", "total_mass", "HAS_OBSERVABLE", "stated=yes ; evidence=e"),
        _rel("a.txt", "cart", "wheel", "CONTAINS", "multiplicity=four ; identical=yes ; evidence=e"),
    ])
    assert sorted(issues) == sorted([
        "a:cart: parts_complete='maybe' is not yes, no or unknown",
        "a:total_mass: over='wheel' is not a SYSTEM of this text unit",
        "a:total_mass: HAS_OBSERVABLE from chassis, which is not a SYSTEM of this text unit",
        "a:cart -> a:wheel: wheel is not a SYSTEM of this text unit",
        "a:cart -> a:wheel: multiplicity='four' is not a positive integer",
    ])


def test_requirement_in_two_files_is_reported():
    req = "modality=shall ; when=none ; when_text=none ; then=x <= 2 ; evidence=e"
    issues = _issues([
        _ent("a.txt", "x", "OBSERVABLE", OBS),
        _ent("b.txt", "x", "OBSERVABLE", OBS, unit="tu2"),
        _ent("a.txt", "R-1", "REQUIREMENT", req),
        _ent("b.txt", "R-1", "REQUIREMENT", req, unit="tu2"),
    ])
    assert issues == ["R-1: requirement R-1 appears in several files"] * 2


def test_requirement_in_overlapping_units_is_kept_once():
    req = "modality=shall ; when=none ; when_text=none ; then=x <= 2 ; evidence=e"
    g = build_graph_reading([
        _ent("a.txt", "x", "OBSERVABLE", OBS),
        _ent("a.txt", "x", "OBSERVABLE", OBS, unit="tu2"),
        _ent("a.txt", "R-1", "REQUIREMENT", req),
        _ent("a.txt", "R-1", "REQUIREMENT", req, unit="tu2"),
    ])
    assert len(g.requirements) == 1 and g.issues() == []
    assert g.requirements[0]["provenance"]["also_in_text_units"] == ["tu2"]
