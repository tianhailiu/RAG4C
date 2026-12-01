"""Collect the evaluation results into the paper's tables (RQ3 accuracy, RQ4 cost and time).

    python scripts/collect_results.py [--with-llm] [--out out/tables.md]

Reads the scored runs under out/ (naming as in design note §7.5/§7.6 and
benchmarks/README.md), scores them with scripts/score_benchmark.py, and
prints Markdown tables:

- RQ3: per approach and benchmark, in-scope conflicts found / expected over
  all runs, stretch conflicts, runs with a false alarm, failed decoys;
- RQ4: per benchmark, our pipeline's size, run time (extraction and the
  deterministic stages 03-08), API cost and SMT problem size.

A run counts as found only with the expected core. Runs of approaches that
are missing for a benchmark show as "–".
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Dict, List, Optional

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
sys.path.insert(0, str(ROOT / "scripts"))
from score_benchmark import score_run  # noqa: E402

BENCHMARKS = ["drone_x4", "automotive_ev_battery", "medical_hospital_bed", "ds_30", "ds_300"]
FIELD = {"drone_x4", "automotive_ev_battery", "medical_hospital_bed"}

# approach -> (label, out/ folder pattern, lenient_global)
APPROACHES = [
    ("ours", "ours (units + structure)", None, False),
    ("rag4c", "RAG4C (earlier pipeline)", "rag4c_{b}", True),
    ("units", "RAG4C + units", "cmp_units_{b}", False),
    ("nodef", "ours without definitional relations", "cmp_nodef_{b}", False),
    ("nounits", "ours without unit conversion", "cmp_nounits_{b}", False),
    ("nogls", "ours without glossary", "cmp_nogls_{b}", False),
]
LLM = [
    ("llm", "LLM alone (guided)", "llm_{b}", False),
    ("llmplain", "LLM alone (plain)", "llmplain_{b}", False),
]


def ours_dir(b: str) -> str:
    """Verdicts: the field benchmarks' fresh runs rerun offline with the glossary fixes (§7.5)."""
    return f"fresh_{b}_g" if b in FIELD else f"fresh_{b}"


def run_dirs(folder: Path) -> List[Path]:
    """The run directories of a folder: itself, run1..runN, or nested rerun outputs."""
    if (folder / "08_smt" / "report.json").exists():
        return [folder]
    return sorted(p.parent.parent for p in folder.glob("*/08_smt/report.json"))


def score(b: str, folder: str, lenient: bool) -> Optional[Dict[str, object]]:
    runs = run_dirs(OUT / folder)
    if not runs:
        return None
    gt = yaml.safe_load((ROOT / "benchmarks" / b / "ground_truth.yaml").read_text(encoding="utf-8"))
    res = [score_run(gt, json.loads((r / "08_smt" / "report.json").read_text(encoding="utf-8")), lenient)
           for r in runs]
    ok = ("found", "found (global)")
    out = {"runs": len(res), "in": [0, 0], "stretch": [0, 0], "fp_runs": 0, "decoys_failed": 0}
    for r in res:
        for c in gt["conflicts"]:
            key = "in" if c["in_scope"] else "stretch"
            out[key][1] += 1
            out[key][0] += r["conflicts"][c["id"]]["status"] in ok
        out["fp_runs"] += bool(r["false_positives"])
        out["decoys_failed"] += sum(v == "failed" for v in r["decoys"].values())
    return out


def rq3(approaches) -> str:
    head = "| approach | " + " | ".join(BENCHMARKS) + " |\n|---|" + "---|" * len(BENCHMARKS) + "\n"
    rows = []
    for key, label, pattern, lenient in approaches:
        cells = []
        for b in BENCHMARKS:
            s = score(b, ours_dir(b) if key == "ours" else pattern.format(b=b), lenient)
            if s is None:
                cells.append("–")
                continue
            cell = f"{s['in'][0]}/{s['in'][1]}"
            if s["stretch"][1]:
                cell += f" (+{s['stretch'][0]}/{s['stretch'][1]})"
            if s["fp_runs"]:
                cell += f", FA {s['fp_runs']}/{s['runs']}"
            if s["decoys_failed"]:
                cell += f", D✗{s['decoys_failed']}"
            cells.append(cell)
        rows.append(f"| {label} | " + " | ".join(cells) + " |")
    note = ("\nCells: in-scope conflicts found with the expected core / expected, over all runs; "
            "(+stretch); FA = runs with a false alarm (an unsat check where the ground truth says sat); "
            "D✗ = failed decoys. RAG4C credited with a matching global core (--lenient-global).\n")
    return head + "\n".join(rows) + "\n" + note


def _cost(run: Path) -> Optional[float]:
    rep = run / "08_smt" / "report.txt"
    m = re.search(r"Total API cost: \$([\d.]+)", rep.read_text(encoding="utf-8")) if rep.exists() else None
    return float(m.group(1)) if m else None


def _words(b: str) -> int:
    return sum(len(f.read_text(encoding="utf-8").split()) for f in (ROOT / "benchmarks" / b / "input").glob("*.txt"))


def rq4() -> str:
    head = ("| benchmark | statements | words | runs | extraction (s) | stages 03–08 (s) | total (s) "
            "| API cost ($) | SMT assertions |\n|---|---|---|---|---|---|---|---|---|\n")
    rows = []
    for b in BENCHMARKS:
        runs = run_dirs(OUT / f"fresh_{b}")
        if not runs:
            continue
        gt = yaml.safe_load((ROOT / "benchmarks" / b / "ground_truth.yaml").read_text(encoding="utf-8"))
        t = [json.loads((r / "00_timings.json").read_text(encoding="utf-8")) for r in runs]
        ext = [x["02_vector_space"] for x in t]
        det = [sum(v for k, v in x.items() if k[:2] in ("03", "04", "05", "06", "07", "08")) for x in t]
        tot = [x["total"] for x in t]
        cost = [c for c in (_cost(r) for r in runs) if c is not None]
        labels = [len(json.loads((r / "08_smt" / "report.json").read_text(encoding="utf-8")).get("labels") or [])
                  for r in run_dirs(OUT / ours_dir(b))]
        m = statistics.mean
        rows.append(f"| {b} | {gt['statements']} | {_words(b)} | {len(runs)} | {m(ext):.0f} | {m(det):.2f} | "
                    f"{m(tot):.0f} | {m(cost):.2f} | {m(labels):.0f} |")
    note = ("\nMeans over runs. Extraction = cleaning and GraphRAG (stage 02, LLM); stages 03–08 are "
            "deterministic. Cost: chat and embedding API, as reported by the pipeline. SMT assertions: "
            "labelled assertions of the check of Φ (statements, implicit relations, domains).\n")
    return head + "\n".join(rows) + "\n" + note


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--with-llm", action="store_true")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    text = ("## RQ3: conflicts found\n\n" + rq3(APPROACHES + (LLM if args.with_llm else []))
            + "\n## RQ4: cost and time of our pipeline\n\n" + rq4())
    print(text)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
