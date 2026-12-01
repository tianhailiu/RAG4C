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
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

from .merging import assign_sections, unit_sections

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
    # GraphRAG's document; differs from file if the input files were merged (stage 02)
    document: str = ""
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
    texts = dict(zip(docs["id"], docs["text"])) if "text" in docs.columns else {}
    out: Dict[str, Dict[str, str]] = {}
    for _, row in tu.iterrows():
        doc_id = row.get("document_id")
        if doc_id is None and "document_ids" in tu.columns:
            ids = list(row["document_ids"])
            doc_id = ids[0] if ids else None
        out[row["id"]] = {"file": str(titles.get(doc_id, doc_id)), "text": row["text"],
                          "sections": unit_sections(row["text"], texts.get(doc_id) or row["text"])}
    return out


def read_raw_graph(output_dir: Path, system_descriptions: Sequence[str] = (),
                   glossaries: Sequence[str] = ()) -> List[RawRecord]:
    """Read the raw snapshot of a GraphRAG output directory.

    The file names are only needed if the input files were merged (see .merging).
    """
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
            kind="entity", file=unit["file"], document=unit["file"], text_unit_id=row["text_unit_ids"],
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
            kind="relationship", file=unit["file"], document=unit["file"], text_unit_id=row["text_unit_ids"],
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

    for tu, unit in units.items():
        if unit.get("sections"):
            assign_sections([r for r in records if r.text_unit_id == tu], unit["sections"], unit["text"],
                            system_descriptions, glossaries)
    return records


def _check_evidence(rec: RawRecord, text: str) -> None:
    ev = rec.attributes.get("evidence")
    if not ev:
        return
    rec.evidence_span = locate_evidence(ev, text)
    if rec.evidence_span is None:
        rec.issues.append("evidence not found verbatim in text unit")


# ======================================================================
# Second part: occurrences, system structure and statements
# ======================================================================
#
# Stage 03 stays local to each text unit: it resolves names only against
# records of the same text unit, and it does not align anything across
# files. Owners are recorded as the HAS_OBSERVABLE edges the LLM wrote; the
# owner rules that need the structure of other files (total over a part,
# root default) are applied by alignment (stage 05).

from ..utils.expr_parser import (  # noqa: E402
    BOOL,
    TERM,
    Compare,
    Name,
    Num,
    ParseError,
    names as formula_names,
    parse_formula,
    walk,
)

_NONE = {"", "none", "null", "n/a"}
STATISTICS = {"max", "min", "mean", "nominal", "rated"}
AGGREGATIONS = {"per_instance", "total"}
MODALITIES = {"shall", "fact", "test"}
TRI_STATE = {"yes", "no", "unknown"}


def _val(attrs: Dict[str, str], key: str) -> Optional[str]:
    """Attribute value, with none/unknown-style placeholders as None."""
    v = attrs.get(key)
    if v is None or v.strip().lower() in _NONE:
        return None
    return v.strip()


def _provenance(rec: RawRecord) -> Dict[str, object]:
    return {
        "file": rec.file,
        "text_unit_id": rec.text_unit_id,
        "evidence": rec.attributes.get("evidence"),
        "span": rec.evidence_span,
    }


@dataclass
class _Unit:
    """Records of one text unit, indexed by lower-case name."""

    file: str
    text_unit_id: str
    label: str  # "fcs" or "fcs#2" if the file has several text units
    systems: Dict[str, RawRecord] = field(default_factory=dict)
    observables: Dict[str, RawRecord] = field(default_factory=dict)
    enum_types: Dict[str, RawRecord] = field(default_factory=dict)
    requirements: List[RawRecord] = field(default_factory=list)
    relations: List[RawRecord] = field(default_factory=list)
    edges: List[RawRecord] = field(default_factory=list)

    def oid(self, name: str) -> str:
        return f"{self.label}:{name}"


def _units(records: List[RawRecord]) -> List[_Unit]:
    order: Dict[str, List[str]] = {}
    for r in records:
        doc = r.document or r.file
        order.setdefault(doc, [])
        if r.text_unit_id not in order[doc]:
            order[doc].append(r.text_unit_id)
    units: Dict[str, _Unit] = {}
    for file, tus in order.items():
        stem = Path(file).stem
        for i, tu in enumerate(tus, start=1):
            label = stem if len(tus) == 1 else f"{stem}#{i}"
            units[tu] = _Unit(file=file, text_unit_id=tu, label=label)
    for r in records:
        u = units[r.text_unit_id]
        if r.kind == "relationship":
            u.edges.append(r)
            continue
        index = {"SYSTEM": u.systems, "OBSERVABLE": u.observables, "ENUMTYPE": u.enum_types}.get(r.type)
        if index is not None:
            key = r.name.lower()
            if key in index:
                r.issues.append(f"duplicate {r.type} record in one text unit; the first is used")
            else:
                index[key] = r
        elif r.type == "REQUIREMENT":
            u.requirements.append(r)
        elif r.type == "RELATION":
            u.relations.append(r)
    return list(units.values())


