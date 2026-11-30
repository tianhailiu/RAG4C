"""Glossary files (stages 03-08), on a synthetic greenhouse example."""

import numpy as np

from raw_helpers import ent, obs, rel, relation, req
from rag4c.pipeline.stages.alignment import AlignmentConfig, align
from rag4c.pipeline.stages.glossary import normalise_phrase, separate_glossary
from rag4c.pipeline.stages.graph_reading import build_graph_reading
from rag4c.pipeline.stages.normalisation import normalise
from rag4c.pipeline.stages.relations import build_relations
from rag4c.pipeline.stages.smt_check import SmtConfig, check
from rag4c.pipeline.stages.units import analyse_units
from rag4c.pipeline.utils.embeddings import EmbeddingCache


def _orthogonal():
    """Embeddings that never merge anything by similarity: one axis per distinct text."""
    axes = {}

    def backend(texts):
        out = []
        for t in texts:
            v = np.zeros(64, dtype=np.float32)
            v[axes.setdefault(t, len(axes))] = 1.0
            out.append(v)
        return out
    return EmbeddingCache(None, "fake", backend)


def _sys(file, name, complete="unknown"):
    return ent(file, name, "SYSTEM", f"definition={name} ; parts_complete={complete} ; evidence=e")


def _owned(file, system, name, stated="yes", **kw):
    return [obs(name, file=file, **kw), rel(file, system, name, "HAS_OBSERVABLE", f"stated={stated} ; evidence=e")]


SD = [_sys("sd.txt", "greenhouse", "yes"), _sys("sd.txt", "heater"),
      rel("sd.txt", "greenhouse", "heater", "CONTAINS", "multiplicity=3 ; identical=yes ; evidence=e")]

GLS = [_sys("gls.txt", "greenhouse"), _sys("gls.txt", "heater"),
       *_owned("gls.txt", "greenhouse", "greenhouse_heat_demand", term="Heat demand", kind="power", unit="none"),
       *_owned("gls.txt", "heater", "heater_rated_power", term="Rated power", kind="power", unit="none",
               statistic="rated"),
       *_owned("gls.txt", "greenhouse", "greenhouse_air_volume", term="Air volume", kind="volume", unit="none")]

# Two documents name the same quantity; B's kind word is not in the kind table.
A = [_sys("a.txt", "greenhouse"),
     *_owned("a.txt", "greenhouse", "greenhouse_heat_demand", term="heat demand of the greenhouse",
             kind="power", unit="kW"),
     req("A-1", "greenhouse_heat_demand >= 8[kW]", file="a.txt")]
B = [_sys("b.txt", "greenhouse"),
     *_owned("b.txt", "greenhouse", "heat_demand", term="heat demand", kind="warmth", unit="none",
             scope="+ventilation"),
     req("B-1", "heat_demand <= 5000[W]", file="b.txt")]


def _pipeline(records, use_glossary=True):
    reading = build_graph_reading(list(records))
    reading, gls = separate_glossary(reading, ["gls.txt"])
    g = gls if use_glossary else None
    units = analyse_units(reading, g.kind_hints() if g else None)
    al = align(reading, units, _orthogonal(), AlignmentConfig(system_descriptions=["sd.txt"]), glossary=g)
    norm = normalise(reading, units, al, glossary=g)
    rels = build_relations(reading, units, al, norm)
    return gls, units, al, norm, check(reading, units, norm, rels, SmtConfig())


def test_phrases_are_normalised():
    assert normalise_phrase("Take-off masses") == "take off mass"
    assert normalise_phrase("heater_rated_power") == "heater rated power"
    assert normalise_phrase("glass") == "glass"  # not a plural


def test_glossary_records_leave_the_document_reading():
    reading = build_graph_reading(SD + GLS + A + B)
    docs, gls = separate_glossary(reading, ["gls.txt"])
    assert {o["provenance"]["file"] for o in docs.occurrences} == {"a.txt", "b.txt"}
    assert set(gls.terms) == {"gls:greenhouse_heat_demand", "gls:heater_rated_power", "gls:greenhouse_air_volume"}
    assert gls.matches == {"a:greenhouse_heat_demand": "gls:greenhouse_heat_demand",
                           "b:heat_demand": "gls:greenhouse_heat_demand"}
    assert gls.unused() == ["gls:greenhouse_air_volume", "gls:heater_rated_power"]


