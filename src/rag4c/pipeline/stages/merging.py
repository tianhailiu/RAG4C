"""Merge the input files into one document, with a header per original file.

``graphrag.merge_inputs: true`` gives GraphRAG one document instead of one per
file, so the LLM sees the files together, as far as they fit into one text unit.
Every file becomes a section under a header line::

    === FILE: sys.txt ===

The system description is put in front of every text unit instead (GraphRAG's
``prepend_metadata``), so every unit knows the parts and their numbers.

The later stages depend on the file of a record (system description, glossary,
provenance), so ``assign_sections`` maps each record of a merged text unit back
to the file of its section.
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

MERGED_NAME = "merged.txt"

_HEADER = re.compile(r"^=== FILE: (\S.*?) ===[ \t]*$", re.MULTILINE)

Section = Tuple[int, int, str]  # start, end, file

# End of the system description in a text unit; GraphRAG adds ".\n" after metadata.
CONTEXT_END = "=== END OF SYSTEM DESCRIPTION ==="


def context(name: str, text: str) -> str:
    """The system description as it is put in front of every text unit."""
    return f"\n{merge_documents([(name, text)])}{CONTEXT_END}"


def context_length(unit_text: str) -> int:
    """Length of the system description in front of a text unit (0: none)."""
    i = unit_text.find(CONTEXT_END)
    if i < 0:
        return 0
    i += len(CONTEXT_END)
    return i + 2 if unit_text[i:i + 2] == ".\n" else i


def merge_documents(docs: Iterable[Tuple[str, str]]) -> str:
    return "\n\n".join(f"=== FILE: {name} ===\n{text.strip()}" for name, text in docs) + "\n"


def sections(text: str) -> List[Section]:
    """The sections of a merged document; [] if it is not one."""
    heads = list(_HEADER.finditer(text or ""))
    ends = [h.start() for h in heads[1:]] + [len(text or "")]
    return [(h.end(), end, h.group(1)) for h, end in zip(heads, ends)]


def unit_sections(unit_text: str, document_text: str) -> List[Section]:
    """Sections of a text unit, in unit coordinates (a chunk may start inside a section)."""
    k = context_length(unit_text)
    if k:
        return (sections(unit_text[:unit_text.find(CONTEXT_END)])
                + [(s + k, e + k, f) for s, e, f in unit_sections(unit_text[k:], document_text)])
    secs = sections(document_text)
    if not secs:
        return []
    offset = document_text.find(unit_text)
    if offset < 0:
        return sections(unit_text)
    n = len(unit_text)
    return [(max(s - offset, 0), min(e - offset, n), f) for s, e, f in secs if s - offset < n and e - offset > 0]


def _at(secs: Sequence[Section], pos: int) -> Optional[str]:
    return next((f for s, e, f in secs if s <= pos < e), None)


def _closest(secs: Sequence[Section], text: str, evidence: Optional[str]) -> Optional[str]:
    """The section with most of the words of evidence that is not a verbatim copy."""
    words = set(re.findall(r"\w+", (evidence or "").lower()))
    if not words:
        return None
    share = [(len(words & set(re.findall(r"\w+", text[s:e].lower()))) / len(words), f) for s, e, f in secs]
    best = max(share, key=lambda x: x[0])
    return best[1] if best[0] > 0.5 else None


def _mentions(text: str, name: str) -> bool:
    words = [re.escape(w) for w in re.split(r"[_\s]+", name.strip()) if w]
    return bool(words) and re.search(r"\b" + r"[\s_-]+".join(words) + r"s?\b", text, re.IGNORECASE) is not None


def _uses(rec, name: str) -> bool:
    formulas = " ".join(rec.attributes.get(k, "") for k in ("when", "then", "expression", "symbols"))
    return re.search(rf"(?<!\w){re.escape(name)}(?!\w)", formulas, re.IGNORECASE) is not None


def assign_sections(records: List, secs: Sequence[Section], text: str,
                    system_descriptions: Sequence[str] = (), glossaries: Sequence[str] = ()) -> None:
    """Set ``file`` of the records of one merged text unit to the file of their section.

    The LLM writes one record per system or observable for the whole unit, so its
    evidence may come from any file that mentions it. Therefore:

    - a statement belongs to the section in which its identifier starts a line;
    - a system named in a system description belongs to that file;
    - an observable used by a statement outside the glossary belongs to the
      statement's file (a glossary term never becomes a variable), and so does
      the enumeration type of such an observable;
    - every other record belongs to the section of its evidence.
    """
    def by_evidence(rec) -> str:
        if rec.evidence_span:
            f = _at(secs, rec.evidence_span[0])
        else:
            f = _closest(secs, text, rec.attributes.get("evidence"))
        if f is None:
            rec.issues.append("no section found for this record")
        return f or rec.file

    statements = [r for r in records if r.kind == "entity" and r.type in {"REQUIREMENT", "RELATION"}]
    for r in statements:
        ident = re.sub(r"_R\d+$", "", r.name)
        m = re.search(rf"^{re.escape(ident)}\b", text, re.MULTILINE | re.IGNORECASE)
        r.file = (_at(secs, m.start()) if m else None) or by_evidence(r)
    for r in records:
        if r.kind == "relationship":
            r.file = by_evidence(r)

    sd_text: Dict[str, str] = {f: text[s:e] for s, e, f in secs if f in system_descriptions}
    doc_statements = [r for r in statements if r.file not in glossaries]
    users: Dict[str, str] = {}  # observable (lower case) -> file of the first statement that uses it
    for r in records:
        if r.kind != "entity":
            continue
        if r.type == "SYSTEM":
            r.file = next((f for f, t in sd_text.items() if _mentions(t, r.name)), None) or by_evidence(r)
        elif r.type == "OBSERVABLE":
            own = by_evidence(r)
            if own in glossaries or own == MERGED_NAME:
                own = next((q.file for q in doc_statements if _uses(q, r.name)), own)
            r.file = own
            if own not in glossaries and r.attributes.get("enum_type"):
                users.setdefault(r.attributes["enum_type"].strip().lower(), own)
    for r in records:
        if r.kind == "entity" and r.type == "ENUMTYPE":
            r.file = users.get(r.name.lower()) or by_evidence(r)
