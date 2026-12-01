"""Stage 05: alignment of systems and observables (design note §6.3, §6.4).

Level 1, systems. The SYSTEM records of the system-description files are the
anchors; their CONTAINS edges form the part-of tree, whose single root is the
whole system. A system named in another file maps to an anchor by

1. the same name (``propulsion_unit`` in PRS and SD);
2. the structure: a system that contains a part must be a proper ancestor of
   that part, and a system that carries a load must be (or contain) the load's
   carrier ("the drone contains the propulsion units" leaves only the
   quadcopter);
3. embedding similarity of name and definition, above a strict threshold.

Systems with the same name in several files are one group. A group that maps
to no anchor stays a system of its own and is reported.

The part-of relation must be acyclic: a system that contains itself, directly
or through other systems, in the system description or in any other file, is
reported and stops the pipeline (:class:`StructureError`).

Then every observable occurrence gets its owner, in this order: (1) a
HAS_OBSERVABLE edge with stated=yes; (2) for aggregation=total over X, a
HAS_OBSERVABLE edge with stated=no to a system that contains X (directly or
further up), else the one system containing X whose name appears in the
occurrence's term, else the whole that directly contains X if that is the
only system above X; if X is nested deeper and nothing names the owner, the
owner stays unknown (no guess, flagged); (3) a HAS_OBSERVABLE edge with
stated=no; (4) the root. For a total over X, an edge to X or to a part of X
contradicts the total and is dropped. Rules 3 and 4 are flagged. Enumerated observables (scenario variables) have no
owner.

Level 2, observables. Occurrences are grouped by agglomerative clustering
(average linkage, cosine distance of embeddings of term, owner, kind and
state) under hard constraints:

- cannot-link: CL1 dimension differs, CL2 kind differs, CL3 owners differ
  (CL4 when one owner contains the other), CL5 statistic differs, CL6 total
  vs. not total, CL7 distinct symbols of one formula, CL9 totals over
  different parts (all memory modules vs. all processors), CL-G different
  glossary terms (the glossary is assumed to be good enough);
- must-link: ML1 the same name in overlapping text units of one file; ML-G
  the same glossary term (see :mod:`.glossary`). A must-link that a
  cannot-link forbids is not applied and is reported (for ML-G: a conflict
  between the glossary and the documents).

Cannot-link pairs get a large distance, so average linkage never merges them.
Each group gets a confidence: high (all signature fields known and equal),
low (an owner from rule 3 or 4, or an unknown dimension), otherwise medium.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

import numpy as np

from ..utils.embeddings import EmbeddingCache, cosine_distances
from .graph_reading import GraphReading
from ..utils.text import phrase
from .units import UnitsResult, dim_text


def _contains_phrase(text: str, part: str) -> bool:
    return bool(part) and f" {part} " in f" {text} "

FAR = 1e6  # distance of a cannot-link pair (sklearn rejects inf)


class StructureError(ValueError):
    """The input's part-of relation is contradictory (a cycle); the pipeline stops."""
RULES = ("CL1", "CL2", "CL3", "CL4", "CL5", "CL6", "CL7", "CL9", "CL-G", "ML1", "ML-G")


@dataclass
class AlignmentConfig:
    system_descriptions: Optional[List[str]] = None  # file names; None or [] = auto
    distance_threshold: float = 0.35  # cosine distance for merging observables
    entity_similarity: float = 0.80  # minimum cosine similarity for rule 3 of systems
    entity_margin: float = 0.05  # best minus second best, for rule 3 of systems
    disabled_rules: Tuple[str, ...] = ()  # for ablations, e.g. ("CL3", "CL4")
    embedding_text: str = "signature"  # one of EMBEDDING_TEXTS, for ablations
    glossaries: Tuple[str, ...] = ()  # glossary files (see .glossary)
    use_glossary: bool = True  # ablation: ignore the glossary in stages 04-08

    @classmethod
    def from_dict(cls, d: Optional[Dict[str, object]]) -> "AlignmentConfig":
        d = d or {}
        return cls(
            system_descriptions=list(d.get("system_descriptions") or []) or None,
            distance_threshold=float(d.get("distance_threshold", 0.35)),
            entity_similarity=float(d.get("entity_similarity", 0.80)),
            entity_margin=float(d.get("entity_margin", 0.05)),
            disabled_rules=tuple(d.get("disabled_rules") or ()),
            embedding_text=str(d.get("embedding_text") or "signature"),
            glossaries=tuple(d.get("glossaries") or ()),
            use_glossary=bool(d.get("use_glossary", True)),
        )


