"""Run the pipeline on an input folder, once or several times.

Usage:
    python scripts/run_extraction.py <out_dir> [--input input] [--config config.yaml] [--runs N]

With --runs N > 1 the extraction is repeated into <out_dir>/run1 ... runN, to
see how stable the LLM output is. The input files are merged into one document
(graphrag.merge_inputs, default true).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag4c.pipeline.runner import DEFAULT_STEPS, run_pipeline  # noqa: E402
from rag4c.rag4c_cli import _load_config  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--input", type=Path, default=ROOT / "input")
    ap.add_argument("--config", type=Path, default=ROOT / "config.yaml")
    ap.add_argument("--runs", type=int, default=1)
    args = ap.parse_args()

    run_dirs = [args.out_dir] if args.runs == 1 else [args.out_dir / f"run{i}" for i in range(1, args.runs + 1)]
    for run_dir in run_dirs:
        cfg = _load_config(args.config)
        cfg.workflow = {"steps": DEFAULT_STEPS, "skip_completed": False}
        print(f"=== extraction -> {run_dir}")
        run_pipeline(input_dir_path=args.input, output_dir=run_dir, config=cfg)


if __name__ == "__main__":
    main()
