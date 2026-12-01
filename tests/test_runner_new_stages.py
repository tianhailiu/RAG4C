"""The runner runs stages 03-08 after GraphRAG (GraphRAG replaced by a fixture)."""

import json
from pathlib import Path

from rag4c.pipeline import runner

FIXTURES = Path(__file__).parent / "fixtures" / "x4"


def test_runner_writes_stage_03(tmp_path, monkeypatch):
    def fake_build_vector_space(*args, **kwargs):
        return {"status": {"success": True, "message": "fixture", "output_dir": str(FIXTURES / "final")},
                "artifacts": {}}

    monkeypatch.setattr(runner, "build_vector_space", fake_build_vector_space)
    # No workflow.steps: the default steps are the new chain.
    cfg = runner.PipelineConfig(
        api={"embedding_model_name": "text-embedding-3-small"},
        alignment={"system_descriptions": ["des.txt"], "embedding_cache": str(FIXTURES / "embeddings.json")},
    )
    out = tmp_path / "out"
    artifacts = runner.run_pipeline(input_dir_path=FIXTURES / "input", output_dir=out, config=cfg)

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
    assert artifacts.checks == status["stages"]["08_smt"]["checks"]
    assert set(status["stages"]) == {"01_cleaning", "02_vector_space", "03_graph_reading", "04_units",
                                     "05_alignment", "06_constraints", "07_relations", "08_smt", "99_summary"}


def test_part_of_cycle_stops_the_pipeline(tmp_path, monkeypatch):
    import pytest
    from raw_helpers import ent, rel
    from rag4c.pipeline.stages.alignment import StructureError
    from rag4c.pipeline.stages.graph_reading import build_graph_reading

    def system(name):
        return ent("des.txt", name, "SYSTEM", f"definition={name} ; parts_complete=yes ; evidence=e")

    def contains(whole, part):
        return rel("des.txt", whole, part, "CONTAINS", "multiplicity=1 ; identical=unknown ; evidence=e")

    reading = build_graph_reading([system("rack"), system("shelf"), contains("rack", "shelf"), contains("shelf", "rack")])
    monkeypatch.setattr(runner, "build_vector_space", lambda *a, **k: {"status": {"success": True, "output_dir": "x"}})
    monkeypatch.setattr(runner, "read_graph", lambda *_: reading)
    cfg = runner.PipelineConfig(alignment={"system_descriptions": ["des.txt"], "embedding_cache": str(tmp_path / "e.json")},
                                units={"kind_embedding": False})
    out = tmp_path / "out"
    with pytest.raises(StructureError, match="part-of cycle"):
        runner.run_pipeline(input_dir_path=FIXTURES / "input", output_dir=out, config=cfg)
    status = json.loads((out / "00_pipeline_status.json").read_text(encoding="utf-8"))
    assert status["stages"]["05_alignment"]["success"] is False
    assert "cannot contain itself" in status["stages"]["05_alignment"]["message"]
    assert "06_constraints" not in status["stages"]
