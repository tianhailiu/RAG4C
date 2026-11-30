"""Unit lists, owners of totals, nested aggregation, and part-of cycles (synthetic examples)."""

import numpy as np
import pytest

from raw_helpers import ent, obs, rel, req
from rag4c.pipeline.stages.alignment import AlignmentConfig, StructureError, align
from rag4c.pipeline.stages.graph_reading import build_graph_reading
from rag4c.pipeline.stages.normalisation import normalise
from rag4c.pipeline.stages.relations import build_relations
from rag4c.pipeline.stages.units import analyse_units, unit_list
from rag4c.pipeline.utils.embeddings import EmbeddingCache

CACHE = EmbeddingCache(None, "fake", lambda texts: [np.ones(4, dtype=np.float32) for _ in texts])


def _sys(file, name, complete="unknown"):
    return ent(file, name, "SYSTEM", f"definition={name} ; parts_complete={complete} ; evidence=e")


def _contains(file, whole, part, mult, identical="yes"):
    return rel(file, whole, part, "CONTAINS", f"multiplicity={mult} ; identical={identical} ; evidence={whole} has {part}")


def _owned(file, system, name, stated="yes", **kw):
    return [obs(name, file=file, **kw), rel(file, system, name, "HAS_OBSERVABLE", f"stated={stated} ; evidence=e")]


# A rack holds 2 identical shelves; each shelf holds 3 identical trays.
SD = [_sys("sd.txt", "rack", "yes"), _sys("sd.txt", "shelf", "yes"), _sys("sd.txt", "tray"),
      _contains("sd.txt", "rack", "shelf", 2), _contains("sd.txt", "shelf", "tray", 3)]
TRAY = [_sys("b.txt", "tray"), *_owned("b.txt", "tray", "tray_capacity", kind="volume", unit="L"),
        req("B-1", "tray_capacity <= 4[L]", file="b.txt")]


def _total(owner_edges):
    out = [_sys("a.txt", "rack"), _sys("a.txt", "tray"),
           obs("total_tray_capacity", file="a.txt", kind="volume", unit="L", aggregation="total", over="tray"),
           req("A-1", "total_tray_capacity >= 30[L]", file="a.txt")]
    for system, stated in owner_edges:
        out.append(rel("a.txt", system, "total_tray_capacity", "HAS_OBSERVABLE", f"stated={stated} ; evidence=e"))
    return out


def _run(records):
    reading = build_graph_reading(list(records))
    units = analyse_units(reading)
    al = align(reading, units, CACHE, AlignmentConfig(system_descriptions=["sd.txt"]))
    norm = normalise(reading, units, al)
    return units, al, build_relations(reading, units, al, norm)


# ---------------------------------------------------------------- F1: several units


def test_unit_lists_are_split():
    assert unit_list("g, kg") == ["g", "kg"]
    assert unit_list("Ah; mAh") == ["Ah", "mAh"]
    assert unit_list("km/h or m/s") == ["km/h", "m/s"]
    assert unit_list("N·m") == ["N·m"] and unit_list("none") == [] and unit_list(None) == []


def test_several_units_of_one_dimension_give_it():
    u = analyse_units(build_graph_reading([obs("box_mass", kind="mass", unit="g, kg")]))
    o = u.occurrences["a:box_mass"]
    assert (o.kind, o.to_dict()["dimension_text"], o.issues) == ("mass", "M", [])


def test_units_of_different_dimensions_are_reported():
    u = analyse_units(build_graph_reading([obs("box_mass", kind="mass", unit="g, N")]))
    o = u.occurrences["a:box_mass"]
    assert o.dimension_source == "kind"  # the kind still decides; the units give nothing
    assert any("do not have one dimension" in i for i in o.issues)


def test_units_with_different_kind_hints_give_no_hint():
    u = analyse_units(build_graph_reading([obs("fan_speed", kind="none", unit="Hz, rpm")]))
    o = u.occurrences["a:fan_speed"]
    assert o.to_dict()["dimension_text"] == "T^-1"
    assert any("imply different kinds" in i for i in o.issues)


# ---------------------------------------------------------------- F2, F3: owners and nested totals


def test_nested_total_multiplies_along_the_path():
    _, al, rels = _run(SD + TRAY + _total([("rack", "yes")]))
    (agg,) = [r for r in rels.relations if r["type"] == "aggregation"]
    assert agg["formula"] == "a__total_tray_capacity = 6 * b__tray_capacity"
    assert agg["assumptions"][:2] == ["3 identical tray (sd.txt: shelf has tray)",
                                      "2 identical shelf (sd.txt: rack has shelf)"]


def test_owner_edge_to_the_summed_part_is_dropped():
    _, al, rels = _run(SD + TRAY + _total([("tray", "yes"), ("rack", "no")]))
    o = al.owners["a:total_tray_capacity"]
    assert o["owner"] == "E:rack"
    assert "owner edge to E:tray contradicts the total over E:tray; dropped" in o["flags"]
    assert [r["formula"] for r in rels.relations if r["type"] == "aggregation"] == [
        "a__total_tray_capacity = 6 * b__tray_capacity"]


def test_inferred_owner_above_the_direct_whole_is_used():
    _, al, _ = _run(SD + TRAY + _total([("rack", "no")]))
    o = al.owners["a:total_tray_capacity"]
    assert (o["owner"], o["owner_source"]) == ("E:rack", "aggregation")
    assert "owner E:rack from the text (stated=no); it contains E:tray" in o["flags"]


