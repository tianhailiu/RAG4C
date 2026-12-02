"""Stage 05 (new): checks of the relations that GraphRAG proposes."""

from pathlib import Path

import pytest
from test_align import Fake

from rag4c.pipeline.stages.align import align_systems
from rag4c.pipeline.stages.dimensions import analyse
from rag4c.pipeline.stages.reading import Load, Observable, Part, Reading, Relation, System, read
from rag4c.pipeline.stages.relation_checks import check_relations
from rag4c.pipeline.utils.expr_parser import parse_formula

FIXTURES = Path(__file__).parent / "fixtures" / "new"

# cart: 1 frame, 4 wheels (each 5 bolts), an unknown number of hooks; the frame carries a box
SYSTEMS = ["cart", "frame", "wheel", "bolt", "hook", "box", "tower"]
PARTS = [("cart", "frame", 1), ("cart", "wheel", 4), ("wheel", "bolt", 5), ("cart", "hook", None)]
OBS = {  # name: (owner, unit)
    "m_x": (None, "kg"), "F_x": (None, "N"),
    "m_cart": ("cart", "kg"), "m_loaded": ("cart", "kg"), "m_frame": ("frame", "kg"), "m_wheel": ("wheel", "kg"),
    "m_bolt": ("bolt", "kg"), "m_hook": ("hook", "kg"), "m_box": ("box", "kg"), "m_tower": ("tower", "kg"),
    "T_cart": ("cart", "K"), "T_frame": ("frame", "K"), "F_total": ("cart", "N"), "F_wheel": ("wheel", "N"),
    "F_bolt": ("bolt", "N"), "P": ("cart", "W"), "v": ("cart", "m/s"), "F": ("cart", "N"), "s": ("cart", "m"),
    "t": ("cart", "s"), "v_wheel": ("wheel", "m/s"), "x": (None, "m")}


def check(expression, origin="implicit", verbatim=True):
    e = parse_formula(expression)
    r = Reading(systems=[System(n, n, None, []) for n in SYSTEMS], parts=[Part(*p) for p in PARTS],
                loads=[Load("frame", "box")],
                observables=[Observable(n, n, None, u, [o] if o else []) for n, (o, u) in OBS.items()],
                relations=[Relation("R", "a", e, origin, {n: n for n in OBS}, "quote", "a.txt", verbatim)])
    c = check_relations(r, analyse(r), align_systems(r, Fake()))
    return c.accepted[0] if c.accepted else c.rejected["R"], c


@pytest.mark.parametrize("expression,form", [
    ("m_cart >= m_frame + 4 * m_wheel", "sum"),
    ("m_cart = m_frame + m_wheel * 4 + m_hook", "sum"),  # number of hooks unknown
    ("m_cart = m_frame + m_wheel * 4 + 3 * m_hook", "sum"),
    ("m_cart >= m_frame + m_tower", "sum"),  # unrelated system
    ("m_cart >= m_frame + 2 * m_box", "sum"),
    ("m_tower <= m_cart + m_box", "sum"),
    ("m_tower = 2 * m_cart", "total"),
    ("m_loaded = 2 * m_cart", "total"),  # factor within one system
    ("T_cart >= T_frame", "sum"),  # no quantity is rejected for its kind
    ("m_cart >= m_frame + m_hook", "sum"),  # at least one
    ("m_cart >= m_frame + 20 * m_bolt", "sum"),  # 4 wheels with 5 bolts each
    ("m_cart >= 4 * 5 * m_bolt", "sum"),
    ("m_loaded = m_cart + m_box", "sum"),
    ("m_loaded >= m_frame + m_box", "sum"),
    ("m_frame + 4 * m_wheel <= m_cart", "sum"),
    ("m_loaded = m_cart + m_x", "sum"),  # system of m_x unknown: not checked
    ("m_x >= m_frame + 3 * m_wheel", "sum"),
    ("F_total = 7 * F_x", "total"),
    ("F_total = 4 * F_wheel", "total"),
    ("4 * 5 * F_bolt = F_total", "total"),
    ("F_total = 20 * F_bolt", "total"),
    ("P = F * v", "law"),
    ("P = F * v_wheel", "law"),  # observables of different systems
    ("x = v_wheel * t", "law"),  # system of x unknown
    ("v = s / t", "law"),
    ("P = 2 * F * v", "law"),
    ("F = m_cart * 9.81[m/s^2]", "law"),
    ("s = 0.5 * v * t", "law")])
