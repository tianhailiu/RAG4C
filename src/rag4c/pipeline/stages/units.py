"""Stage 04: units, kinds of quantity and dimensions (design note §6.2).

For every occurrence of stage 03 this stage determines

- its **kind of quantity** (mass, force, rotational frequency, count, ...),
  from the ``kind`` text and the unit (``data/quantity_kinds.yaml``);
- its **dimension** over the seven SI base dimensions, from its unit as
  written, from its kind, or by inference from the formulas it appears in;

and it parses every unit text into an exact SI factor and offset
(``si = factor * value + offset``) with Pint, using fractions, so that stage 06
can convert literals exactly.

Dimension inference: every comparison, sum and stated relation is a linear
equation over dimension vectors (``TWR = T/(m*g)`` gives
``dim(TWR) = dim(T) - dim(m) - dim(g)``). Occurrences whose dimension is not
known from a unit or kind are unknowns; the equations are solved by
propagation. An equation whose sides end up with different dimensions is
reported, as is an occurrence whose dimension stays unknown. Nothing is
converted here.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

from ..utils.expr_parser import (
    Arith,
    Compare,
    Expr,
    Logic,
    Name,
    Neg,
    Not,
    Num,
    ParseError,
    parse_formula,
)
from ..utils.text import phrase
from .graph_reading import GraphReading

KINDS_FILE = Path(__file__).resolve().parents[1] / "data" / "quantity_kinds.yaml"

# Base dimensions in SI order, with Pint's names and short symbols.
BASE = [("[length]", "L"), ("[mass]", "M"), ("[time]", "T"), ("[current]", "I"),
        ("[temperature]", "Θ"), ("[substance]", "N"), ("[luminosity]", "J")]
_SI_BASE_UNITS = {"L": "m", "M": "kg", "T": "s", "I": "A", "Θ": "K", "N": "mol", "J": "cd"}

Dim = Tuple[Fraction, ...]
ZERO: Dim = tuple(Fraction(0) for _ in BASE)


def dim_add(a: Dim, b: Dim) -> Dim:
    return tuple(x + y for x, y in zip(a, b))


def dim_scale(a: Dim, k: Fraction) -> Dim:
    return tuple(x * k for x in a)


def dim_text(d: Optional[Dim]) -> Optional[str]:
    """``M L T^-2`` style; ``1`` for dimensionless; None if unknown."""
    if d is None:
        return None
    parts = []
    for (_, sym), e in zip(BASE, d):
        if e == 0:
            continue
        parts.append(sym if e == 1 else f"{sym}^{_frac(e)}")
    return " ".join(parts) if parts else "1"


def dim_dict(d: Optional[Dim]) -> Optional[Dict[str, object]]:
    if d is None:
        return None
    return {sym: _num(e) for (_, sym), e in zip(BASE, d) if e != 0}


def si_unit_of(d: Dim) -> str:
    """Coherent SI unit built from base units, for kinds without a named unit."""
    parts = []
    for (_, sym), e in zip(BASE, d):
        if e == 0:
            continue
        u = _SI_BASE_UNITS[sym]
        parts.append(u if e == 1 else f"{u}^{_frac(e)}")
    return "*".join(parts) if parts else "1"


def _frac(f: Fraction) -> str:
    return str(f.numerator) if f.denominator == 1 else f"({f})"


def _num(f: Fraction) -> object:
    return f.numerator if f.denominator == 1 else str(f)


# ---------------------------------------------------------------- units


@dataclass
class UnitInfo:
    text: str
    pint: Optional[str] = None  # the expression given to Pint
    dimension: Optional[Dim] = None
    factor: Optional[Fraction] = None  # si = factor * value + offset
    offset: Fraction = Fraction(0)
    kind_hint: Optional[str] = None
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, object]:
        return {
            "text": self.text,
            "pint": self.pint,
            "dimension": dim_dict(self.dimension),
            "dimension_text": dim_text(self.dimension),
            "factor": None if self.factor is None else str(self.factor),
            "offset": str(self.offset),
            "kind_hint": self.kind_hint,
            "error": self.error,
        }


_DIGIT_EXPONENT = re.compile(r"(?<=[A-Za-zµΩ])([23])(?![\d.^])")


@lru_cache(maxsize=1)
def _registry():
    import pint

    return pint.UnitRegistry(non_int_type=Fraction)


@lru_cache(maxsize=1)
def kind_table() -> Dict[str, object]:
    return yaml.safe_load(KINDS_FILE.read_text(encoding="utf-8"))


def parse_unit(text: str) -> UnitInfo:
    """Parse a unit as written into dimension, exact factor and offset."""
    table = kind_table()
    info = UnitInfo(text=text)
    alias = table["unit_aliases"].get(text.strip())
    expr = alias["pint"] if alias else text.strip()
    if alias:
        info.kind_hint = alias.get("kind")
    else:
        info.kind_hint = table["unit_kind_hints"].get(text.strip())
    expr = expr.replace("·", "*").replace("⋅", "*").replace("²", "^2").replace("³", "^3")
    # Exponents written as plain digits after a unit symbol: m2, m/s2, cd/m2, cm3.
    expr = _DIGIT_EXPONENT.sub(r"^\1", expr)
    info.pint = expr
    ureg = _registry()
    try:
        zero = ureg.Quantity(Fraction(0), expr).to_base_units()
        one = ureg.Quantity(Fraction(1), expr).to_base_units()
    except Exception as err:  # Pint raises several exception types
        info.error = f"Pint cannot parse unit {text!r}: {type(err).__name__}: {err}"
        return info
    info.dimension = tuple(Fraction(one.dimensionality.get(name, 0)) for name, _ in BASE)
    info.offset = Fraction(zero.magnitude)
    info.factor = Fraction(one.magnitude) - info.offset
    return info


# ---------------------------------------------------------------- kinds


@lru_cache(maxsize=1)
def _kind_dims() -> Dict[str, Optional[Dim]]:
    dims: Dict[str, Optional[Dim]] = {}
    for kind, spec in kind_table()["kinds"].items():
        si = str(spec["si_unit"])
        if si == "none":
            dims[kind] = None
        elif si == "1":
            dims[kind] = ZERO
        else:
            u = parse_unit(si)
            if u.dimension is None:
                raise ValueError(f"quantity_kinds.yaml: bad si_unit {si!r} for {kind}")
            dims[kind] = u.dimension
    return dims


def _clean(kind_text: Optional[str]) -> str:
    """Normalised kind text; the prompt's escape ``other:`` is removed."""
    t = str(kind_text or "").strip()
    if t.lower().startswith("other:"):
        t = t[len("other:"):]
    return phrase(t)


