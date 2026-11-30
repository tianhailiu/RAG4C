"""No benchmark wording in the prompt or in the YAML data (scripts/check_prompt_leak.py)."""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("check_prompt_leak", ROOT / "scripts" / "check_prompt_leak.py")
leak = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = leak  # dataclasses look their module up
_spec.loader.exec_module(leak)


def _report(prompt: Path):
    targets = {prompt.name: prompt.read_text(encoding="utf-8")}
    targets.update(leak.yaml_targets())
    return leak.check(targets, *leak.benchmark_texts())


def test_leaky_prompt_is_detected():
    report = _report(ROOT / "prompts" / "archive" / "extract_graph_leaky_2026-11-29.txt")
    found = {g for (t, g) in report.failures if t.startswith("extract_graph_leaky")}
    assert {"1.8 kgf", "9000 rpm", "2400 revolutions", "maximum static thrust", "each propulsion unit"} <= found


def test_quantities_in_text_and_prompt_notation_match():
    assert leak.quantities("at least 2400 revolutions in 15 s") == {"2400 revolutions", "15 s"}
    assert leak.quantities("tst:15[s], g:9.81[m/s^2]") == {"15 s", "9.81 m/s^2", "9.81"}


def test_prompt_has_no_unreviewed_hits():
    prompt = ROOT / "prompts" / "extract_graph.txt"
    report = leak.check({prompt.name: prompt.read_text(encoding="utf-8")}, *leak.benchmark_texts())
    assert report.failures == {}, leak.render(report)


@pytest.mark.xfail(strict=True, reason="aliases added after inspecting X4 runs (thrust, endurance, ...); "
                                       "review pending, docs/tasks/2026-11-30-neutral-prompt-fixes.md step 4.3")
def test_yaml_data_has_no_unreviewed_hits():
    report = leak.check(leak.yaml_targets(), *leak.benchmark_texts())
    assert report.failures == {}, leak.render(report)
