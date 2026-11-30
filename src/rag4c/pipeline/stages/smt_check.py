"""Stage 08: SMT encoding and checking (design note §6.7, §6.8).

Encodes the requirements (stage 06), the relations and domain axioms (stage
07) and the aliases (stage 06) for Z3 and checks them.

Encoding

- One real per numerical variable (SI). An enumerated observable gets a sort
  with the values the documents name plus one value ``OTHER__<var>``: the
  documents name only some values, and without the extra value the solver
  could not make a scenario such as "endurance test" false.
- A condition given only as text is a Boolean ``scenario__<name>``.
- Every assertion has a label (requirement id, relation id, ``ALIAS-...``,
  ``DOM-...``) and is asserted as ``label => body``; the labels are passed as
  assumptions, so an unsatisfiable core is a set of labels. A guarded
  statement is ``label => (guard => body)``. A relation that requires other
  statements (bound transfer) is ``label => (required labels => body)``, so
  the required statement appears in the core with it.

Checks

1. Φ: all assertions.
2. Φ ∧ S for every scenario S that guards a statement (scenario
   realisability): a guarded requirement cannot hide a conflict by making its
   scenario false. Each check describes one moment in one scenario.
3. For an unsatisfiable check: minimal cores (``core.minimize``), and further
   cores found by leaving out one label of a known core at a time.
4. A core with ``ALIAS-*`` labels is re-checked without them; if the conflict
   disappears, it depends on that synonym decision (§6.8).
5. For a satisfiable check: a witness, each value in SI and in the unit the
   documents used.
"""

from __future__ import annotations

import json
import operator
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import z3

from ..utils.expr_parser import Arith, Compare, Expr, Logic, Name, Neg, Not, Num, parse_formula
from .graph_reading import GraphReading
from .normalisation import Normalised, scenario_name
from .relations import Relations
from .units import unit_list, UnitsResult

_ARITH = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}
_CMP = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge, "=": operator.eq,
        "!=": operator.ne}


@dataclass
class SmtConfig:
    max_cores: int = 3  # per unsatisfiable check
    timeout_ms: int = 60000  # per solver call
    exclude_relation_types: Tuple[str, ...] = ()  # ablation, e.g. ("compositional", "definitional")
    exclude_aliases: bool = False  # ablation: no synonym equalities of the alignment (glossary ones stay)

    @classmethod
    def from_dict(cls, d: Optional[Dict[str, object]]) -> "SmtConfig":
        d = d or {}
        return cls(max_cores=int(d.get("max_cores", 3)), timeout_ms=int(d.get("timeout_ms", 60000)),
                   exclude_relation_types=tuple(d.get("exclude_relation_types") or ()),
                   exclude_aliases=bool(d.get("exclude_aliases", False)))


class EncodingError(ValueError):
    pass


