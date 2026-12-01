"""Stage 05 (new): alignment of systems, with hand-made embeddings."""

from pathlib import Path

import numpy as np
from rag4c.pipeline.stages.align import align_systems, cluster
from rag4c.pipeline.stages.reading import Load, Part, Reading, System, read

FIXTURES = Path(__file__).parent / "fixtures" / "new"


class Fake:
    """Texts in one group are at distance 0.1, all others orthogonal."""

    def __init__(self, *groups):
        self.groups = groups

    def embed(self, texts):
        n = len(texts)
        out = np.zeros((n, n + len(self.groups)))
        for i, t in enumerate(texts):
            g = next((k for k, words in enumerate(self.groups) if any(t.startswith(w) for w in words)), None)
            if g is None:
                out[i, i] = 1
            else:
                out[i, n + g], out[i, i] = np.sqrt(0.9), np.sqrt(0.1)
        return out


def reading(*names, parts=(), loads=()):
    """Names are ``unit:name``."""
    return Reading(systems=[System(n, n.split(":")[1], None, []) for n in names],
                   parts=[Part(*p) for p in parts], loads=[Load(*x) for x in loads])


def groups(systems):
    return sorted(sorted(e.members) for e in systems.entities)


def test_cluster_is_average_linkage_with_a_veto():
    d = np.array([[0, .1, .5], [.1, 0, .5], [.5, .5, 0]])
    yes = lambda a, b: True  # noqa: E731
    assert cluster(d, 0.3, yes) == [[0, 1], [2]]
    assert cluster(d, 0.5, yes) == [[0, 1, 2]]
    assert cluster(d, 0.5, lambda a, b: not {0, 1} <= {*a, *b}) == [[0, 2], [1]]
    assert cluster(np.zeros((0, 0)), 0.5, yes) == []


def test_same_name_is_certain_and_similar_meaning_uncertain():
    s = align_systems(reading("a:pump", "b:pump", "c:delivery_unit"), Fake(("pump", "delivery")))
    assert groups(s) == [["a:pump", "b:pump", "c:delivery_unit"]]
    assert s.entities[0].id == "pump" and s.entities[0].uncertain
    s = align_systems(reading("a:pump", "b:pump", "c:tank"), Fake())
    assert groups(s) == [["a:pump", "b:pump"], ["c:tank"]]
    assert not any(e.uncertain for e in s.entities)


def test_separate_parts_stay_apart_also_through_other_units():
    r = reading("a:car", "a:front_axle", "a:rear_axle", "b:front_axle", "c:rear_axle",
                parts=[("a:car", "a:front_axle", 1), ("a:car", "a:rear_axle", 1)])
    s = align_systems(r, Fake(("front", "rear")))
    assert groups(s) == [["a:car"], ["a:front_axle", "b:front_axle"], ["a:rear_axle", "c:rear_axle"]]
    assert {p["why"] for p in s.near if {p["a"], p["b"]} == {"a:front_axle", "a:rear_axle"}} == {
        "separate parts of one whole"}


def test_whole_and_part_stay_apart_over_several_levels():
    r = reading("a:rack", "a:server", "b:server", "b:board",
                parts=[("a:rack", "a:server", 10), ("b:server", "b:board", 2)])
    s = align_systems(r, Fake(("rack", "board")))
    assert groups(s) == [["a:rack"], ["a:server", "b:server"], ["b:board"]]
    assert s.within("rack") == {"server", "board"}


def test_carried_item_is_not_the_carrier_nor_its_whole():
    r = reading("a:ship", "a:hold", "a:cargo", parts=[("a:ship", "a:hold", 1)], loads=[("a:hold", "a:cargo")])
    assert len(align_systems(r, Fake(("ship", "hold", "cargo"))).entities) == 3


def test_same_name_against_the_structure_is_reported():
    r = reading("a:unit", "a:module", "b:module", "b:unit",
                parts=[("a:unit", "a:module", 1), ("b:module", "b:unit", 1)])
    s = align_systems(r, Fake())
    assert len(s.entities) == 3 and len(s.issues) == 1 and "same name" in s.issues[0]


def test_multiplicities_are_combined():
    r = reading("a:car", "a:wheel", "b:car", "b:wheel", "c:car", "c:wheel",
                parts=[("a:car", "a:wheel", None), ("b:car", "b:wheel", 4), ("c:car", "c:wheel", 6)])
    s = align_systems(r, Fake())
    assert s.parts == {("car", "wheel"): 4}
    assert s.issues == ["car contains 4 or 6 of wheel; the first number counts"]


def test_drone():
    r = read(FIXTURES / "drone")
    s = align_systems(r, Fake())
    names = {"drone", "airframe", "payload_bay", "battery_pack", "propulsion_unit", "motor", "propeller",
             "speed_controller", "payload"}
    assert {e.id for e in s.entities} == names and len(s.of) == len(r.systems)
    assert s.parts[("drone", "propulsion_unit")] == 4
    assert ("payload_bay", "payload") in s.loads


def test_nothing_to_align():
    assert align_systems(Reading(), Fake()).entities == []
