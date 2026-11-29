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

Then every observable occurrence gets its owner, in this order: (1) a
HAS_OBSERVABLE edge with stated=yes; (2) for aggregation=total over X, the
whole that contains X; (3) a HAS_OBSERVABLE edge with stated=no; (4) the root.
Rules 3 and 4 are flagged. Enumerated observables (scenario variables) have no
owner.

Level 2, observables. Occurrences are grouped by agglomerative clustering
(average linkage, cosine distance of embeddings of term, owner, kind and
state) under hard constraints:

- cannot-link: CL1 dimension differs, CL2 kind differs, CL3 owners differ
  (CL4 when one owner contains the other), CL5 statistic differs, CL6 total
  vs. not total, CL7 distinct symbols of one formula;
- must-link: ML1 the same name in overlapping text units of one file.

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
from .units import UnitsResult, dim_text

FAR = 1e6  # distance of a cannot-link pair (sklearn rejects inf)
RULES = ("CL1", "CL2", "CL3", "CL4", "CL5", "CL6", "CL7", "ML1")


@dataclass
class AlignmentConfig:
    system_descriptions: Optional[List[str]] = None  # file names; None or [] = auto
    distance_threshold: float = 0.35  # cosine distance for merging observables
    entity_similarity: float = 0.80  # minimum cosine similarity for rule 3 of systems
    entity_margin: float = 0.05  # best minus second best, for rule 3 of systems
    disabled_rules: Tuple[str, ...] = ()  # for ablations, e.g. ("CL3", "CL4")
    embedding_text: str = "signature"  # one of EMBEDDING_TEXTS, for ablations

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
        whole, part = mapping[str(c["whole"])]["entity"], mapping[str(c["part"])]["entity"]
        if part in parent and parent[part][0] != whole:
            issues.append(f"{part} is a part of both {parent[part][0]} and {whole}")
            continue
        parent[part] = (whole, c["multiplicity"], str(c["identical"]))
    wholes = {w for w, _, _ in parent.values()}
    roots = sorted(w for w in wholes if w not in parent)
    root = roots[0] if len(roots) == 1 else None
    if len(roots) != 1:
        issues.append(f"the part-of tree has {len(roots)} roots ({', '.join(roots) or 'none'}); "
                      "no root default for owners")

    carriers: Dict[str, List[str]] = {}
    for c in reading.carries:
        if _file_of(c) in sd_files:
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
    return systems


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
        stated = [systems.entity_of(e["system"]) for e in edges if e["stated"] == "yes"]
        inferred = [systems.entity_of(e["system"]) for e in edges if e["stated"] == "no"]
        owner, source = None, None
        if stated:
            owner, source = stated[0], "stated"
            if len(set(stated)) > 1:
                flags.append(f"several stated owners: {sorted(set(stated))}")
        elif o["aggregation"] == "total" and o["over"]:
            over = systems.entity_of(str(o["over"]))
            if over and over in systems.parent:
                owner, source = systems.parent[over][0], "aggregation"
            else:
                flags.append(f"total over {o['over']}, which has no whole in the part-of tree")
        if owner is None and inferred:
            owner, source = inferred[0], "inferred"
            flags.append("owner inferred by the LLM (stated=no)")
        if owner is None:
            owner, source = systems.root, "root"
            flags.append("no owner in the text: root default" if systems.root
                         else "no owner in the text and no root")
        owners[oid] = {"owner": owner, "owner_source": source, "flags": flags}
    return owners


# ====================================================================== level 2


def _signature(o: Dict[str, object], units: UnitsResult, owner: Dict[str, object],
               enum_values: Dict[str, List[str]]) -> Dict[str, object]:
    u = units.occurrences[str(o["id"])]
    return {
        "enum_values": sorted(enum_values.get(str(o["enum_type"]), [])) if o["enum_type"] else None,
        "owner": owner["owner"],
        "owner_source": owner["owner_source"],
        "kind": u.kind,
        "dimension": dim_text(u.dimension),
        "statistic": o["statistic"],
        "aggregation": o["aggregation"],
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
            "pairs": self.pairs,
            "issues": self.issues,
        }


def align(reading: GraphReading, units: UnitsResult, embedder: Optional[EmbeddingCache],
          cfg: Optional[AlignmentConfig] = None) -> AlignmentResult:
    cfg = cfg or AlignmentConfig()
    if cfg.embedding_text not in EMBEDDING_TEXTS:
        raise ValueError(f"alignment.embedding_text must be one of {EMBEDDING_TEXTS}, not {cfg.embedding_text!r}")
    disabled = set(cfg.disabled_rules)
    systems = align_systems(reading, cfg, embedder)
    owners = resolve_owners(reading, units, systems)
    issues = list(systems.issues)

    enum_values = {str(e["id"]): list(e["values"]) for e in reading.enum_types}
    items = []
    for o in reading.occurrences:
        sig = _signature(o, units, owners[str(o["id"])], enum_values)
        items.append({"id": str(o["id"]), "occ": o, "sig": sig,
                      "text": _embedding_text(o, sig, systems, cfg.embedding_text)})
    n = len(items)
    if n == 0:
        return AlignmentResult(systems, owners, [], [], issues)
    if embedder is None:
        raise ValueError("observable alignment needs embeddings")
    dist = cosine_distances(embedder.embed([it["text"] for it in items])).astype(float)

    symbol_pairs = _symbol_pairs(reading)
    reasons: Dict[Tuple[int, int], List[str]] = {}
    for i, j in combinations(range(n), 2):
        r = _cannot_link(items[i], items[j], systems, symbol_pairs, disabled)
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
        observables.append(_group(members, items, dist))
    observables.sort(key=lambda g: g["id"])

    pairs = []
    for i, j in combinations(range(n), 2):
        same = labels[_node_index(nodes, i)] == labels[_node_index(nodes, j)]
        r = reasons.get((i, j), [])
        if same or dist[i, j] < cfg.distance_threshold + 0.15:
            pairs.append({"a": items[i]["id"], "b": items[j]["id"], "distance": round(float(dist[i, j]), 4),
                          "cannot_link": r, "merged": same})
    pairs.sort(key=lambda p: p["distance"])
    return AlignmentResult(systems, owners, observables, pairs, issues)


def _node_index(nodes: List[List[int]], i: int) -> int:
    return next(k for k, node in enumerate(nodes) if i in node)


def _group(members: List[int], items, dist) -> Dict[str, object]:
    sigs = [items[i]["sig"] for i in members]
    if len(members) == 1:
        confidence = "single"
    elif any(s["owner_source"] in {"inferred", "root"}
             or (s["dimension"] is None and s["kind"] != "enumeration") for s in sigs):
        confidence = "low"
    elif all(s == {**sigs[0], "owner_source": s["owner_source"]} for s in sigs) and all(
            v is not None for k, v in sigs[0].items()
            if k not in {"statistic", "aggregation", "state", "enum_values"}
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
