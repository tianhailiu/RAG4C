"""Score pipeline runs against a benchmark's gold annotation (RQ1, RQ2).

    python scripts/score_annotation.py benchmarks/<name> <run_dir> [<run_dir> ...] [--json out.json]

Mapping. Every occurrence of the documents (not of the glossary) is mapped to
a gold quantity: among the gold occurrences of the same file and of a
statement that uses the occurrence, the one with the best match of symbol,
kind and wording. A solver variable maps to the gold quantity of its
occurrences (the majority, if a wrong merge mixes quantities).

Enumerated observables (scenario variables) are not mapped; they are scored
as conditions. Only literals with a unit count for unit normalisation.

RQ2:
- grouping: B-cubed precision and recall of the alignment groups against the
  gold quantities, over the mapped occurrences; gold quantities whose
  occurrences end up in exactly one group of their own ("exact");
- kinds: share of mapped occurrences whose kind is the gold kind;
- units: literals per statement, as written and in SI, against the gold list.

RQ1 (formulas compared semantically with Z3, over gold quantity names):
- conditions: statements under a condition (by statement id);
- requirements: the constraint of each statement;
- relations by type (stated, compositional, aggregation, definitional): a
  pipeline relation equivalent to a gold relation is a true positive; one
  that is not equivalent but implied by the gold relations and constraints is
  sound and redundant (neither, per the annotation conventions); otherwise a
  false positive. Gold relations marked ``stretch`` are reported separately.
- bindings of the stated relations' symbols.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import yaml
import z3

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from rag4c.pipeline.utils.expr_parser import (  # noqa: E402
    Arith, Compare, Logic, Name, Neg, Not, Num, ParseError, parse_formula,
)

_WORD = re.compile(r"[a-z0-9]+")
_MEAN = re.compile(r"mean\((q_[A-Za-z0-9_]+)\)")
_PIPE_MEAN = re.compile(r"^mean__(.+)__([A-Z]+_\d+)$")


def _words(text: Optional[str]) -> Set[str]:
    return {w.rstrip("s") for w in _WORD.findall(str(text or "").lower().replace("_", " ")) if len(w) > 1}


def _load(run: Path, name: str):
    return json.loads((run / name).read_text(encoding="utf-8"))


# ====================================================================== formulas to Z3


class _Z3:
    def __init__(self):
        self.vars: Dict[str, z3.ArithRef] = {}

    def var(self, name: str) -> z3.ArithRef:
        return self.vars.setdefault(name, z3.Real(name))

    def build(self, e, rename) -> z3.ExprRef:
        if isinstance(e, Num):
            return z3.RealVal(str(Fraction(e.value)))
        if isinstance(e, Name):
            return self.var(rename(e.id))
        if isinstance(e, Neg):
            return -self.build(e.operand, rename)
        if isinstance(e, Arith):
            a, b = self.build(e.left, rename), self.build(e.right, rename)
            return {"+": a + b, "-": a - b, "*": a * b, "/": a / b, "^": a ** b}[e.op]
        if isinstance(e, Compare):
            a, b = self.build(e.left, rename), self.build(e.right, rename)
            return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b, "=": a == b, "!=": a != b}[e.op]
        if isinstance(e, Not):
            return z3.Not(self.build(e.operand, rename))
        if isinstance(e, Logic):
            a, b = self.build(e.left, rename), self.build(e.right, rename)
            return {"AND": z3.And(a, b), "OR": z3.Or(a, b), "IMPLIES": z3.Implies(a, b),
                    "IFF": a == b}[e.op]
        raise TypeError(type(e).__name__)

    def valid(self, f: z3.BoolRef, assumptions: List[z3.BoolRef] = ()) -> bool:
        s = z3.Solver()
        s.set("timeout", 5000)
        s.add(*assumptions, z3.Not(f))
        return s.check() == z3.unsat

    def equivalent(self, a, b) -> bool:
        return self.valid(a == b)


def _gold_formula(text: str, statement: Optional[str]) -> str:
    """``mean(q_n)`` -> ``mean_q_n_TST_01`` (one mean per statement interval)."""
    tag = re.sub(r"\W", "_", statement or "")
    return _MEAN.sub(lambda m: f"mean_{m.group(1)}_{tag}", text)


# ====================================================================== mapping


class Mapping:
    def __init__(self, ann: Dict[str, object], run: Path):
        self.ann = ann
        occ = _load(run, "03_occurrences.json")["occurrences"]
        st = _load(run, "03_statements.json")
        glossaries = {"gls.txt"}
        self.occurrences = {o["id"]: o for o in occ if o["provenance"]["file"] not in glossaries}
        uses: Dict[str, Set[str]] = defaultdict(set)
        for r in st["requirements"]:
            for part in ("then", "when"):
                for b in ((r.get(part) or {}).get("bindings") or {}).values():
                    if b.get("kind") == "occurrence":
                        uses[b["target"]].add(r["id"])
        for r in st["relations"]:
            for b in (r.get("symbols") or {}).values():
                if b.get("kind") == "occurrence":
                    uses[b["target"]].add(r.get("requirement") or r["id"].split("_R")[0])
        self.uses = uses
        units = _load(run, "04_units.json")["occurrences"]
        self.kind = {u["id"]: u["kind"] for u in units}
        # Enumerated observables are scenario variables, scored as conditions, not as quantities.
        self.occurrences = {k: o for k, o in self.occurrences.items() if self.kind.get(k) != "enumeration"}
        self.to_gold: Dict[str, Optional[str]] = {oid: self._match(o) for oid, o in self.occurrences.items()}

    def _match(self, o: Dict[str, object]) -> Optional[str]:
        file = o["provenance"]["file"]
        statements = self.uses.get(o["id"], set())
        best, best_score = None, 0.0
        mine = _words(o.get("term")) | _words(o.get("name"))
        for qid, q in self.ann["quantities"].items():
            for g in q.get("occurrences") or []:
                if g["file"] != file or g["statement"] not in statements:
                    continue
                score = 1.0
                if o.get("symbol") and g.get("symbol") and str(o["symbol"]) == str(g["symbol"]):
                    score += 3
                if self.kind.get(o["id"]) == q.get("kind"):
                    score += 1
                gw = _words(g["text"]) | _words(q.get("name"))
                score += 2 * len(mine & gw) / max(1, len(mine | gw))
                if score > best_score:
                    best, best_score = qid, score
        return best

    def variables(self, norm: Dict[str, object]) -> Dict[str, Optional[str]]:
        out = {}
        for v in norm["variables"]:
            golds = [self.to_gold.get(o) for o in v["occurrences"] if self.to_gold.get(o)]
            out[v["name"]] = Counter(golds).most_common(1)[0][0] if golds else None
        return out


# ====================================================================== scoring


def _prf(tp: int, fp: int, fn: int) -> Dict[str, object]:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p and r else (0.0 if p == 0 or r == 0 else None)
    return {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r, "f1": f}


def _bcubed(pred: Dict[str, str], gold: Dict[str, str]) -> Tuple[float, float]:
    items = sorted(set(pred) & set(gold))
    if not items:
        return 0.0, 0.0
    p = r = 0.0
    for i in items:
        same_pred = {j for j in items if pred[j] == pred[i]}
        same_gold = {j for j in items if gold[j] == gold[i]}
        both = same_pred & same_gold
        p += len(both) / len(same_pred)
        r += len(both) / len(same_gold)
    return p / len(items), r / len(items)


def _num(text: str) -> Optional[Fraction]:
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)(?:\s*/\s*(\d+))?", str(text))
    if not m:
        return None
    v = Fraction(m.group(1))
    return v / int(m.group(2)) if m.group(2) else v


def score_run(ann: Dict[str, object], run: Path) -> Dict[str, object]:
    m = Mapping(ann, run)
    align = _load(run, "05_alignment.json")
    norm = _load(run, "06_constraints.json")
    rels = _load(run, "07_relations.json")
    var_gold = m.variables(norm)
    zz = _Z3()
    out: Dict[str, object] = {}

    # ---------------- RQ2: grouping, kinds, units
    group_of = {o: g["id"] for g in align["observables"] for o in g["members"] if o in m.occurrences}
    gold_of = {o: q for o, q in m.to_gold.items() if q}
    bp, br = _bcubed({o: group_of[o] for o in gold_of if o in group_of}, gold_of)
    groups: Dict[str, Set[str]] = defaultdict(set)
    for o, g in group_of.items():
        groups[g].add(o)
    exact = 0
    for qid in ann["quantities"]:
        mine = {o for o, q in gold_of.items() if q == qid}
        if mine and any(members & set(gold_of) == mine for members in groups.values()):
            exact += 1
    mapped_q = {q for q in gold_of.values()}
    kinds_ok = sum(m.kind.get(o) == ann["quantities"][q].get("kind") for o, q in gold_of.items())
    out["rq2"] = {
        "occurrences": len(m.occurrences), "mapped": len(gold_of),
        "unmapped": sorted(o for o, q in m.to_gold.items() if not q),
        "gold_quantities": len(ann["quantities"]),
        "gold_quantities_without_occurrence": sorted(set(ann["quantities"]) - mapped_q),
        "bcubed_precision": bp, "bcubed_recall": br,
        "quantities_exact": exact,
        "kind_accuracy": kinds_ok / len(gold_of) if gold_of else None,
    }
    gold_units = defaultdict(list)
    for u in ann.get("units") or []:
        if re.search(r"[A-Za-z]", str(u["si"])):  # only literals with a unit are unit normalisation
            gold_units[u["statement"]].append(_num(u["si"]))
    pred_units = defaultdict(list)
    for r in norm["requirements"]:
        for part in ("then",):
            for lit in ((r.get(part) or {}).get("literals") or []):
                pred_units[r["id"]].append(_num(lit["si"]))
    for r in norm["relations"]:
        stmt = r.get("requirement") or str(r["id"]).split("_R")[0]
        for lit in ((r.get("expression") or {}).get("literals") or []):
            pred_units[stmt].append(_num(lit["si"]))
    tp = fp = fn = 0
    for stmt in set(gold_units) | set(pred_units):
        g, p = Counter(gold_units[stmt]), Counter(pred_units[stmt])
        tp += sum((g & p).values())
        fp += sum((p - g).values())
        fn += sum((g - p).values())
    out["rq2"]["units"] = _prf(tp, fp, fn)

    # ---------------- RQ1: conditions
    gold_cond = set(ann.get("conditions") or {})
    pred_cond = {r["id"] for r in norm["requirements"] if r["guard"].get("formula") or r["guard"].get("scenarios")}
    out["rq1"] = {"conditions": _prf(len(gold_cond & pred_cond), len(pred_cond - gold_cond),
                                     len(gold_cond - pred_cond))}

    def rename_pipe(stmt: Optional[str]):
        def f(name: str) -> str:
            mm = _PIPE_MEAN.match(name)
            if mm and var_gold.get(mm.group(1)):
                return f"mean_{var_gold[mm.group(1)]}_{mm.group(2)}"
            return var_gold.get(name) or name
        return f

    def pipe(formula: Optional[str], stmt: Optional[str] = None):
        if not formula:
            return None
        try:
            return zz.build(parse_formula(formula), rename_pipe(stmt))
        except (ParseError, TypeError):
            return None

    def gold(formula: str, stmt: Optional[str]):
        return zz.build(parse_formula(_gold_formula(formula, stmt)), lambda n: n)

    # ---------------- RQ1: requirement constraints
    pred_req = {r["id"]: pipe((r.get("then") or {}).get("formula")) for r in norm["requirements"]}
    tp = fp = fn = 0
    wrong = []
    for sid, f in (ann.get("requirements") or {}).items():
        p = pred_req.get(sid)
        if p is None:
            fn += 1
        elif zz.equivalent(p, gold(f, sid)):
            tp += 1
        else:
            fp += 1
            fn += 1
            wrong.append(sid)
    out["rq1"]["requirements"] = {**_prf(tp, fp, fn), "wrong": wrong}

    # ---------------- RQ1: relations
    gold_rels: List[Tuple[str, Dict[str, object], z3.BoolRef]] = []
    for kind, items in (ann.get("relations") or {}).items():
        for r in items or []:
            gold_rels.append((kind, r, gold(r["formula"], r.get("statement"))))
    background = [g for _, _, g in gold_rels]
    background += [gold(f, sid) for sid, f in (ann.get("requirements") or {}).items()
                   if sid not in (ann.get("conditions") or {})]
    background += [zz.var(q) >= 0 for q, spec in ann["quantities"].items()
                   if spec.get("kind") in ("mass", "duration", "length", "volume", "energy", "electric charge")]
    type_of = {"stated": "stated", "compositional": "compositional", "aggregation": "aggregation",
               "definitional": "definitional"}
    matched: Set[int] = set()
    per_type = {t: {"tp": 0, "fp": 0, "neutral": 0, "fn": 0, "fn_stretch": 0, "false": [], "missed": []}
                for t in type_of}
    for r in rels["relations"]:
        t = type_of.get(r["type"])
        if not t:
            continue
        stmt = None
        if t == "definitional":
            mm = re.search(r"-([A-Z]+-\d+)$", r["id"])
            stmt = re.sub(r"\W", "_", mm.group(1)) if mm else None
        p = pipe(r["formula"], stmt)
        if p is None:
            per_type[t]["fp"] += 1
            per_type[t]["false"].append(r["id"])
            continue
        hit = next((i for i, (k, g, f) in enumerate(gold_rels)
                    if k == t and i not in matched and zz.equivalent(p, f)), None)
        if hit is not None:
            matched.add(hit)
            per_type[t]["tp"] += 1
        elif zz.valid(p, background):
            per_type[t]["neutral"] += 1
        else:
            per_type[t]["fp"] += 1
            per_type[t]["false"].append(r["id"])
    for i, (k, g, _) in enumerate(gold_rels):
        if i not in matched:
            key = "fn_stretch" if g.get("stretch") else "fn"
            per_type[k][key] += 1
            per_type[k]["missed"].append(g["formula"] + (" (stretch)" if g.get("stretch") else ""))
    out["rq1"]["relations"] = {t: {**v, **{k: x for k, x in _prf(v["tp"], v["fp"], v["fn"]).items()
                                           if k in ("precision", "recall", "f1")}}
                               for t, v in per_type.items()}

    # ---------------- RQ1: bindings of stated relations
    st = _load(run, "03_statements.json")
    tp = fp = fn = 0
    for g in (ann.get("relations") or {}).get("stated") or []:
        pred = next((r for r in st["relations"] if (r.get("requirement") or r["id"].split("_R")[0]) == g["statement"]),
                    None)
        for sym, target in g["bindings"].items():
            b = ((pred or {}).get("symbols") or {}).get(sym)
            if b is None:
                fn += 1
            elif target.startswith("q_"):
                ok = b.get("kind") == "occurrence" and m.to_gold.get(b.get("target")) == target
                tp, fp, fn = (tp + 1, fp, fn) if ok else (tp, fp + 1, fn + 1)
            else:
                ok = b.get("kind") == "constant" and _num(str(b.get("value"))) == _num(target)
                tp, fp, fn = (tp + 1, fp, fn) if ok else (tp, fp + 1, fn + 1)
    out["rq1"]["bindings"] = _prf(tp, fp, fn)
    return out


def _fmt(x) -> str:
    return "-" if x is None else f"{x:.2f}" if isinstance(x, float) else str(x)


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("benchmark", type=Path)
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--json", type=Path)
    args = ap.parse_args(argv)
    ann = yaml.safe_load((args.benchmark / "annotation.yaml").read_text(encoding="utf-8"))
    results = {str(r): score_run(ann, r) for r in args.runs}
    print(f"{args.benchmark.name}: {len(ann['quantities'])} gold quantities")
    for run, res in results.items():
        q, r1 = res["rq2"], res["rq1"]
        print(f"  {Path(run).name}: RQ2 mapped {q['mapped']}/{q['occurrences']} occurrences, "
              f"B-cubed P {_fmt(q['bcubed_precision'])} R {_fmt(q['bcubed_recall'])}, "
              f"exact quantities {q['quantities_exact']}/{q['gold_quantities']}, kinds {_fmt(q['kind_accuracy'])}, "
              f"units P {_fmt(q['units']['precision'])} R {_fmt(q['units']['recall'])}")
        print(f"        RQ1 conditions P {_fmt(r1['conditions']['precision'])} R {_fmt(r1['conditions']['recall'])}; "
              f"requirements {r1['requirements']['tp']}/{r1['requirements']['tp'] + r1['requirements']['fn']}"
              f"{' wrong ' + str(r1['requirements']['wrong']) if r1['requirements']['wrong'] else ''}; "
              f"bindings {r1['bindings']['tp']}/{r1['bindings']['tp'] + r1['bindings']['fn']}")
        for t, v in r1["relations"].items():
            if v["tp"] or v["fp"] or v["fn"] or v["neutral"] or v["fn_stretch"]:
                extra = f", stretch missed {v['fn_stretch']}" if v["fn_stretch"] else ""
                print(f"        {t}: tp {v['tp']} fp {v['fp']} neutral {v['neutral']} fn {v['fn']}{extra}"
                      + (f"  false {v['false']}" if v["false"] else "")
                      + (f"  missed {v['missed']}" if v["missed"] else ""))
    if args.json:
        args.json.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