def _readable(name: str) -> str:
    return name.replace("_", " ")


def _stem(record_id: str) -> str:
    return record_id.split(":", 1)[0]


def _file_of(record: Dict[str, object]) -> str:
    return str(record["provenance"]["file"])


# ====================================================================== level 1


@dataclass
class Systems:
    sd_files: List[str]
    sd_source: str  # "config" or "auto"
    anchors: Dict[str, Dict[str, object]]  # entity id -> anchor
    parent: Dict[str, Tuple[str, Optional[int], str]]  # part -> (whole, multiplicity, identical)
    root: Optional[str]
    carriers: Dict[str, List[str]]  # load -> carriers (anchors)
    mapping: Dict[str, Dict[str, object]]  # system record id -> {entity, rule, evidence}
    issues: List[str] = field(default_factory=list)

    def ancestors(self, e: str) -> List[str]:
        out, seen = [], set()
        while e in self.parent and e not in seen:
            seen.add(e)
            e = self.parent[e][0]
            out.append(e)
        return out

    def related(self, a: str, b: str) -> bool:
        return a in self.ancestors(b) or b in self.ancestors(a)

    def entity_of(self, system_record: Optional[str]) -> Optional[str]:
        if system_record is None:
            return None
        m = self.mapping.get(system_record)
        return m["entity"] if m else None


def _sd_files(reading: GraphReading, cfg: AlignmentConfig) -> Tuple[List[str], str]:
    files = sorted({_file_of(s) for s in reading.systems})
    if cfg.system_descriptions:
        missing = [f for f in cfg.system_descriptions if f not in files]
        if missing:
            raise ValueError(f"system description file(s) not in the input: {missing}")
        return list(cfg.system_descriptions), "config"
    with_reqs = {r["file"] for r in reading.requirements}
    with_contains = {_file_of(c) for c in reading.contains}
    return sorted(f for f in files if f in with_contains and f not in with_reqs), "auto"