def _parse_scope(text: Optional[str], issues: List[str]) -> List[Dict[str, str]]:
    if not text:
        return []
    items = []
    for part in re.split(r"[,\s]+", text.strip()):
        if not part:
            continue
        if part[0] in "+-" and len(part) > 1:
            items.append({"sign": part[0], "item": part[1:].lower()})
        else:
            issues.append(f"scope item {part!r} has no + or - sign")
    return items


def _enum_values(rec: RawRecord) -> List[str]:
    v = _val(rec.attributes, "values")
    return [x.strip() for x in v.split(",") if x.strip()] if v else []


def _system(u: _Unit, rec: RawRecord) -> Dict[str, object]:
    issues = list(rec.issues)
    pc = _val(rec.attributes, "parts_complete") or "unknown"
    if pc not in TRI_STATE:
        issues.append(f"parts_complete={pc!r} is not yes, no or unknown")
    return {
        "id": u.oid(rec.name.lower()),
        "name": rec.name.lower(),
        "definition": _val(rec.attributes, "definition"),
        "parts_complete": pc,
        "provenance": _provenance(rec),
        "issues": issues,
    }


def _occurrence(u: _Unit, rec: RawRecord) -> Dict[str, object]:
    a = rec.attributes
    issues = list(rec.issues)
    statistic = _val(a, "statistic")
    if statistic and statistic not in STATISTICS:
        issues.append(f"statistic={statistic!r} is not one of {sorted(STATISTICS)}")
    aggregation = _val(a, "aggregation")
    if aggregation and aggregation not in AGGREGATIONS:
        issues.append(f"aggregation={aggregation!r} is not per_instance, total or none")
    over = _val(a, "over")
    over_id = None
    if over:
        if aggregation != "total":
            issues.append("over is given but aggregation is not total")
        if over.lower() in u.systems:
            over_id = u.oid(over.lower())
        else:
            issues.append(f"over={over!r} is not a SYSTEM of this text unit")
    elif aggregation == "total":
        issues.append("aggregation=total without over")
    enum_type = _val(a, "enum_type")
    enum_type_id = None
    if enum_type:
        if enum_type.lower() in u.enum_types:
            enum_type_id = u.oid(enum_type.lower())
        else:
            issues.append(f"enum_type={enum_type!r} is not an ENUMTYPE of this text unit")

    owners = []
    for e in u.edges:
        if e.type == "HAS_OBSERVABLE" and e.target.lower() == rec.name.lower():
            stated = _val(e.attributes, "stated")
            if stated not in {"yes", "no"}:
                issues.append(f"HAS_OBSERVABLE from {e.source.lower()} has stated={stated!r}")
            if e.source.lower() not in u.systems:
                issues.append(f"HAS_OBSERVABLE from {e.source.lower()}, which is not a SYSTEM of this text unit")
                continue
            owners.append({"system": u.oid(e.source.lower()), "stated": stated,
                           "evidence": e.attributes.get("evidence")})
    if len(owners) > 1:
        issues.append("several HAS_OBSERVABLE edges: " + ", ".join(o["system"] for o in owners))

    return {
        "id": u.oid(rec.name.lower()),
        "name": rec.name.lower(),
        "term": _val(a, "term"),
        "kind": _val(a, "kind"),
        "statistic": statistic,
        "aggregation": aggregation,
        "over": over_id,
        "state": _val(a, "state"),
        "scope": _parse_scope(_val(a, "scope"), issues),
        "symbol": _val(a, "symbol"),
        "unit_as_written": _val(a, "unit_as_written"),
        "enum_type": enum_type_id,
        "definition": _val(a, "definition"),
        "owner_edges": owners,
        "provenance": _provenance(rec),
        "issues": issues,
    }


def _edge_records(u: _Unit) -> Tuple[List[Dict[str, object]], List[Dict[str, object]]]:
    contains, carries = [], []
    for e in u.edges:
        if e.type not in {"CONTAINS", "CARRIES"}:
            continue
        issues = list(e.issues)
        src, dst = e.source.lower(), e.target.lower()
        for end in (src, dst):
            if end not in u.systems:
                issues.append(f"{end} is not a SYSTEM of this text unit")
        rec: Dict[str, object] = {"provenance": _provenance(e), "issues": issues}
        if e.type == "CONTAINS":
            mult = _val(e.attributes, "multiplicity")
            m: Optional[int] = None
            if mult is not None:
                if re.fullmatch(r"\d+", mult) and int(mult) > 0:
                    m = int(mult)
                else:
                    issues.append(f"multiplicity={mult!r} is not a positive integer")
            identical = _val(e.attributes, "identical") or "unknown"
            if identical not in TRI_STATE:
                issues.append(f"identical={identical!r} is not yes, no or unknown")
            rec = {"whole": u.oid(src), "part": u.oid(dst), "multiplicity": m,
                   "identical": identical, **rec}
            contains.append(rec)
        else:
            rec = {"carrier": u.oid(src), "load": u.oid(dst), **rec}
            carries.append(rec)
    return contains, carries