@lru_cache(maxsize=1)
def _lookup() -> Dict[str, List[str]]:
    """Normalised kind names, aliases and ambiguous words -> kinds."""
    table = kind_table()
    out: Dict[str, List[str]] = {}
    for kind, spec in table["kinds"].items():
        for t in [kind, *(spec.get("aliases") or [])]:
            out.setdefault(phrase(t), [kind])
    for word, kinds in (table.get("ambiguous") or {}).items():
        out[phrase(word)] = list(kinds)
    return out


def kind_candidates(kind_text: Optional[str]) -> Optional[List[str]]:
    """Kinds a ``kind`` text names in the table; None if it is not there."""
    t = _clean(kind_text)
    return list(_lookup()[t]) if t in _lookup() else None


def prompt_kind_list() -> str:
    """The kind names of the table, for the extraction prompt (``{kind_list}``)."""
    return ", ".join(kind_table()["kinds"])


@dataclass
class KindResolution:
    candidates: List[str]
    rule: str  # table | pattern | head | embedding
    note: Optional[str] = None


def _table_or_head(t: str) -> Optional[KindResolution]:
    if t in _lookup():
        return KindResolution(list(_lookup()[t]), "table")
    ws = t.split()
    for i in range(1, len(ws)):  # longest trailing word sequence first
        tail = " ".join(ws[i:])
        if tail in _lookup():
            return KindResolution(list(_lookup()[tail]), "head", f"head {tail!r} of {t!r}")
    return None


