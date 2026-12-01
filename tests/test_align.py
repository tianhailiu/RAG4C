"""Stage 05 (new): alignment of systems, with hand-made embeddings."""

from pathlib import Path

import numpy as np
from rag4c.pipeline.stages.align import align_observables, align_systems, cluster
from rag4c.pipeline.stages.dimensions import analyse
from rag4c.pipeline.stages.reading import Load, Observable, Part, Reading, Requirement, System, read
from rag4c.pipeline.utils.expr_parser import names, parse_formula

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


def test_a_cycle_in_the_parts_is_ignored_and_reported():
    r = reading("a:x", "a:y", parts=[("a:x", "a:y", 2), ("a:y", "a:x", 1)])
    s = align_systems(r, Fake())
    assert s.parts == {("x", "y"): 2} and s.count("x", "y") == 2
    assert s.issues == ["y contains x and is contained in it; ignored"]


def test_count_over_levels():
    r = reading("a:rack", "a:server", "a:dimm", "a:fan", parts=[
        ("a:rack", "a:server", 10), ("a:server", "a:dimm", 8), ("a:server", "a:fan", None)])
    s = align_systems(r, Fake())
    assert (s.count("rack", "dimm"), s.count("rack", "fan"), s.count("server", "dimm")) == (80, None, 8)


# ---------------------------------------------------------------- observables

def observables(specs, accepted=(), then=None, fake=Fake(("a_", "b_")), threshold=0.35):
    """specs: ``unit:name`` -> (system, SI unit)."""
    systems = sorted({o for o, _ in specs.values() if o})
    r = Reading(systems=[System(o, o.split(":")[1], None, []) for o in systems],
                observables=[Observable(n, n.split(":")[1], None, u, [o] if o else [])
                             for n, (o, u) in specs.items()])
    for k, t in enumerate([then] if isinstance(then, str) else then or ()):
        e = parse_formula(t)
        r.requirements.append(Requirement(f"AB-{k}", "u", None, None, e, {
            n.split(":")[1]: n for n in specs if n.split(":")[1] in names(e)}, None, "a.txt"))
    # The hand-made embeddings look at the start of the text: name with blanks.
    obs = align_observables(r, analyse(r), align_systems(r, Fake()), accepted, fake, threshold)
    return sorted(sorted(v.members) for v in obs.variables), obs


SPEED = {"u:a speed": ("u:pump", "m/s"), "u:b speed": ("u:pump", "m/s")}
SIMILAR = Fake(("a speed", "b speed", "a mass"))


def test_similar_observables_of_one_system_are_joined_and_uncertain():
    groups_, obs = observables(SPEED, fake=SIMILAR)
    assert groups_ == [["u:a speed", "u:b speed"]]
    assert obs.variables[0].uncertain and obs.variables[0].id == "pump__a_speed"


def test_same_name_is_certain():
    groups_, obs = observables({"u:speed": ("u:pump", "m/s"), "w:speed": ("w:pump", "m/s")}, fake=Fake())
    assert groups_ == [["u:speed", "w:speed"]] and not obs.variables[0].uncertain


def test_never_joined():
    other_dimension = {**SPEED, "u:b speed": ("u:pump", "kg")}
    assert len(observables(other_dimension, fake=SIMILAR)[0]) == 2
    groups_, obs = observables(SPEED, accepted=[{"x": "u:a speed", "y": "u:b speed"}], fake=SIMILAR)
    assert len(groups_) == 2 and obs.near[0]["why"] == "in one relation or statement"


def test_observables_of_different_systems_are_compared():
    for other in ("u:tank", None):  # an unrelated or an unknown system
        groups_, obs = observables({**SPEED, "u:b speed": (other, "m/s")}, fake=SIMILAR)
        assert len(groups_) == 1 and obs.variables[0].uncertain
    # the same name in different systems is not enough
    assert len(observables({"u:mass": ("u:pump", "kg"), "w:mass": ("w:tank", "kg")}, fake=Fake())[0]) == 2
    # whole and part, and two parts of one whole, are different systems
    for parts in ([("u:pump", "u:tank", 1)], [("u:plant", "u:pump", 1), ("u:plant", "u:tank", 1)]):
        r = reading("u:pump", "u:tank", "u:plant", parts=parts)
        r.observables = [Observable("u:a speed", "a speed", None, "m/s", ["u:pump"]),
                         Observable("u:b speed", "b speed", None, "m/s", ["u:tank"])]
        assert len(align_observables(r, analyse(r), align_systems(r, Fake()), [], SIMILAR).variables) == 2


def test_names_of_one_statement_are_different():
    specs = {"u:a_speed": ("u:pump", "m/s"), "u:b_speed": ("u:pump", "m/s")}
    fake = Fake(("a speed", "b speed"))
    assert len(observables(specs, fake=fake)[0]) == 1
    assert len(observables(specs, then="a_speed < b_speed", fake=fake)[0]) == 2
    assert len(observables(specs, then="a_speed < 2[m/s] AND b_speed < 3[m/s]", fake=fake)[0]) == 2
    assert len(observables(specs, then="a_speed < 2[m/s]", fake=fake)[0]) == 1


def test_turns_and_angles_are_different():
    specs = {"u:a_speed": ("u:pump", "1/s"), "u:b_speed": ("u:pump", "rad/s")}
    fake = Fake(("a speed", "b speed"))
    assert len(observables(specs, then=["a_speed < 2[rpm]", "b_speed < 3[Hz]"], fake=fake)[0]) == 1
    assert len(observables(specs, then=["a_speed < 2[rpm]", "b_speed < 3[rad/s]"], fake=fake)[0]) == 2


def test_drone_observables_stay_as_extracted():
    from rag4c.pipeline.stages.relation_checks import check_relations

    r = read(FIXTURES / "drone")
    d = analyse(r)
    s = align_systems(r, Fake())
    accepted = [c.relation.bindings for c in check_relations(r, d, s).accepted]
    obs = align_observables(r, d, s, accepted, Fake())
    assert len(obs.variables) == len(r.observables)
    assert obs.of["merged:rotational_speed"] == "propeller__rotational_speed"


def test_nothing_to_align():
    assert align_systems(Reading(), Fake()).entities == []
    assert observables({})[0] == []