def align_systems(reading: GraphReading, cfg: AlignmentConfig, embedder: Optional[EmbeddingCache]) -> Systems:
    sd_files, sd_source = _sd_files(reading, cfg)
    issues: List[str] = []
    if not sd_files:
        issues.append("no system-description file: there are no anchors, so every system is its own group")

    anchors: Dict[str, Dict[str, object]] = {}
    mapping: Dict[str, Dict[str, object]] = {}
    for s in reading.systems:
        if _file_of(s) not in sd_files:
            continue
        eid = f"E:{s['name']}"
        a = anchors.setdefault(eid, {"id": eid, "name": s["name"], "definition": s["definition"],
                                     "parts_complete": s["parts_complete"], "members": []})
        a["members"].append(s["id"])
        if s["parts_complete"] != a["parts_complete"]:
            issues.append(f"{eid}: parts_complete differs between system descriptions")
            a["parts_complete"] = "unknown"
        mapping[str(s["id"])] = {"entity": eid, "rule": "anchor", "evidence": None}

    parent: Dict[str, Tuple[str, Optional[int], str]] = {}
    for c in reading.contains:
        if _file_of(c) not in sd_files:
            continue
        if str(c["whole"]) not in mapping or str(c["part"]) not in mapping:
            missing = [str(c[k]) for k in ("whole", "part") if str(c[k]) not in mapping]
            issues.append(f"contains edge {c['whole']} -> {c['part']}: no system record for "
                          f"{', '.join(missing)} in the system description; edge skipped")
            continue
        whole, part = mapping[str(c["whole"])]["entity"], mapping[str(c["part"])]["entity"]
        if part in parent and parent[part][0] != whole:
            issues.append(f"{part} is a part of both {parent[part][0]} and {whole}")
            continue
        parent[part] = (whole, c["multiplicity"], str(c["identical"]))
    _check_cycles({p: [w] for p, (w, _, _) in parent.items()}, "the system description")
    wholes = {w for w, _, _ in parent.values()}
    roots = sorted(w for w in wholes if w not in parent)
    root = roots[0] if len(roots) == 1 else None
    if len(roots) != 1:
        issues.append(f"the part-of tree has {len(roots)} roots ({', '.join(roots) or 'none'}); "
                      "no root default for owners")

    carriers: Dict[str, List[str]] = {}
    for c in reading.carries:
        if _file_of(c) in sd_files and str(c["load"]) in mapping and str(c["carrier"]) in mapping:
            load = mapping[str(c["load"])]["entity"]
            carriers.setdefault(load, []).append(mapping[str(c["carrier"])]["entity"])

    systems = Systems(sd_files, sd_source, anchors, parent, root, carriers, mapping, issues)
    by_name = {a["name"]: eid for eid, a in anchors.items()}

    # Other files: group by name, then map each group.
    groups: Dict[str, List[Dict[str, object]]] = {}
    for s in reading.systems:
        if _file_of(s) not in sd_files:
            groups.setdefault(str(s["name"]), []).append(s)
    for name, records in sorted(groups.items()):
        ids = [str(r["id"]) for r in records]
        if name in by_name:
            _map(systems, ids, by_name[name], "name", None)
            continue
        candidates, evidence = _structural_candidates(reading, systems, set(ids), by_name)
        if candidates is not None and len(candidates) == 1:
            _map(systems, ids, next(iter(candidates)), "structure", evidence)
            continue
        pool = sorted(candidates) if candidates else sorted(anchors)
        chosen = _by_similarity(records, pool, anchors, cfg, embedder, strict=not candidates)
        if chosen:
            rule = "structure + similarity" if candidates else "similarity"
            _map(systems, ids, chosen[0], rule, (evidence or []) + [chosen[1]])
        else:
            eid = f"E:{name}"
            for i in ids:
                mapping[i] = {"entity": eid, "rule": "unmapped", "evidence": evidence}
            why = (f"structure allows {sorted(candidates)}" if candidates
                   else "no name match, no structural evidence, no similar anchor")
            issues.append(f"system {name} ({', '.join(ids)}) maps to no anchor: {why}")

    # Every file's CONTAINS edges, on the mapped systems, must be acyclic too.
    edges: Dict[str, List[str]] = {}
    evidence: Dict[Tuple[str, str], str] = {}
    for c in reading.contains:
        whole, part = systems.entity_of(str(c["whole"])), systems.entity_of(str(c["part"]))
        if whole and part:
            edges.setdefault(part, []).append(whole)
            evidence.setdefault((part, whole), f"{_file_of(c)}: {c['provenance'].get('evidence')}")
    _check_cycles(edges, "the documents", evidence)
    return systems


def _check_cycles(part_of: Dict[str, List[str]], where: str,
                  evidence: Optional[Dict[Tuple[str, str], str]] = None) -> None:
    """Raise StructureError if some system contains itself (part -> wholes graph)."""
    state: Dict[str, int] = {}  # 1 on the current path, 2 done

    def visit(node: str, path: List[str]) -> None:
        state[node] = 1
        for whole in part_of.get(node, []):
            if state.get(whole) == 1:
                cycle = path[path.index(whole):] + [whole] if whole in path else [node, whole]
                steps = [f"{w} contains {p}" for p, w in zip(cycle, cycle[1:])]
                why = [evidence[(p, w)] for p, w in zip(cycle, cycle[1:]) if evidence and (p, w) in evidence]
                raise StructureError(f"part-of cycle in {where}: {'; '.join(reversed(steps))}"
                                     + (f" (evidence: {' | '.join(why)})" if why else "")
                                     + "; a system cannot contain itself")
            if state.get(whole) != 2:
                visit(whole, path + [whole])
        state[node] = 2

    for n in sorted(part_of):
        if n not in state:
            visit(n, [n])


