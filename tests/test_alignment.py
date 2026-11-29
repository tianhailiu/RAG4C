"""Stage 05: alignment of systems and observables (offline, cached embeddings)."""

from pathlib import Path

import numpy as np
import pytest

from raw_helpers import ent, obs, rel, relation, req
from rag4c.pipeline.stages.alignment import AlignmentConfig, align, write_alignment
from rag4c.pipeline.stages.graph_reading import build_graph_reading, read_graph
from rag4c.pipeline.stages.units import analyse_units
from rag4c.pipeline.utils.embeddings import EmbeddingCache, MissingEmbedding

FIXTURES = Path(__file__).parent / "fixtures" / "x4"
RUNS = ["final", "v2_run1", "v2_run2", "v2_run3"]
ALL_CL = ("CL1", "CL2", "CL3", "CL4", "CL5", "CL6", "CL7")


@pytest.fixture(scope="module")
def cache():
    return EmbeddingCache(FIXTURES / "embeddings.json", "text-embedding-3-small")


def _run(run, cache, **cfg):
    reading = read_graph(FIXTURES / run)
    return align(reading, analyse_units(reading), cache, AlignmentConfig(**cfg))


def _merged(res):
    return sorted(g["members"] for g in res.observables if len(g["members"]) > 1)


# ---------------------------------------------------------------- systems


def test_system_mapping(cache):
    s = _run("final", cache).systems
    assert (s.sd_files, s.sd_source, s.root) == (["des.txt"], "auto", "E:x4_delivery_quadcopter")
    m = {k: (v["entity"], v["rule"]) for k, v in s.mapping.items()}
    assert m["fcs:drone"] == m["sys:drone"] == ("E:x4_delivery_quadcopter", "structure")
    assert m["prs:propulsion_unit"] == ("E:propulsion_unit", "name")
    assert m["tst:propeller"] == ("E:propeller", "name")
    assert m["sys:payload"] == ("E:payload", "name")
    assert s.parent["E:propulsion_unit"] == ("E:x4_delivery_quadcopter", 4, "yes")
    assert s.ancestors("E:propeller") == ["E:propulsion_unit", "E:x4_delivery_quadcopter"]


def test_owners(cache):
    owners = {k: (v["owner"], v["owner_source"]) for k, v in _run("final", cache).owners.items()}
    q = "E:x4_delivery_quadcopter"
    assert owners["fcs:drone_all_up_weight"] == (q, "stated")
    assert owners["sys:drone_take_off_mass"] == (q, "stated")
    assert owners["fcs:drone_propulsion_unit_total_maximum_static_thrust"] == (q, "stated")
    assert owners["prs:propulsion_unit_maximum_static_thrust"] == ("E:propulsion_unit", "stated")
    assert owners["tst:propeller_revolutions"] == ("E:propeller", "stated")
    assert owners["tst:test"] == (None, "scenario")


# ---------------------------------------------------------------- observables


@pytest.mark.parametrize("run", RUNS)
def test_expected_groups(cache, run):
    """§6.4: one merge, take-off mass = all-up weight; everything else single."""
    res = _run(run, cache)
    assert _merged(res) == [["fcs:drone_all_up_weight", "sys:drone_take_off_mass"]]
    (group,) = [g for g in res.observables if len(g["members"]) > 1]
    assert group["confidence"] == "medium"
    assert group["signature_differs_in"] == ["scope", "state"]
    assert len(res.observables) == 13 and res.issues == []


def test_constraints_block_close_pairs(cache):
    pairs = {(p["a"], p["b"]): p for p in _run("final", cache).pairs}
    p = pairs[("prs:propulsion_unit_mass", "sys:payload_mass")]
    assert p["distance"] < 0.35 and p["cannot_link"] == ["CL3"] and not p["merged"]
    p = pairs[("prs:propulsion_unit_maximum_static_thrust",
               "fcs:drone_propulsion_unit_total_maximum_static_thrust")]
    assert p["cannot_link"] == ["CL4", "CL6"]
    p = pairs[("fcs:drone_thrust_to_weight_ratio", "fcs:drone_all_up_weight")]
    assert set(p["cannot_link"]) == {"CL1", "CL2", "CL7"}