def _count_pattern(t: str) -> Optional[KindResolution]:
    pats = kind_table().get("count_patterns") or {}
    inner = None
    for pre in pats.get("prefixes") or []:
        pre = phrase(pre)
        if t.startswith(pre + " "):
            inner = t[len(pre) + 1:]
    for suf in pats.get("suffixes") or []:
        suf = phrase(suf)
        if t.endswith(" " + suf):
            inner = t[:-len(suf) - 1]
    if inner is None:
        return None
    found = _table_or_head(inner)
    counted = [k for k in (found.candidates if found else []) if kind_table()["kinds"][k].get("counts")]
    if len(counted) == 1:
        return KindResolution(counted, "pattern", f"count of {inner!r}: {counted[0]}")
    return KindResolution(["count"], "pattern", f"count of {inner!r}")


def resolve_kind_text(kind_text: Optional[str], embedder=None, margin: float = 0.05) -> Optional[KindResolution]:
    """Kinds a kind text names, by the rules of quantity_kinds.yaml (see there).

    The embedding rule is used only if ``embedder`` is given: the nearest kind
    name, if it is at least ``margin`` (cosine similarity) closer than the second.
    """
    t = _clean(kind_text)
    if not t:
        return None
    if t in _lookup():
        return KindResolution(list(_lookup()[t]), "table")
    found = _count_pattern(t) or _table_or_head(t)
    if found or embedder is None:
        return found
    from ..utils.embeddings import cosine_distances

    names = list(kind_table()["kinds"])
    sims = 1.0 - cosine_distances(embedder.embed([t] + names))[0, 1:]
    order = sorted(range(len(names)), key=lambda i: -sims[i])
    best, second = order[0], order[1]
    note = f"similarity {sims[best]:.3f} to {names[best]!r}, next {names[second]!r} {sims[second]:.3f}"
    if sims[best] - sims[second] < margin:
        return None
    return KindResolution([names[best]], "embedding", note)


def default_kind(d: Dim) -> Optional[str]:
    for kind, spec in kind_table()["kinds"].items():
        if spec.get("default_for_dimension") and _kind_dims()[kind] == d:
            return kind
    return None


def si_unit_for(kind: Optional[str], d: Optional[Dim]) -> Optional[str]:
    if kind and kind in kind_table()["kinds"]:
        si = str(kind_table()["kinds"][kind]["si_unit"])
        return None if si == "none" else si
    return si_unit_of(d) if d is not None else None


# ---------------------------------------------------------------- inference

# A linear form over dimension vectors: sum(coeff * dim(var)) + const.
Form = Tuple[Dict[str, Fraction], Dim]


class _Skip(Exception):
    """The formula contains something without a dimension (enumerations)."""


@dataclass
class _Equation:
    source: str  # statement id and part, e.g. "FCS-01_R1 expression"
    text: str  # the sub-formula that gives the equation
    form: Form


@dataclass
class OccurrenceUnits:
    id: str
    kind_text: Optional[str]
    kind: Optional[str] = None
    kind_source: Optional[str] = None
    dimension: Optional[Dim] = None
    dimension_source: Optional[str] = None
    unit_as_written: Optional[str] = None
    si_unit: Optional[str] = None
    candidates: Optional[List[str]] = None
    glossary_kind_text: Optional[str] = None  # used because kind_text is not in the kind table
    kind_rule: Optional[str] = None  # how the kind text was read: table | pattern | head | embedding
    kind_rule_note: Optional[str] = None
    issues: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "id": self.id,
            "kind_text": self.kind_text,
            **({"glossary_kind_text": self.glossary_kind_text} if self.glossary_kind_text else {}),
            "kind_rule": self.kind_rule,
            **({"kind_rule_note": self.kind_rule_note} if self.kind_rule_note else {}),
            "kind": self.kind,
            "kind_source": (f"glossary {self.kind_source}" if self.glossary_kind_text and self.kind_source
                            and self.kind_source.startswith("kind") else self.kind_source),
            "dimension": dim_dict(self.dimension),
            "dimension_text": dim_text(self.dimension),
            "dimension_source": self.dimension_source,
            "unit_as_written": self.unit_as_written,
            "si_unit": self.si_unit,
            "issues": self.issues,
        }


