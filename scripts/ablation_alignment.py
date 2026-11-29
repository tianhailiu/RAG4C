"""Ablation of stage 05: embedding text and constraint rules.

Usage:
    python scripts/ablation_alignment.py [fixture dir] [--gold gold.json] [--live]

For every run folder of the fixture (default tests/fixtures/x4), every
embedding-text mode, and the constraint rules on or off, it aligns the
observable occurrences and compares the result with the gold groups:

- pairwise precision, recall and F1 of the merged pairs;
- gold distance: the largest cosine distance within a gold group (smaller is
  better);
- closest wrong pair: the smallest distance between occurrences that the gold
  keeps apart (larger is better); margin = closest wrong pair - gold distance;
- wrong pairs below the threshold: how much the constraints have to block.

The gold file lists the groups with more than one member (default
<fixture>/gold_alignment.json). Embeddings come from <fixture>/embeddings.json;
--live fetches missing ones from the API.
"""

from __future__ import annotations

import argparse
import json
import sys
from itertools import combinations
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag4c.pipeline.stages.alignment import EMBEDDING_TEXTS, AlignmentConfig, align  # noqa: E402
from rag4c.pipeline.stages.graph_reading import read_graph  # noqa: E402
from rag4c.pipeline.stages.units import analyse_units  # noqa: E402
from rag4c.pipeline.utils.embeddings import EmbeddingCache, openai_backend  # noqa: E402

ALL_CL = ("CL1", "CL2", "CL3", "CL4", "CL5", "CL6", "CL7")


def pairs_of(groups):
    return {frozenset(p) for g in groups for p in combinations(sorted(g), 2)}


def evaluate(reading, units, cache, gold_groups, mode, constraints, threshold):
    cfg = AlignmentConfig(embedding_text=mode, disabled_rules=() if constraints else ALL_CL,
                          distance_threshold=threshold)
    res = align(reading, units, cache, cfg)
    ids = [str(o["id"]) for o in reading.occurrences]
    gold = pairs_of(g for g in gold_groups if set(g) <= set(ids))
    got = pairs_of(g["members"] for g in res.observables)
    tp = len(gold & got)
    precision = tp / len(got) if got else 1.0
    recall = tp / len(gold) if gold else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    # Distances of all pairs, from the embeddings of this mode (constraints do not change them).
    full = align(reading, units, cache, AlignmentConfig(embedding_text=mode, disabled_rules=ALL_CL,
                                                        distance_threshold=10.0))
    dist = {frozenset((p["a"], p["b"])): p["distance"] for p in full.pairs}
    gold_d = max((dist[p] for p in gold), default=float("nan"))
    wrong = [d for p, d in dist.items() if p not in gold]
    return {"precision": precision, "recall": recall, "f1": f1, "gold_distance": gold_d,
            "closest_wrong": min(wrong), "margin": min(wrong) - gold_d,
            "wrong_below_threshold": sum(d < threshold for d in wrong)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fixture", type=Path, nargs="?", default=ROOT / "tests" / "fixtures" / "x4")
    ap.add_argument("--gold", type=Path)
    ap.add_argument("--threshold", type=float, default=0.35)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--json", type=Path, help="also write the per-run results")
    args = ap.parse_args()

    gold_groups = json.loads((args.gold or args.fixture / "gold_alignment.json").read_text())["groups"]
    model = "text-embedding-3-small"
    cache = EmbeddingCache(args.fixture / "embeddings.json", model, openai_backend(model) if args.live else None)
    runs = sorted(p for p in args.fixture.iterdir() if (p / "raw_entities.parquet").exists())
    loaded = [(r.name, read_graph(r)) for r in runs]
    loaded = [(n, g, analyse_units(g)) for n, g in loaded]

    rows, per_run = [], []
    for mode in EMBEDDING_TEXTS:
        for constraints in (True, False):
            results = [evaluate(g, u, cache, gold_groups, mode, constraints, args.threshold) for _, g, u in loaded]
            per_run += [{"run": n, "mode": mode, "constraints": constraints, **r}
                        for (n, _, _), r in zip(loaded, results)]
            rows.append((mode, constraints, {k: mean(r[k] for r in results) for k in results[0]}))

    print(f"Runs: {', '.join(n for n, _, _ in loaded)}; threshold {args.threshold}; means over runs\n")
    print("| embedding text | constraints | precision | recall | F1 | gold distance | closest wrong pair | margin | wrong pairs < τ |")
    print("|---|---|---|---|---|---|---|---|---|")
    for mode, constraints, m in rows:
        print(f"| {mode} | {'on' if constraints else 'off'} | {m['precision']:.2f} | {m['recall']:.2f} | "
              f"{m['f1']:.2f} | {m['gold_distance']:.3f} | {m['closest_wrong']:.3f} | {m['margin']:+.3f} | "
              f"{m['wrong_below_threshold']:.1f} |")
    if args.json:
        args.json.write_text(json.dumps(per_run, indent=2))


if __name__ == "__main__":
    main()