def test_ablation_reproduces_over_merging(cache):
    res = _run("final", cache, disabled_rules=ALL_CL)
    assert _merged(res) == [
        ["ers:battery_pack_mass", "mrs:airframe_mass", "prs:propulsion_unit_mass", "sys:payload_mass"],
        ["fcs:drone_all_up_weight", "fcs:drone_propulsion_unit_total_maximum_static_thrust",
         "fcs:drone_thrust_to_weight_ratio", "sys:drone_take_off_mass"],
        ["prs:propeller_rotational_speed", "tst:propeller_revolutions"],
    ]


def test_write(cache, tmp_path):
    assert write_alignment(_run("final", cache), tmp_path).name == "05_alignment.json"


def test_missing_embedding_is_an_error():
    reading = read_graph(FIXTURES / "final")
    with pytest.raises(MissingEmbedding):
        align(reading, analyse_units(reading), EmbeddingCache(None, "none"), AlignmentConfig())


# ---------------------------------------------------------------- rules on small inputs


def _fake(texts):
    """Same vector for every text: only the constraints separate occurrences."""
    return [np.ones(4, dtype=np.float32) for _ in texts]


def _align(records, **cfg):
    reading = build_graph_reading(records)
    return align(reading, analyse_units(reading), EmbeddingCache(None, "fake", _fake), AlignmentConfig(**cfg))


SD = [
    ent("sd.txt", "cart", "SYSTEM", "definition=cart ; parts_complete=yes ; evidence=e"),
    ent("sd.txt", "wheel", "SYSTEM", "definition=wheel ; parts_complete=unknown ; evidence=e"),
    rel("sd.txt", "cart", "wheel", "CONTAINS", "multiplicity=4 ; identical=yes ; evidence=e"),
]


def _with_owner(file, system, name, stated="yes", **kw):
    return [
        ent(file, system, "SYSTEM", "definition=x ; parts_complete=unknown ; evidence=e"),
        obs(name, file=file, **kw),
        rel(file, system, name, "HAS_OBSERVABLE", f"stated={stated} ; evidence=e"),
    ]


def test_identical_embeddings_merge_only_compatible_occurrences():
    res = _align(SD + _with_owner("a.txt", "cart", "cart_mass") + _with_owner("b.txt", "cart", "vehicle_mass")
                 + _with_owner("c.txt", "wheel", "wheel_mass") + _with_owner("d.txt", "cart", "cart_max_mass",
                                                                           statistic="max"))
    assert _merged(res) == [["a:cart_mass", "b:vehicle_mass"]]
    pairs = {(p["a"], p["b"]): p["cannot_link"] for p in res.pairs}
    assert pairs[("a:cart_mass", "c:wheel_mass")] == ["CL4"]
    assert pairs[("a:cart_mass", "d:cart_max_mass")] == ["CL5"]


def test_owner_rules_and_confidence():
    total = dict(aggregation="total", over="wheel")
    res = _align(SD + [
        # rule 2: total over wheel -> the cart
        ent("a.txt", "wheel", "SYSTEM", "definition=x ; parts_complete=unknown ; evidence=e"),
        obs("all_wheels_mass", file="a.txt", **total),
        # rule 4: no owner in the text -> root
        obs("vehicle_mass", file="b.txt"),
    ] + _with_owner("c.txt", "cart", "cart_mass", stated="no"))
    owners = {k: v["owner_source"] for k, v in res.owners.items()}
    assert owners == {"a:all_wheels_mass": "aggregation", "b:vehicle_mass": "root", "c:cart_mass": "inferred"}
    # CL6 keeps the total apart; the root default and the inferred owner merge with low confidence.
    (group,) = [g for g in res.observables if len(g["members"]) > 1]
    assert group["members"] == ["b:vehicle_mass", "c:cart_mass"] and group["confidence"] == "low"


