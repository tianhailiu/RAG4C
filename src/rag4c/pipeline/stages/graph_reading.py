"""Stage 03, first part: read GraphRAG's raw graph snapshot.

GraphRAG groups the extracted records before it summarises them: entities by
``(title, type)`` and relationships by ``(source, target)``. The raw snapshot
(``raw_entities.parquet``, ``raw_relationships.parquet``) keeps, per group, two
aligned lists: ``description`` (one per extracted record, unsummarised) and
``text_unit_ids`` (the text unit of each record). Exploding the two lists
together gives back one record per text unit, which is what this module
returns.

Descriptions follow the record format of ``prompts/extract_graph.txt``:
``key=value ; key=value ; ... ; evidence=<verbatim text>``. Relationship
descriptions start with the relationship type: ``HAS_OBSERVABLE: stated=yes ;
evidence=...``. Nothing is guessed: missing keys and evidence that cannot be
found in the text unit are reported as issues.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

# Keys per record type, in the order the prompt asks for them.
ENTITY_KEYS: Dict[str, List[str]] = {
    "SYSTEM": ["definition", "parts_complete", "evidence"],
    "OBSERVABLE": [
        "term", "kind", "statistic", "aggregation", "over", "state", "scope",
        "symbol", "unit_as_written", "enum_type", "definition", "evidence",
    ],
    "REQUIREMENT": ["modality", "when", "when_text", "then", "evidence"],
    "RELATION": ["expression", "symbols", "when", "when_text", "evidence"],
    "ENUMTYPE": ["values", "evidence"],
}
RELATIONSHIP_KEYS: Dict[str, List[str]] = {
    "CONTAINS": ["multiplicity", "identical", "evidence"],
    "CARRIES": ["evidence"],
    "HAS_OBSERVABLE": ["stated", "evidence"],
    "COVERS": ["evidence"],
    "PRODUCES": ["evidence"],
    "CONSUMES": ["evidence"],
}

_EVIDENCE = re.compile(r"(?:^|\s;\s*|;)\s*evidence\s*=")
_REL_TYPE = re.compile(r"^\s*([A-Z][A-Z_]*)\s*:\s*")
_KEY = re.compile(r"^([a-z_]+)\s*=(.*)$", re.DOTALL)


@dataclass
class RawRecord:
    """One extracted record in one text unit."""

    kind: str  # "entity" or "relationship"
    file: str
    text_unit_id: str
    # entity: name and type; relationship: source, target and type
    name: str = ""
    type: str = ""
    source: str = ""
    target: str = ""
    description: str = ""
    attributes: Dict[str, str] = field(default_factory=dict)
    evidence_span: Optional[List[int]] = None
    issues: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        d: Dict[str, object] = {"kind": self.kind, "file": self.file, "text_unit_id": self.text_unit_id}
        if self.kind == "entity":
            d.update(name=self.name, type=self.type)
        else:
            d.update(source=self.source, target=self.target, type=self.type)
        d.update(attributes=self.attributes, evidence_span=self.evidence_span, issues=self.issues)
        return d


def parse_attributes(text: str) -> Dict[str, str]:
    """Parse ``key=value ; ... ; evidence=...`` into a dict.

    ``evidence`` takes the rest of the line. A segment without ``key=`` is
    appended to the previous value, so a stray ``;`` inside a value is kept.
    """
    text = (text or "").strip()
    evidence: Optional[str] = None
    m = _EVIDENCE.search(text)
    if m:
        evidence = text[m.end():].strip()
        text = text[: m.start()]
    attrs: Dict[str, str] = {}
    last: Optional[str] = None
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        km = _KEY.match(part)
        if km:
            last = km.group(1)
            attrs[last] = km.group(2).strip()
        elif last is not None:
            attrs[last] = f"{attrs[last]}; {part}"
        else:
            attrs.setdefault("_unparsed", part)
    if evidence is not None:
        attrs["evidence"] = evidence
    return attrs


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def locate_evidence(evidence: str, text: str) -> Optional[List[int]]:
    """Character span of ``evidence`` in ``text``, ignoring case and spacing."""
    if not evidence or evidence.lower() == "none":
        return None
    words = [re.escape(w) for w in evidence.split()]
    if not words:
        return None
    m = re.search(r"\s+".join(words), text or "", flags=re.IGNORECASE)
    return [m.start(), m.end()] if m else None


def _explode(df: pd.DataFrame) -> pd.DataFrame:
    """One row per (record, text unit) from the aligned list columns."""
    if df.empty:
        return df
    df = df.copy()
    lengths_ok = df["description"].map(len) == df["text_unit_ids"].map(len)
    if not bool(lengths_ok.all()):
        raise ValueError("raw snapshot: description and text_unit_ids lists differ in length")
    return df.explode(["description", "text_unit_ids"], ignore_index=True)


def _text_unit_files(output_dir: Path) -> Dict[str, Dict[str, str]]:
    """Map text unit id -> {file, text}."""
    tu = pd.read_parquet(output_dir / "text_units.parquet")
    docs = pd.read_parquet(output_dir / "documents.parquet")
    titles = dict(zip(docs["id"], docs["title"]))
    out: Dict[str, Dict[str, str]] = {}
    for _, row in tu.iterrows():
        doc_id = row.get("document_id")
        if doc_id is None and "document_ids" in tu.columns:
            ids = list(row["document_ids"])
            doc_id = ids[0] if ids else None
        out[row["id"]] = {"file": str(titles.get(doc_id, doc_id)), "text": row["text"]}
    return out


def read_raw_graph(output_dir: Path) -> List[RawRecord]:
    """Read the raw snapshot of a GraphRAG output directory."""
    output_dir = Path(output_dir)
    for name in ("raw_entities.parquet", "raw_relationships.parquet"):
        if not (output_dir / name).exists():
            raise FileNotFoundError(
                f"{name} not found in {output_dir}; run GraphRAG with snapshots.raw_graph=true"
            )
    units = _text_unit_files(output_dir)
    records: List[RawRecord] = []

    ents = _explode(pd.read_parquet(output_dir / "raw_entities.parquet"))
    for _, row in ents.iterrows():
        unit = units.get(row["text_unit_ids"], {"file": "?", "text": ""})
        rec = RawRecord(
            kind="entity", file=unit["file"], text_unit_id=row["text_unit_ids"],
            name=row["title"], type=row["type"], description=row["description"],
        )
        rec.attributes = parse_attributes(rec.description)
        expected = ENTITY_KEYS.get(rec.type)
        if expected is None:
            rec.issues.append(f"unknown entity type {rec.type}")
        else:
            missing = [k for k in expected if k not in rec.attributes]
            if missing:
                rec.issues.append("missing keys: " + ", ".join(missing))
        _check_evidence(rec, unit["text"])
        records.append(rec)

    rels = _explode(pd.read_parquet(output_dir / "raw_relationships.parquet"))
    for _, row in rels.iterrows():
        unit = units.get(row["text_unit_ids"], {"file": "?", "text": ""})
        desc = row["description"]
        rec = RawRecord(
            kind="relationship", file=unit["file"], text_unit_id=row["text_unit_ids"],
            source=row["source"], target=row["target"], description=desc,
        )
        m = _REL_TYPE.match(desc or "")
        if m:
            rec.type = m.group(1)
            rec.attributes = parse_attributes(desc[m.end():])
        else:
            rec.attributes = parse_attributes(desc)
            rec.issues.append("no relationship type prefix")
        expected = RELATIONSHIP_KEYS.get(rec.type)
        if expected is None and rec.type:
            rec.issues.append(f"unknown relationship type {rec.type}")
        elif expected:
            missing = [k for k in expected if k not in rec.attributes]
            if missing:
                rec.issues.append("missing keys: " + ", ".join(missing))
        _check_evidence(rec, unit["text"])
        records.append(rec)
    return records


def _check_evidence(rec: RawRecord, text: str) -> None:
    ev = rec.attributes.get("evidence")
    if not ev:
        return
    rec.evidence_span = locate_evidence(ev, text)
    if rec.evidence_span is None:
        rec.issues.append("evidence not found verbatim in text unit")
