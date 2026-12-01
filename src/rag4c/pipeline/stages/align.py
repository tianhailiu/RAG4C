"""Stage 05: align the records of different text units (design: redesign 2026-12-01).

Systems are clustered by the embedding of name and definition (average linkage).
Two systems never share a cluster if

- one contains the other, directly or over other clusters;
- a text unit lists them as separate parts of one whole;
- one carries the other, or contains a system that carries it.

Observables are clustered in the same way, also across systems. Two observables
never share a cluster if

- their dimensions differ;
- they have no common system, and the structure keeps their systems apart (whole
  and part, parts of one whole, carried item and carrier);
- both occur in one accepted relation or in one statement;
- one is measured in turns and the other in angles.

Systems with the same name have distance 0, and so have observables with the same
name and a common system. A cluster joined by embedding alone
is uncertain: the names differ, and only their meaning is similar.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from itertools import combinations
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import numpy as np

from ..utils.embeddings import EmbeddingCache, cosine_distances
from .dimensions import Dimensions
from .reading import Reading, System

Members = Sequence[int]


def cluster(dist: np.ndarray, threshold: float, allowed: Callable[[Members, Members], bool]) -> List[List[int]]:
    """Average-linkage clustering that merges only pairs of clusters that ``allowed`` accepts.

    A refusal must be final: clusters that contain two refused ones are refused too.
    """
    n = len(dist)
    groups: Dict[int, List[int]] = {i: [i] for i in range(n)}
    d = np.array(dist, dtype=float)
    np.fill_diagonal(d, np.inf)
    while n > 1:
        i, j = sorted(int(x) for x in np.unravel_index(int(np.argmin(d)), d.shape))
        if not d[i, j] <= threshold:
            break
        a, b = groups[i], groups[j]
        if not allowed(a, b):
            d[i, j] = d[j, i] = np.inf
            continue
        row = (len(a) * d[i] + len(b) * d[j]) / (len(a) + len(b))  # a refused pair stays infinite
        row[[i, j]] = np.inf
        d[i, :] = d[:, i] = row
        d[j, :] = d[:, j] = np.inf
        groups[i] = sorted(a + b)
        del groups[j]
    return sorted(groups.values())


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

    def apart(self, a: str, b: str) -> bool:
        """The structure says that a and b are different systems."""
        if a == b:
            return False
        if a in self.within(b) or b in self.within(a):
            return True
        if any((w, a) in self.parts and (w, b) in self.parts for w, _ in self.parts):
            return True
        return any(i in (a, b) and (c in (a, b) or c in self.within(b if i == a else a)) for c, i in self.loads)

    def count(self, whole: str, part: str) -> Optional[int]:
        """How many of ``part`` are in ``whole``, over all levels; None if a number is unknown."""
        total = 0
        for (w, p), k in self.parts.items():
            if w != whole or (p != part and part not in self.within(p)):
                continue
            below = 1 if p == part else self.count(p, part)
            if k is None or below is None:
                return None
            total += k * below
        return total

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
        if key[0] == key[1] or key[0] in out.within(key[1]):
            out.issues.append(f"{key[0]} contains {key[1]} and is contained in it; ignored")
            continue
        known = out.parts.get(key)
        if known is not None and p.multiplicity is not None and known != p.multiplicity:
            out.issues.append(f"{key[0]} contains {known} or {p.multiplicity} of {key[1]}; the first number counts")
        out.parts[key] = known if known is not None else p.multiplicity
    out.loads = {(out.of[x.carrier], out.of[x.item]) for x in r.loads}
    return out


# ---------------------------------------------------------------- observables

@dataclass
class Variable:
    """One quantity: the observable records that denote it."""

    id: str
    members: List[str]  # observable ids
    uncertain: bool  # joined by embedding, not by name
    max_distance: float
    owners: List[str]  # systems


@dataclass
class Observables:
    variables: List[Variable] = field(default_factory=list)
    of: Dict[str, str] = field(default_factory=dict)  # observable -> variable
    near: List[Dict[str, object]] = field(default_factory=list)  # similar pairs that were not joined

    def to_dict(self) -> Dict[str, object]:
        return {"variables": [asdict(v) for v in self.variables], "near": self.near}


def _together(r: Reading, accepted: Iterable[Dict[str, str]]) -> Set[frozenset]:
    """Pairs of observables that occur in one accepted relation or in one statement."""
    groups = [set(b.values()) for b in accepted] + [set(q.bindings.values()) for q in r.requirements]
    return {frozenset(p) for g in groups for p in combinations(sorted(g), 2)}


def align_observables(r: Reading, d: Dimensions, s: Systems, accepted: Iterable[Dict[str, str]],
                      embedder: EmbeddingCache, threshold: float = 0.35) -> Observables:
    """``accepted``: the bindings of the accepted relations (names -> observables)."""
    out = Observables()
    o = r.observables
    if not o:
        return out
    owners = [{s.of[x] for x in x_.owners} for x_ in o]
    together = _together(r, accepted)

    pairs = {(a, b): s.apart(a, b) for a in set().union(*owners) for b in set().union(*owners)}

    def why_not(i: int, j: int) -> Optional[str]:
        if not owners[i] & owners[j] and any(pairs[a, b] for a in owners[i] for b in owners[j]):
            return "different systems"
        if d.of.get(o[i].id) is None or d.of.get(o[i].id) != d.of.get(o[j].id):
            return "different dimensions"
        if frozenset((o[i].id, o[j].id)) in together:
            return "in one relation or statement"
        if {d.angular.get(o[i].id), d.angular.get(o[j].id)} == {"turns", "angles"}:
            return "turns and angles"
        return None

    similarity = cosine_distances(embedder.embed([text(x.name, x.definition) for x in o])).astype(float)
    dist = similarity.copy()
    for i, j in combinations(range(len(o)), 2):
        if _phrase(o[i].name) == _phrase(o[j].name) and owners[i] & owners[j]:
            dist[i, j] = dist[j, i] = 0.0
    reason = {(i, j): why_not(i, j) for i, j in combinations(range(len(o)), 2)}

    def allowed(a: Members, b: Members) -> bool:
        return not any(reason[min(i, j), max(i, j)] for i in a for j in b)

    taken: Set[str] = set()
    for g in cluster(dist, threshold, allowed):
        members = [o[i] for i in g]
        own = sorted(set().union(*(owners[i] for i in g)))
        phrases = [_phrase(m.name) for m in members]
        name = max(sorted(set(phrases)), key=phrases.count).replace(" ", "_")
        base = vid = f"{own[0]}__{name}" if own else name
        k = 2
        while vid in taken:
            vid, k = f"{base}_{k}", k + 1
        taken.add(vid)
        out.variables.append(Variable(vid, [m.id for m in members], len(set(phrases)) > 1, round(max(
            (float(similarity[i, j]) for i, j in combinations(g, 2)), default=0.0), 4), own))
        out.of.update({m.id: vid for m in members})
    for (i, j), why in reason.items():
        if dist[i, j] <= threshold and out.of[o[i].id] != out.of[o[j].id]:
            out.near.append({"a": o[i].id, "b": o[j].id, "distance": round(float(dist[i, j]), 4),
                             "why": why or "average distance or structure of the clusters"})
    out.near.sort(key=lambda p: p["distance"])
    return out