@dataclass
class UnitsResult:
    units: Dict[str, UnitInfo]
    occurrences: Dict[str, OccurrenceUnits]
    equations: List[Dict[str, object]]
    statement_issues: Dict[str, List[str]]

    def issues(self) -> List[str]:
        out = [f"unit {u.text!r}: {u.error}" for u in self.units.values() if u.error]
        out += [f"{o.id}: {i}" for o in self.occurrences.values() for i in o.issues]
        out += [f"{s}: {i}" for s, items in self.statement_issues.items() for i in items]
        return out

    def to_dict(self) -> Dict[str, object]:
        return {
            "units": {t: u.to_dict() for t, u in sorted(self.units.items())},
            "occurrences": [o.to_dict() for o in self.occurrences.values()],
            "equations": self.equations,
            "statement_issues": self.statement_issues,
        }


def _unit(units: Dict[str, UnitInfo], text: str) -> UnitInfo:
    if text not in units:
        units[text] = parse_unit(text)
    return units[text]


_UNIT_LIST = re.compile(r"\s*(?:,|;|\band\b|\bor\b)\s*")


def unit_list(text: Optional[str]) -> List[str]:
    """``unit_as_written`` may list several units of one observable (``g, kg``)."""
    if not text or str(text).strip().lower() == "none":
        return []
    return [u for u in _UNIT_LIST.split(str(text).strip()) if u]


def _unit_of_occurrence(r: "OccurrenceUnits", units: Dict[str, UnitInfo]) -> Optional[UnitInfo]:
    """One unit for the dimension: the first of the list, if all have its dimension."""
    texts = unit_list(r.unit_as_written)
    if not texts:
        return None
    infos = [_unit(units, t) for t in texts]
    if len(infos) == 1:
        return infos[0]
    dims = {i.dimension for i in infos}
    if None in dims or len(dims) > 1:
        r.issues.append(f"units {r.unit_as_written!r} do not have one dimension "
                        f"({', '.join(f'{t}: {dim_text(i.dimension)}' for t, i in zip(texts, infos))}); "
                        "the units give no dimension")
        return None
    hints = {i.kind_hint for i in infos} - {None}
    first = infos[0]
    if len(hints) > 1:  # e.g. Hz and rpm: same dimension, different kinds
        r.issues.append(f"units {r.unit_as_written!r} imply different kinds {sorted(hints)}; no kind hint")
        return replace(first, kind_hint=None)
    return replace(first, kind_hint=hints.pop() if hints else None)


def _initial(o: Dict[str, object], units: Dict[str, UnitInfo], glossary_kind: Optional[str] = None,
             embedder=None, margin: float = 0.05) -> OccurrenceUnits:
    """Kind and dimension from the kind text and the unit as written.

    The occurrence's own kind text is read first (table, count pattern, head);
    then ``glossary_kind``, the kind text of its glossary term, by the same
    rules; then the own text by embedding (if ``embedder``).
    """
    r = OccurrenceUnits(id=str(o["id"]), kind_text=o.get("kind"), unit_as_written=o.get("unit_as_written"))
    res = resolve_kind_text(r.kind_text)
    if res is None and glossary_kind:
        res = resolve_kind_text(glossary_kind)
        if res is not None:
            r.glossary_kind_text = glossary_kind
    if res is None and r.kind_text and embedder is not None:
        res = resolve_kind_text(r.kind_text, embedder, margin)
    if res is None and r.kind_text:
        r.issues.append(f"kind {r.kind_text!r} is not in the kind table")
    cands = res.candidates if res else None
    if res:
        r.kind_rule, r.kind_rule_note = res.rule, res.note
    if cands == ["enumeration"] or o.get("enum_type"):
        r.kind, r.kind_source = "enumeration", "kind" if cands == ["enumeration"] else "enum_type"
        return r
    r.candidates = cands
    unit = _unit_of_occurrence(r, units)
    if unit and unit.dimension is not None:
        r.dimension, r.dimension_source = unit.dimension, "unit"
        _choose_kind(r, unit.kind_hint, "unit")
    elif cands and len(cands) == 1 and _kind_dims()[cands[0]] is not None:
        r.kind, r.kind_source = cands[0], "kind"
        r.dimension, r.dimension_source = _kind_dims()[cands[0]], "kind"
    return r


