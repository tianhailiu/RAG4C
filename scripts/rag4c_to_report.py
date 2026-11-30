"""Convert the old RAG4C consistency report into our stage 08 report shape.

    python scripts/rag4c_to_report.py <run_dir> [<run_dir> ...]

The old pipeline (tag ``rag4c-baseline``) checks all requirements together
once and writes ``07_consistency/report.txt`` (``status: sat|unsat`` and, if
unsat, ``unsat-core: ID, ID``). It has no scenarios, so the converted report
has only the check of Phi; ``scripts/score_benchmark.py`` then counts
conflicts under a condition as missed and a global unsat as a false alarm
(``--lenient-global`` also credits a global core that matches a conflict).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, List


def convert(run: Path) -> Dict[str, object]:
    text = (run / "07_consistency" / "report.txt").read_text(encoding="utf-8")
    status = re.search(r"^status:\s*(\w+)", text, re.MULTILINE)
    core = re.search(r"^unsat-core:\s*(.*)$", text, re.MULTILINE)
    result = status.group(1) if status else "unknown"
    labels = [x.strip() for x in core.group(1).split(",") if x.strip()] if core else []
    check = {"scenario": None, "scenario_text": None, "result": result,
             "cores": [{"labels": labels}] if result == "unsat" else []}
    return {"checks": [check], "source": "rag4c-baseline"}


def main(argv: List[str]) -> int:
    for a in argv:
        run = Path(a)
        report = convert(run)
        (run / "08_smt").mkdir(exist_ok=True)
        (run / "08_smt" / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        c = report["checks"][0]
        print(f"{run}: {c['result']} {c['cores'][0]['labels'] if c['cores'] else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
