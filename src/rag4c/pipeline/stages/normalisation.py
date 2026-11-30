"""Stage 06: variables and SI normalisation (design note §6.5, §6.7).

Turns the requirements and stated relations into formulas over solver
variables, with every literal converted exactly to coherent SI.

Variables. Every observable group of stage 05 becomes solver variables:

- a single occurrence, or a group with confidence ``high``: one variable for
  all members (the paper's alignment α by substitution);
- a group with confidence ``medium`` or ``low``: one variable per member and a
  named equality ``ALIAS-<a>-<b>`` per further member, so that a conflict that
  depends on the merge shows it in the unsatisfiable core; if both members
  match the same glossary term, the equality is ``GLOSS-<term>-<b>`` instead
  (the merge rests on the glossary, not on the alignment's judgement);
- enumerated observables: one variable over the values of their enumeration.

A condition without a formula (``when=none``, ``when_text`` given) becomes a
named Boolean scenario (``With the payload on board`` gives
``payload_on_board``).

Literals: ``value[unit]`` becomes ``factor * value + offset`` in SI, as an
exact number. A literal whose unit implies a different kind than the
observable it is compared with (``rad/s`` against a rotational frequency) is
reported and not converted. Units with an offset (°C) are converted only when
the literal is compared directly with one observable; inside arithmetic they
are reported (differences of affine quantities are not supported).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Dict, List, Optional

from ..utils.expr_parser import (
    BOOL,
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
from .alignment import AlignmentResult
from .graph_reading import GraphReading
from .units import UnitsResult, parse_unit


def var_name(occurrence_id: str) -> str:
    """Solver variable name for an occurrence id (``fcs:drone_x`` -> ``fcs__drone_x``)."""
    return re.sub(r"\W", "_", occurrence_id.replace(":", "__"))


def si_number(value: Fraction) -> Expr:
    """An exact number: a decimal if it terminates, otherwise a quotient."""
    neg = value < 0
    v = -value if neg else value
    d = v.denominator
    twos = fives = 0
    while d % 2 == 0:
        d //= 2
        twos += 1
    while d % 5 == 0:
        d //= 5
        fives += 1
    if d == 1:
        k = max(twos, fives)
        digits = str(v.numerator * 10 ** k // v.denominator)
        if k:
            digits = digits.rjust(k + 1, "0")
            digits = f"{digits[:-k]}.{digits[-k:]}".rstrip("0").rstrip(".")
        return Num(("-" if neg else "") + digits)
    q = Arith("/", Num(str(v.numerator)), Num(str(v.denominator)))
    return Neg(q) if neg else q


def number_value(e: Expr) -> Optional[Fraction]:
    """Value of a number produced by :func:`si_number` (or a bare literal)."""
    if isinstance(e, Num) and e.unit is None:
        return Fraction(e.value)
    if isinstance(e, Neg):
        v = number_value(e.operand)
        return -v if v is not None else None
    if isinstance(e, Arith) and e.op == "/" and isinstance(e.left, Num) and isinstance(e.right, Num):
        return Fraction(e.left.value) / Fraction(e.right.value)
    return None


_LEADING = re.compile(r"^(with|in|during|when|while|at|if|for|under)\s+", re.IGNORECASE)
_ARTICLES = re.compile(r"\b(the|a|an)\b\s*", re.IGNORECASE)


def scenario_name(when_text: str) -> str:
    """``With the payload on board`` -> ``payload_on_board``."""
    t = _LEADING.sub("", when_text.strip().rstrip(",.;"))
    t = _ARTICLES.sub("", t)
    return re.sub(r"\W+", "_", t.lower()).strip("_") or "scenario"


@dataclass
class Variable:
    name: str
    sort: str  # real | enum
    occurrences: List[str]
    group: str
    kind: Optional[str] = None
    si_unit: Optional[str] = None
    enum_values: Optional[List[str]] = None
    owner: Optional[str] = None

    def to_dict(self) -> Dict[str, object]:
        return {k: v for k, v in self.__dict__.items() if v is not None}


@dataclass
class Normalised:
    variables: Dict[str, Variable]
    occurrence_var: Dict[str, str]
    aliases: List[Dict[str, object]]
    scenarios: Dict[str, Dict[str, object]]
    requirements: List[Dict[str, object]]
    relations: List[Dict[str, object]]
    issues: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "variables": [v.to_dict() for v in self.variables.values()],
            "aliases": self.aliases,
            "scenarios": self.scenarios,
            "requirements": self.requirements,
            "relations": self.relations,
            "issues": self.issues,
        }


def _variables(reading: GraphReading, units: UnitsResult, alignment: AlignmentResult, glossary=None):
    variables: Dict[str, Variable] = {}
    occ_var: Dict[str, str] = {}
    aliases: List[Dict[str, object]] = []
    occ = {str(o["id"]): o for o in reading.occurrences}
    enum_values = {str(e["id"]): list(e["values"]) for e in reading.enum_types}
    pair_distance = {frozenset((p["a"], p["b"])): p["distance"] for p in alignment.pairs}

    for g in alignment.observables:
        members = list(g["members"])
        first = units.occurrences[members[0]]
        if first.kind == "enumeration":
            values = sorted({v for m in members for v in enum_values.get(str(occ[m]["enum_type"]), [])})
            name = var_name(members[0])
            variables[name] = Variable(name, "enum", members, g["id"], kind="enumeration", enum_values=values)
            occ_var.update({m: name for m in members})
            continue
        substitute = len(members) == 1 or g["confidence"] == "high"
        heads = [members[0]] if substitute else members
        for m in heads:
            name = var_name(m)
            variables[name] = Variable(name, "real", members if substitute else [m], g["id"],
                                       kind=first.kind, si_unit=first.si_unit, owner=g["owner"])
            if substitute:
                occ_var.update({x: name for x in members})
            else:
                occ_var[m] = name
        if not substitute:
            terms = g.get("glossary_terms") or {}
            placed = [members[0]]
            for other in members[1:]:
                # Prefer an equality backed by the glossary: a placed member with the same term.
                same = next((m for m in placed if terms.get(m) and terms.get(m) == terms.get(other)), None)
                first = same or members[0]
                a, b = var_name(first), var_name(other)
                entry = {
                    "formula": f"{a} = {b}",
                    "group": g["id"],
                    "confidence": g["confidence"],
                    "distance": pair_distance.get(frozenset((first, other))),
                    "signature_differs_in": g["signature_differs_in"],
                }
                if same and glossary is not None:
                    t = glossary.terms[terms[other]]
                    entry.update({"id": f"GLOSS-{glossary.label(terms[other])}-{b}", "source": "glossary",
                                  "term": terms[other],
                                  "evidence": {"file": t["provenance"]["file"], "text": t["provenance"]["evidence"]}})
                else:
                    entry.update({"id": f"ALIAS-{a}-{b}", "source": "alignment"})
                aliases.append(entry)
                placed.append(other)
    return variables, occ_var, aliases


class _Normaliser:
    def __init__(self, units: UnitsResult, occ_var: Dict[str, str], variables: Dict[str, Variable],
                 convert_units: bool = True):
        self.convert_units = convert_units
        self.units = units
        self.occ_var = occ_var
        self.variables = variables

    def unit(self, text: str):
        return self.units.units.get(text) or parse_unit(text)

    def literal(self, num: Num, issues: List[str], against: Optional[str], direct: bool,
                literals: List[Dict[str, object]], where: str) -> Expr:
        if num.unit is None:
            return num
        if not self.convert_units:  # ablation: the number as written, unit ignored
            literals.append({"as_written": str(num), "si": num.value, "unit_ignored": True})
            return Num(num.value)
        u = self.unit(num.unit)
        if u.factor is None:
            issues.append(f"{where}: unit {num.unit!r} cannot be parsed; {num} is not converted")
            return num
        if against is not None and u.kind_hint:
            kind = self.variables[against].kind
            if kind and kind != u.kind_hint:
                issues.append(f"{where}: {num} is a {u.kind_hint}, but {against} is a {kind}; not converted")
                return num
        if u.offset and not direct:
            issues.append(f"{where}: {num} has an offset unit inside arithmetic; not converted")
            return num
        si = u.factor * Fraction(num.value) + u.offset
        out = si_number(si)
        literals.append({"as_written": str(num), "si": str(out)})
        return out

    def formula(self, text: Optional[str], bindings: Dict[str, Dict[str, object]], where: str,
                issues: List[str]) -> Optional[Dict[str, object]]:
        if not text:
            return None
        try:
            expr = parse_formula(text, BOOL)
        except ParseError as err:
            issues.append(f"{where}: {err}")
            return None
        literals: List[Dict[str, object]] = []
        ok = [True]

        def name(e: Name) -> Expr:
            b = bindings.get(e.id, {})
            kind = b.get("kind")
            if kind == "occurrence":
                return Name(self.occ_var[str(b["target"])])
            if kind == "enum_value":
                return Name(str(b["value"]))
            if kind == "constant":
                value = Num(str(b["value"]), b.get("unit"))
                return self.literal(value, issues, None, False, literals, f"{where} constant {e.id}")
            issues.append(f"{where}: name {e.id!r} is {kind or 'unresolved'}")
            ok[0] = False
            return e

        def direct_var(e: Expr) -> Optional[str]:
            if isinstance(e, Name) and bindings.get(e.id, {}).get("kind") == "occurrence":
                return self.occ_var[str(bindings[e.id]["target"])]
            return None

        def go(e: Expr, against: Optional[str] = None, direct: bool = False) -> Expr:
            if isinstance(e, Num):
                return self.literal(e, issues, against, direct, literals, where)
            if isinstance(e, Name):
                return name(e)
            if isinstance(e, Neg):
                return Neg(go(e.operand))
            if isinstance(e, Arith):
                return Arith(e.op, go(e.left), go(e.right))
            if isinstance(e, Compare):
                # A literal compared directly with one observable is checked against its kind,
                # and may use an offset unit (absolute temperature).
                lvar, rvar = direct_var(e.left), direct_var(e.right)
                left = go(e.left, rvar, direct=rvar is not None and isinstance(e.left, Num))
                right = go(e.right, lvar, direct=lvar is not None and isinstance(e.right, Num))
                return Compare(e.op, left, right)
            if isinstance(e, Not):
                return Not(go(e.operand))
            if isinstance(e, Logic):
                return Logic(e.op, go(e.left), go(e.right))
            raise TypeError(type(e).__name__)

        out = go(expr)
        return {"text": text, "formula": str(out) if ok[0] else None, "literals": literals}


def normalise(reading: GraphReading, units: UnitsResult, alignment: AlignmentResult,
              convert_units: bool = True, glossary=None) -> Normalised:
    """``convert_units=False`` is the unit-unaware ablation: numbers are used as written."""
    variables, occ_var, aliases = _variables(reading, units, alignment, glossary)
    n = _Normaliser(units, occ_var, variables, convert_units)
    issues: List[str] = []
    scenarios: Dict[str, Dict[str, object]] = {}

    def guard(record: Dict[str, object], where: str) -> Dict[str, object]:
        when = record.get("when")
        g = {"formula": None, "scenarios": [], "text": record.get("when_text")}
        if when and when.get("formula"):
            f = n.formula(when["formula"], when.get("bindings", {}), f"{where} when", issues)
            g["formula"] = f["formula"] if f else None
        elif record.get("when_text"):
            s = scenario_name(str(record["when_text"]))
            scenarios.setdefault(s, {"name": s, "texts": [], "statements": []})
            if record["when_text"] not in scenarios[s]["texts"]:
                scenarios[s]["texts"].append(record["when_text"])
            scenarios[s]["statements"].append(str(record["id"]))
            g["scenarios"] = [s]
        return g

    requirements = []
    for r in reading.requirements:
        where = str(r["id"])
        then = r.get("then") or {}
        requirements.append({
            "id": r["id"],
            "modality": r["modality"],
            "guard": guard(r, where),
            "then": n.formula(then.get("formula"), then.get("bindings", {}), f"{where} then", issues),
            "provenance": r["provenance"],
        })

    relations = []
    for r in reading.relations:
        where = str(r["id"])
        expr = r.get("expression") or {}
        relations.append({
            "id": r["id"],
            "requirement": r.get("requirement"),
            "guard": guard(r, where),
            "expression": n.formula(expr.get("formula"), expr.get("bindings", {}), f"{where} expression", issues),
            "provenance": r["provenance"],
        })
    return Normalised(variables, occ_var, aliases, scenarios, requirements, relations, issues)


def write_normalised(result: Normalised, out_dir: Path) -> Path:
    path = Path(out_dir) / "06_constraints.json"
    path.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return path
