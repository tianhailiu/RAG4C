"""Stage 05: align the records of different text units (design: redesign 2026-12-01).

Systems are clustered by the embedding of name and definition (average linkage).
Two systems never share a cluster if

- one contains the other, directly or over other clusters;
- a text unit lists them as separate parts of one whole;
- one carries the other, or contains a system that carries it.

Systems with the same name have distance 0. A cluster joined by embedding alone
is uncertain: the names differ, and only their meaning is similar.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from itertools import combinations
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from ..utils.embeddings import EmbeddingCache, cosine_distances
from .reading import Reading, System

Members = Sequence[int]


def cluster(dist: np.ndarray, threshold: float, allowed: Callable[[Members, Members], bool]) -> List[List[int]]:
    """Average-linkage clustering that merges only pairs of clusters that ``allowed`` accepts."""
    groups: List[List[int]] = [[i] for i in range(len(dist))]
    while True:
        pairs = sorted((float(dist[np.ix_(a, b)].mean()), i, j)
                       for (i, a), (j, b) in combinations(enumerate(groups), 2))
        for d, i, j in pairs:
            if d > threshold:
                return sorted(groups)
            if allowed(groups[i], groups[j]):
                groups[i] = sorted(groups[i] + groups[j])
                del groups[j]
                break
        else:
            return sorted(groups)


@dataclass
class Entity:
    """One system: the records of all text units that denote it."""

    id: str
    members: List[str]  # ids of the system records
    uncertain: bool  # joined by embedding, not by name
    max_distance: float


@dataclass
class Systems:
    entities: List[Entity] = field(default_factory=list)
    of: Dict[str, str] = field(default_factory=dict)  # system record -> entity
    parts: Dict[Tuple[str, str], Optional[int]] = field(default_factory=dict)  # (whole, part) -> multiplicity
    loads: Set[Tuple[str, str]] = field(default_factory=set)  # (carrier, item)
    near: List[Dict[str, object]] = field(default_factory=list)  # similar pairs that were not joined
    issues: List[str] = field(default_factory=list)

    def within(self, whole: str) -> Set[str]:
        """All direct and indirect parts."""
        out: Set[str] = set()
        todo = [whole]
        while todo:
            w = todo.pop()
            new = {p for (x, p) in self.parts if x == w} - out
            out |= new
            todo += new
        return out

    def to_dict(self) -> Dict[str, object]:
        return {"entities": [asdict(e) for e in self.entities],
                "parts": [{"whole": w, "part": p, "multiplicity": k} for (w, p), k in sorted(self.parts.items())],
                "loads": [{"carrier": c, "item": i} for c, i in sorted(self.loads)],
                "near": self.near, "issues": self.issues}


def _phrase(name: str) -> str:
    return " ".join(name.replace("_", " ").split()).lower()


def text(name: str, definition: Optional[str]) -> str:
    return f"{_phrase(name)}: {definition}" if definition else _phrase(name)


def align_systems(r: Reading, embedder: EmbeddingCache, threshold: float = 0.35) -> Systems:
    out = Systems()
    s: List[System] = r.systems
    if not s:
        return out
    index = {x.id: i for i, x in enumerate(s)}
    similarity = cosine_distances(embedder.embed([text(x.name, x.definition) for x in s])).astype(float)
    dist = similarity.copy()
    for i, j in combinations(range(len(s)), 2):
        if _phrase(s[i].name) == _phrase(s[j].name):
            dist[i, j] = dist[j, i] = 0.0

    forbidden: Dict[Tuple[int, int], str] = {}

    def forbid(a: str, b: str, why: str) -> None:
        i, j = sorted((index[a], index[b]))
        if i != j:
            forbidden.setdefault((i, j), why)

    parts_of: Dict[str, List[str]] = {}
    for p in r.parts:
        parts_of.setdefault(p.whole, []).append(p.part)
    for ps in parts_of.values():
        for a, b in combinations(ps, 2):
            forbid(a, b, "separate parts of one whole")

    # Part-of and carries between the clusters built so far: a merge must not
    # make a system contain or carry itself.
    group = list(range(len(s)))

    def contains(a: int, b: int) -> bool:
        seen, todo = set(), [a]
        while todo:
            g = todo.pop()
            for p in r.parts:
                if group[index[p.whole]] == g:
                    n = group[index[p.part]]
                    if n == b:
                        return True
                    if n not in seen:
                        seen.add(n)
                        todo.append(n)
        return False

    def carries(a: int, b: int) -> bool:
        return any(group[index[x.item]] == b and (group[index[x.carrier]] == a or contains(a, group[index[x.carrier]]))
                   for x in r.loads)

    def allowed(a: Members, b: Members) -> bool:
        if any((min(i, j), max(i, j)) in forbidden for i in a for j in b):
            return False
        ga, gb = group[a[0]], group[b[0]]
        if contains(ga, gb) or contains(gb, ga) or carries(ga, gb) or carries(gb, ga):
            return False
        for i in b:
            group[i] = ga
        return True

    for g in cluster(dist, threshold, allowed):
        members = [s[i] for i in g]
        names = [_phrase(m.name) for m in members]
        name = max(sorted(set(names)), key=names.count).replace(" ", "_")
        taken = {e.id for e in out.entities}
        eid, k = name, 2
        while eid in taken:
            eid, k = f"{name}_{k}", k + 1
        out.entities.append(Entity(eid, [m.id for m in members], len(set(names)) > 1, round(max(
            (float(similarity[i, j]) for i, j in combinations(g, 2)), default=0.0), 4)))
        out.of.update({m.id: eid for m in members})

    for i, j in combinations(range(len(s)), 2):
        a, b = out.of[s[i].id], out.of[s[j].id]
        if a != b and _phrase(s[i].name) == _phrase(s[j].name):
            out.issues.append(f"{s[i].id} and {s[j].id} have the same name, but the system structure keeps them apart")
        if a != b and dist[i, j] <= threshold:
            out.near.append({"a": s[i].id, "b": s[j].id, "distance": round(float(dist[i, j]), 4),
                             "why": forbidden.get((i, j), "structure or average distance of the clusters")})
    out.near.sort(key=lambda p: p["distance"])

    for p in r.parts:
        key = out.of[p.whole], out.of[p.part]
        known = out.parts.get(key)
        if known is not None and p.multiplicity is not None and known != p.multiplicity:
            out.issues.append(f"{key[0]} contains {known} or {p.multiplicity} of {key[1]}; the first number counts")
        out.parts[key] = known if known is not None else p.multiplicity
    out.loads = {(out.of[x.carrier], out.of[x.item]) for x in r.loads}
    return out
