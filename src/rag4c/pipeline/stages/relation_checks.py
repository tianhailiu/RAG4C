"""Stage 05: check the relations that GraphRAG proposes.

The dimension check is done before (stage 04). Here the form of a relation
decides what must hold:

- **sum** ``whole = a + 3 * b``: an additive quantity; every summand belongs to
  a part of the whole (its coefficient is the number of such parts in the part
  tree), to an item carried by it, or to the whole itself (both coefficient 1);
  no summand is contained in another one. What has no known system is not checked;
- **total** ``total = 4 * item``: any quantity; the coefficient is the number of
  the items in the part tree;
- a sum with ``=`` that leaves out a listed part is weakened to ``>=``;
- **law** ``z = x * y`` or ``z = x / y``, also with constants: only the dimensions. Its observables may
  belong to different systems (the force of a wheel and the speed of the cart).

The checks are necessary, not sufficient: they reject relations that cannot
hold, and do not prove the others. A relation that the text states (with a
verbatim quote) is kept even if it has none of these forms.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from itertools import combinations
from typing import Callable, Dict, List, Optional, Set, Tuple

from ..utils.expr_parser import Arith, Compare, Expr, Name, Neg, Num, names, walk
from .align import Systems
from .dimensions import Dimensions, parse_unit
from .reading import Reading, Relation

# Quantities of a whole that are the sum over its parts.
ADDITIVE = {parse_unit(u).dimension: n for u, n in
            (("kg", "mass"), ("m^3", "volume"), ("C", "electric charge"), ("J", "energy"))}
DURATION = parse_unit("s").dimension


@dataclass
class Checked:
    relation: Relation
    form: str  # sum | total | law | stated
    expression: Expr  # as proposed, or weakened from = to >=
    # law with a duration: names of (amount, rate, duration), amount = rate * duration
    rate: Optional[Tuple[str, str, str]] = None
    note: Optional[str] = None


@dataclass
class RelationChecks:
    accepted: List[Checked] = field(default_factory=list)
    rejected: Dict[str, str] = field(default_factory=dict)  # relation id -> reason
    issues: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {"accepted": [{"id": c.relation.id, "form": c.form, "origin": c.relation.origin, "rate": c.rate,
                              "expression": str(c.expression), "note": c.note} for c in self.accepted],
                "rejected": self.rejected, "issues": self.issues}


class Rejected(ValueError):
    pass


# ---------------------------------------------------------------- forms

def linear(e: Expr) -> Optional[Dict[str, Fraction]]:
    """Coefficients of a sum of names with plain numbers as factors; None for any other term."""
    if isinstance(e, Name):
        return {e.id: Fraction(1)}
    if isinstance(e, Neg):
        x = linear(e.operand)
        return x and {n: -k for n, k in x.items()}
    if isinstance(e, Arith) and e.op in "+-":
        a, b = linear(e.left), linear(e.right)
        if a is None or b is None:
            return None
        for n, k in b.items():
            a[n] = a.get(n, Fraction(0)) + (k if e.op == "+" else -k)
        return a
    if isinstance(e, Arith) and e.op == "*":
        for number, term in ((e.left, e.right), (e.right, e.left)):
            k, x = _number(number), linear(term)
            if k is not None and x is not None:
                return {n: k * c for n, c in x.items()}
    return None


def _number(e: Expr) -> Optional[Fraction]:
    if isinstance(e, Num) and e.unit is None:
        return Fraction(e.value)
    if isinstance(e, Arith) and e.op == "*":
        a, b = _number(e.left), _number(e.right)
        return None if a is None or b is None else a * b
    return None


def monomial(e: Expr) -> Optional[Dict[str, int]]:
    """Exponents of the names in a product or quotient; None for any other term."""
    if isinstance(e, Name):
        return {e.id: 1}
    if isinstance(e, Num):
        return {}
    if isinstance(e, Arith) and e.op in "*/":
        a, b = monomial(e.left), monomial(e.right)
        if a is None or b is None:
            return None
        for n, k in b.items():
            a[n] = a.get(n, 0) + (k if e.op == "*" else -k)
        return a
    return None


def _rate(powers: Dict[str, int], dim: Callable[[str], object]) -> Optional[Tuple[str, str, str]]:
    """(amount, rate, duration) if the law says amount = rate * duration."""
    if sorted(powers.values()) not in ([-1, -1, 1], [-1, 1, 1]):
        return None
    sign = 1 if sum(powers.values()) < 0 else -1  # the amount is alone on its side
    amount = next(n for n, k in powers.items() if k == sign)
    factors = [n for n in powers if n != amount]
    durations = [n for n in factors if dim(n) == DURATION]
    if len(durations) != 1:
        return None
    return amount, next(n for n in factors if n != durations[0]), durations[0]


# ---------------------------------------------------------------- checks

class _Checker:
    def __init__(self, r: Reading, d: Dimensions, s: Systems):
        self.d, self.s = d, s
        self.owners: Dict[str, Set[str]] = {o.id: {s.of[x] for x in o.owners} for o in r.observables}

    def owner(self, rel: Relation, name: str) -> Set[str]:
        """The systems of an observable; empty if unknown."""
        return self.owners[rel.bindings[name]]

    def dim(self, rel: Relation, name: str):
        return self.d.of.get(rel.bindings[name])

    def check(self, rel: Relation) -> Checked:
        e = rel.expression
        if rel.id in self.d.rejected:
            raise Rejected(self.d.rejected[rel.id])
        if not isinstance(e, Compare):
            raise Rejected("no equation or inequality")
        a, b = linear(e.left), linear(e.right)
        if a is not None and b is not None:
            return self.sum_or_total(rel, e.op, a, b)
        x, y = monomial(e.left), monomial(e.right)
        if x is not None and y is not None and e.op == "=":
            return self.law(rel, x, y)
        raise Rejected("neither a sum over parts, a total nor a law")

    def sum_or_total(self, rel: Relation, op: str, a: Dict[str, Fraction], b: Dict[str, Fraction]) -> Checked:
        if len(b) == 1 and list(b.values()) == [1] and not (len(a) == 1 and list(a.values()) == [1]):
            a, b, op = b, a, {"<=": ">=", ">=": "<=", "<": ">", ">": "<"}.get(op, op)
        if len(a) != 1 or list(a.values()) != [1]:
            raise Rejected("no single observable on one side")
        whole = next(iter(a))
        if whole in b:
            raise Rejected(f"{whole} occurs on both sides")
        if op not in ("=", ">="):
            raise Rejected(f"a whole is not {op} the sum of its parts")
        total = len(b) == 1 and op == "=" and next(iter(b.values())) != 1
        if not total and self.dim(rel, whole) not in ADDITIVE:
            raise Rejected(f"{whole} is not an additive quantity ({', '.join(ADDITIVE.values())})")
        if len(b) == 1 and not total and self.owner(rel, whole) & self.owner(rel, next(iter(b))):
            raise Rejected("equates two observables of one system; that is for the alignment")
        for name, k in b.items():
            self.summand(rel, whole, name, k, op)
        for m, n in combinations(b, 2):
            for x, y in ((m, n), (n, m)):
                if any(p in self.s.within(w) for w in self.owner(rel, x) for p in self.owner(rel, y)):
                    raise Rejected(f"{y} is already contained in {x}")
        expr: Expr = rel.expression
        if expr.left != Name(whole):
            expr = Compare(op, expr.right, expr.left)
        note = None
        if op == "=" and not total:
            owners = set().union(*(self.owner(rel, n) for n in b))
            left_out = sorted({p for w in self.owner(rel, whole) for p in self.left_out(w, owners)})
            if left_out:
                expr = Compare(">=", expr.left, expr.right)
                note = f"= weakened to >=: {', '.join(left_out)} left out"
        return Checked(rel, "total" if total else "sum", expr, note=note)

    def left_out(self, w: str, owners: Set[str]) -> List[str]:
        """Parts of ``w`` that no summand covers, itself or by its parts."""
        if w in owners:
            return []
        out: List[str] = []
        for (whole, p) in self.s.parts:
            if whole == w and p not in owners:
                below = self.left_out(p, owners) if self.s.within(p) & owners else [p]
                out += below
        return out

    def summand(self, rel: Relation, whole: str, name: str, k: Fraction, op: str) -> None:
        reasons = []
        if not self.owner(rel, whole) or not self.owner(rel, name):
            return  # nothing to compare the factor with
        for w in self.owner(rel, whole):
            inside = self.s.within(w)
            for p in self.owner(rel, name):
                if p in inside:
                    n = self.s.count(w, p)
                    if n == k or (n is None and k == 1 and op == ">="):
                        return
                    reasons.append(f"{name} has the factor {k}, but {w} contains {n or 'an unknown number'} of {p}")
                elif p == w or any(i == p and (c == w or c in inside) for c, i in self.s.loads):
                    if k == 1:
                        return
                    reasons.append(f"{name} has the factor {k}, but {p} is counted once")
                else:
                    reasons.append(f"{p} is neither a part of {w} nor carried by it")
        raise Rejected(reasons[0])

    def law(self, rel: Relation, x: Dict[str, int], y: Dict[str, int]) -> Checked:
        powers = dict(x)
        for n, k in y.items():
            powers[n] = powers.get(n, 0) - k
        powers = {n: k for n, k in powers.items() if k}
        if len(powers) < 2:
            raise Rejected("a law relates at least two observables")
        # A constant factor (E = 0.5 * P * t) is no mean of a rate.
        constant = any(isinstance(n, Num) for n in walk(rel.expression))
        return Checked(rel, "law", rel.expression, None if constant else _rate(powers, lambda n: self.dim(rel, n)))


def check_relations(r: Reading, d: Dimensions, s: Systems) -> RelationChecks:
    out = RelationChecks()
    c = _Checker(r, d, s)
    for rel in r.relations:
        stated = rel.origin == "stated" and rel.verbatim
        try:
            if rel.expression is None:
                raise Rejected("no readable expression")
            missing = sorted(names(rel.expression) - set(rel.bindings))
            if missing:
                raise Rejected(f"{', '.join(missing)} has no OBSERVABLE record")
            try:
                checked = c.check(rel)
                out.accepted.append(checked)
                if checked.note:
                    out.issues.append(f"{rel.id}: {checked.note}")
            except Rejected as err:
                if not stated or rel.id in d.rejected:
                    raise
                out.accepted.append(Checked(rel, "stated", rel.expression))
                if "neither a sum" not in str(err):
                    out.issues.append(f"{rel.id}: stated in the text, but {err}")
        except Rejected as err:
            out.rejected[rel.id] = str(err)
            out.issues.append(f"{rel.id}: rejected: {err}")
    return out
