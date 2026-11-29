"""The runner calls graph reading after GraphRAG (GraphRAG replaced by a fixture)."""

import json
from pathlib import Path

from rag4c.pipeline import runner

FIXTURES = Path(__file__).parent / "fixtures" / "x4"


def test_runner_writes_stage_03(tmp_path, monkeypatch):
    def fake_build_vector_space(*args, **kwargs):
        return {"status": {"success": True, "message": "fixture", "output_dir": str(FIXTURES / "final")},
                "artifacts": {}}

    monkeypatch.setattr(runner, "build_vector_space", fake_build_vector_space)
    cfg = runner.PipelineConfig(workflow={"steps": ["cleaning", "vectorization", "graph_reading"]})
    out = tmp_path / "out"
    runner.run_pipeline(input_dir_path=FIXTURES / "input", output_dir=out, config=cfg)

    for name in ("03_structure.json", "03_occurrences.json", "03_statements.json"):
        assert (out / name).exists()
    status = json.loads((out / "00_pipeline_status.json").read_text(encoding="utf-8"))
    stage = status["stages"]["03_graph_reading"]
    assert stage["success"] and stage["issues"] == []
    assert stage["message"] == "14 occurrences, 9 requirements, 1 relations, 0 issues"
