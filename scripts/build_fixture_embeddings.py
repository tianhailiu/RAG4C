"""Compute the embeddings that stage 05 needs for the test fixtures (API calls).

Usage:
    python scripts/build_fixture_embeddings.py [tests/fixtures/x4]

Runs graph reading, units and alignment on every run folder of the fixture
in every embedding-text mode, and stores all embedded texts in
<fixture>/embeddings.json, so that the tests
run offline. Re-run it when the embedding text of stage 05 changes.
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag4c.pipeline.stages.alignment import EMBEDDING_TEXTS, AlignmentConfig, align  # noqa: E402
from rag4c.pipeline.stages.graph_reading import read_graph  # noqa: E402
from rag4c.pipeline.stages.units import analyse_units  # noqa: E402
from rag4c.pipeline.utils.embeddings import EmbeddingCache, openai_backend  # noqa: E402


def main() -> None:
    fixture = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "fixtures" / "x4"
    api = (yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8")) or {}).get("api", {})
    model = api.get("embedding_model_name", "text-embedding-3-small")
    base = api.get("embedding_model_api_base")
    cache = EmbeddingCache(fixture / "embeddings.json", model, openai_backend(model, base))
    for run in sorted(p for p in fixture.iterdir() if (p / "raw_entities.parquet").exists()):
        reading = read_graph(run)
        units = analyse_units(reading)
        for mode in EMBEDDING_TEXTS:  # every embedding-text mode, for the ablation tests
            align(reading, units, cache, AlignmentConfig(embedding_text=mode))
        print(f"{run.name}: {len(cache.vectors)} texts cached")
    cache.save()


if __name__ == "__main__":
    main()
