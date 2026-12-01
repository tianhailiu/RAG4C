"""Oracle extraction: run stages 03-08 on reviewed raw records instead of GraphRAG's output (design note G5).

    python scripts/oracle_extraction.py benchmarks/<name> <base_run> --out <dir> [--config config.yaml]
                                        [--set key=value ...]

The raw records are read from ``benchmarks/<name>/gold_raw.json`` (the format
of a run's ``raw_records.json``: one record per entity or relationship and
text unit, as stage 03 gets them from GraphRAG). ``<base_run>`` supplies the
vector-space description and the embedding cache, so no API call is made for
texts already embedded. Scoring the output with score_benchmark.py and
score_annotation.py separates errors of the extraction (LLM) from errors of
the deterministic stages: with correct raw records, every remaining error
is in stages 03-08 or outside the method.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import rag4c.pipeline.runner as runner  # noqa: E402
from rag4c.pipeline.runner import PipelineConfig, run_pipeline  # noqa: E402
from rag4c.pipeline.stages.graph_reading import RawRecord, build_graph_reading  # noqa: E402


def load_records(path: Path):
    out = []
    for d in json.loads(path.read_text(encoding="utf-8")):
        r = RawRecord(kind=d["kind"], file=d["file"], text_unit_id=d["text_unit_id"])
        for k in ("name", "type", "source", "target", "description", "attributes", "evidence_span", "issues"):
            if k in d and d[k] is not None:
                setattr(r, k, d[k])
        out.append(r)
    return out


def _set(cfg, assignment):
    key, value = assignment.split("=", 1)
    *path, last = key.split(".")
    d = cfg
    for p in path:
        d = d.setdefault(p, {})
    d[last] = yaml.safe_load(value)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("benchmark", type=Path)
    ap.add_argument("base_run", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--config", type=Path, default=ROOT / "config.yaml")
    ap.add_argument("--set", action="append", default=[])
    args = ap.parse_args(argv)

    raw = yaml.safe_load(os.path.expandvars(args.config.read_text(encoding="utf-8")))
    for a in args.set:
        _set(raw, a)
    records = load_records(args.benchmark / "gold_raw.json")
    args.out.mkdir(parents=True, exist_ok=True)
    cache = args.out / "05_embeddings_cache.json"
    if (args.base_run / "05_embeddings.json").exists() and not cache.exists():
        shutil.copy(args.base_run / "05_embeddings.json", cache)
    vs = json.loads((args.base_run / "02_vector_space.json").read_text(encoding="utf-8"))
    runner.build_vector_space = lambda *a, _vs=vs, **k: _vs
    runner.read_graph = lambda _dir: build_graph_reading(records)
    cfg = PipelineConfig(
        api=raw.get("api", {}),
        workflow={"steps": ["vectorization", "graph_reading", "units", "alignment", "constraints",
                            "relations", "smt_check"]},
        units=raw.get("units") or {},
        alignment={**(raw.get("alignment") or {}), "embedding_cache": str(cache)},
        normalisation=raw.get("normalisation") or {}, smt=raw.get("smt") or {},
    )
    print(f"=== oracle extraction {args.benchmark.name}: {len(records)} records -> {args.out}")
    run_pipeline(input_dir_path=args.benchmark / "input", output_dir=args.out, config=cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
