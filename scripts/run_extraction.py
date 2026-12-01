"""Run cleaning, GraphRAG extraction and stages 03-08 (graph reading to SMT check), then dump the raw records.

Usage:
    python scripts/run_extraction.py <out_dir> [--input input] [--config config.yaml] [--runs N]

With --runs N > 1 the extraction is repeated into <out_dir>/run1 ... runN, to
see how stable the LLM output is. Each run directory gets raw_records.md and
raw_records.json (see scripts/dump_raw_graph.py), next to the output files of
stages 03-08. Later pipeline stages are not run. Alignment calls the
embedding API for texts not yet in 05_embeddings.json.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag4c.pipeline.runner import run_pipeline  # noqa: E402
from rag4c.rag4c_cli import _load_config  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--input", type=Path, default=ROOT / "input")
    ap.add_argument("--config", type=Path, default=ROOT / "config.yaml")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--merge", action="store_true",
                    help="merge the input files into one document with a header per file (graphrag.merge_inputs)")
    args = ap.parse_args()

    run_dirs = [args.out_dir] if args.runs == 1 else [args.out_dir / f"run{i}" for i in range(1, args.runs + 1)]
    for run_dir in run_dirs:
        cfg = _load_config(args.config)
        cfg.workflow = {"steps": ["cleaning", "vectorization", "graph_reading", "units", "alignment", "constraints", "relations", "smt_check"], "skip_completed": False}
        if args.merge:
            cfg.graphrag = {**cfg.graphrag, "merge_inputs": True}
        print(f"=== extraction -> {run_dir}")
        run_pipeline(input_dir_path=args.input, output_dir=run_dir, config=cfg)
        dump = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "dump_raw_graph.py"), str(run_dir),
             "--evidence", "--json", str(run_dir / "raw_records.json"),
             "--system-descriptions", *(cfg.alignment.get("system_descriptions") or []),
             "--glossaries", *(cfg.alignment.get("glossaries") or [])],
            capture_output=True, text=True, check=True,
        )
        (run_dir / "raw_records.md").write_text(dump.stdout, encoding="utf-8")
        print(f"    wrote {run_dir / 'raw_records.md'}")


if __name__ == "__main__":
    main()
