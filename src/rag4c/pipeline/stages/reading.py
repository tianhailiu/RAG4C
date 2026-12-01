"""Stage 03: read GraphRAG's raw records (prompts/extract_graph_implicit.txt).

Reading is local to each text unit: names in formulas are resolved only against
the records of the same text unit; alignment connects the text units later.

The description of a system is a text, that of an observable a text with its SI
unit in brackets; requirements and relations have keys. The LLM writes free text,
so the keys are read tolerantly: ``key:`` or ``key=``, and with a report ``key>``. Whatever is repaired,
missing or unreadable is listed in ``issues``; nothing is dropped silently.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import pandas as pd

from ..utils.expr_parser import BOOL, Compare, Expr, ParseError, names, parse_formula, walk
from .merging import Section, _at, _closest, _mentions, unit_sections

ENTITY_KEYS: Dict[str, Tuple[str, ...]] = {
    "SYSTEM": ("definition",),
    "OBSERVABLE": ("definition", "unit"),
    "REQUIREMENT": ("when", "then", "evidence"),
    "RELATION": ("expression", "origin", "evidence"),
}
RELATIONSHIP_KEYS: Dict[str, Tuple[str, ...]] = {
    "CONTAINS": ("multiplicity",),
    "CARRIES": (),
    "HAS_OBSERVABLE": (),
}
OPTIONAL_KEYS = {"when"}  # absent: the statement always applies
_IDENTIFIER = re.compile(r"^([A-Z][A-Z0-9]*-\d+)\b[ \t]*[:.)]?[ \t]*(.*)$", re.MULTILINE)  # AB-01: ...
_REL_TYPE = re.compile(r"^\s*([A-Z][A-Z_]*)\s*:?\s*")
_NUMBER_WORDS = {w: i for i, w in enumerate(
    "one two three four five six seven eight nine ten eleven twelve".split(), 1)}


# ---------------------------------------------------------------- records

@dataclass
class System:
    id: str
    name: str
    definition: Optional[str]
    files: List[str]


@dataclass
class Observable:
    id: str
    name: str
    definition: Optional[str]
    unit: Optional[str]  # SI unit given by the LLM
    owners: List[str] = field(default_factory=list)  # system ids (HAS_OBSERVABLE)
    files: List[str] = field(default_factory=list)  # of the statements that use it
    created: bool = False  # used in a formula, but the LLM wrote no record


@dataclass
class Requirement:
    id: str  # identifier in the text
    unit_id: str  # text unit
    condition: Optional[Expr]  # ``when`` as a formula over observables
    scenario: Optional[str]  # ``when`` as text, if it is not such a formula
    then: Optional[Expr]  # None: no numerical constraint, or unreadable
    bindings: Dict[str, str]  # name in the formulas -> observable id
    evidence: Optional[str]
    file: str
    unreadable: bool = False  # ``then`` is missing or not a formula


@dataclass
class Relation:
    id: str
    unit_id: str
    expression: Optional[Expr]
    origin: str  # stated | implicit
    bindings: Dict[str, str]
    evidence: Optional[str]
    file: str
    verbatim: bool = False  # the evidence is a quote from the text


@dataclass
class Part:
    whole: str
    part: str
    multiplicity: Optional[int]


@dataclass
class Load:
    carrier: str
    item: str


@dataclass
class Reading:
    systems: List[System] = field(default_factory=list)
    observables: List[Observable] = field(default_factory=list)
    requirements: List[Requirement] = field(default_factory=list)
    relations: List[Relation] = field(default_factory=list)
    parts: List[Part] = field(default_factory=list)
    loads: List[Load] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)  # identifiers in the text without a requirement
    missing_numeric: List[str] = field(default_factory=list)  # those with a number in their text
    issues: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        def plain(rec) -> Dict[str, object]:
            d = {k: getattr(rec, k) for k in rec.__dataclass_fields__}
            return {k: str(v) if k in ("condition", "then", "expression") and v is not None else v
                    for k, v in d.items()}

        return {k: [plain(r) for r in getattr(self, k)]
                for k in ("systems", "observables", "requirements", "relations")} | {
            "parts": [asdict(p) for p in self.parts], "loads": [asdict(x) for x in self.loads],
            "missing": self.missing, "missing_numeric": self.missing_numeric, "issues": self.issues}


# ---------------------------------------------------------------- attributes

def parse_attributes(text: Optional[str], keys: Iterable[str]) -> Tuple[Dict[str, str], List[str]]:
    """``key: value ; key: value`` -> ({key: value}, issues). ``evidence`` takes the rest."""
    text = (text or "").strip()
    keys = tuple(keys)
    issues: List[str] = []
    if not keys:
        return {}, [f"unexpected text {text!r}"] if text and text.lower() != "none" else []
    attrs: Dict[str, str] = {}
    if text.endswith(")") and text.count(")") > text.count("("):  # the end of the record, left by GraphRAG
        text = text[:-1].rstrip()
        issues.append("repaired: stray ) at the end")
    found = []
    for m in re.finditer(rf"(?:^|;)\s*({'|'.join(keys)})\s*([:=>])\s*", text):
        found.append(m)
        if m.group(1) == "evidence":
            break
    lead = text[: found[0].start()].strip() if found else text
    if lead:
        if keys[0] == "definition" and (not found or found[0].group(1) != "definition"):
            attrs["definition"] = lead
            issues.append("repaired: definition without its key")
        else:
            issues.append(f"unreadable text {lead!r}")
    for i, m in enumerate(found):
        key, sep = m.groups()
        end = found[i + 1].start() if i + 1 < len(found) else len(text)
        if key in attrs:
            issues.append(f"key {key} written twice, first value kept")
            continue
        attrs[key] = text[m.end():end].strip()
        if sep == ">":
            issues.append(f"repaired: {key}{sep} read as {key}:")
    missing = [k for k in keys if k not in attrs and k not in OPTIONAL_KEYS]
    if missing:
        issues.append("missing keys: " + ", ".join(missing))
    return attrs, issues


def parse_text(text: Optional[str], unit: bool) -> Tuple[Dict[str, str], List[str]]:
    """``Mass of the lid [kg]``, or the keys ``definition`` and ``unit``."""
    text = (text or "").strip()
    keys = ("definition", "unit") if unit else ("definition",)
    if re.match(r"(definition|unit)\s*[:=>]", text):
        return parse_attributes(text, keys)
    issues: List[str] = []
    if text.endswith(")") and text.count(")") > text.count("("):
        text = text[:-1].rstrip()
        issues.append("repaired: stray ) at the end")
    if not unit:
        return {"definition": text}, issues
    m = re.fullmatch(r"(.*?)\s*\[([^\[\]]*)\]\s*\.?", text, re.DOTALL)
    if m is None:
        return parse_attributes(text, keys) if re.search(r";\s*unit\s*[:=>]", text) else (
            {"definition": text}, issues + ["no unit in brackets"])
    return {"definition": m.group(1), "unit": m.group(2)}, issues


def _value(attrs: Dict[str, str], key: str) -> Optional[str]:
    v = attrs.get(key, "").strip()
    return None if not v or v.lower() == "none" else v


def _multiplicity(text: Optional[str]) -> Optional[int]:
    t = (text or "").strip().lower()
    return int(t) if t.isdigit() and int(t) > 0 else _NUMBER_WORDS.get(t)


def _located(evidence: str, text: str) -> Optional[int]:
    """Position of ``evidence`` in ``text``, ignoring case and spacing."""
    m = re.search(r"\s+".join(re.escape(w) for w in evidence.split()), text, re.IGNORECASE)
    return m.start() if m else None


# ---------------------------------------------------------------- text units

@dataclass
class _Unit:
    label: str
    file: str  # of the document
    text: str
    sections: List[Section]  # of a merged document
    systems: Dict[str, str] = field(default_factory=dict)  # lower-case name -> id
    observables: Dict[str, Observable] = field(default_factory=dict)

    def id(self, name: str) -> str:
        return f"{self.label}:{name.lower()}"

    def file_of(self, evidence: Optional[str]) -> Optional[str]:
        if not self.sections:
            return self.file
        if not evidence:
            return None
        pos = _located(evidence, self.text)
        return _at(self.sections, pos) if pos is not None else _closest(self.sections, self.text, evidence)

    def file_of_identifier(self, ident: str) -> Optional[str]:
        if not self.sections:
            return self.file
        m = re.search(rf"^{re.escape(ident)}\b", self.text, re.MULTILINE | re.IGNORECASE)
        return _at(self.sections, m.start()) if m else None

    def files_mentioning(self, name: str) -> List[str]:
        if not self.sections:
            return [self.file]
        return [f for s, e, f in self.sections if _mentions(self.text[s:e], name)]


def _units(output_dir: Path) -> Dict[str, _Unit]:
    tu = pd.read_parquet(output_dir / "text_units.parquet")
    docs = pd.read_parquet(output_dir / "documents.parquet")
    doc = {d["id"]: (str(d["title"]), d["text"]) for _, d in docs.iterrows()}
    out: Dict[str, _Unit] = {}
    count: Dict[str, int] = {}
    for _, row in tu.iterrows():
        title, text = doc.get(row["document_id"], (str(row["document_id"]), row["text"]))
        stem = Path(title).stem
        count[stem] = count.get(stem, 0) + 1
        label = stem if count[stem] == 1 else f"{stem}#{count[stem]}"
        out[row["id"]] = _Unit(label, title, row["text"], unit_sections(row["text"], text))
    return out


def _rows(path: Path) -> pd.DataFrame:
    """One row per (record, text unit)."""
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; run GraphRAG with snapshots.raw_graph=true")
    df = pd.read_parquet(path)
    if df.empty:
        return df
    if not bool((df["description"].map(len) == df["text_unit_ids"].map(len)).all()):
        raise ValueError(f"{path.name}: description and text_unit_ids lists differ in length")
    return df.explode(["description", "text_unit_ids"], ignore_index=True)


# ---------------------------------------------------------------- reading

class _Reader:
    def __init__(self, output_dir: Path):
        self.units = _units(output_dir)
        self.ents = _rows(output_dir / "raw_entities.parquet")
        self.rels = _rows(output_dir / "raw_relationships.parquet")
        self.out = Reading()

    def issue(self, unit: _Unit, record: str, text: str) -> None:
        self.out.issues.append(f"{unit.label}: {record}: {text}")

    def formula(self, unit: _Unit, record: str, key: str, text: Optional[str]) -> Optional[Expr]:
        if text is None:
            return None
        try:
            return parse_formula(text, BOOL)
        except ParseError as err:
            self.issue(unit, record, f"{key}: {err}")
            return None

    def bind(self, unit: _Unit, record: str, expr: Optional[Expr], file: str) -> Dict[str, str]:
        out: Dict[str, str] = {}
        for n in sorted(names(expr)) if expr is not None else []:
            o = unit.observables.get(n.lower())
            if o is None:  # the LLM used a name without writing its record
                self.issue(unit, record, f"{n} has no OBSERVABLE record; created")
                o = Observable(unit.id(n), n.lower(), None, None, created=True)
                unit.observables[n.lower()] = o
                self.out.observables.append(o)
            out[n] = o.id
            if file not in o.files:
                o.files.append(file)
        return out

    def read(self) -> Reading:
        statements = []
        for _, row in self.ents.iterrows():
            unit, name, type_ = self.units[row["text_unit_ids"]], str(row["title"]), str(row["type"])
            keys = ENTITY_KEYS.get(type_)
            if keys is None:
                self.issue(unit, name, f"unknown entity type {type_}")
                continue
            attrs, issues = (parse_text(row["description"], type_ == "OBSERVABLE") if "definition" in keys
                             else parse_attributes(row["description"], keys))
            for i in issues:
                self.issue(unit, name, i)
            if type_ == "SYSTEM":
                self.system(unit, name, attrs)
            elif type_ == "OBSERVABLE":
                self.observable(unit, name, attrs)
            else:
                statements.append((unit, name, type_, attrs))
        for _, row in self.rels.iterrows():
            self.relationship(self.units[row["text_unit_ids"]], str(row["source"]), str(row["target"]),
                              str(row["description"] or ""))
        for unit, name, type_, attrs in statements:
            (self.requirement if type_ == "REQUIREMENT" else self.relation)(unit, name, attrs)
        self.completeness()
        for o in self.out.observables:
            if not o.owners and not o.created:
                self.out.issues.append(f"{o.id}: no system has this observable")
        return self.out

    def completeness(self) -> None:
        """Statements of the text that the LLM did not write, for example because its answer was cut off."""
        found = {q.id.upper() for q in self.out.requirements}
        texts: Dict[str, str] = {}
        for unit in self.units.values():
            for m in _IDENTIFIER.finditer(unit.text):
                texts.setdefault(m.group(1), m.group(2))
        self.out.missing = [i for i in texts if i not in found]
        if not self.out.missing:
            return
        numeric = [i for i in self.out.missing if re.search(r"\d", texts[i])]
        self.out.missing_numeric = numeric
        self.out.issues.append(f"{len(self.out.missing)} of {len(texts)} statements have no REQUIREMENT record, "
                               f"{len(numeric)} of them with a number in their text"
                               + (f": {', '.join(numeric)}" if numeric else ""))
        last = list(texts)[-1]
        if last in self.out.missing and len(texts) > 1:
            self.out.issues.append(f"the last statement {last} is missing: the answer may be cut off")

    def system(self, unit: _Unit, name: str, attrs: Dict[str, str]) -> None:
        if name.lower() in unit.systems:
            self.issue(unit, name, "SYSTEM written twice, first record kept")
            return
        unit.systems[name.lower()] = unit.id(name)
        self.out.systems.append(System(unit.id(name), name.lower(), _value(attrs, "definition"),
                                       unit.files_mentioning(name)))

    def observable(self, unit: _Unit, name: str, attrs: Dict[str, str]) -> None:
        if name.lower() in unit.observables:
            self.issue(unit, name, "OBSERVABLE written twice, first record kept")
            return
        o = Observable(unit.id(name), name.lower(), _value(attrs, "definition"), _value(attrs, "unit"))
        unit.observables[name.lower()] = o
        self.out.observables.append(o)

    def relationship(self, unit: _Unit, source: str, target: str, text: str) -> None:
        where = f"{source} -> {target}"
        m = _REL_TYPE.match(text)
        type_ = m.group(1) if m else ""
        if type_ not in RELATIONSHIP_KEYS:
            self.issue(unit, where, f"unknown relationship type in {text!r}")
            return
        attrs, issues = parse_attributes(text[m.end():], RELATIONSHIP_KEYS[type_])
        for i in issues:
            self.issue(unit, where, i)
        a = unit.systems.get(source.lower())
        if a is None:
            self.issue(unit, where, f"{type_}: {source} has no SYSTEM record")
            return
        if type_ == "HAS_OBSERVABLE":
            o = unit.observables.get(target.lower())
            if o is None:
                self.issue(unit, where, f"{type_}: {target} has no OBSERVABLE record")
            elif a not in o.owners:
                o.owners.append(a)
            return
        b = unit.systems.get(target.lower())
        if b is None:
            self.issue(unit, where, f"{type_}: {target} has no SYSTEM record")
        elif type_ == "CARRIES":
            self.out.loads.append(Load(a, b))
        else:
            value = _value(attrs, "multiplicity")
            k = _multiplicity(value)
            if value is not None and k is None:
                self.issue(unit, where, f"multiplicity {value!r} is not a positive number")
            self.out.parts.append(Part(a, b, k))

    def evidence(self, unit: _Unit, name: str, attrs: Dict[str, str]) -> Optional[str]:
        ev = _value(attrs, "evidence")
        if ev and ev.endswith(">") and _located(ev, unit.text) is None:
            ev = ev[:-1].rstrip()  # a piece of the delimiter <|>
        if ev and _located(ev, unit.text) is None:
            self.issue(unit, name, "evidence is not verbatim")
        return ev

    def requirement(self, unit: _Unit, name: str, attrs: Dict[str, str]) -> None:
        ev = self.evidence(unit, name, attrs)
        file = unit.file_of_identifier(name) or unit.file_of(ev)
        if file is None:
            self.issue(unit, name, "no source file found")
            file = unit.file
        then = self.formula(unit, name, "then", _value(attrs, "then"))
        bindings = self.bind(unit, name, then, file)
        when = _value(attrs, "when")
        condition = self.condition(unit, name, when)
        if condition is not None:
            bindings |= self.bind(unit, name, condition, file)
        first = next((r for r in self.out.requirements if r.id == name), None)
        if first is not None:  # overlapping text units
            same = str(first.then) == str(then) and (str(first.condition), first.scenario) == (
                str(condition), when if condition is None else None)
            self.issue(unit, name, "requirement written twice, first record kept"
                       + ("" if same else "; the records differ"))
            return
        self.out.requirements.append(Requirement(
            name, unit.label, condition, when if condition is None else None, then, bindings, ev, file,
            then is None and ("then" not in attrs or _value(attrs, "then") is not None)))

    def condition(self, unit: _Unit, record: str, when: Optional[str]) -> Optional[Expr]:
        """``when`` as a formula if it compares observables; otherwise it stays text (a scenario)."""
        if when is None:
            return None
        try:
            e = parse_formula(when, BOOL)
        except ParseError:
            return None
        if not any(isinstance(x, Compare) for x in walk(e)):
            return None
        unknown = sorted(n for n in names(e) if n.lower() not in unit.observables)
        if unknown:
            self.issue(unit, record, f"when: {', '.join(unknown)} has no OBSERVABLE record; read as a scenario")
            return None
        return e

    def relation(self, unit: _Unit, name: str, attrs: Dict[str, str]) -> None:
        ev = self.evidence(unit, name, attrs)
        file = unit.file_of(ev)
        if file is None:
            self.issue(unit, name, "no source file found")
            file = unit.file
        expr = self.formula(unit, name, "expression", _value(attrs, "expression"))
        if expr is not None and not isinstance(expr, Compare):
            self.issue(unit, name, "expression is not one equation or inequality")
            expr = None
        origin = (_value(attrs, "origin") or "implicit").lower()
        if origin not in ("stated", "implicit"):
            self.issue(unit, name, f"origin {origin!r} read as implicit")
            origin = "implicit"
        self.out.relations.append(Relation(
            f"{unit.label}:{name}", unit.label, expr, origin, self.bind(unit, name, expr, file), ev, file,
            bool(ev) and _located(ev, unit.text) is not None))


def read(output_dir: Path) -> Reading:
    """Read the raw snapshot of a GraphRAG output directory."""
    return _Reader(Path(output_dir)).read()


def write_reading(r: Reading, out_dir: Path) -> Path:
    path = Path(out_dir) / "03_reading.json"
    path.write_text(json.dumps(r.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return path