class _Encoder:
    def __init__(self, norm: Normalised, rels: Relations):
        # A fresh context per check: Z3 declares enumeration sorts per context.
        self.ctx = z3.Context()
        ctx = self.ctx
        self.env: Dict[str, z3.ExprRef] = {}
        self.sorts: Dict[str, Tuple[z3.DatatypeSortRef, Dict[str, z3.ExprRef]]] = {}
        for v in norm.variables.values():
            if v.sort == "enum":
                values = list(v.enum_values or []) + [f"OTHER__{v.name}"]
                sort, consts = z3.EnumSort(f"{v.name}__values", values, ctx=ctx)
                self.sorts[v.name] = (sort, dict(zip(values, consts)))
                self.env[v.name] = z3.Const(v.name, sort)
            else:
                self.env[v.name] = z3.Real(v.name, ctx)
        for d in rels.derived:
            self.env[d["name"]] = z3.Real(d["name"], ctx)
        self.scenarios = {s: z3.Bool(f"scenario__{s}", ctx) for s in norm.scenarios}

    def enum_value(self, value: str, var: Optional[str]) -> z3.ExprRef:
        if var is not None and var in self.sorts:
            consts = self.sorts[var][1]
            if value not in consts:
                raise EncodingError(f"{value} is not a value of {var}")
            return consts[value]
        owners = [consts[value] for _, consts in self.sorts.values() if value in consts]
        if len(owners) != 1:
            raise EncodingError(f"enumeration value {value} is {'ambiguous' if owners else 'unknown'}")
        return owners[0]

    def term(self, e: Expr, enum_var: Optional[str] = None) -> z3.ExprRef:
        if isinstance(e, Num):
            if e.unit is not None:
                raise EncodingError(f"literal {e} was not converted to SI")
            return z3.RealVal(str(Fraction(e.value)), self.ctx)
        if isinstance(e, Name):
            if e.id in self.env:
                return self.env[e.id]
            return self.enum_value(e.id, enum_var)
        if isinstance(e, Neg):
            return -self.term(e.operand)
        if isinstance(e, Arith):
            if e.op == "^":
                return self.term(e.left) ** self.term(e.right)
            return _ARITH[e.op](self.term(e.left), self.term(e.right))
        raise EncodingError(f"unexpected term {e}")

    def formula(self, e: Expr) -> z3.BoolRef:
        if isinstance(e, Compare):
            lvar = e.left.id if isinstance(e.left, Name) and e.left.id in self.sorts else None
            rvar = e.right.id if isinstance(e.right, Name) and e.right.id in self.sorts else None
            return _CMP[e.op](self.term(e.left, rvar), self.term(e.right, lvar))
        if isinstance(e, Not):
            return z3.Not(self.formula(e.operand))
        if isinstance(e, Logic):
            a, b = self.formula(e.left), self.formula(e.right)
            return {"AND": lambda: z3.And(a, b), "OR": lambda: z3.Or(a, b),
                    "IMPLIES": lambda: z3.Implies(a, b), "IFF": lambda: a == b}[e.op]()
        raise EncodingError(f"unexpected formula {e}")

    def guard(self, g: Optional[Dict[str, object]]) -> Optional[z3.BoolRef]:
        if not g:
            return None
        parts = []
        if g.get("formula"):
            parts.append(self.formula(parse_formula(str(g["formula"]))))
        parts += [self.scenarios[s] for s in g.get("scenarios") or []]
        return z3.And(*parts) if len(parts) > 1 else (parts[0] if parts else None)


@dataclass
class SmtReport:
    labels: Dict[str, Dict[str, object]]  # label -> provenance and description
    scenarios: List[Dict[str, object]]
    checks: List[Dict[str, object]]
    not_encoded: List[str]
    smt2: str = ""
    issues: List[str] = field(default_factory=list)

    def conflicts(self) -> List[Dict[str, object]]:
        return [c for c in self.checks if c["result"] == "unsat"]

    def to_dict(self) -> Dict[str, object]:
        return {"checks": self.checks, "scenarios": self.scenarios, "labels": self.labels,
                "not_encoded": self.not_encoded, "issues": self.issues}


def _value(v: z3.ExprRef) -> Tuple[Optional[Fraction], str]:
    if z3.is_rational_value(v):
        f = v.as_fraction()
        return Fraction(f.numerator, f.denominator), str(f)
    if z3.is_algebraic_value(v):
        return None, v.as_decimal(12)
    return None, str(v)


