"""Stage 04: dimensions of observables and formulas, exact conversion to SI.

The dimension of an observable comes from the SI unit the LLM gave it. A unit
written next to it in a statement (``lid_volume <= 90[L]``) must have the same
dimension; if not, the written unit counts, because it is from the text, and the
mismatch is reported. The dimension of an observable without any unit is inferred
from the formulas that use it (``amount = rate * duration``). A statement whose formula is not dimensionally consistent
is rejected: it is reported and not checked by the solver.

Conversion is exact (fractions): ``si = factor * value + offset``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from typing import Callable, Dict, Iterator, List, Optional, Tuple

from ..utils.expr_parser import Arith, Compare, Expr, Logic, Name, Neg, Not, Num, walk
from .reading import Reading

# SI base dimensions: Pint's names and short symbols.
BASE = [("[length]", "L"), ("[mass]", "M"), ("[time]", "T"), ("[current]", "I"),
        ("[temperature]", "Θ"), ("[substance]", "N"), ("[luminosity]", "J")]
Dim = Tuple[Fraction, ...]
ONE: Dim = tuple(Fraction(0) for _ in BASE)

# Spellings that Pint does not know or reads differently: it defines a
# revolution, turn or cycle as 2*pi rad, but ISO 80000-3 counts it as 1
# (9000 rpm = 150 s^-1); fps is foot per second, px a length, mcd a micro-day.
SPELLINGS = {
    "rpm": "1/min", "r/min": "1/min", "rev/min": "1/min", "rps": "1/s", "r/s": "1/s", "rev/s": "1/s",
    "rev": "dimensionless", "revolution": "dimensionless", "revolutions": "dimensionless",
    "turn": "dimensionless", "turns": "dimensionless", "cycle": "dimensionless", "cycles": "dimensionless",
    "%": "percent", "fps": "1/s", "px": "dimensionless", "mcd": "millicandela", "1": "dimensionless",
}
# Same dimension, but one turn is 1 in the first and 2*pi in the second.
_TURNS = re.compile(r"\b(Hz|rpm|rps|r/min|r/s|rev\w*|turns?|cycles?)\b")
_ANGLES = re.compile(r"\b(rad|mrad|deg\w*)\b|°(?![CFR])")
_DIGIT_EXPONENT = re.compile(r"(?<=[A-Za-zµΩ])([23])(?![\d.^])")


class DimensionError(ValueError):
    """A formula that is not dimensionally consistent."""


def multiply(a: Dim, b: Dim, power: int = 1) -> Dim:
    return tuple(x + power * y for x, y in zip(a, b))


def dim_text(d: Optional[Dim]) -> Optional[str]:
    """``M L T^-2`` style; ``1`` for dimensionless."""
    if d is None:
        return None
    parts = [s if e == 1 else f"{s}^{e}" for (_, s), e in zip(BASE, d) if e]
    return " ".join(parts) or "1"


# ---------------------------------------------------------------- units

@dataclass(frozen=True)
class Unit:
    dimension: Dim
    factor: Fraction  # si = factor * value + offset
    offset: Fraction


@lru_cache(maxsize=1)
def _registry():
    import pint

    return pint.UnitRegistry(non_int_type=Fraction)


@lru_cache(maxsize=None)
def parse_unit(text: str) -> Unit:
    """Dimension, exact factor and offset of a unit as written; ``ValueError`` if unknown."""
    expr = SPELLINGS.get(text.strip(), text.strip())
    expr = expr.replace("·", "*").replace("⋅", "*").replace("²", "^2").replace("³", "^3")
    expr = _DIGIT_EXPONENT.sub(r"^\1", expr)  # m2, m/s2, cm3
    try:
        q = _registry().Quantity
        zero, one = q(Fraction(0), expr).to_base_units(), q(Fraction(1), expr).to_base_units()
    except Exception as err:  # Pint raises several exception types
        raise ValueError(f"unit {text!r} is unknown ({type(err).__name__})") from err
    offset = Fraction(zero.magnitude)
    return Unit(tuple(Fraction(one.dimensionality.get(n, 0)) for n, _ in BASE),
                Fraction(one.magnitude) - offset, offset)


# ---------------------------------------------------------------- formulas

def dimension(e: Expr, of: Callable[[str], Optional[Dim]]) -> Optional[Dim]:
    """Dimension of a term (None: the number 0, which fits any); of a boolean formula: ``ONE``.

    ``of`` gives the dimension of a name. Raises :class:`DimensionError`.
    """
    if isinstance(e, Num):
        if e.unit is None:
            return None if Fraction(e.value) == 0 else ONE
        try:
            return parse_unit(e.unit).dimension
        except ValueError as err:
            raise DimensionError(str(err)) from err
    if isinstance(e, Name):
        d = of(e.id)
        if d is None:
            raise DimensionError(f"dimension of {e.id} is unknown")
        return d
    if isinstance(e, Neg):
        return dimension(e.operand, of)
    if isinstance(e, Not):
        return dimension(e.operand, of)
    if isinstance(e, Logic):
        dimension(e.left, of)
        dimension(e.right, of)
        return ONE
    if isinstance(e, Arith) and e.op == "^":
        base = dimension(e.left, of)
        if not isinstance(e.right, Num) or e.right.unit is not None:
            raise DimensionError(f"exponent {e.right} is not a number")
        return base if base is None else tuple(x * Fraction(e.right.value) for x in base)
    left, right = dimension(e.left, of), dimension(e.right, of)
    if isinstance(e, Arith) and e.op in "*/":
        if left is None:
            return None
        return multiply(left, right if right is not None else ONE, 1 if e.op == "*" else -1)
    if left is not None and right is not None and left != right:
        raise DimensionError(f"{e.left} has dimension {dim_text(left)}, but {e.right} has {dim_text(right)}")
    if isinstance(e, Compare):
        return ONE
    return left if left is not None else right


def si_number(value: Fraction) -> Expr:
    """An exact number: a decimal if it terminates, otherwise a quotient."""
    if value < 0:
        return Neg(si_number(-value))
    d, twos, fives = value.denominator, 0, 0
    while d % 2 == 0:
        d, twos = d // 2, twos + 1
    while d % 5 == 0:
        d, fives = d // 5, fives + 1
    if d != 1:
        return Arith("/", Num(str(value.numerator)), Num(str(value.denominator)))
    k = max(twos, fives)
    if k == 0:
        return Num(str(value.numerator))
    digits = str(value.numerator * 10 ** k // value.denominator).rjust(k + 1, "0")
    return Num(f"{digits[:-k]}.{digits[-k:]}")


def to_si(e: Expr, absolute: bool = False) -> Expr:
    """Every number with a unit as an exact number in SI.

    A unit with an offset (°C) is an absolute value only if it is compared
    directly with one observable; inside arithmetic its meaning is unclear.
    """
    if isinstance(e, Num):
        if e.unit is None:
            return e
        u = parse_unit(e.unit)
        if u.offset and not absolute:
            raise DimensionError(f"{e} has a unit with an offset inside arithmetic")
        return si_number(u.factor * Fraction(e.value) + u.offset)
    if isinstance(e, Name):
        return e
    if isinstance(e, Neg):
        # -5[°C]: the sign belongs to the number, not to the converted value.
        if isinstance(e.operand, Num) and e.operand.unit is not None:
            return to_si(Num(str(-Fraction(e.operand.value)), e.operand.unit), absolute)
        return Neg(to_si(e.operand))
    if isinstance(e, Not):
        return Not(to_si(e.operand))
    if isinstance(e, Compare):
        return Compare(e.op, to_si(e.left, isinstance(e.right, Name)), to_si(e.right, isinstance(e.left, Name)))
    return type(e)(e.op, to_si(e.left), to_si(e.right))


# ---------------------------------------------------------------- stage

@dataclass
class Dimensions:
    of: Dict[str, Dim] = field(default_factory=dict)  # observable id -> dimension
    rejected: Dict[str, str] = field(default_factory=dict)  # requirement or relation id -> reason
    angular: Dict[str, str] = field(default_factory=dict)  # observable id -> turns | angles, as written
    issues: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {"dimensions": {k: dim_text(d) for k, d in self.of.items()}, "rejected": self.rejected,
                "issues": self.issues}


def _statements(r: Reading) -> Iterator[Tuple[str, List[Expr], Dict[str, str]]]:
    for q in r.requirements:
        yield q.id, [e for e in (q.condition, q.then) if e is not None], q.bindings
    for x in r.relations:
        yield x.id, [e for e in (x.expression,) if e is not None], x.bindings


def _written(e: Expr) -> Iterator[Tuple[str, str]]:
    """(name, unit) for a name that is compared directly with a number."""
    for c in walk(e):
        if isinstance(c, Compare):
            for a, b in ((c.left, c.right), (c.right, c.left)):
                b = b.operand if isinstance(b, Neg) else b
                if isinstance(a, Name) and isinstance(b, Num) and b.unit is not None:
                    yield a.id, b.unit


Form = Tuple[Dim, Dict[str, Fraction]]  # dimension times powers of observables with unknown dimension


def _form(e: Expr, of: Dict[str, Dim], bindings: Dict[str, str], equations: List[Form]) -> Optional[Form]:
    """The form of a term; what has to be dimensionless is added to ``equations``. None: the number 0."""
    if isinstance(e, Num):
        if e.unit is None:
            return None if Fraction(e.value) == 0 else (ONE, {})
        return parse_unit(e.unit).dimension, {}
    if isinstance(e, Name):
        o = bindings[e.id]
        return (of[o], {}) if o in of else (ONE, {o: Fraction(1)})
    if isinstance(e, (Neg, Not)):
        return _form(e.operand, of, bindings, equations)
    if isinstance(e, Arith) and e.op == "^":
        base = _form(e.left, of, bindings, equations)
        if base is None or not isinstance(e.right, Num):
            return None
        k = Fraction(e.right.value)
        return tuple(x * k for x in base[0]), {o: p * k for o, p in base[1].items()}
    left, right = (_form(x, of, bindings, equations) for x in (e.left, e.right))
    if isinstance(e, Logic):
        return None
    if left is None or right is None:
        return None if isinstance(e, Arith) and e.op in "*/" else (left or right)
    sign = 1 if isinstance(e, Arith) and e.op == "*" else -1
    both = multiply(left[0], right[0], sign), {
        o: left[1].get(o, Fraction(0)) + sign * right[1].get(o, Fraction(0)) for o in {*left[1], *right[1]}}
    if isinstance(e, Arith) and e.op in "*/":
        return both
    equations.append(both)  # sum, difference or comparison: both sides have the same dimension
    return left


def infer(r: Reading, of: Dict[str, Dim]) -> Dict[str, str]:
    """Add the dimensions that follow from the formulas to ``of``; observable -> statement used."""
    out: Dict[str, str] = {}
    size = -1
    while size != len(of):
        size = len(of)
        for sid, exprs, bindings in _statements(r):
            equations: List[Form] = []
            try:
                for e in exprs:
                    _form(e, of, bindings, equations)
            except (ValueError, KeyError):
                continue  # an unknown unit or name is reported with the statement
            for dim, powers in equations:
                unknown = [(o, k) for o, k in powers.items() if k]
                if len(unknown) == 1 and unknown[0][0] not in of:
                    o, k = unknown[0]
                    of[o] = tuple(-x / k for x in dim)
                    out[o] = sid
    return out


def analyse(r: Reading) -> Dimensions:
    out = Dimensions()
    written: Dict[str, List[Tuple[str, str]]] = {}  # observable id -> (statement, unit)
    for sid, exprs, bindings in _statements(r):
        for e in exprs:
            for name, unit in _written(e):
                if name in bindings:
                    written.setdefault(bindings[name], []).append((sid, unit))

    mixed = set()  # observables measured in turns and in angles
    for o in r.observables:
        try:
            given = parse_unit(o.unit).dimension if o.unit else None
        except ValueError as err:
            given = None
            out.issues.append(f"{o.id}: {err}")
        for sid, unit in written.get(o.id, []):
            try:
                d = parse_unit(unit).dimension
            except ValueError:
                continue  # reported with the statement
            if o.id not in out.of:
                out.of[o.id] = d
                if given is not None and given != d:
                    out.issues.append(f"{o.id}: SI unit {o.unit} has dimension {dim_text(given)}, but {sid} uses "
                                      f"{unit} ({dim_text(d)}); the written unit counts")
        if o.id not in out.of and given is not None:
            out.of[o.id] = given
        units = [u for _, u in written.get(o.id, [])]
        kinds = {k for k, pattern in (("turns", _TURNS), ("angles", _ANGLES)) if any(pattern.search(u) for u in units)}
        if len(kinds) == 2:
            mixed.add(o.id)
        elif kinds:
            out.angular[o.id] = kinds.pop()

    inferred = infer(r, out.of)
    for o in r.observables:
        if not o.unit:
            how = (f"; dimension {dim_text(out.of[o.id])}" + (f" from {inferred[o.id]}" if o.id in inferred else "")
                   if o.id in out.of else "")
            out.issues.append(f"{o.id}: no SI unit{how}")

    for sid, exprs, bindings in _statements(r):
        try:
            for e in exprs:
                dimension(e, lambda n: out.of.get(bindings.get(n, "")))
                to_si(e)
            bad = sorted(mixed & set(bindings.values()))
            if bad:
                raise DimensionError(f"{bad[0]} is given in turns and in angles")
        except DimensionError as err:
            out.rejected[sid] = str(err)
            out.issues.append(f"{sid}: not checked: {err}")
    return out


def write_dimensions(d: Dimensions, out_dir: Path) -> Path:
    path = Path(out_dir) / "04_dimensions.json"
    path.write_text(json.dumps(d.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return path
