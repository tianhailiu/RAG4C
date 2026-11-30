"""The ground truth of the field benchmarks (benchmarks/*/ground_truth.yaml) is consistent."""

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("check_benchmarks", ROOT / "scripts" / "check_benchmarks.py")
cb = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = cb
_spec.loader.exec_module(cb)

BENCHES = sorted(p.parent for p in (ROOT / "benchmarks").glob("*/ground_truth.yaml"))


@pytest.mark.parametrize("bench", BENCHES, ids=[b.name for b in BENCHES])
def test_ground_truth(bench):
    assert cb.check(bench) == []
    assert cb.check_annotation(bench) == []


def test_three_fields():
    fields = {yaml.safe_load((b / "ground_truth.yaml").read_text())["field"].split()[0] for b in BENCHES}
    assert {"automotive", "medical", "aerospace"} <= fields


def test_checker_finds_a_wrong_ground_truth(tmp_path):
    bench = tmp_path / "automotive_ev_battery"
    shutil.copytree(ROOT / "benchmarks" / "automotive_ev_battery", bench)
    gt = yaml.safe_load((bench / "ground_truth.yaml").read_text())
    gt["oracle"]["statements"]["VIS-03"]["formula"] = "m_pack < 129"  # the conflict is gone
    (bench / "ground_truth.yaml").write_text(yaml.safe_dump(gt))
    errors = cb.check(bench)
    assert "operating_state: expected unsat, oracle says sat" in errors
    assert any(e.startswith("C1: core") and "satisfiable" in e for e in errors)


def test_annotation_check_finds_a_wrong_phrase(tmp_path):
    bench = tmp_path / "medical_hospital_bed"
    shutil.copytree(ROOT / "benchmarks" / "medical_hospital_bed", bench)
    ann = yaml.safe_load((bench / "annotation.yaml").read_text())
    ann["quantities"]["q_m_bat"]["occurrences"][0]["text"] = "The battery weighs"
    ann["requirements"].pop("SYS-04")
    (bench / "annotation.yaml").write_text(yaml.safe_dump(ann))
    errors = cb.check_annotation(bench)
    assert "annotation: q_m_bat: 'The battery weighs' not verbatim in ELE-02" in errors
    assert any("requirements differ from the statements: ['SYS-04']" in e for e in errors)