def check(reading: GraphReading, units: UnitsResult, norm: Normalised, rels: Relations,
          cfg: Optional[SmtConfig] = None) -> SmtReport:
    cfg = cfg or SmtConfig()
    enc = _Encoder(norm, rels)
    solver = z3.Solver(ctx=enc.ctx)
    solver.set("core.minimize", True)
    solver.set("timeout", cfg.timeout_ms)
    labels: Dict[str, Dict[str, object]] = {}
    literal: Dict[str, z3.BoolRef] = {}
    not_encoded: List[str] = []
    issues: List[str] = []
    pending: List[Tuple[str, Dict[str, object], Optional[str], Optional[Dict[str, object]], List[str]]] = []

    req_text = {str(r["id"]): r for r in reading.requirements}
    for r in norm.requirements:
        then = (r.get("then") or {}).get("formula")
        if not then:
            not_encoded.append(f"{r['id']}: no normalised formula")
            continue
        src = req_text.get(str(r["id"]), {})
        info = {"kind": "requirement", "file": r["provenance"]["file"], "modality": r["modality"],
                "text": r["provenance"].get("evidence"), "formula": then, "guard": r["guard"],
                "as_written": (src.get("then") or {}).get("text")}
        pending.append((str(r["id"]), info, then, r["guard"], []))
    for rel in rels.relations:
        if rel["type"] in cfg.exclude_relation_types:
            continue
        info = {"kind": "relation", "type": rel["type"], "formula": rel["formula"], "guard": rel["guard"],
                "requires": rel["requires"], "assumptions": rel["assumptions"],
                "provenance": [{"file": p.get("file"), "evidence": p.get("evidence")} for p in rel["provenance"]]}
        pending.append((str(rel["id"]), info, rel["formula"], rel["guard"], list(rel["requires"])))
    for a in norm.aliases:
        if a.get("source") == "glossary":
            info = {"kind": "glossary", "formula": a["formula"], "term": a["term"], **a["evidence"]}
        elif cfg.exclude_aliases:
            continue
        else:
            info = {"kind": "alias", "formula": a["formula"], "confidence": a["confidence"],
                    "distance": a["distance"], "signature_differs_in": a["signature_differs_in"]}
        pending.append((str(a["id"]), info, a["formula"], None, []))
    for ax in rels.axioms:
        pending.append((str(ax["id"]), {"kind": "domain", "formula": ax["formula"], "reason": ax["reason"]},
                        ax["formula"], None, []))

    for label, _, _, _, _ in pending:
        literal[label] = z3.Bool(label, enc.ctx)
    for label, info, f, guard, requires in pending:
        try:
            body = enc.formula(parse_formula(str(f)))
            g = enc.guard(guard)
            if g is not None:
                body = z3.Implies(g, body)
            req = [literal[q] for q in requires if q in literal]
            missing = [q for q in requires if q not in literal]
            if missing:
                not_encoded.append(f"{label}: requires {missing}, which are not encoded")
                continue
            if req:
                body = z3.Implies(z3.And(*req) if len(req) > 1 else req[0], body)
        except EncodingError as err:
            not_encoded.append(f"{label}: {err}")
            continue
        solver.add(z3.Implies(literal[label], body))
        labels[label] = info
    active = [literal[l] for l in labels]

    # Scenarios: every distinct guard of an encoded statement.
    scenarios: Dict[str, Dict[str, object]] = {}
    for label, info in labels.items():
        g = info.get("guard")
        if not g or not (g.get("formula") or g.get("scenarios")):
            continue
        key = json.dumps({"f": g.get("formula"), "s": g.get("scenarios")}, sort_keys=True)
        if key not in scenarios:
            name = (g["scenarios"][0] if g.get("scenarios") and not g.get("formula")
                    else scenario_name(str(g.get("text") or g.get("formula"))))
            scenarios[key] = {"name": name, "text": g.get("text"), "formula": g.get("formula"),
                              "only_named": not g.get("formula"), "statements": []}
        scenarios[key]["statements"].append(label)
    scen_lit: Dict[str, z3.BoolRef] = {}
    for s in scenarios.values():
        lit = z3.Bool(f"S__{s['name']}", enc.ctx)
        g = enc.guard({"formula": s["formula"], "scenarios": [] if s["formula"] else [s["name"]]})
        solver.add(lit == g)
        scen_lit[s["name"]] = lit

    def run(assumptions: List[z3.BoolRef]):
        return solver.check(*assumptions)

    def core_labels() -> List[str]:
        return sorted(str(c) for c in solver.unsat_core() if str(c) in labels)

    def witness() -> Dict[str, Dict[str, object]]:
        m = solver.model()
        out: Dict[str, Dict[str, object]] = {}
        for v in norm.variables.values():
            val = m.eval(enc.env[v.name], model_completion=True)
            entry: Dict[str, object] = {"value": str(val)}
            if v.sort == "real":
                frac, text = _value(val)
                entry = {"si": text, "si_unit": v.si_unit}
                unit = _written_unit(reading, units, v.occurrences)
                if unit and frac is not None:
                    u = units.units[unit]
                    if u.factor:
                        entry["as_written"] = f"{float((frac - u.offset) / u.factor):.10g} {unit}"
            out[v.name] = entry
        for d in rels.derived:
            frac, text = _value(m.eval(enc.env[d["name"]], model_completion=True))
            out[d["name"]] = {"si": text, "derived": True}
        return out

    checks: List[Dict[str, object]] = []
    targets = [(None, [])] + [(s["name"], [scen_lit[s["name"]]]) for s in scenarios.values()]
    for name, extra in targets:
        result = run(active + extra)
        entry: Dict[str, object] = {"scenario": name, "result": str(result)}
        if name is not None:
            s = next(x for x in scenarios.values() if x["name"] == name)
            entry["scenario_text"] = s["text"]
            entry["conditional"] = s["only_named"]
        if result == z3.sat:
            entry["witness"] = witness()
        elif result == z3.unsat:
            cores = [core_labels()]
            frontier = list(cores)
            while frontier and len(cores) < cfg.max_cores:
                base = frontier.pop(0)
                for l in base:
                    rest = [literal[x] for x in labels if x != l]
                    if run(rest + extra) == z3.unsat:
                        c = core_labels()
                        if c not in cores:
                            cores.append(c)
                            frontier.append(c)
                            if len(cores) >= cfg.max_cores:
                                break
            entry["cores"] = []
            for c in cores:
                aliases = [l for l in c if l.startswith("ALIAS-")]
                depends = None
                if aliases:
                    rest = [literal[x] for x in labels if x not in aliases]
                    depends = run(rest + extra) == z3.sat
                entry["cores"].append({"labels": c, "aliases": aliases,
                                       "depends_on_synonym_decision": depends})
        else:
            entry["reason"] = solver.reason_unknown()
            issues.append(f"check {name or 'Φ'}: {result} ({entry['reason']})")
        checks.append(entry)

    smt2 = solver.sexpr() + "\n(check-sat-assuming (" + " ".join(f"|{l}|" for l in labels) + "))\n"
    return SmtReport(labels, list(scenarios.values()), checks, not_encoded, smt2, issues)