def _choose_kind(r: OccurrenceUnits, hint: Optional[str], source: str) -> None:
    """Pick the kind once the dimension is known."""
    d = r.dimension
    if r.candidates:
        matching = [k for k in r.candidates if _kind_dims()[k] == d]
        if len(matching) == 1:
            r.kind = matching[0]
            r.kind_source = "kind" if len(r.candidates) == 1 else f"kind + {source} dimension"
            return
        if not matching:
            r.issues.append(f"dimension {dim_text(d)} ({source}) does not fit kind {r.kind_text!r} "
                            f"({', '.join(f'{k}: {dim_text(_kind_dims()[k])}' for k in r.candidates)})")
    if hint and _kind_dims().get(hint) == d:
        r.kind, r.kind_source = hint, f"{source} hint"
    elif default_kind(d):
        r.kind, r.kind_source = default_kind(d), f"default for {dim_text(d)}"


def _form(e: Expr, ctx: "_Context") -> Form:
    """Dimension of a term as a linear form; collects equations on the way."""
    if isinstance(e, Num):
        if e.unit is None:
            return ({}, ZERO)
        u = _unit(ctx.units, e.unit)
        if u.dimension is None:
            raise _Skip(f"unit {e.unit!r} cannot be parsed")
        return ({}, u.dimension)
    if isinstance(e, Name):
        b = ctx.bindings.get(e.id, {})
        kind = b.get("kind")
        if kind == "constant":
            if b.get("unit") is None:
                return ({}, ZERO)
            u = _unit(ctx.units, str(b["unit"]))
            if u.dimension is None:
                raise _Skip(f"unit {b['unit']!r} cannot be parsed")
            return ({}, u.dimension)
        if kind == "occurrence":
            occ = ctx.occ.get(str(b["target"]))
            if occ is None or occ.kind == "enumeration":
                raise _Skip("enumeration")
            if occ.dimension is not None and occ.dimension_source in {"unit", "kind"}:
                return ({}, occ.dimension)
            return ({occ.id: Fraction(1)}, ZERO)
        raise _Skip(f"name {e.id} is {kind or 'unresolved'}")
    if isinstance(e, Neg):
        return _form(e.operand, ctx)
    if isinstance(e, Arith):
        left = _form(e.left, ctx)
        if e.op == "^":
            if isinstance(e.right, Num) and e.right.unit is None:
                k = Fraction(e.right.value)
                return ({v: c * k for v, c in left[0].items()}, dim_scale(left[1], k))
            ctx.equate(left, ({}, ZERO), str(e.left))
            ctx.equate(_form(e.right, ctx), ({}, ZERO), str(e.right))
            return ({}, ZERO)
        right = _form(e.right, ctx)
        if e.op in "+-":
            ctx.equate(left, right, str(e))
            return left
        sign = Fraction(1) if e.op == "*" else Fraction(-1)
        coeffs = dict(left[0])
        for v, c in right[0].items():
            coeffs[v] = coeffs.get(v, Fraction(0)) + sign * c
        return ({v: c for v, c in coeffs.items() if c != 0}, dim_add(left[1], dim_scale(right[1], sign)))
    raise _Skip(f"unexpected node {type(e).__name__}")


@dataclass
class _Context:
    source: str
    bindings: Dict[str, Dict[str, object]]
    occ: Dict[str, OccurrenceUnits]
    units: Dict[str, UnitInfo]
    equations: List[_Equation]

    def equate(self, a: Form, b: Form, text: str) -> None:
        coeffs = dict(a[0])
        for v, c in b[0].items():
            coeffs[v] = coeffs.get(v, Fraction(0)) - c
        coeffs = {v: c for v, c in coeffs.items() if c != 0}
        self.equations.append(_Equation(self.source, text, (coeffs, dim_add(a[1], dim_scale(b[1], Fraction(-1))))))


