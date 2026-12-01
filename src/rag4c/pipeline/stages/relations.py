"""Stage 07: relation construction (design note §6.6).

Builds the relations that connect the observables, over the solver variables
of stage 06. Every relation has an id, a type, a formula, a guard, the
statements it depends on (``requires``), its provenance and its assumptions.

- **Stated** (from RELATION records): the formula as normalised by stage 06.
  Every variable that occurs as a divisor gets the domain axiom ``x > 0``.
- **Aggregation** (from ``aggregation=total ; over=X``): the total equals the
  multiplicity of X times the per-item observable of X with the same kind and
  statistic (``T = 4 * T_pu``). Requires identical parts and a known
  multiplicity. Thrust is not additive in general, so this comes from the
  stated total, never from the composition rule.
- **Compositional** (from the system description): for an observable of an
  extensive kind (mass, ...) owned by a whole that some statement constrains,
  the whole is the sum of its direct parts, each times its multiplicity:
  an equality if the parts list is complete, otherwise ``>=``. Loads carried
  by the whole or its parts are added if the observable's scope includes them
  (``+payload``); if the scope does not mention them, the relation is ``>=``,
  because the loads may or may not be included. A part without an observable
  of that kind gets a fresh variable ``>= 0``; a part with parts of its own is
  composed in turn, so the relation reaches every level of the parts list.
- **Definitional** (``data/definitional_relations.yaml``): when a statement
  gives an accumulated quantity (number of revolutions) and an interval of one
  owner, and an observable of the rate kind (rotational frequency) has the
  same owner, a derived variable ``mean`` with ``mean * interval = amount`` is
  introduced, guarded by the statement's condition. A bound on the rate that
  applies at all times (unconditional, no statistic) also bounds the mean
  (bound transfer); that relation requires the bound's requirement, so the
  requirement appears in a core together with it.
- **Domain axioms**: observables of extensive kinds, counts, numbers of
  revolutions and durations are ``>= 0``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import yaml

from ..utils.expr_parser import BOOL, Arith, Compare, Expr, Logic, Name, Num, parse_formula, walk
from .alignment import AlignmentResult
from .graph_reading import GraphReading
from .normalisation import Normalised, Variable
from .units import UnitsResult, kind_table

DATA = Path(__file__).resolve().parents[1] / "data"
NONNEGATIVE_KINDS = {"count", "number of revolutions", "duration"}


@lru_cache(maxsize=1)
def definitional_library() -> List[Dict[str, str]]:
    return yaml.safe_load((DATA / "definitional_relations.yaml").read_text(encoding="utf-8"))["relations"]


def extensive_kinds() -> Set[str]:
    return {k for k, spec in kind_table()["kinds"].items() if spec.get("extensive")}


def _label(s: str) -> str:
    """Assertion label: letters, digits, _ . - (``FCS-01-agg``)."""
    return re.sub(r"[^\w.\-]", "_", s)


def _var(s: str) -> str:
    """Variable name: letters, digits and _ only, as in the formula syntax."""
    return re.sub(r"\W", "_", s)


@dataclass
class Relations:
    relations: List[Dict[str, object]]
    axioms: List[Dict[str, object]]
    derived: List[Dict[str, object]]  # variables introduced here (derived means, fresh parts)
    issues: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {"relations": self.relations, "axioms": self.axioms, "derived_variables": self.derived,
                "issues": self.issues}


class _Builder:
    def __init__(self, reading: GraphReading, units: UnitsResult, alignment: AlignmentResult, norm: Normalised):
        self.reading = reading
        self.units = units
        self.alignment = alignment
        self.norm = norm
        self.systems = alignment.systems
        self.occ = {str(o["id"]): o for o in reading.occurrences}
        self.relations: List[Dict[str, object]] = []
        self.axioms: Dict[str, Dict[str, object]] = {}
        self.derived: List[Dict[str, object]] = []
        self.issues: List[str] = []
        self.used = self._constrained_variables()

    # ------------------------------------------------------------ helpers

    def _constrained_variables(self) -> Set[str]:
        """Variables that occur in some requirement or stated relation."""
        used: Set[str] = set()
        for r in self.norm.requirements:
            for part in (r.get("then"), r["guard"]):
                f = (part or {}).get("formula")
                if f:
                    used |= {n.id for n in walk(parse_formula(f)) if isinstance(n, Name)}
        for r in self.norm.relations:
            f = (r.get("expression") or {}).get("formula")
            if f:
                used |= {n.id for n in walk(parse_formula(f)) if isinstance(n, Name)}
        return used & set(self.norm.variables)

    def var(self, occurrence_id: str) -> str:
        return self.norm.occurrence_var[occurrence_id]

    def variables_of(self, owner: str, kind: str) -> List[Variable]:
        return [v for v in self.norm.variables.values() if v.owner == owner and v.kind == kind]

    def sig(self, variable: Variable) -> Dict[str, object]:
        o = self.occ[variable.occurrences[0]]
        return {"statistic": o["statistic"], "aggregation": o["aggregation"], "state": o["state"],
                "scope": {(s["sign"], s["item"]) for s in o["scope"]}}

    def add(self, rel: Dict[str, object]) -> None:
        if any(r["id"] == rel["id"] for r in self.relations):  # labels name assertions: keep them unique
            k = 2
            while any(r["id"] == f"{rel['id']}-{k}" for r in self.relations):
                k += 1
            self.issues.append(f"relation label {rel['id']} used twice; renamed to {rel['id']}-{k}")
            rel["id"] = f"{rel['id']}-{k}"
        rel.setdefault("guard", {"formula": None, "scenarios": []})
        rel.setdefault("requires", [])
        rel.setdefault("assumptions", [])
        self.relations.append(rel)

    def axiom(self, var: str, op: str, why: str) -> None:
        aid = f"DOM-{'pos' if op == '>' else 'nonneg'}-{var}"
        if aid not in self.axioms:
            self.axioms[aid] = {"id": aid, "formula": f"{var} {op} 0", "reason": why}
        elif op == ">":  # strengthen >= 0 to > 0
            self.axioms[aid]["formula"] = f"{var} > 0"

    # ------------------------------------------------------------ stated

    def stated(self) -> None:
        for r in self.norm.relations:
            f = (r.get("expression") or {}).get("formula")
            if not f:
                self.issues.append(f"{r['id']}: no normalised expression; relation skipped")
                continue
            expr = parse_formula(f, BOOL)
            for node in walk(expr):
                if isinstance(node, Arith) and node.op == "/":
                    for n in walk(node.right):
                        if isinstance(n, Name) and n.id in self.norm.variables:
                            self.axiom(n.id, ">", f"divisor in {r['id']}")
            self.add({
                "id": str(r["id"]), "type": "stated", "formula": f, "guard": r["guard"],
                "provenance": [r["provenance"]],
                "assumptions": [],
            })

    # ------------------------------------------------------------ aggregation

    def aggregations(self) -> None:
        for oid, o in self.occ.items():
            if o["aggregation"] != "total" or not o["over"]:
                continue
            total = self.var(oid)
            part = self.systems.entity_of(str(o["over"]))
            label = self._statement_label(oid, "agg")
            if part not in self.systems.parent:
                self.issues.append(f"{label}: {o['over']} has no whole in the part-of tree; aggregation skipped")
                continue
            owner = self.norm.variables[total].owner
            path = self._part_path(part, owner)
            if path is None:
                self.issues.append(f"{label}: the total is owned by {owner}, but {part} is a part of "
                                   f"{self.systems.parent[part][0]}, not of {owner}")
                continue
            # Multiplicities multiply along the part-of path (cells in modules in the pack).
            mult, levels, ok = 1, [], True
            for p, whole, m, identical in path:
                if m is None:
                    self.issues.append(f"{label}: multiplicity of {p} unknown; aggregation skipped")
                    ok = False
                    break
                if identical != "yes" and m > 1:
                    self.issues.append(f"{label}: the {m} parts {p} are not stated to be identical; "
                                       "aggregation skipped")
                    ok = False
                    break
                mult *= m
                levels.append(f"{m} identical {p.split(':', 1)[1]} ({self._contains_evidence(p)})")
            if not ok:
                continue
            kind = self.norm.variables[total].kind
            if kind is None:
                self.issues.append(f"{label}: kind of {total} unknown, so the per-item observable of {part} "
                                   "cannot be matched; aggregation skipped")
                continue
            candidates =[v for v in self.variables_of(part, kind)
                          if self.sig(v)["statistic"] == o["statistic"] and self.sig(v)["aggregation"] != "total"]
            assumptions = levels + ([f"{mult} {part.split(':', 1)[1]} in all"] if len(levels) > 1 else [])
            if len(candidates) == 1:
                item = candidates[0].name
            else:
                item = self.fresh(part, kind, o["statistic"], nonnegative=False)
                if candidates:
                    self.issues.append(f"{label}: several per-item observables of {part}; fresh variable {item}")
                assumptions.append(f"no per-item observable of {part}: fresh variable {item}")
            self.add({
                "id": label, "type": "aggregation", "formula": f"{total} = {mult} * {item}",
                "provenance": [o["provenance"]], "assumptions": assumptions,
            })

    def _part_path(self, part: str, owner: Optional[str]):
        """[(part, whole, multiplicity, identical), ...] from ``part`` up to ``owner``; None if not above."""
        path, e, seen = [], part, set()
        while e in self.systems.parent and e not in seen:
            seen.add(e)
            whole, m, identical = self.systems.parent[e]
            path.append((e, whole, m, identical))
            if whole == owner:
                return path
            e = whole
        return None

    def _contains_evidence(self, part: str) -> str:
        for c in self.reading.contains:
            if self.systems.entity_of(str(c["part"])) == part and str(c["provenance"]["file"]) in self.systems.sd_files:
                return f"{c['provenance']['file']}: {c['provenance']['evidence']}"
        return "system description"

    def _statement_label(self, oid: str, suffix: str) -> str:
        """``FCS-01-agg`` if one statement uses the occurrence, else ``AGG-<var>``."""
        users = set()
        for r in self.reading.requirements:
            for part in ("then", "when"):
                b = (r.get(part) or {}).get("bindings", {})
                if any(x.get("target") == oid for x in b.values()):
                    users.add(str(r["id"]))
        for r in self.reading.relations:
            if any(x.get("target") == oid for x in r["symbols"].values()):
                users.add(str(r.get("requirement") or r["id"]))
        return _label(f"{users.pop()}-{suffix}") if len(users) == 1 else _label(f"{suffix.upper()}-{self.var(oid)}")

    def fresh(self, owner: str, kind: str, statistic: Optional[str], nonnegative: bool) -> str:
        name = _var(f"fresh__{owner.split(':', 1)[1]}__{kind.replace(' ', '_')}"
                      + (f"__{statistic}" if statistic else ""))
        if not any(d["name"] == name for d in self.derived):
            self.derived.append({"name": name, "sort": "real", "kind": kind, "owner": owner,
                                 "reason": "part without an observable of this kind"})
            if nonnegative:
                self.axiom(name, ">=", f"{kind} is extensive")
        return name

    # ------------------------------------------------------------ composition

    def compositions(self) -> None:
        extensive = extensive_kinds()
        children: Dict[str, List[Tuple[str, Optional[int]]]] = {}
        for part, (whole, mult, _) in self.systems.parent.items():
            children.setdefault(whole, []).append((part, mult))
        done: Set[str] = set()
        for v in list(self.norm.variables.values()):
            if v.sort != "real" or v.kind not in extensive or v.owner not in children or v.name not in self.used:
                continue
            sig = self.sig(v)
            if sig["statistic"] or sig["aggregation"] == "total":
                continue  # a maximum or a stated total is not the sum of the parts' values
            self._compose(v.owner, v.name, v.kind, sig["scope"], [self.occ[v.occurrences[0]]["provenance"]],
                          children, done)

    def _compose(self, whole: str, name: str, kind: str, scope, provenance, children, done: Set[str]) -> bool:
        """Adds ``name = sum of the parts of whole``; True if the relation constrains anything.

        A part that has parts of its own is composed in turn (a server of the rack
        is its chassis, processors, ...): with a fresh variable if no observable
        of the kind is owned by the part, so composition reaches every level.
        """
        if name in done:
            return True
        done.add(name)
        terms, assumptions, exact = [], [], True
        anchor = self.systems.anchors[whole]
        if anchor["parts_complete"] != "yes":
            exact = False
            assumptions.append(f"parts of {anchor['name']} not stated to be complete: lower bound")
        else:
            assumptions.append(f"parts of {anchor['name']} complete ({anchor['members'][0]})")
        fresh_before = {d["name"] for d in self.derived}
        grounded = False
        for part, mult in sorted(children[whole]):
            if mult is None:
                mult, exact = 1, False
                assumptions.append(f"multiplicity of {part} unknown: at least 1, lower bound")
            item = self._part_variable(part, kind)
            known = item in self.norm.variables
            if part in children:
                sub_scope = self.sig(self.norm.variables[item])["scope"] if known else []
                known = self._compose(part, item, kind, sub_scope, [], children, done) or known
            grounded = grounded or known
            terms.append(item if mult == 1 else f"{mult} * {item}")
        for load in self._carried_loads(whole):
            item = self._part_variable(load, kind)
            sign = next((s for s, i in scope if i == load.split(":", 1)[1]), None)
            if sign == "+":
                terms.append(item)
                grounded = grounded or item in self.norm.variables
                assumptions.append(f"scope +{load.split(':', 1)[1]}: carried load included")
            elif sign == "-":
                assumptions.append(f"scope -{load.split(':', 1)[1]}: carried load excluded")
            else:
                exact = False
                assumptions.append(f"scope does not say whether the carried {load.split(':', 1)[1]} "
                                   "is included: lower bound without it")
        if not grounded:
            # Only fresh variables: the relation constrains nothing; leave it out.
            self._drop_fresh(fresh_before)
            done.discard(name)
            return False
        op = "=" if exact else ">="
        self.add({
            "id": _label(f"SD-{kind.replace(' ', '_')}-{name}"), "type": "compositional",
            "formula": f"{name} {op} {' + '.join(terms)}",
            "provenance": [{"file": f, "evidence": "part-of structure"} for f in self.systems.sd_files]
            + list(provenance),
            "assumptions": assumptions,
        })
        return True

    def _drop_fresh(self, keep: Set[str]) -> None:
        dropped = {d["name"] for d in self.derived} - keep
        self.derived = [d for d in self.derived if d["name"] not in dropped]
        for name in dropped:
            self.axioms.pop(f"DOM-nonneg-{name}", None)

    def _part_variable(self, part: str, kind: str) -> str:
        found = [v for v in self.variables_of(part, kind)
                 if not self.sig(v)["statistic"] and self.sig(v)["aggregation"] != "total"]
        if len(found) == 1:
            return found[0].name
        if len(found) > 1:
            self.issues.append(f"several {kind} observables of {part}: {[v.name for v in found]}; fresh variable")
        return self.fresh(part, kind, None, nonnegative=True)

    def _carried_loads(self, whole: str) -> List[str]:
        inside = {whole} | {p for p in self.systems.parent if whole in self.systems.ancestors(p)}
        return sorted(load for load, carriers in self.systems.carriers.items() if set(carriers) & inside)

    # ------------------------------------------------------------ definitional

    def definitional(self) -> None:
        for entry in definitional_library():
            for r in self.norm.requirements:
                then = (r.get("then") or {}).get("formula")
                if not then:
                    continue
                names = {n.id for n in walk(parse_formula(then)) if isinstance(n, Name)}
                vs = [self.norm.variables[n] for n in sorted(names) if n in self.norm.variables]
                amounts = [v for v in vs if v.kind == entry["amount_kind"]]
                intervals = [v for v in vs if v.kind == entry["interval_kind"]]
                for amount in amounts:
                    # A total over parts (all memory modules of the rack) is not the
                    # owner's own rate, so it is no candidate.
                    rates = [v for v in self.norm.variables.values()
                             if v.kind == entry["rate_kind"] and v.owner == amount.owner and v.owner
                             and self.sig(v)["aggregation"] != "total"]
                    same = [i for i in intervals if i.owner in (amount.owner, None)]
                    if not rates or len(same) != 1:
                        continue
                    interval = same[0]
                    if len(rates) > 1:
                        # The statement does not say which rate it measures (lifting or
                        # lowering speed of the same platform): no guess.
                        self.issues.append(
                            f"DEF-{entry['id']}-{_label(str(r['id']))}: several {entry['rate_kind']} observables "
                            f"of {amount.owner} ({', '.join(v.name for v in rates)}); the rate that {r['id']} "
                            "measures is not determined, relation not instantiated")
                        continue
                    self._instantiate(entry, r, amount, interval, rates[0])

    def _instantiate(self, entry, req, amount: Variable, interval: Variable, rate: Variable) -> None:
        stmt = _label(str(req["id"]))
        mean = _var(f"mean__{rate.name}__{stmt}")
        self.derived.append({"name": mean, "sort": "real", "kind": rate.kind, "owner": rate.owner,
                             "reason": f"{entry['name']} of {rate.name} over the interval of {req['id']}"})
        self.axiom(interval.name, ">", f"interval of {entry['name']}")
        guard = req["guard"]
        self.add({
            "id": f"DEF-{entry['id']}-{stmt}", "type": "definitional",
            "formula": f"{mean} * {interval.name} = {amount.name}", "guard": guard,
            "provenance": [req["provenance"]],
            "assumptions": [entry["source"], f"{amount.name} and {interval.name} from {req['id']}, "
                            f"same owner as {rate.name}"],
        })
        # Bound transfer: an unconditional bound on the rate holds at all times,
        # so it also bounds the mean over any interval.
        for b in self.norm.requirements:
            then = (b.get("then") or {}).get("formula")
            if not then or b["guard"]["formula"] or b["guard"]["scenarios"]:
                continue
            if self.sig(rate)["statistic"]:
                continue
            transferred = self._transfer(parse_formula(then), rate.name, mean)
            if transferred is None:
                continue
            self.add({
                "id": f"DEF-mean-{_label(str(b['id']))}-{stmt}", "type": "definitional",
                "formula": transferred, "guard": guard, "requires": [str(b["id"])],
                "provenance": [b["provenance"], req["provenance"]],
                "assumptions": [f"{b['id']} applies at all times, so it bounds the mean of {rate.name} "
                                f"over the interval of {req['id']}"],
            })

    @staticmethod
    def _transfer(expr: Expr, rate: str, mean: str) -> Optional[str]:
        """``rate <= c`` (or conjunctions of such bounds) with the rate replaced by the mean."""
        parts = []
        stack = [expr]
        while stack:
            e = stack.pop()
            if isinstance(e, Logic) and e.op == "AND":
                stack += [e.right, e.left]
            elif isinstance(e, Compare) and e.op in {"<", "<=", ">", ">="}:
                sides = (e.left, e.right)
                if Name(rate) not in sides:
                    continue
                other = e.right if e.left == Name(rate) else e.left
                if any(isinstance(n, Name) for n in walk(other)):
                    continue  # only bounds by constants
                parts.append(str(Compare(e.op, *(Name(mean) if s == Name(rate) else s for s in sides))))
            else:
                return None
        return " AND ".join(parts) if parts else None

    # ------------------------------------------------------------ domain

    def domain(self) -> None:
        extensive = extensive_kinds()
        for v in self.norm.variables.values():
            if v.sort == "real" and (v.kind in extensive or v.kind in NONNEGATIVE_KINDS):
                self.axiom(v.name, ">=", f"{v.kind} is non-negative")


def build_relations(reading: GraphReading, units: UnitsResult, alignment: AlignmentResult,
                    norm: Normalised) -> Relations:
    b = _Builder(reading, units, alignment, norm)
    b.stated()
    b.aggregations()
    b.compositions()
    b.definitional()
    b.domain()
    return Relations(b.relations, sorted(b.axioms.values(), key=lambda a: a["id"]), b.derived, b.issues)


def write_relations(result: Relations, out_dir: Path) -> Path:
    path = Path(out_dir) / "07_relations.json"
    path.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return path