def test_nested_total_without_an_owner_is_not_guessed():
    _, al, rels = _run(SD + TRAY + _total([]))
    o = al.owners["a:total_tray_capacity"]
    assert (o["owner"], o["owner_source"]) == (None, "unknown")
    assert any("owner not named, and E:tray is inside E:shelf, E:rack; no owner guessed" in f for f in o["flags"])
    assert [r for r in rels.relations if r["type"] == "aggregation"] == []


def test_owner_named_in_the_term():
    records = SD + TRAY + _total([("tray", "yes")])
    records = [r if r.name != "TOTAL_TRAY_CAPACITY" else
               obs("total_tray_capacity", file="a.txt", kind="volume", unit="L", aggregation="total", over="tray",
                   term="total capacity of all trays of the rack") for r in records]
    _, al, rels = _run(records)
    o = al.owners["a:total_tray_capacity"]
    assert o["owner"] == "E:rack" and "owner E:rack named in the term; it contains E:tray" in o["flags"]
    assert [r["formula"] for r in rels.relations if r["type"] == "aggregation"] == [
        "a__total_tray_capacity = 6 * b__tray_capacity"]


def test_single_level_total_without_an_owner_uses_the_whole():
    sd = [_sys("sd.txt", "shelf", "yes"), _sys("sd.txt", "tray"), _contains("sd.txt", "shelf", "tray", 3)]
    total = [_sys("a.txt", "tray"),
             obs("total_tray_capacity", file="a.txt", kind="volume", unit="L", aggregation="total", over="tray"),
             req("A-1", "total_tray_capacity >= 30[L]", file="a.txt")]
    _, al, rels = _run(sd + TRAY + total)
    assert al.owners["a:total_tray_capacity"]["owner"] == "E:shelf"
    assert [r["formula"] for r in rels.relations if r["type"] == "aggregation"] == [
        "a__total_tray_capacity = 3 * b__tray_capacity"]


def test_nested_total_needs_identical_parts_on_every_level():
    sd = [_sys("sd.txt", "rack", "yes"), _sys("sd.txt", "shelf", "yes"), _sys("sd.txt", "tray"),
          _contains("sd.txt", "rack", "shelf", 2, identical="unknown"), _contains("sd.txt", "shelf", "tray", 3)]
    _, _, rels = _run(sd + TRAY + _total([("rack", "yes")]))
    assert [r for r in rels.relations if r["type"] == "aggregation"] == []
    assert any("the 2 parts E:shelf are not stated to be identical" in i for i in rels.issues)


# ---------------------------------------------------------------- part-of cycles stop the pipeline


def test_cycle_in_the_system_description_stops():
    sd = [_sys("sd.txt", "rack", "yes"), _sys("sd.txt", "shelf"), _sys("sd.txt", "tray"),
          _contains("sd.txt", "rack", "shelf", 2), _contains("sd.txt", "shelf", "tray", 3),
          _contains("sd.txt", "tray", "rack", 1)]
    with pytest.raises(StructureError, match="part-of cycle in the system description.*cannot contain itself"):
        _run(sd + TRAY)


def test_a_system_that_contains_itself_stops():
    sd = SD + [_contains("sd.txt", "tray", "tray", 1)]
    with pytest.raises(StructureError, match="E:tray contains E:tray"):
        _run(sd + TRAY)


def test_cycle_across_files_stops():
    other = [_sys("c.txt", "tray"), _sys("c.txt", "rack"), _contains("c.txt", "tray", "rack", 1)]
    with pytest.raises(StructureError, match="part-of cycle in the documents.*c.txt: tray has rack"):
        _run(SD + TRAY + other)


# ---------------------------------------------------------------- definitional relations: no guessing


def _orthogonal():
    axes = {}

    def backend(texts):
        out = []
        for t in texts:
            v = np.zeros(64, dtype=np.float32)
            v[axes.setdefault(t, len(axes))] = 1.0
            out.append(v)
        return out
    return EmbeddingCache(None, "fake", backend)


def _lift(two_speeds):
    sd = [_sys("sd.txt", "lift", "yes"), _sys("sd.txt", "platform"), _contains("sd.txt", "lift", "platform", 1)]
    req_ = [_sys("a.txt", "platform"),
            *_owned("a.txt", "platform", "up_speed", term="up speed", kind="speed", unit="mm/s"),
            req("A-1", "up_speed <= 15[mm/s]", file="a.txt")]
    if two_speeds:
        req_ += [*_owned("a.txt", "platform", "down_speed", term="down speed", kind="speed", unit="mm/s"),
                 req("A-2", "down_speed <= 15[mm/s]", file="a.txt")]
    test = [_sys("t.txt", "platform"),
            *_owned("t.txt", "platform", "travel", term="travel", kind="length", unit="mm"),
            *_owned("t.txt", "platform", "travel_time", term="travel time", kind="duration", unit="s"),
            req("T-1", "travel = 360[mm] AND travel_time = 20[s]", modality="test", file="t.txt")]
    reading = build_graph_reading(sd + req_ + test)
    units = analyse_units(reading)
    al = align(reading, units, _orthogonal(), AlignmentConfig(system_descriptions=["sd.txt"]))
    norm = normalise(reading, units, al)
    return build_relations(reading, units, al, norm)


def test_definitional_relation_with_one_rate():
    rels = _lift(two_speeds=False)
    assert [r["id"] for r in rels.relations if r["type"] == "definitional"] == ["DEF-speed-T-1", "DEF-mean-A-1-T-1"]


def test_definitional_relation_with_several_rates_is_not_guessed():
    rels = _lift(two_speeds=True)
    assert [r for r in rels.relations if r["type"] == "definitional"] == []
    assert any(i.startswith("DEF-speed-T-1: several speed observables of E:platform") and "not instantiated" in i
               for i in rels.issues)