def _written_unit(reading: GraphReading, units: UnitsResult, occurrences: List[str]) -> Optional[str]:
    for oid in occurrences:
        o = units.occurrences.get(oid)
        for u in unit_list(o.unit_as_written if o else None):
            if u in units.units:
                return u
    return None


def render_text(report: SmtReport) -> str:
    lines = ["Consistency report", "==================", ""]
    for c in report.checks:
        title = "All statements (Φ)" if c["scenario"] is None else f"Scenario {c['scenario']}"
        if c.get("scenario_text"):
            title += f" — \"{c['scenario_text']}\""
        lines.append(f"{title}: {c['result'].upper()}")
        if c.get("conditional"):
            lines.append("  (the condition is only named in the text; the result is conditional on it)")
        for i, core in enumerate(c.get("cores", []), 1):
            lines.append(f"  Conflict, core {i}:")
            for label in core["labels"]:
                lines.append(f"    - {label}: {_describe(label, report.labels[label])}")
            if core["aliases"]:
                dep = ("disappears" if core["depends_on_synonym_decision"] else "remains")
                lines.append(f"    Without the synonym decision(s) {', '.join(core['aliases'])} the conflict {dep}.")
        if c["result"] == "sat":
            shown = {k: v for k, v in c["witness"].items() if "si" in v}
            lines.append("  Witness: " + "; ".join(
                f"{k} = {v['si']}{' ' + v['si_unit'] if v.get('si_unit') and v['si_unit'] != '1' else ''}"
                + (f" ({v['as_written']})" if v.get("as_written") else "") for k, v in sorted(shown.items())))
        lines.append("")
    if report.not_encoded:
        lines += ["Not encoded:"] + [f"  - {x}" for x in report.not_encoded] + [""]
    return "\n".join(lines)


def _describe(label: str, info: Dict[str, object]) -> str:
    kind = info["kind"]
    if kind == "requirement":
        return f"[{info['file']}] {info['text']}  ⇒  {info['formula']}"
    if kind == "relation":
        extra = f"; assumes {', '.join(info['assumptions'])}" if info["assumptions"] else ""
        req = f"; requires {', '.join(info['requires'])}" if info["requires"] else ""
        return f"{info['type']} relation {info['formula']}{req}{extra}"
    if kind == "glossary":
        return f"glossary entry: {info['formula']} ([{info['file']}] {info['text']})"
    if kind == "alias":
        return (f"synonym decision {info['formula']} (confidence {info['confidence']}, embedding distance "
                f"{info['distance']}, differs in {', '.join(info['signature_differs_in']) or 'nothing'})")
    return f"domain axiom {info['formula']} ({info['reason']})"


def write_report(report: SmtReport, out_dir: Path) -> Dict[str, Path]:
    d = Path(out_dir) / "08_smt"
    d.mkdir(parents=True, exist_ok=True)
    paths = {"smt2": d / "problem.smt2", "json": d / "report.json", "text": d / "report.txt"}
    paths["smt2"].write_text(report.smt2, encoding="utf-8")
    paths["json"].write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False, default=str),
                             encoding="utf-8")
    paths["text"].write_text(render_text(report), encoding="utf-8")
    return paths