def _map(systems: Systems, ids: Iterable[str], entity: str, rule: str, evidence) -> None:
    for i in ids:
        systems.mapping[i] = {"entity": entity, "rule": rule, "evidence": evidence}


def _structural_candidates(reading: GraphReading, systems: Systems, ids: Set[str],
                           by_name: Dict[str, str]) -> Tuple[Optional[Set[str]], List[str]]:
    """Anchors a system can be, given what it contains and carries in its own file."""
    candidates: Optional[Set[str]] = None
    evidence: List[str] = []
    for c in reading.contains:
        if c["whole"] in ids:
            part = by_name.get(str(c["part"]).split(":", 1)[1])
            if part:
                allowed = set(systems.ancestors(part))
                candidates = allowed if candidates is None else candidates & allowed
                evidence.append(f"{c['whole']} contains {c['part']} (= {part})")
    for c in reading.carries:
        if c["carrier"] in ids:
            load = by_name.get(str(c["load"]).split(":", 1)[1])
            if load and load in systems.carriers:
                allowed = set()
                for carrier in systems.carriers[load]:
                    allowed |= {carrier, *systems.ancestors(carrier)}
                candidates = allowed if candidates is None else candidates & allowed
                evidence.append(f"{c['carrier']} carries {c['load']} (= {load}, carried by "
                                f"{', '.join(systems.carriers[load])})")
    return candidates, evidence


def _system_text(name: str, definition: Optional[str]) -> str:
    return f"{_readable(name)}: {definition}" if definition else _readable(name)


def _by_similarity(records, pool: List[str], anchors, cfg: AlignmentConfig,
                   embedder: Optional[EmbeddingCache], strict: bool) -> Optional[Tuple[str, str]]:
    if not pool or embedder is None:
        return None
    texts = [_system_text(str(records[0]["name"]), records[0]["definition"])]
    texts += [_system_text(str(anchors[a]["name"]), anchors[a]["definition"]) for a in pool]
    vec = embedder.embed(texts)
    sims = 1.0 - cosine_distances(vec)[0, 1:]
    order = np.argsort(-sims)
    best = float(sims[order[0]])
    second = float(sims[order[1]]) if len(order) > 1 else -1.0
    if strict and best < cfg.entity_similarity:
        return None
    if best - second < cfg.entity_margin:
        return None
    return pool[order[0]], f"similarity {best:.3f} (next {second:.3f})"


# ====================================================================== owners


def resolve_owners(reading: GraphReading, units: UnitsResult, systems: Systems) -> Dict[str, Dict[str, object]]:
    owners: Dict[str, Dict[str, object]] = {}
    for o in reading.occurrences:
        oid = str(o["id"])
        flags: List[str] = []
        if units.occurrences[oid].kind == "enumeration":
            owners[oid] = {"owner": None, "owner_source": "scenario", "flags": []}
            continue
        edges = o["owner_edges"]
        total_over = systems.entity_of(str(o["over"])) if o["aggregation"] == "total" and o["over"] else None
        if total_over:
            kept = []
            for e in edges:
                ent = systems.entity_of(e["system"])
                if ent and (ent == total_over or total_over in systems.ancestors(ent)):
                    flags.append(f"owner edge to {ent} contradicts the total over {total_over}; dropped")
                else:
                    kept.append(e)
            edges = kept
        stated = [systems.entity_of(e["system"]) for e in edges if e["stated"] == "yes"]
        inferred = [systems.entity_of(e["system"]) for e in edges if e["stated"] == "no"]
        owner, source = None, None
        if stated:
            owner, source = stated[0], "stated"
            if len(set(stated)) > 1:
                flags.append(f"several stated owners: {sorted(set(stated))}")
        elif o["aggregation"] == "total" and o["over"]:
            over = total_over
            ancestors = systems.ancestors(over) if over else []
            above = next((x for x in inferred if x in ancestors), None)
            term = phrase(o.get("term"))
            named = [a for a in ancestors if _contains_phrase(term, phrase(systems.anchors[a]["name"]))]
            if above:
                owner, source = above, "aggregation"
                flags.append(f"owner {above} from the text (stated=no); it contains {over}")
            elif len(named) == 1:
                owner, source = named[0], "aggregation"
                flags.append(f"owner {named[0]} named in the term; it contains {over}")
            elif len(ancestors) == 1:
                owner, source = ancestors[0], "aggregation"
            elif ancestors:
                source = "unknown"
                flags.append(f"total over {over}: owner not named, and {over} is inside "
                             f"{', '.join(ancestors)}; no owner guessed")
            else:
                flags.append(f"total over {o['over']}, which has no whole in the part-of tree")
        if owner is None and inferred and source != "unknown":
            owner, source = inferred[0], "inferred"
            flags.append("owner inferred by the LLM (stated=no)")
        if owner is None and source != "unknown":
            owner, source = systems.root, "root"
            flags.append("no owner in the text: root default" if systems.root
                         else "no owner in the text and no root")
        owners[oid] = {"owner": owner, "owner_source": source, "flags": flags}
    return owners