def test_accepted_forms(expression, form):
    got, c = check(expression)
    assert (None if isinstance(got, str) else got.form) == form


@pytest.mark.parametrize("expression,reason", [
    ("m_cart = m_frame + 3 * m_wheel", "factor 3, but cart contains 4 of wheel"),
    ("m_cart >= m_frame + 4 * m_bolt", "factor 4, but cart contains 20 of bolt"),
    ("F_total = 6 * F_wheel", "factor 6"),
    ("m_cart >= m_x + 3 * m_wheel", "factor 3"),  # the known summand is still checked
    ("m_cart >= 4 * m_wheel + 20 * m_bolt", "m_bolt is already contained in m_wheel"),
    ("m_cart <= m_frame + 4 * m_wheel", "not <= the sum"),
    ("m_loaded = m_cart", "for the alignment"),
    ("m_cart = m_cart + m_box", "both sides"),
    ("m_cart + m_box = m_frame + m_wheel", "no single observable"),
    ("m_cart = F_wheel", "has dimension"),
    ("s = v * t + s * 2 + x", "neither a sum"),
    ("m_cart = m_box - m_frame", "factor -1"),
    ("P = 2 * F * v + P", "neither a sum")])
def test_rejected_with_reason(expression, reason):
    got, c = check(expression)
    assert isinstance(got, str) and reason in got
    assert c.issues == [f"R: rejected: {got}"]


def test_equality_that_leaves_out_a_part_is_weakened():
    got, c = check("m_cart = m_frame + 4 * m_wheel")
    assert str(got.expression) == "m_cart >= m_frame + 4 * m_wheel"
    assert c.issues == ["R: = weakened to >=: hook left out"]
    got, c = check("m_frame + 20 * m_bolt = m_cart")
    assert str(got.expression) == "m_cart >= m_frame + 20 * m_bolt"
    assert str(check("m_loaded = m_cart + m_box")[0].expression) == "m_loaded = m_cart + m_box"


def test_stated_relations():
    got, c = check("m_cart = m_frame + 3 * m_wheel", "stated")
    assert got.form == "stated" and "stated in the text, but" in c.issues[0]
    assert check("P = 2 * F * v + P", "stated")[1].issues == []
    # not a quote from the text, or wrong dimensions: no exception
    assert isinstance(check("m_cart = m_frame + 3 * m_wheel", "stated", verbatim=False)[0], str)
    assert isinstance(check("m_cart = F_wheel", "stated")[0], str)


def test_drone():
    r = read(FIXTURES / "drone")
    c = check_relations(r, analyse(r), align_systems(r, Fake()))
    assert c.rejected == {} and c.issues == []
    assert sorted(x.form for x in c.accepted) == ["law", "law", "sum", "sum", "sum", "total"]


def test_checks_can_be_switched_off():
    r = Reading(systems=[System(n, n, None, []) for n in SYSTEMS], parts=[Part(*p) for p in PARTS],
                observables=[Observable(n, n, None, u, [o] if o else []) for n, (o, u) in OBS.items()],
                relations=[Relation("R", "a", parse_formula("m_cart = m_frame + 3 * m_wheel"), "implicit",
                                    {n: n for n in OBS}, "q", "a.txt", True)])
    assert check_relations(r, analyse(r), align_systems(r, Fake()), check=False).accepted[0].form == "unchecked"
