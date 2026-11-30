"""Re-run stages 03-08 on finished runs, reusing their GraphRAG output (no LLM calls).

    python scripts/rerun_stages.py <run_dir> [<run_dir> ...] --out <dir> [--config config.yaml]
                                   [--set alignment.use_glossary=false ...]

Each run dir must contain 02_vector_space.json (its GraphRAG output directory
must still exist). Embeddings are taken from the run's 05_embeddings.json;
missing ones are fetched with the configured embedding model.
"""

import argparse
import json
import os
import shutil
from pathlib import Path

import yaml

from rag4c.pipeline.runner import PipelineConfig, run_pipeline


def _set(cfg, assignment):
    key, value = assignment.split("=", 1)
    *path, last = key.split(".")
    d = cfg
    for p in path:
        d = d.setdefault(p, {})
    d[last] = yaml.safe_load(value)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--config", type=Path, default=Path("config.yaml"))
    ap.add_argument("--set", action="append", default=[], help="override a config key, e.g. smt.max_cores=1")
    args = ap.parse_args()
    raw = yaml.safe_load(os.path.expandvars(args.config.read_text(encoding="utf-8")))
    for a in args.set:
        _set(raw, a)
    for run in args.runs:
        out = args.out / run.name
        out.mkdir(parents=True, exist_ok=True)
        cache = out.parent / f".{run.name}_05_embeddings.json"
        if (run / "05_embeddings.json").exists() and not cache.exists():
            shutil.copy(run / "05_embeddings.json", cache)
        vs = json.loads((run / "02_vector_space.json").read_text(encoding="utf-8"))
        import rag4c.pipeline.runner as runner
        runner.build_vector_space = lambda *a, _vs=vs, **k: _vs
        cfg = PipelineConfig(
            api=raw.get("api", {}),
            workflow={"steps": ["vectorization", "graph_reading", "units", "alignment", "constraints",
                                "relations", "smt_check"]},
            units=raw.get("units") or {},
            alignment={**(raw.get("alignment") or {}), "embedding_cache": str(cache)},
            normalisation=raw.get("normalisation") or {}, smt=raw.get("smt") or {},
        )
        print(f"=== {run} -> {out}")
        run_pipeline(input_dir_path=Path("input"), output_dir=out, config=cfg)


if __name__ == "__main__":
    main()