# ====================================================================== level 2


def _signature(o: Dict[str, object], units: UnitsResult, owner: Dict[str, object],
               enum_values: Dict[str, List[str]], systems: Optional["Systems"] = None) -> Dict[str, object]:
    u = units.occurrences[str(o["id"])]
    return {
        "enum_values": sorted(enum_values.get(str(o["enum_type"]), [])) if o["enum_type"] else None,
        "owner": owner["owner"],
        "owner_source": owner["owner_source"],
        "kind": u.kind,
        "dimension": dim_text(u.dimension),
        "statistic": o["statistic"],
        "aggregation": o["aggregation"],
        "over": (systems.entity_of(str(o["over"])) if systems else str(o["over"]))
        if o["aggregation"] == "total" and o.get("over") else None,
        "state": o["state"],
        "scope": [f"{s['sign']}{s['item']}" for s in o["scope"]],
    }


# What is embedded for an observable occurrence (ablation of §6.4, step 2):
#   term                  the term as written
#   signature             term + aligned owner + kind (stage 04) + state  (default)
#   signature+definition  signature + the LLM's definition of the occurrence
#   definition            the LLM's definition alone (the term if there is none)
EMBEDDING_TEXTS = ("term", "signature", "signature+definition", "definition")


def _embedding_text(o: Dict[str, object], sig: Dict[str, object], systems: Systems,
                    mode: str = "signature") -> str:
    term = str(o["term"] or _readable(str(o["name"])))
    if mode == "term":
        return term
    if mode == "definition":
        return str(o["definition"] or term)
    owner = systems.anchors.get(sig["owner"], {}).get("name") if sig["owner"] else None
    if owner is None and sig["owner"]:
        owner = str(sig["owner"]).split(":", 1)[1]
    parts = [f"term: {o['term'] or _readable(str(o['name']))}"]
    if owner:
        parts.append(f"owner: {_readable(owner)}")
    if sig["kind"]:
        parts.append(f"kind: {sig['kind']}")
    if sig["state"]:
        parts.append(f"state: {sig['state']}")
    if mode == "signature+definition" and o["definition"]:
        parts.append(f"definition: {o['definition']}")
    return "; ".join(parts)