def test_structure_maps_a_differently_named_system():
    res = _align(SD + [
        ent("a.txt", "vehicle", "SYSTEM", "definition=x ; parts_complete=unknown ; evidence=e"),
        ent("a.txt", "wheel", "SYSTEM", "definition=x ; parts_complete=unknown ; evidence=e"),
        rel("a.txt", "vehicle", "wheel", "CONTAINS", "multiplicity=none ; identical=unknown ; evidence=e"),
    ], system_descriptions=["sd.txt"])
    # Without the setting, a.txt (part-of relations, no requirements) would count as a
    # system description too, and "vehicle" would become an anchor of its own.
    assert res.systems.mapping["a:vehicle"]["entity"] == "E:cart"
    assert res.systems.mapping["a:vehicle"]["rule"] == "structure"


def test_unmappable_system_is_reported():
    res = _align(SD + [ent("a.txt", "trailer", "SYSTEM", "definition=x ; parts_complete=unknown ; evidence=e")])
    assert res.systems.mapping["a:trailer"] == {"entity": "E:trailer", "rule": "unmapped", "evidence": []}
    # The fake embeddings make all anchors equally similar, so similarity cannot decide either.
    assert res.issues == ["system trailer (a:trailer) maps to no anchor: no name match, "
                          "no structural evidence, no similar anchor"]


def test_symbols_of_one_formula_never_merge():
    res = _align(SD + _with_owner("a.txt", "cart", "front_mass") + [
        obs("rear_mass", file="a.txt"),
        rel("a.txt", "cart", "rear_mass", "HAS_OBSERVABLE", "stated=yes ; evidence=e"),
        relation("A_R1", "f = 2 * r", "f:front_mass, r:rear_mass"),
    ])
    assert _merged(res) == []
    assert res.pairs[0]["cannot_link"] == ["CL7"]


def test_enumerations_with_different_values_stay_apart():
    def enum(name, type_, values):
        return [obs(name, kind="enumeration", unit="none", enum_type=type_),
                ent("a.txt", type_, "ENUMTYPE", f"values={values} ; evidence=e")]

    res = _align(SD + enum("test", "test_type", "ENDURANCE") + enum("throttle", "throttle_type", "FULL")
                 + [req("R-1", "a = 1", when="test = ENDURANCE AND throttle = FULL")])
    assert _merged(res) == []


# ---------------------------------------------------------------- embedding-text ablation


@pytest.mark.parametrize("mode", ["term", "signature", "signature+definition", "definition"])
def test_every_embedding_text_gives_the_gold_groups_with_constraints(cache, mode):
    res = _run("final", cache, embedding_text=mode)
    assert _merged(res) == [["fcs:drone_all_up_weight", "sys:drone_take_off_mass"]]


@pytest.mark.parametrize("mode", ["term", "signature", "signature+definition", "definition"])
def test_without_constraints_every_embedding_text_over_merges(cache, mode):
    res = _run("final", cache, embedding_text=mode, disabled_rules=ALL_CL)
    merged = _merged(res)
    assert ["fcs:drone_all_up_weight", "sys:drone_take_off_mass"] not in merged  # never exactly the gold
    assert sum(len(g) for g in merged) > 2


def test_term_alone_cannot_tell_component_masses_apart(cache):
    # Three occurrences have the term "mass": only the owner separates them.
    res = _run("final", cache, embedding_text="term", disabled_rules=ALL_CL, distance_threshold=10.0)
    d = {(p["a"], p["b"]): p["distance"] for p in res.pairs}
    assert d[("ers:battery_pack_mass", "prs:propulsion_unit_mass")] == 0.0


def test_signature_separates_best(cache):
    """The gold pair is closer than every wrong pair only with the signature text."""
    def margin(mode):
        res = _run("final", cache, embedding_text=mode, disabled_rules=ALL_CL, distance_threshold=10.0)
        gold = {"fcs:drone_all_up_weight", "sys:drone_take_off_mass"}
        g = [p["distance"] for p in res.pairs if {p["a"], p["b"]} == gold][0]
        return min(p["distance"] for p in res.pairs if {p["a"], p["b"]} != gold) - g

    margins = {m: margin(m) for m in ("term", "signature", "signature+definition", "definition")}
    assert margins["signature"] > 0
    assert all(margins["signature"] > v for m, v in margins.items() if m != "signature")


def test_unknown_embedding_text_is_rejected(cache):
    with pytest.raises(ValueError, match="embedding_text"):
        _run("final", cache, embedding_text="description")