def test_term_forms():
    from rag4c.pipeline.stages.glossary import term_forms
    assert "take off mass" in term_forms("take-off mass of the drone", ["drone"])
    assert "total maximum static thrust" in term_forms("drone_total_maximum_static_thrust", ["drone"])
    assert "thrust to weight ratio" in term_forms("Thrust-to-weight ratio (TWR)", [])
    assert "number of revolution" in term_forms("number of revolutions of a propeller", ["propeller"])


def test_matching_is_exact_not_containment():
    extra = [*_owned("gls.txt", "heater", "heater_power", term="Power", kind="power", unit="none")]
    c = [_sys("c.txt", "heater"),
         *_owned("c.txt", "heater", "heater_rated_power", term="rated power", kind="power"),
         *_owned("c.txt", "heater", "heater_power", term="power of the heater", kind="power"),
         *_owned("c.txt", "heater", "heater_power_duration", term="power duration", kind="duration")]
    _, gls = separate_glossary(build_graph_reading(SD + GLS + extra + c), ["gls.txt"])
    assert gls.matches["c:heater_rated_power"] == "gls:heater_rated_power"  # not the general "Power"
    assert gls.matches["c:heater_power"] == "gls:heater_power"  # "of the heater" and the system name removed
    assert "c:heater_power_duration" not in gls.matches  # a more specific term is not the entry


def test_a_tie_is_reported():
    twins = [*_owned("gls.txt", "heater", "heater_load", term="load", kind="power", unit="none"),
             *_owned("gls.txt", "greenhouse", "greenhouse_load", term="Load", kind="power", unit="none")]
    c = [*_owned("c.txt", "heater", "x", term="load", kind="power")]
    _, gls = separate_glossary(build_graph_reading(SD + GLS + twins + c), ["gls.txt"])
    assert "c:x" not in gls.matches
    assert any("several glossary terms of equal length" in i for i in gls.issues)


def test_glossary_formula_is_kept_only_if_every_symbol_is_used():
    formulas = [relation("GLS_R1", "D = 3 * P", "D:greenhouse_heat_demand, P:heater_rated_power", file="gls.txt"),
                relation("GLS_R2", "D = V", "D:greenhouse_heat_demand, V:greenhouse_air_volume", file="gls.txt")]
    c = [_sys("c.txt", "heater"),
         *_owned("c.txt", "heater", "heater_rated_power", term="rated power", kind="power", unit="kW",
                 statistic="rated")]
    docs, gls = separate_glossary(build_graph_reading(SD + GLS + formulas + A + c), ["gls.txt"])
    (kept,) = [r for r in docs.relations if r["id"] == "GLS_R1"]
    assert {s: b["target"] for s, b in kept["symbols"].items()} == {
        "D": "a:greenhouse_heat_demand", "P": "c:heater_rated_power"}
    assert gls.relations_kept == ["GLS_R1"]
    assert any(i.startswith("GLS_R2: glossary formula 'D = V' dropped: symbol(s) ['V']") for i in gls.issues)


def test_kind_from_the_glossary_only_when_the_own_kind_is_unknown():
    _, units, *_ = _pipeline(SD + GLS + A + B)
    b = units.occurrences["b:heat_demand"]
    assert (b.kind, b.glossary_kind_text, b.to_dict()["kind_source"]) == ("power", "power", "glossary kind")
    assert b.issues == []
    a = units.occurrences["a:greenhouse_heat_demand"]
    assert a.glossary_kind_text is None and a.kind == "power"


def test_same_term_is_merged_and_the_core_names_the_glossary_entry():
    _, _, al, norm, report = _pipeline(SD + GLS + A + B)
    (group,) = [g for g in al.observables if len(g["members"]) > 1]
    assert group["members"] == ["a:greenhouse_heat_demand", "b:heat_demand"]
    (gloss,) = norm.aliases
    assert gloss["id"] == "GLOSS-heat_demand-b__heat_demand" and gloss["source"] == "glossary"
    (unsat,) = [c for c in report.checks if c["result"] == "unsat"]
    assert unsat["cores"][0]["labels"] == ["A-1", "B-1", "GLOSS-heat_demand-b__heat_demand"]
    assert unsat["cores"][0]["aliases"] == []  # a glossary entry is not a synonym decision of the method