def _cannot_link(a: Dict[str, object], b: Dict[str, object], systems: Systems,
                 symbol_pairs: Set[frozenset], disabled: Set[str]) -> List[str]:
    sa, sb = a["sig"], b["sig"]
    reasons = []

    def known(x, y):
        return x is not None and y is not None

    if known(sa["dimension"], sb["dimension"]) and sa["dimension"] != sb["dimension"]:
        reasons.append("CL1")
    if known(sa["kind"], sb["kind"]) and sa["kind"] != sb["kind"]:
        reasons.append("CL2")
    elif known(sa["enum_values"], sb["enum_values"]) and not set(sa["enum_values"]) & set(sb["enum_values"]):
        reasons.append("CL2")  # enumerations without a common value are different kinds
    if known(sa["owner"], sb["owner"]) and sa["owner"] != sb["owner"]:
        reasons.append("CL4" if systems.related(sa["owner"], sb["owner"]) else "CL3")
    if sa["statistic"] != sb["statistic"]:
        reasons.append("CL5")
    if (sa["aggregation"] == "total") != (sb["aggregation"] == "total"):
        reasons.append("CL6")
    if frozenset((a["id"], b["id"])) in symbol_pairs:
        reasons.append("CL7")
    if (sa["aggregation"] == "total" and sb["aggregation"] == "total"
            and known(sa.get("over"), sb.get("over")) and sa["over"] != sb["over"]):
        reasons.append("CL9")
    return [r for r in reasons if r not in disabled]


def _symbol_pairs(reading: GraphReading) -> Set[frozenset]:
    pairs: Set[frozenset] = set()
    for r in reading.relations:
        targets = sorted({str(b["target"]) for b in r["symbols"].values() if b.get("kind") == "occurrence"})
        pairs |= {frozenset(p) for p in combinations(targets, 2)}
    return pairs


class _UnionFind:
    def __init__(self, items: Iterable[str]):
        self.parent = {i: i for i in items}

    def find(self, x: str) -> str:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        self.parent[self.find(a)] = self.find(b)


@dataclass
class AlignmentResult:
    systems: Systems
    owners: Dict[str, Dict[str, object]]
    observables: List[Dict[str, object]]
    pairs: List[Dict[str, object]]
    issues: List[str]
    glossary_links: Dict[str, str] = field(default_factory=dict)  # occurrence id -> glossary term id

    def group_of(self, occurrence_id: str) -> Optional[Dict[str, object]]:
        return next((g for g in self.observables if occurrence_id in g["members"]), None)

    def to_dict(self) -> Dict[str, object]:
        s = self.systems
        return {
            "systems": {
                "system_descriptions": s.sd_files,
                "system_descriptions_source": s.sd_source,
                "root": s.root,
                "anchors": list(s.anchors.values()),
                "contains": [{"whole": w, "part": p, "multiplicity": m, "identical": i}
                             for p, (w, m, i) in s.parent.items()],
                "carries": [{"carrier": c, "load": load} for load, cs in s.carriers.items() for c in cs],
                "mapping": s.mapping,
            },
            "owners": self.owners,
            "observables": self.observables,
            "glossary_links": self.glossary_links,
            "pairs": self.pairs,
            "issues": self.issues,
        }


def _glossary_owner(term: Dict[str, object], systems: Systems) -> Optional[str]:
    edges = term.get("owner_edges") or []
    for stated in ("yes", "no"):
        for e in edges:
            if e.get("stated") == stated and systems.entity_of(str(e["system"])):
                return systems.entity_of(str(e["system"]))
    return None


def _glossary_links(glossary, reading: GraphReading, owners, systems: Systems, issues: List[str]) -> Dict[str, str]:
    """Matches of stage 03 that the documents do not contradict."""
    occ = {str(o["id"]): o for o in reading.occurrences}
    links: Dict[str, str] = {}
    for oid, tid in sorted(glossary.matches.items()):
        if oid not in occ:
            continue
        t, o = glossary.terms[tid], occ[oid]
        why = []
        towner, oowner = _glossary_owner(t, systems), owners[oid]["owner"]
        if towner and oowner and towner != oowner:
            why.append(f"owner {towner} in the glossary, {oowner} in the document")
        if (t.get("aggregation") == "total") != (o.get("aggregation") == "total"):
            why.append("total in one, not in the other")
        if t.get("statistic") and t.get("statistic") != o.get("statistic"):
            why.append(f"statistic {t['statistic']} in the glossary, {o.get('statistic')} in the document")
        if why:
            issues.append(f"glossary entry {glossary.label(tid)} ({tid}) contradicts {oid}: {'; '.join(why)}; not linked")
        else:
            links[oid] = tid
    return links