def _collect(e: Expr, ctx: _Context, skipped: List[Tuple[str, str]]) -> None:
    """Walk a boolean formula; each comparison is an equation."""
    if isinstance(e, Logic):
        _collect(e.left, ctx, skipped)
        _collect(e.right, ctx, skipped)
    elif isinstance(e, Not):
        _collect(e.operand, ctx, skipped)
    elif isinstance(e, Compare):
        try:
            ctx.equate(_form(e.left, ctx), _form(e.right, ctx), str(e))
        except _Skip as why:
            if str(why) != "enumeration":
                skipped.append((ctx.source, f"{e} not used for dimensions ({why})"))


def _formulas(reading: GraphReading):
    for r in reading.requirements:
        for part in ("when", "then"):
            if r.get(part) and r[part].get("formula"):
                yield f"{r['id']} {part}", r[part]
    for r in reading.relations:
        for part in ("expression", "when"):
            if r.get(part) and r[part].get("formula"):
                yield f"{r['id']} {part}", r[part]


def analyse_units(reading: GraphReading, kind_hints: Optional[Dict[str, str]] = None,
                  embedder=None, kind_margin: float = 0.05) -> UnitsResult:
    """``kind_hints``: occurrence id -> kind text of its glossary term (see :mod:`.glossary`).

    ``embedder`` enables the embedding rule for kind texts; ``kind_margin`` is
    its margin (untuned).
    """
    units: Dict[str, UnitInfo] = {}
    hints = kind_hints or {}
    occ = {str(o["id"]): _initial(o, units, hints.get(str(o["id"])), embedder, kind_margin)
           for o in reading.occurrences}

    equations: List[_Equation] = []
    skipped: List[Tuple[str, str]] = []
    for source, f in _formulas(reading):
        try:
            expr = parse_formula(f["formula"])
        except ParseError:
            continue  # stage 03 reported it
        ctx = _Context(source, f.get("bindings", {}), occ, units, equations)
        _collect(expr, ctx, skipped)

    # Propagation: solve equations with exactly one unknown until nothing changes.
    known: Dict[str, Tuple[Dim, str]] = {}

    def residual(eq: _Equation) -> Form:
        coeffs, const = {}, eq.form[1]
        for v, c in eq.form[0].items():
            if v in known:
                const = dim_add(const, dim_scale(known[v][0], c))
            else:
                coeffs[v] = c
        return coeffs, const

    changed = True
    while changed:
        changed = False
        for eq in equations:
            coeffs, const = residual(eq)
            if len(coeffs) == 1:
                (v, c), = coeffs.items()
                known[v] = (dim_scale(const, Fraction(-1) / c), eq.source)
                changed = True

    log: List[Dict[str, object]] = []
    statement_issues: Dict[str, List[str]] = {}
    for eq in equations:
        coeffs, const = residual(eq)
        if coeffs:
            status = "underdetermined"
        elif const == ZERO:
            status = "consistent"
        else:
            status = "conflict"
            sid = eq.source.split(" ")[0]
            statement_issues.setdefault(sid, []).append(
                f"{eq.source}: dimensions differ in {eq.text!r} (left minus right is {dim_text(const)})")
        used = sorted(v for v, (_, src) in known.items() if src == eq.source and v in eq.form[0])
        log.append({"source": eq.source, "formula": eq.text, "status": status, "infers": used})
    for source, message in skipped:
        statement_issues.setdefault(source.split(" ")[0], []).append(f"{source}: {message}")

    for r in occ.values():
        if r.kind == "enumeration":
            continue
        if r.id in known:
            r.dimension, src = known[r.id]
            r.dimension_source = f"inferred from {src}"
            _choose_kind(r, None, "inferred")
        elif r.dimension is None:
            r.issues.append("dimension unknown: no unit, no kind with a dimension, and no formula "
                            "that determines it")
        if r.kind is None and r.dimension is not None:
            r.issues.append(f"no kind for dimension {dim_text(r.dimension)}")
        r.si_unit = si_unit_for(r.kind, r.dimension)

    # Literals whose unit does not fit the dimension of what they are compared
    # with show up as conflicts above; also report units that Pint rejects.
    return UnitsResult(units=units, occurrences=occ, equations=log, statement_issues=statement_issues)


def write_units(result: UnitsResult, out_dir: Path) -> Path:
    path = Path(out_dir) / "04_units.json"
    path.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return path