def test_without_the_glossary_nothing_is_merged():
    _, units, al, _, report = _pipeline(SD + GLS + A + B, use_glossary=False)
    assert all(len(g["members"]) == 1 for g in al.observables)
    b = units.occurrences["b:heat_demand"]  # "warmth" is not in the table; the literal 5000[W] decides
    assert (b.kind, b.glossary_kind_text, b.kind_source) == ("power", None, "default for L^2 M T^-3")
    assert {c["result"] for c in report.checks} == {"sat"}


def test_a_glossary_merge_that_the_documents_contradict_is_reported():
    c = [_sys("c.txt", "greenhouse"),
         *_owned("c.txt", "greenhouse", "heat_demand", term="heat demand", kind="power", unit="kW",
                 aggregation="total", over="heater")]
    _, _, al, norm, _ = _pipeline(SD + GLS + A + c)
    assert all(len(g["members"]) == 1 for g in al.observables)
    assert any("glossary entry heat_demand (gls:greenhouse_heat_demand) contradicts c:heat_demand: "
               "total in one, not in the other" in i for i in al.issues)
    d = [_sys("d.txt", "heater"), *_owned("d.txt", "heater", "heat_demand", term="heat demand", kind="power")]
    _, _, al, _, _ = _pipeline(SD + GLS + A + d)
    assert any("contradicts d:heat_demand: owner E:greenhouse in the glossary, E:heater in the document" in i
               for i in al.issues)


def test_glossary_structure_is_compared_with_the_system_description():
    edges = [rel("gls.txt", "greenhouse", "heater", "CONTAINS", "multiplicity=4 ; identical=yes ; evidence=e"),
             _sys("gls.txt", "fan"),
             rel("gls.txt", "greenhouse", "fan", "CONTAINS", "multiplicity=2 ; identical=yes ; evidence=e")]
    _, _, al, _, _ = _pipeline(SD + GLS + edges + A)
    assert "glossary: E:greenhouse contains 4 E:heater; the system description says 3" in al.issues
    assert any(i.startswith("glossary: gls:greenhouse contains gls:fan, but they are not both systems") for i in al.issues)
    assert any(i.startswith("system fan (gls:fan) maps to no anchor") for i in al.issues)


def test_different_glossary_terms_are_never_merged():
    # Same owner, kind and unit; fake embeddings that put everything at distance 0.
    from raw_helpers import obs as _obs
    same = EmbeddingCache(None, "fake", lambda texts: [np.ones(4, dtype=np.float32) for _ in texts])
    gls = [_sys("gls.txt", "heater"),
           *_owned("gls.txt", "heater", "heater_heating_power", term="Heating power", kind="power", unit="none"),
           *_owned("gls.txt", "heater", "heater_standby_power", term="Standby power", kind="power", unit="none")]
    docs = [_sys("c.txt", "heater"),
            *_owned("c.txt", "heater", "heating_power", term="heating power", kind="power", unit="W"),
            *_owned("c.txt", "heater", "standby_power", term="standby power", kind="power", unit="W")]
    reading, g = separate_glossary(build_graph_reading(SD + gls + docs), ["gls.txt"])
    units = analyse_units(reading, g.kind_hints())
    al = align(reading, units, same, AlignmentConfig(system_descriptions=["sd.txt"]), glossary=g)
    assert all(len(x["members"]) == 1 for x in al.observables)
    (pair,) = [p for p in al.pairs if {p["a"], p["b"]} == {"c:heating_power", "c:standby_power"}]
    assert "CL-G" in pair["cannot_link"]
    al = align(reading, units, same, AlignmentConfig(system_descriptions=["sd.txt"], disabled_rules=("CL-G",)),
               glossary=g)
    assert any(len(x["members"]) == 2 for x in al.observables)  # without CL-G the embeddings merge them