class _Resolver:
    """Resolves the names of a formula within one text unit."""

    def __init__(self, u: _Unit, symbols: Optional[Dict[str, Dict[str, object]]] = None):
        self.u = u
        self.symbols = symbols or {}
        self.enum_values: Dict[str, List[str]] = {}
        for key, rec in u.enum_types.items():
            for v in _enum_values(rec):
                self.enum_values.setdefault(v.upper(), []).append(u.oid(key))

    def binding(self, name: str) -> Dict[str, object]:
        if name in self.symbols:
            return self.symbols[name]
        candidates = []
        if name.lower() in self.u.observables:
            candidates.append({"kind": "occurrence", "target": self.u.oid(name.lower())})
        if name.upper() in self.enum_values:
            candidates.append({"kind": "enum_value", "value": name.upper(),
                               "enum_types": self.enum_values[name.upper()]})
        if len(candidates) == 1:
            return candidates[0]
        if not candidates:
            return {"kind": "unresolved"}
        return {"kind": "ambiguous", "candidates": candidates}


def _formula(text: Optional[str], resolver: _Resolver, what: str, issues: List[str],
             occurrences: Dict[str, Dict[str, object]]) -> Optional[Dict[str, object]]:
    if text is None:
        return None
    try:
        expr = parse_formula(text, BOOL)
    except ParseError as err:
        issues.append(f"{what}: {err}")
        return {"text": text, "formula": None, "bindings": {}}
    bindings = {n: resolver.binding(n) for n in sorted(formula_names(expr))}
    for n, b in bindings.items():
        if b["kind"] in {"unresolved", "ambiguous"}:
            issues.append(f"{what}: name {n!r} is {b['kind']}")
    # An enumeration value compared with an enumerated observable must be one
    # of that observable's values.
    for node in walk(expr):
        if not (isinstance(node, Compare) and node.op in {"=", "!="}):
            continue
        for obs, val in ((node.left, node.right), (node.right, node.left)):
            if not (isinstance(obs, Name) and isinstance(val, Name)):
                continue
            bo, bv = bindings.get(obs.id, {}), bindings.get(val.id, {})
            if bo.get("kind") == "occurrence" and bv.get("kind") == "enum_value":
                et = occurrences.get(bo["target"], {}).get("enum_type")
                if et not in bv["enum_types"]:
                    issues.append(f"{what}: {val.id} is not a value of the enumeration of {obs.id}")
    return {"text": text, "formula": str(expr), "bindings": bindings}


def _symbol_table(u: _Unit, text: Optional[str], issues: List[str]) -> Dict[str, Dict[str, object]]:
    table: Dict[str, Dict[str, object]] = {}
    if not text:
        return table
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        sym, sep, binding = part.partition(":")
        sym, binding = sym.strip(), binding.strip()
        if not sep or not sym or not binding:
            issues.append(f"symbols: cannot read {part!r} as symbol:binding")
            continue
        try:
            b = parse_formula(binding, TERM)
        except ParseError as err:
            issues.append(f"symbols: binding of {sym}: {err}")
            continue
        if isinstance(b, Num):
            table[sym] = {"kind": "constant", "value": b.value, "unit": b.unit}
        elif isinstance(b, Name) and b.id.lower() in u.observables:
            table[sym] = {"kind": "occurrence", "target": u.oid(b.id.lower())}
        else:
            issues.append(f"symbols: {sym} is bound to {binding!r}, which is neither an OBSERVABLE "
                          "of this text unit nor a constant")
            table[sym] = {"kind": "unresolved", "text": binding}
    return table


def _covers(u: _Unit, req_name: str) -> List[str]:
    return sorted(u.oid(e.target.lower()) for e in u.edges
                  if e.type == "COVERS" and e.source.upper() == req_name.upper()
                  and e.target.lower() in u.observables)


