"""The RQ1/RQ2 scorer on a pipeline run of the drone fixture (offline)."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

from rag4c.pipeline import runner

# scripts/score_annotation.py reads the output of the rule-based stages, which the
# runner no longer runs (tag rules-v1); it needs a version for the new schema.
pytestmark = pytest.mark.skip(reason="scores the output of the rule-based stages (tag rules-v1)")

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("score_annotation", ROOT / "scripts" / "score_annotation.py")
sa = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = sa
_spec.loader.exec_module(sa)

V3 = ROOT / "tests" / "fixtures" / "x4_v3"
ANN = yaml.safe_load((ROOT / "benchmarks" / "drone_x4" / "annotation.yaml").read_text())


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = tmp_path_factory.mktemp("run") / "run1"
    runner_build = runner.build_vector_space
    runner.build_vector_space = lambda *a, **k: {"status": {"success": True, "output_dir": str(V3 / "run1")}}
    try:
        cfg = runner.PipelineConfig(
            workflow={"steps": ["vectorization", "graph_reading", "units", "alignment", "constraints",
                                "relations", "smt_check"]},
            units={"kind_embedding": False},
            alignment={"system_descriptions": ["des.txt"], "glossaries": ["gls.txt"],
                       "embedding_cache": str(V3 / "embeddings.json")},
        )
        runner.run_pipeline(input_dir_path=V3 / "input", output_dir=out, config=cfg)
    finally:
        runner.build_vector_space = runner_build
    return out


def test_correct_run_scores_perfectly(run):
    res = sa.score_run(ANN, run)
    assert (res["rq2"]["bcubed_precision"], res["rq2"]["bcubed_recall"]) == (1.0, 1.0)
    assert res["rq2"]["quantities_exact"] == 11 and res["rq2"]["units"]["recall"] == 1.0
    assert res["rq1"]["requirements"]["wrong"] == [] and res["rq1"]["bindings"]["tp"] == 4
    rel = res["rq1"]["relations"]
    assert {t: (v["tp"], v["fp"], v["fn"]) for t, v in rel.items()} == {
        "stated": (1, 0, 0), "compositional": (1, 0, 0), "aggregation": (1, 0, 0), "definitional": (2, 0, 0)}
    assert rel["compositional"]["neutral"] == 1  # the sound lower bound for the FCS occurrence


def test_wrong_relation_and_requirement_are_found(run, tmp_path):
    bad = tmp_path / "bad"
    bad.mkdir()
    for f in run.iterdir():
        if f.is_file():
            (bad / f.name).write_bytes(f.read_bytes())
    rels = json.loads((bad / "07_relations.json").read_text())
    for r in rels["relations"]:
        if r["type"] == "aggregation":
            r["formula"] = r["formula"].replace("= 4 *", "= 5 *")
    (bad / "07_relations.json").write_text(json.dumps(rels))
    norm = json.loads((bad / "06_constraints.json").read_text())
    for r in norm["requirements"]:
        if r["id"] == "PRS-01":
            r["then"]["formula"] = r["then"]["formula"].replace("0.12", "120")
    (bad / "06_constraints.json").write_text(json.dumps(norm))
    res = sa.score_run(ANN, bad)
    assert res["rq1"]["relations"]["aggregation"]["fp"] == 1 and res["rq1"]["relations"]["aggregation"]["fn"] == 1
    assert res["rq1"]["requirements"]["wrong"] == ["PRS-01"]