def _check_glossary_structure(glossary, systems: Systems, issues: List[str]) -> None:
    """Glossary CONTAINS / CARRIES edges against the system description."""
    for c in glossary.contains:
        whole, part = systems.entity_of(str(c["whole"])), systems.entity_of(str(c["part"]))
        if whole not in systems.anchors or part not in systems.anchors:
            issues.append(f"glossary: {c['whole']} contains {c['part']}, but they are not both systems of the "
                          "system description")
        elif systems.parent.get(part, (None,))[0] != whole:
            issues.append(f"glossary: {whole} contains {part}; the system description does not say so")
        elif c.get("multiplicity") not in (None, systems.parent[part][1]):
            issues.append(f"glossary: {whole} contains {c['multiplicity']} {part}; the system description "
                          f"says {systems.parent[part][1]}")
    for c in glossary.carries:
        carrier, load = systems.entity_of(str(c["carrier"])), systems.entity_of(str(c["load"]))
        allowed = {x for k in systems.carriers.get(load, []) for x in (k, *systems.ancestors(k))}
        if carrier not in allowed:
            issues.append(f"glossary: {c['carrier']} carries {c['load']}; the system description does not say so")


def align(reading: GraphReading, units: UnitsResult, embedder: Optional[EmbeddingCache],
          cfg: Optional[AlignmentConfig] = None, glossary=None) -> AlignmentResult:
    """``glossary``: a :class:`.glossary.Glossary` (its records are not in ``reading``)."""
    cfg = cfg or AlignmentConfig()
    if cfg.embedding_text not in EMBEDDING_TEXTS:
        raise ValueError(f"alignment.embedding_text must be one of {EMBEDDING_TEXTS}, not {cfg.embedding_text!r}")
    disabled = set(cfg.disabled_rules)
    systems = align_systems(reading, cfg, embedder)
    owners = resolve_owners(reading, units, systems)
    issues = list(systems.issues)
    links: Dict[str, str] = {}
    if glossary is not None and cfg.use_glossary:
        links = _glossary_links(glossary, reading, owners, systems, issues)
        _check_glossary_structure(glossary, systems, issues)

    enum_values = {str(e["id"]): list(e["values"]) for e in reading.enum_types}
    items = []
    for o in reading.occurrences:
        sig = _signature(o, units, owners[str(o["id"])], enum_values, systems)
        items.append({"id": str(o["id"]), "occ": o, "sig": sig,
                      "text": _embedding_text(o, sig, systems, cfg.embedding_text)})
    n = len(items)
    if n == 0:
        return AlignmentResult(systems, owners, [], [], issues, links)
    if embedder is None:
        raise ValueError("observable alignment needs embeddings")
    dist = cosine_distances(embedder.embed([it["text"] for it in items])).astype(float)

    symbol_pairs = _symbol_pairs(reading)
    reasons: Dict[Tuple[int, int], List[str]] = {}
    for i, j in combinations(range(n), 2):
        r = _cannot_link(items[i], items[j], systems, symbol_pairs, disabled)
        ta, tb = links.get(items[i]["id"]), links.get(items[j]["id"])
        if ta and tb and ta != tb and "CL-G" not in disabled:
            r = r + ["CL-G"]
        if r:
            reasons[(i, j)] = r

    # ML1: the same name in overlapping text units of one file.
    uf = _UnionFind(it["id"] for it in items)
    if "ML1" not in disabled:
        for i, j in combinations(range(n), 2):
            a, b = items[i], items[j]
            if (a["occ"]["name"] == b["occ"]["name"]
                    and a["occ"]["provenance"]["file"] == b["occ"]["provenance"]["file"]):
                if (i, j) in reasons:
                    issues.append(f"must-link {a['id']} = {b['id']} contradicts {reasons[(i, j)]}; not merged")
                else:
                    uf.union(a["id"], b["id"])
    # ML-G: the same glossary term.
    if "ML-G" not in disabled:
        for i, j in combinations(range(n), 2):
            a, b = items[i], items[j]
            if links.get(a["id"]) and links.get(a["id"]) == links.get(b["id"]):
                if (i, j) in reasons:
                    issues.append(f"glossary entry {glossary.label(links[a['id']])} contradicts the documents: "
                                  f"{a['id']} and {b['id']} differ ({', '.join(reasons[(i, j)])}); not merged")
                else:
                    uf.union(a["id"], b["id"])

    # Clustering over must-link groups; a cannot-link pair inside a pair of
    # groups makes their average distance far above the threshold.
    supers: Dict[str, List[int]] = {}
    for i, it in enumerate(items):
        supers.setdefault(uf.find(it["id"]), []).append(i)
    nodes = list(supers.values())
    m = len(nodes)
    d = np.zeros((m, m))
    for a, b in combinations(range(m), 2):
        vals = [FAR if (min(i, j), max(i, j)) in reasons else dist[i, j] for i in nodes[a] for j in nodes[b]]
        d[a, b] = d[b, a] = float(np.mean(vals))
    if m == 1:
        labels = [0]
    else:
        from sklearn.cluster import AgglomerativeClustering

        labels = AgglomerativeClustering(n_clusters=None, metric="precomputed", linkage="average",
                                         distance_threshold=cfg.distance_threshold).fit_predict(d).tolist()
    clusters: Dict[int, List[int]] = {}
    for node, label in zip(nodes, labels):
        clusters.setdefault(label, []).extend(node)

    observables = []
    for members in clusters.values():
        members.sort(key=lambda i: items[i]["id"])
        bad = [(items[i]["id"], items[j]["id"], reasons[(min(i, j), max(i, j))])
               for i, j in combinations(members, 2) if (min(i, j), max(i, j)) in reasons]
        if bad:
            issues.append(f"cluster contains cannot-link pairs: {bad}")
        g = _group(members, items, dist)
        g["glossary_terms"] = {items[i]["id"]: links[items[i]["id"]] for i in members if items[i]["id"] in links}
        observables.append(g)
    observables.sort(key=lambda g: g["id"])

    pairs = []
    for i, j in combinations(range(n), 2):
        same = labels[_node_index(nodes, i)] == labels[_node_index(nodes, j)]
        r = reasons.get((i, j), [])
        if same or dist[i, j] < cfg.distance_threshold + 0.15:
            pairs.append({"a": items[i]["id"], "b": items[j]["id"], "distance": round(float(dist[i, j]), 4),
                          "cannot_link": r, "merged": same})
    pairs.sort(key=lambda p: p["distance"])
    return AlignmentResult(systems, owners, observables, pairs, issues, links)


