"""Glossary files: definitions of the terms the documents use.

A glossary is an input document like the others and goes through GraphRAG
with the same prompt. Its records are definitions, not statements about the
system, so they are taken out of the document reading before stage 04
(``alignment.glossaries`` names the files):

- An OBSERVABLE record of a glossary is a *term*. It never becomes a solver
  variable. A document occurrence matches a term if its term or name *equals*
  the glossary term (lower case, hyphens and underscores as spaces, plurals
  reduced to the singular, an abbreviation in parentheses removed), after
  removing names of systems ("drone", "battery pack") and a trailing
  "of ..."/"for ..." phrase ("take-off mass of the drone" matches "take-off
  mass"). A more specific term does not match a general entry ("upwards
  travel" is not "travel", "travel duration" is not "travel"). The longest
  matching term wins; a tie is reported, not resolved. The glossary is
  assumed to be good enough (design note §10.1): occurrences that match the
  same term are merged in stage 05 (must-link ``ML-G``, still subject to the
  cannot-link rules), occurrences that match different terms are never
  merged (``CL-G``), and the equality of a merge is the named assertion
  ``GLOSS-<term>-...`` in the SMT problem, so a core shows which glossary
  entry it uses.
- The kind of a term is used in stage 04 only when a matching occurrence's
  own kind text is not in the kind table.
- A RELATION record of a glossary (a definition written as a formula) is kept
  only if every symbol is a term that some document occurrence matches; its
  symbols are then bound to those occurrences. Otherwise it is dropped and
  reported.
- CONTAINS and CARRIES records of a glossary do not change the structure
  (the system description gives it); stage 05 compares them with the system
  description and reports differences. SYSTEM records stay in the reading, so
  they are mapped to anchors and an unknown system is reported.
- Requirements, enumerations and enumeration types of a glossary are dropped
  and reported: a glossary states no requirements.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from ..utils.text import phrase
from .graph_reading import GraphReading


def normalise_phrase(text: Optional[str]) -> str:
    """``Take-off masses`` -> ``take off mass``."""
    return phrase(text)


def _without_parentheses(text: Optional[str]) -> str:
    return re.sub(r"\([^)]*\)", " ", str(text or ""))


def _remove(text: str, part: str) -> str:
    return " ".join(f" {text} ".replace(f" {part} ", " ").split())


def term_forms(text: Optional[str], system_names: Sequence[str]) -> List[str]:
    """The phrase of an occurrence's term or name, and its forms without a
    trailing "of/for ..." phrase and without names of systems."""
    t = phrase(_without_parentheses(text))
    words = t.split()
    forms = {t}
    for i, w in enumerate(words):
        if w in ("of", "for") and i > 0:
            forms.add(" ".join(words[:i]))
    for f in list(forms):
        g = f
        for name in sorted(system_names, key=lambda n: -len(n.split())):
            g = _remove(g, name)
        forms.add(g)
    forms = {" ".join(w for w in f.split() if w not in ("the", "a", "an")) for f in forms}
    return sorted(f for f in forms if f)


@dataclass
class Glossary:
    files: List[str]
    terms: Dict[str, Dict[str, object]]  # glossary occurrence id -> record (with "phrase", "label")
    matches: Dict[str, str]  # document occurrence id -> glossary occurrence id
    contains: List[Dict[str, object]]
    carries: List[Dict[str, object]]
    relations_kept: List[str]
    issues: List[str] = field(default_factory=list)

    def kind_hints(self) -> Dict[str, str]:
        """Document occurrence id -> kind text of its glossary term."""
        return {occ: str(self.terms[t]["kind"]) for occ, t in self.matches.items() if self.terms[t].get("kind")}

    def label(self, term_id: str) -> str:
        return str(self.terms[term_id]["label"])

    def unused(self) -> List[str]:
        used = set(self.matches.values())
        return sorted(t for t in self.terms if t not in used)

    def to_dict(self) -> Dict[str, object]:
        return {
            "files": self.files,
            "terms": [{"id": t, "label": r["label"], "term": r["term"], "kind": r["kind"],
                       "definition": r["definition"], "owner_edges": r["owner_edges"],
                       "matched_by": sorted(o for o, x in self.matches.items() if x == t)}
                      for t, r in self.terms.items()],
            "unused_terms": self.unused(),
            "relations_kept": self.relations_kept,
            "contains": self.contains,
            "carries": self.carries,
            "issues": self.issues,
        }


def _file(r: Dict[str, object]) -> str:
    return str((r.get("provenance") or {}).get("file") or r.get("file"))


def separate_glossary(reading: GraphReading, files: Sequence[str]) -> Tuple[GraphReading, Glossary]:
    """Split the glossary files' records off the document reading."""
    files = list(files)
    present = {_file(r) for r in reading.all_records()}
    issues = [f"glossary file {f} has no records" for f in files if f not in present]
    is_gls = lambda r: _file(r) in files  # noqa: E731

    terms: Dict[str, Dict[str, object]] = {}
    for o in reading.occurrences:
        if not is_gls(o):
            continue
        if o.get("enum_type") or str(o.get("kind") or "").lower() == "enumeration":
            issues.append(f"{o['id']}: enumerated observable in a glossary; not used")
            continue
        p_ = phrase(_without_parentheses(o.get("term") or str(o["name"]).replace("_", " ")))
        terms[str(o["id"])] = {**o, "phrase": p_, "label": p_.replace(" ", "_")}
    for kind, records in (("requirement", reading.requirements), ("enumeration type", reading.enum_types)):
        for r in records:
            if is_gls(r):
                issues.append(f"{r['id']}: {kind} in a glossary; not used")

    docs = [o for o in reading.occurrences if not is_gls(o)]
    system_names = sorted({phrase(str(s["name"])) for s in reading.systems})
    matches: Dict[str, str] = {}
    for o in docs:
        forms = set(term_forms(o.get("term"), system_names)) | set(term_forms(str(o["name"]), system_names))
        found = [(len(t["phrase"].split()), tid) for tid, t in terms.items() if t["phrase"] in forms]
        if not found:
            continue
        longest = max(n for n, _ in found)
        best = sorted(tid for n, tid in found if n == longest)
        if len(best) > 1:
            issues.append(f"{o['id']}: matches several glossary terms of equal length {best}; none used")
            continue
        matches[str(o["id"])] = best[0]

    # Glossary formulas: kept if every symbol is a matched term.
    by_term: Dict[str, List[str]] = {}
    for occ, t in sorted(matches.items()):
        by_term.setdefault(t, []).append(occ)
    relations, kept = [], []
    for r in reading.relations:
        if not is_gls(r):
            relations.append(r)
            continue
        targets = {s: b.get("target") for s, b in r["symbols"].items() if b.get("kind") == "occurrence"}
        missing = sorted(s for s, t in targets.items() if t not in by_term)
        if missing or any(b.get("kind") not in {"occurrence", "constant"} for b in r["symbols"].values()):
            issues.append(f"{r['id']}: glossary formula {r['expression'].get('text')!r} dropped: "
                          f"symbol(s) {missing or 'unresolved'} name no term that the documents use")
            continue

        def rebind(bindings: Dict[str, Dict[str, object]]) -> Dict[str, Dict[str, object]]:
            return {s: ({**b, "target": by_term[b["target"]][0], "glossary_term": b["target"]}
                        if b.get("kind") == "occurrence" else b) for s, b in bindings.items()}

        expr = dict(r["expression"])
        expr["bindings"] = rebind(expr.get("bindings", {}))
        relations.append({**r, "expression": expr, "symbols": rebind(r["symbols"])})
        kept.append(str(r["id"]))

    doc_reading = replace(
        reading,
        contains=[c for c in reading.contains if not is_gls(c)],
        carries=[c for c in reading.carries if not is_gls(c)],
        enum_types=[e for e in reading.enum_types if not is_gls(e)],
        occurrences=docs,
        requirements=[r for r in reading.requirements if not is_gls(r)],
        relations=relations,
    )
    glossary = Glossary(files, terms, matches,
                        [c for c in reading.contains if is_gls(c)],
                        [c for c in reading.carries if is_gls(c)], kept, issues)
    return doc_reading, glossary


def write_glossary(glossary: Glossary, out_dir: Path) -> Path:
    path = Path(out_dir) / "03_glossary.json"
    path.write_text(json.dumps(glossary.to_dict(), indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return path
