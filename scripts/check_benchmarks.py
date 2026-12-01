"""Check the ground truth of the benchmarks in benchmarks/*/ground_truth.yaml with Z3.

For each benchmark:

- every statement id in the input files has an oracle formula, and vice versa;
- the verdict of Phi alone and of Phi with each scenario is the expected one
  (Phi = the unconditional statements, all implicit relations, and DOM);
- every listed core (with DOM) is unsatisfiable, and minimal: leaving out any
  listed statement or implicit relation makes it satisfiable;
- every decoy (with DOM, in its scenario) is satisfiable, and its unit-unaware
  reading ("naive") is not, so the trap is real.

    python scripts/check_benchmarks.py [benchmarks/<name> ...]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

import yaml
import z3

ROOT = Path(__file__).resolve().parent.parent
_ID = re.compile(r"^([A-Z]{2,4}-\d{2,4})\s*:", re.MULTILINE)
_NAME = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")
_Z3 = {"And": z3.And, "Or": z3.Or, "Not": z3.Not, "Implies": z3.Implies, "IsInt": z3.IsInt}


class Oracle:
    def __init__(self, spec: Dict[str, object]):
        self.vars: Dict[str, z3.ArithRef] = {}
        self.statements: Dict[str, z3.BoolRef] = {}
        self.scenario: Dict[str, Optional[str]] = {}
        for sid, s in (spec.get("statements") or {}).items():
            f, sc = (s, None) if isinstance(s, str) else (s["formula"], s.get("scenario"))
            self.statements[sid] = self.parse(f)
            self.scenario[sid] = sc
        self.implicit = {k: self.parse(f) for k, f in (spec.get("implicit") or {}).items()}

    def parse(self, formula: str) -> z3.BoolRef:
        env = dict(_Z3)
        for name in _NAME.findall(formula):
            if name not in env:
                env[name] = self.vars.setdefault(name, z3.Real(name))
        return eval(formula, {"__builtins__": {}}, env)  # noqa: S307 - our own ground truth files

    def sat(self, formulas: List[z3.BoolRef]) -> bool:
        s = z3.Solver()
        s.add(*formulas)
        r = s.check()
        if r == z3.unknown:
            raise RuntimeError(f"solver returned unknown: {s.reason_unknown()}")
        return r == z3.sat

    def phi(self, scenario: Optional[str]) -> List[z3.BoolRef]:
        return ([f for sid, f in self.statements.items() if self.scenario[sid] in (None, scenario)]
                + list(self.implicit.values()))

    def pick(self, statements: List[str], implicit: List[str]) -> Dict[str, z3.BoolRef]:
        out = {sid: self.statements[sid] for sid in statements}
        out.update({k: self.implicit[k] for k in implicit})
        return out


def check(bench: Path) -> List[str]:
    gt = yaml.safe_load((bench / "ground_truth.yaml").read_text(encoding="utf-8"))
    errors: List[str] = []
    o = Oracle(gt["oracle"])
    dom = [o.implicit["DOM"]] if "DOM" in o.implicit else []

    ids = sorted({m for f in (bench / "input").glob("*.txt") for m in _ID.findall(f.read_text(encoding="utf-8"))})
    if set(ids) != set(o.statements):
        errors.append(f"statement ids differ: input only {sorted(set(ids) - set(o.statements))}, "
                      f"oracle only {sorted(set(o.statements) - set(ids))}")
    if gt.get("statements") != len(ids):
        errors.append(f"statements: {gt.get('statements')} in the ground truth, {len(ids)} in the input")
    unknown = {sc for sc in o.scenario.values() if sc} - set(gt.get("scenarios") or {})
    if unknown:
        errors.append(f"scenarios used but not declared: {sorted(unknown)}")

    for name, expected in (gt.get("expected") or {}).items():
        got = "sat" if o.sat(o.phi(None if name == "all" else name)) else "unsat"
        if got != expected:
            errors.append(f"{name}: expected {expected}, oracle says {got}")

    for c in gt.get("conflicts") or []:
        for core in c["cores"]:
            parts = o.pick(core["statements"], core.get("implicit") or [])
            if o.sat(list(parts.values()) + dom):
                errors.append(f"{c['id']}: core {sorted(parts)} is satisfiable")
                continue
            for k in parts:
                if not o.sat([f for x, f in parts.items() if x != k] + dom):
                    errors.append(f"{c['id']}: core not minimal, {k} is not needed")
            off = [sid for sid in core["statements"] if o.scenario[sid] not in (None, c["scenario"])]
            if off:
                errors.append(f"{c['id']}: statements of another scenario in the core: {off}")

    for d in gt.get("decoys") or []:
        parts = o.pick(d["statements"], d.get("implicit") or [])
        if not o.sat(o.phi(d.get("scenario")) + dom):
            errors.append(f"{d['id']}: Phi in its scenario is unsatisfiable, the decoy cannot be checked")
        if not o.sat(list(parts.values()) + dom):
            errors.append(f"{d['id']}: the decoy statements are inconsistent")
        if d.get("naive") and o.sat([o.parse(f) for f in d["naive"]]):
            errors.append(f"{d['id']}: the unit-unaware reading is satisfiable, so it is no trap")
    return errors


_Q = re.compile(r"\bq_[A-Za-z0-9_]+")


def check_annotation(bench: Path) -> List[str]:
    """The gold annotation (annotation.yaml) is consistent with the input files."""
    path = bench / "annotation.yaml"
    if not path.exists():
        return []
    ann = yaml.safe_load(path.read_text(encoding="utf-8"))
    errors: List[str] = []
    files = {f.name: f.read_text(encoding="utf-8") for f in (bench / "input").glob("*.txt")}
    lines = {m.group(1): line for text in files.values() for line in text.splitlines()
             for m in [_ID.match(line)] if m}
    quantities = ann.get("quantities") or {}
    if set(ann.get("requirements") or {}) != set(lines):
        errors.append(f"annotation: requirements differ from the statements: "
                      f"{sorted(set(ann.get('requirements') or {}) ^ set(lines))}")
    for qid, q in quantities.items():
        for occ in q.get("occurrences") or []:
            line = lines.get(occ["statement"], "")
            if occ["file"] not in files or occ["statement"] not in files[occ["file"]]:
                errors.append(f"annotation: {qid}: statement {occ['statement']} not in {occ['file']}")
            elif occ["text"] not in line:
                errors.append(f"annotation: {qid}: {occ['text']!r} not verbatim in {occ['statement']}")
    for u in ann.get("units") or []:
        if u["as_written"] not in lines.get(u["statement"], ""):
            errors.append(f"annotation: unit {u['as_written']!r} not in {u['statement']}")
    formulas = list((ann.get("requirements") or {}).values())
    for kind, rels in (ann.get("relations") or {}).items():
        for r in rels or []:
            formulas.append(r["formula"])
            for k in ("quantity", "total", "part_quantity", "rate", "amount", "interval"):
                if k in r and r[k] not in quantities:
                    errors.append(f"annotation: {kind} relation names unknown quantity {r[k]!r}")
    for f in formulas:
        for q in _Q.findall(f):
            if q not in quantities:
                errors.append(f"annotation: unknown quantity {q!r} in {f!r}")
    for cid in ann.get("conditions") or {}:
        if cid not in lines:
            errors.append(f"annotation: condition of unknown statement {cid}")
    return errors


def main(argv: List[str]) -> int:
    benches = [Path(a) for a in argv] or sorted(p.parent for p in (ROOT / "benchmarks").glob("*/ground_truth.yaml"))
    failed = 0
    for b in benches:
        errors = check(b) + check_annotation(b)
        gt = yaml.safe_load((b / "ground_truth.yaml").read_text(encoding="utf-8"))
        n_c, n_d = len(gt.get("conflicts") or []), len(gt.get("decoys") or [])
        print(f"{b.name}: {'OK' if not errors else 'FAILED'} ({gt['statements']} statements, "
              f"{n_c} conflicts, {n_d} decoys)")
        for e in errors:
            print(f"  - {e}")
        failed += bool(errors)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
