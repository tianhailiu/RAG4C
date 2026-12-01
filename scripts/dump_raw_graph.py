"""Print GraphRAG's raw extraction records per input file, with parsed attributes.

Usage:
    python scripts/dump_raw_graph.py <graphrag output dir | pipeline output dir> [--json out.json]

A pipeline output directory is resolved through its 02_vector_space.json.
The report lists, per file, the entities by type and the relationships, and
ends with the issues found (missing keys, evidence not found in the text).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rag4c.pipeline.stages.graph_reading import ENTITY_KEYS, read_raw_graph  # noqa: E402

_TYPE_ORDER = list(ENTITY_KEYS)


def _resolve(path: Path) -> Path:
    vs = path / "02_vector_space.json"
    if vs.exists():
        return Path(json.loads(vs.read_text(encoding="utf-8"))["status"]["output_dir"])
    return path


def _fmt_attrs(attrs: dict, skip_none: bool = True) -> str:
    parts = []
    for k, v in attrs.items():
        if k == "evidence":
            continue
        if skip_none and v.lower() in {"none", "unknown"}:
            continue
        parts.append(f"{k}={v}")
    return " ; ".join(parts)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path)
    ap.add_argument("--json", type=Path, help="also write all records as JSON")
    ap.add_argument("--all-keys", action="store_true", help="also print keys whose value is none/unknown")
    ap.add_argument("--evidence", action="store_true", help="print the evidence of every record")
    ap.add_argument("--system-descriptions", nargs="*", default=[], help="for merged inputs: file names")
    ap.add_argument("--glossaries", nargs="*", default=[], help="for merged inputs: file names")
    args = ap.parse_args()

    out_dir = _resolve(args.path)
    records = read_raw_graph(out_dir, args.system_descriptions, args.glossaries)
    by_file = defaultdict(list)
    for r in records:
        by_file[r.file].append(r)

    print(f"# Raw records from {out_dir}\n")
    counts = Counter((r.kind, r.type) for r in records)
    print("Totals: " + ", ".join(f"{t or '?'} {n}" for (_, t), n in sorted(counts.items())) + "\n")

    for file in sorted(by_file):
        recs = by_file[file]
        units = sorted({r.text_unit_id for r in recs})
        print(f"## {file}  ({len(units)} text unit{'s' if len(units) != 1 else ''})\n")
        ents = [r for r in recs if r.kind == "entity"]
        ents.sort(key=lambda r: (_TYPE_ORDER.index(r.type) if r.type in _TYPE_ORDER else 99, r.name))
        for r in ents:
            flag = "  !" if r.issues else ""
            print(f"- {r.type:<11} {r.name}: {_fmt_attrs(r.attributes, not args.all_keys)}{flag}")
            if args.evidence:
                print(f"    evidence: {r.attributes.get('evidence', '')}")
        print()
        rels = sorted((r for r in recs if r.kind == "relationship"), key=lambda r: (r.type, r.source, r.target))
        for r in rels:
            flag = "  !" if r.issues else ""
            attrs = _fmt_attrs(r.attributes, not args.all_keys)
            print(f"- {r.type or '?':<14} {r.source} -> {r.target}{': ' + attrs if attrs else ''}{flag}")
            if args.evidence:
                print(f"    evidence: {r.attributes.get('evidence', '')}")
        print()

    issues = [r for r in records if r.issues]
    print(f"## Issues ({len(issues)})\n")
    for r in issues:
        label = f"{r.type} {r.name}" if r.kind == "entity" else f"{r.type} {r.source} -> {r.target}"
        print(f"- [{r.file}] {label}: {'; '.join(r.issues)}")

    if args.json:
        args.json.write_text(json.dumps([r.to_dict() for r in records], indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nWrote {len(records)} records to {args.json}")


if __name__ == "__main__":
    main()