def _node_index(nodes: List[List[int]], i: int) -> int:
    return next(k for k, node in enumerate(nodes) if i in node)


def _group(members: List[int], items, dist) -> Dict[str, object]:
    sigs = [items[i]["sig"] for i in members]
    if len(members) == 1:
        confidence = "single"
    elif any(s["owner_source"] in {"inferred", "root", "unknown"}
             or (s["dimension"] is None and s["kind"] != "enumeration") for s in sigs):
        confidence = "low"
    elif all(s == {**sigs[0], "owner_source": s["owner_source"]} for s in sigs) and all(
            v is not None for k, v in sigs[0].items()
            if k not in {"statistic", "aggregation", "over", "state", "enum_values"}
            and not (k in {"owner", "dimension"} and sigs[0]["kind"] == "enumeration")):
        confidence = "high"
    else:
        confidence = "medium"
    differ = sorted({k for s in sigs for k in s if k != "owner_source" and s[k] != sigs[0][k]})
    first = sigs[0]
    return {
        "id": f"O:{items[members[0]]['id']}",
        "members": [items[i]["id"] for i in members],
        "owner": first["owner"],
        "kind": first["kind"],
        "dimension": first["dimension"],
        "confidence": confidence,
        "signature_differs_in": differ,
        "max_distance": round(max((float(dist[i, j]) for i, j in combinations(members, 2)), default=0.0), 4),
        "texts": {items[i]["id"]: items[i]["text"] for i in members},
    }


def write_alignment(result: AlignmentResult, out_dir: Path) -> Path:
    path = Path(out_dir) / "05_alignment.json"
    path.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return path
