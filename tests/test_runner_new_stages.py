"""The runner runs the stages after GraphRAG (GraphRAG replaced by a recorded extraction)."""

import json
from pathlib import Path

import numpy as np
import pytest

from rag4c.pipeline import runner

FIXTURES = Path(__file__).parent / "fixtures" / "new"
INPUT = Path(__file__).resolve().parent.parent / "benchmarks" / "drone_x4" / "input"


@pytest.fixture
def offline(monkeypatch):
    calls = []

    def fake_build_vector_space(text, **kwargs):
        calls.append((text, kwargs))
        return {"status": {"success": True, "message": "fixture", "output_dir": str(FIXTURES / "drone")}, "artifacts": {}}

    # Every text is orthogonal to every other one.
    monkeypatch.setattr(runner, "build_vector_space", fake_build_vector_space)
    index = {}
    monkeypatch.setattr(runner, "openai_backend", lambda *a, **k: lambda texts: [
        np.eye(64, dtype=np.float32)[index.setdefault(t, len(index))] for t in texts])
    return calls


def _status(out):
    return json.loads((out / "00_pipeline_status.json").read_text(encoding="utf-8"))["stages"]


def test_default_steps_end_to_end(tmp_path, offline):
    out = tmp_path / "out"
    artifacts = runner.run_pipeline(input_dir_path=INPUT, output_dir=out, config=runner.PipelineConfig())
    for name in ("01_merged.txt", "03_reading.json", "04_dimensions.json", "05_alignment.json", "08_smt/report.json"):
        assert (out / name).exists()
    stages = _status(out)
    assert set(stages) == {"01_cleaning", "02_vector_space", "03_graph_reading", "04_dimensions", "05_alignment",
                           "08_smt", "99_summary"}
    assert all(s["success"] for s in stages.values())
    assert stages["03_graph_reading"]["message"] == "9 systems, 16 observables, 9 requirements, 6 relations"
    assert stages["05_alignment"]["message"] == "9 systems, 16 variables, 6 relations accepted, 0 rejected"
    assert artifacts.checks == {"all": "sat", "payload_on_board": "unsat", "endurance_test_at_full_throttle": "unsat"}
    assert stages["08_smt"]["cores"]["endurance_test_at_full_throttle"] == ["PRS-03", "R_6", "TST-01"]


def test_the_input_files_are_merged_by_default(tmp_path, offline):
    runner.run_pipeline(input_dir_path=INPUT, output_dir=tmp_path / "out", config=runner.PipelineConfig())
    text, kwargs = offline[0]
    files = len(list(INPUT.glob("*.txt")))
    assert text.count("=== FILE: ") == files - 1 and "FILE: des.txt" not in text
    assert "=== FILE: des.txt ===" in kwargs["context"]  # in front of every text unit
    assert (tmp_path / "out" / "01_merged.txt").read_text(encoding="utf-8").count("=== FILE: ") == files
    assert kwargs["cleaned_dir"] is None and "chunking" not in kwargs["settings_overrides"]  # GraphRAG's default


def test_chunk_size_and_gleanings_can_be_set(tmp_path, offline):
    cfg = runner.PipelineConfig(graphrag={"chunk_size": 3000, "max_gleanings": 0})
    runner.run_pipeline(input_dir_path=INPUT, output_dir=tmp_path / "out", config=cfg)
    overrides = offline[0][1]["settings_overrides"]
    assert overrides["chunking"] == {"size": 3000} and overrides["max_gleanings"] == 0


def test_steps_of_an_old_config_still_work(tmp_path, offline):
    cfg = runner.PipelineConfig(workflow={"steps": [
        "cleaning", "vectorization", "graph_reading", "units", "alignment", "constraints", "relations", "smt_check"]})
    assert runner.run_pipeline(input_dir_path=INPUT, output_dir=tmp_path / "out", config=cfg).checks["all"] == "sat"


def test_a_step_without_the_steps_before_it(tmp_path, offline):
    cfg = runner.PipelineConfig(workflow={"steps": ["cleaning", "vectorization", "alignment"]})
    with pytest.raises(RuntimeError, match="needs the steps before it"):
        runner.run_pipeline(input_dir_path=INPUT, output_dir=tmp_path / "out", config=cfg)
    assert _status(tmp_path / "out")["05_alignment"]["success"] is False


def test_the_pipeline_uses_the_new_prompt():
    from rag4c.pipeline.stages.graphrag_vectorizer import _create_custom_extract_graph_prompt

    assert "-Implicit relations-" in _create_custom_extract_graph_prompt()
