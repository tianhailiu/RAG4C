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
    cfg = runner.PipelineConfig(
        workflow={"steps": ["cleaning", "vectorization", "graph_reading", "units", "alignment", "constraints", "relations", "smt_check"]},
        api={"embedding_model_name": "text-embedding-3-small"},
        alignment={"system_descriptions": ["des.txt"], "embedding_cache": str(FIXTURES / "embeddings.json")},
    )
    out = tmp_path / "out"
    runner.run_pipeline(input_dir_path=FIXTURES / "input", output_dir=out, config=cfg)

    for name in ("03_structure.json", "03_occurrences.json", "03_statements.json", "04_units.json",
                 "05_alignment.json", "06_constraints.json", "07_relations.json",
                 "08_smt/report.txt"):
        assert (out / name).exists()
    status = json.loads((out / "00_pipeline_status.json").read_text(encoding="utf-8"))
    stage = status["stages"]["03_graph_reading"]
    assert stage["success"] and stage["issues"] == []
    assert stage["message"] == "14 occurrences, 9 requirements, 1 relations, 0 issues"
    units = status["stages"]["04_units"]
    assert units["success"] and units["issues"] == []
    al = status["stages"]["05_alignment"]
    assert al["success"] and al["issues"] == []
    assert al["merged"] == [{"members": ["fcs:drone_all_up_weight", "sys:drone_take_off_mass"],
                             "confidence": "medium"}]
    assert status["stages"]["06_constraints"]["issues"] == []
    assert status["stages"]["07_relations"]["relations"] == [
        "FCS-01_R1", "FCS-01-agg", "SD-mass-fcs__drone_all_up_weight", "SD-mass-sys__drone_take_off_mass",
        "DEF-rot-TST-01", "DEF-mean-PRS-03-TST-01"]
    assert status["stages"]["08_smt"]["checks"] == {
        "all": "sat", "payload_on_board": "unsat", "endurance_test_at_full_throttle": "unsat"}
