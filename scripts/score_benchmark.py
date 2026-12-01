"""Score pipeline runs against a benchmark's ground truth (benchmarks/README.md, protocol).

    python scripts/score_benchmark.py benchmarks/<name> <run_dir> [<run_dir> ...]

Per run and per conflict: found (the scenario is unsat and a reported core's
statement ids equal those of a listed core), unsat with a different core, or
missed. A conflict that depends on an uncertain merge is marked (cond.). Per
scenario that the ground truth calls sat but the run reports unsat: a false
positive (conditional ones are counted apart). Per decoy: passed unless a reported core contains
all its statements. Statement ids in a core are the labels of the form
``ABC-01``; derived labels (``FCS-01-agg``, ``FCS-01_R1``, ``GLOSS-...``) are
implicit relations and not compared.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

import yaml

_STATEMENT = re.compile(r"^[A-Z]{2,4}-\d{2,4}$")


def _norm(text: Optional[str]) -> str:
    return re.sub(r"\W+", " ", str(text or "").lower()).strip()


def score_run(gt: Dict[str, object], report: Dict[str, object], lenient_global: bool = False) -> Dict[str, object]:
    """``lenient_global``: for a tool without scenarios, a conflict whose scenario
    is not reported counts as "found (global)" if Phi is unsat with a matching core."""
    by_text = {_norm(c.get("scenario_text")): c for c in report.get("checks", []) if c.get("scenario")}
    phi = next((c for c in report.get("checks", []) if c.get("scenario") is None), None)

    def check_of(scenario: Optional[str]):
        if scenario in (None, "all"):
            return phi
        want = _norm(gt["scenarios"][scenario])
        if want in by_text:
            return by_text[want]
        # A condition copied slightly shorter or longer (e.g. without "In the").
        near = [c for t, c in by_text.items() if t and (t in want or want in t)]
        return near[0] if len(near) == 1 else None

    def core_ids(check) -> List[frozenset]:
        return [frozenset(l for l in core["labels"] if _STATEMENT.match(l)) for core in check.get("cores", [])]

    out = {"conflicts": {}, "false_positives": [], "conditional_false_positives": [], "decoys": {}, "scenarios_missing": []}
    for name in gt["scenarios"]:
        if check_of(name) is None:
            out["scenarios_missing"].append(name)
    for c in gt["conflicts"]:
        check = check_of(c["scenario"])
        listed = {frozenset(core["statements"]) for core in c["cores"]}
        if check is None and lenient_global and phi is not None and phi["result"] == "unsat":
            status = "found (global)" if listed & set(core_ids(phi)) else "missed"
        elif check is None or check["result"] != "unsat":
            status = "missed"
        else:
            status = "found" if listed & set(core_ids(check)) else "other core"
        out["conflicts"][c["id"]] = {"status": status, "in_scope": c["in_scope"], "scenario": c["scenario"],
                                     "certain": None if check is None else check.get("certain", True)}
    for name, expected in gt["expected"].items():
        check = check_of(name)
        if expected == "sat" and check is not None and check["result"] == "unsat":
            certain = check.get("certain", True) is True
            out["false_positives" if certain else "conditional_false_positives"].append(name)
    for d in gt.get("decoys") or []:
        need = set(d["statements"])
        hit = any(need <= set(ids) for c in report["checks"] for ids in core_ids(c))
        out["decoys"][d["id"]] = "failed" if hit else "passed"
    return out


def main(argv: List[str]) -> int:
    lenient = "--lenient-global" in argv
    argv = [a for a in argv if a != "--lenient-global"]
    bench, runs = Path(argv[0]), [Path(a) for a in argv[1:]]
    gt = yaml.safe_load((bench / "ground_truth.yaml").read_text(encoding="utf-8"))
    results = {r.name: score_run(gt, json.loads((r / "08_smt" / "report.json").read_text(encoding="utf-8")), lenient)
               for r in runs}
    ids = [c["id"] for c in gt["conflicts"]] + [d["id"] for d in gt.get("decoys") or []]
    print(f"{bench.name}: " + ", ".join(f"{c['id']} {'in scope' if c['in_scope'] else 'stretch'} "
                                         f"({c['scenario']})" for c in gt["conflicts"]))
    print("run".ljust(8) + "".join(i.ljust(16) for i in ids) + "false positives")
    for run, res in results.items():
        cells = [res["conflicts"][c["id"]]["status"] + (
            " (cond.)" if res["conflicts"][c["id"]]["status"] == "found"
            and res["conflicts"][c["id"]]["certain"] is not True else "") for c in gt["conflicts"]]
        cells += [res["decoys"][d["id"]] for d in gt.get("decoys") or []]
        fp = ", ".join(res["false_positives"]) or "-"
        if res["conditional_false_positives"]:
            fp += f"  (conditional: {', '.join(res['conditional_false_positives'])})"
        miss = f"  (scenarios not reported: {', '.join(res['scenarios_missing'])})" if res["scenarios_missing"] else ""
        print(run.ljust(8) + "".join(c.ljust(16) for c in cells) + fp + miss)
    for c in gt["conflicts"]:
        n = sum(res["conflicts"][c["id"]]["status"] == "found" for res in results.values())
        print(f"  {c['id']}: found {n}/{len(results)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