@dataclass
class GraphReading:
    """Result of stage 03."""

    systems: List[Dict[str, object]]
    contains: List[Dict[str, object]]
    carries: List[Dict[str, object]]
    enum_types: List[Dict[str, object]]
    occurrences: List[Dict[str, object]]
    requirements: List[Dict[str, object]]
    relations: List[Dict[str, object]]

    def all_records(self) -> List[Dict[str, object]]:
        return (self.systems + self.contains + self.carries + self.enum_types
                + self.occurrences + self.requirements + self.relations)

    def issues(self) -> List[str]:
        out = []
        for r in self.all_records():
            label = r.get("id") or "{} -> {}".format(r.get("whole") or r.get("carrier"),
                                                     r.get("part") or r.get("load"))
            out += [f"{label}: {i}" for i in r.get("issues", [])]
        return out


def build_graph_reading(records: List[RawRecord]) -> GraphReading:
    """Turn raw records into occurrences, structure and statements."""
    g = GraphReading([], [], [], [], [], [], [])
    for u in _units(records):
        g.systems += [_system(u, r) for r in u.systems.values()]
        contains, carries = _edge_records(u)
        g.contains += contains
        g.carries += carries
        g.enum_types += [{"id": u.oid(k), "name": k, "values": _enum_values(r),
                          "provenance": _provenance(r), "issues": list(r.issues)}
                         for k, r in u.enum_types.items()]
        occ = {o["id"]: o for o in (_occurrence(u, r) for r in u.observables.values())}
        g.occurrences += list(occ.values())

        for r in u.requirements:
            issues = list(r.issues)
            modality = _val(r.attributes, "modality")
            if modality not in MODALITIES:
                issues.append(f"modality={modality!r} is not shall, fact or test")
            resolver = _Resolver(u)
            then = _formula(_val(r.attributes, "then"), resolver, "then", issues, occ)
            if then is None:
                issues.append("then is missing")
            g.requirements.append({
                "id": r.name,
                "file": r.file,
                "modality": modality,
                "when": _formula(_val(r.attributes, "when"), resolver, "when", issues, occ),
                "when_text": _val(r.attributes, "when_text"),
                "then": then,
                "covers": _covers(u, r.name),
                "provenance": _provenance(r),
                "issues": issues,
            })

        for r in u.relations:
            issues = list(r.issues)
            symbols = _symbol_table(u, _val(r.attributes, "symbols"), issues)
            expression = _formula(_val(r.attributes, "expression"), _Resolver(u, symbols),
                                  "expression", issues, occ)
            if expression is None:
                issues.append("expression is missing")
            req = re.sub(r"_R\d+$", "", r.name)
            g.relations.append({
                "id": r.name,
                "file": r.file,
                "requirement": req if any(q.name == req for q in u.requirements) else None,
                "expression": expression,
                "symbols": symbols,
                "when": _formula(_val(r.attributes, "when"), _Resolver(u), "when", issues, occ),
                "when_text": _val(r.attributes, "when_text"),
                "provenance": _provenance(r),
                "issues": issues,
            })

    _deduplicate_requirements(g)
    return g


def _deduplicate_requirements(g: GraphReading) -> None:
    """A requirement in two overlapping text units is kept once if both agree."""
    by_id: Dict[str, List[Dict[str, object]]] = {}
    for r in g.requirements:
        by_id.setdefault(str(r["id"]), []).append(r)
    kept = []
    for rid, recs in by_id.items():
        if len(recs) == 1:
            kept += recs
            continue
        files = {r["file"] for r in recs}
        keyset = {(str((r["then"] or {}).get("formula")), str((r["when"] or {}).get("formula")))
                  for r in recs}
        if len(files) == 1 and len(keyset) == 1:
            first = recs[0]
            first["provenance"]["also_in_text_units"] = [r["provenance"]["text_unit_id"] for r in recs[1:]]
            kept.append(first)
        else:
            why = "in several files" if len(files) > 1 else "with different formulas in overlapping text units"
            for r in recs:
                r["issues"].append(f"requirement {rid} appears {why}")
            kept += recs
    g.requirements = kept


def read_graph(output_dir: Path, system_descriptions: Sequence[str] = (),
               glossaries: Sequence[str] = ()) -> GraphReading:
    """Stage 03: read GraphRAG's raw snapshot in ``output_dir``."""
    return build_graph_reading(read_raw_graph(output_dir, system_descriptions, glossaries))


def write_graph_reading(g: GraphReading, out_dir: Path) -> Dict[str, Path]:
    """Write 03_structure.json, 03_occurrences.json and 03_statements.json."""
    import json

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "structure": (out_dir / "03_structure.json",
                      {"systems": g.systems, "contains": g.contains, "carries": g.carries,
                       "enum_types": g.enum_types}),
        "occurrences": (out_dir / "03_occurrences.json", {"occurrences": g.occurrences}),
        "statements": (out_dir / "03_statements.json",
                       {"requirements": g.requirements, "relations": g.relations}),
    }
    for path, data in files.values():
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return {k: p for k, (p, _) in files.items()}
