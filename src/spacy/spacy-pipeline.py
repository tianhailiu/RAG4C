#!/usr/bin/env python3
"""
Extract "observable" candidates from all text files in a folder using spaCy,
write them to observables.json as a flat list: ["obs1", "obs2", ...],
then group them semantically into synonym/near-synonym clusters and write
groups.json as: [["obsA","obsB"], ["obsC"], ...].

Usage:
  python extract_observables.py --in ./specs --out ./out \
      --spacy-model en_core_web_sm --sim-threshold 0.78

Notes:
- Extraction: spaCy noun chunks + requirement-sentence + verb/object heuristics.
- Grouping: vector embeddings (spaCy vectors if available, else SentenceTransformers if installed).
- Similarity grouping is "semantic similarity" (near-synonyms), not guaranteed strict synonymy.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Set, Tuple

import spacy


# -----------------------------
# Configuration / Heuristics
# -----------------------------

REQUIREMENT_TRIGGERS = {
    "shall", "should", "must", "require", "need", "ensure"
}

# Verbs that typically take observables as objects in requirements text.
OBSERVATION_VERBS = {
    "log", "monitor", "measure", "record", "sample", "store", "report", "detect", "track"
}

# Heads that are usually *actors* or generic placeholders, not observables.
GENERIC_HEADS = {
    "system", "controller", "ecu", "unit", "component", "device", "module", "software",
    "value", "data", "information", "parameter", "signal", "message", "packet", "frame",
    "requirement", "specification", "function", "operation", "time", "interval"
}

# Common “boilerplate” noun phrases to drop (normalized form).
DROP_PHRASES = {
    "the system", "system", "this system", "controller", "the controller",
    "the ecu", "ecu",
}

# File types to read by default.
DEFAULT_EXTS = {".txt", ".md", ".rst", ".req", ".spec"}


# -----------------------------
# Utilities
# -----------------------------

def read_text_file(path: Path) -> str:
    # Robust-ish read; you can adjust encodings as needed
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return path.read_text(errors="ignore")


def iter_files(folder: Path, exts: Set[str], recursive: bool) -> Iterable[Path]:
    if recursive:
        for p in folder.rglob("*"):
            if p.is_file() and p.suffix.lower() in exts:
                yield p
    else:
        for p in folder.iterdir():
            if p.is_file() and p.suffix.lower() in exts:
                yield p


def normalize_whitespace(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def normalize_phrase(span) -> str:
    """
    Canonicalize a candidate observable phrase:
      - lowercase lemmas
      - drop determiners/punct
      - keep compounds (e.g., "engine speed")
    """
    toks = []
    for tok in span:
        if tok.pos_ in {"DET", "PUNCT", "SPACE"}:
            continue
        if tok.like_num:
            # Drop raw numeric tokens from the *name* (keep semantics separate if needed)
            continue
        lemma = tok.lemma_.lower()
        toks.append(lemma)
    s = " ".join(toks)
    s = normalize_whitespace(s)
    return s


def is_requirement_sentence(sent) -> bool:
    # Simple trigger-based filter
    for tok in sent:
        if tok.lemma_.lower() in REQUIREMENT_TRIGGERS:
            return True
    return False


def is_candidate_observable(chunk) -> bool:
    """
    Baseline filtering for noun chunks:
      - root should be NOUN/PROPN
      - exclude generic actor-ish heads
      - exclude very short/generic phrases
    """
    root = chunk.root
    if root.pos_ not in {"NOUN", "PROPN"}:
        return False

    head = root.lemma_.lower()
    if head in GENERIC_HEADS:
        return False

    s = normalize_phrase(chunk)
    if not s or s in DROP_PHRASES:
        return False

    # avoid single very-generic tokens
    if s in GENERIC_HEADS:
        return False

    # avoid 1-character tokens etc.
    if len(s) < 2:
        return False

    return True


def is_observed_object(chunk) -> bool:
    """
    Higher-precision heuristic:
    observable candidates often appear as objects/prep objects of observation verbs.
    """
    root = chunk.root
    # obj/dobj are used depending on spaCy version/model
    if root.dep_ not in {"dobj", "obj", "pobj", "attr"}:
        return False

    # Look upward for an observation verb (direct head or head's head)
    heads = [root.head]
    if root.head is not None:
        heads.append(root.head.head)

    for h in heads:
        if h is None:
            continue
        if h.pos_ == "VERB" and h.lemma_.lower() in OBSERVATION_VERBS:
            return True
    return False


# -----------------------------
# Extraction
# -----------------------------

def extract_observables_from_text(nlp, text: str, prefer_observed_objects: bool) -> Set[str]:
    doc = nlp(text)
    obs: Set[str] = set()

    for sent in doc.sents:
        if not is_requirement_sentence(sent):
            continue

        # Candidate noun chunks in sentence
        for chunk in sent.noun_chunks:
            if not is_candidate_observable(chunk):
                continue

            if prefer_observed_objects:
                # Keep if it's likely the *thing being logged/measured/etc.*
                if not is_observed_object(chunk):
                    continue

            norm = normalize_phrase(chunk)
            if norm and norm not in DROP_PHRASES:
                obs.add(norm)

    return obs


# -----------------------------
# Embeddings + Grouping
# -----------------------------

@dataclass
class Embedder:
    name: str
    embed_fn: callable  # (List[str]) -> "np.ndarray"

def build_embedder(nlp, st_model_name: Optional[str]) -> Embedder:
    """
    Prefer spaCy vectors if available. If the loaded model has no vectors,
    fall back to SentenceTransformers if installed.
    """
    # spaCy vectors available?
    if getattr(nlp.vocab, "vectors_length", 0) and nlp.vocab.vectors_length > 0:
        import numpy as np

        def spacy_embed(texts: List[str]) -> "np.ndarray":
            # Using Doc.vector (average of token vectors); for phrases it's usually fine.
            vecs = []
            for t in texts:
                d = nlp(t)
                v = d.vector
                vecs.append(v)
            return np.vstack(vecs)

        return Embedder(name=f"spacy:{nlp.meta.get('name','model')}", embed_fn=spacy_embed)

    # Fall back to sentence-transformers
    try:
        from sentence_transformers import SentenceTransformer
        import numpy as np  # noqa: F401

        model_name = st_model_name or "sentence-transformers/all-MiniLM-L6-v2"
        model = SentenceTransformer(model_name)

        def st_embed(texts: List[str]):
            # normalize_embeddings=True yields cosine-friendly vectors
            return model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

        return Embedder(name=f"st:{model_name}", embed_fn=st_embed)
    except Exception as e:
        raise RuntimeError(
            "No vector embeddings available.\n"
            "- Either use a spaCy model with vectors (en_core_web_md or en_core_web_lg), or\n"
            "- Install sentence-transformers: pip install sentence-transformers\n"
            f"Underlying error: {e}"
        )


def cosine_sim_matrix(vectors):
    import numpy as np

    # Ensure normalized for cosine
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    v = vectors / norms
    return v @ v.T


def greedy_similarity_clustering(items: List[str], vectors, sim_threshold: float) -> List[List[str]]:
    """
    Simple greedy clustering:
      - iterate items in input order
      - assign item to the cluster whose centroid is most similar (>= threshold)
      - else start a new cluster

    This is fast, deterministic, and good enough for a first baseline.
    """
    import numpy as np

    if not items:
        return []

    # normalize vectors for cosine
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    vecs = vectors / norms

    clusters: List[List[int]] = []
    centroids: List[np.ndarray] = []

    for i, v in enumerate(vecs):
        best_k = -1
        best_sim = -1.0
        for k, c in enumerate(centroids):
            sim = float(v @ c)
            if sim > best_sim:
                best_sim = sim
                best_k = k

        if best_sim >= sim_threshold and best_k >= 0:
            clusters[best_k].append(i)
            # update centroid
            new_cent = np.mean(vecs[clusters[best_k]], axis=0)
            new_cent /= (np.linalg.norm(new_cent) or 1.0)
            centroids[best_k] = new_cent
        else:
            clusters.append([i])
            centroids.append(v.copy())

    # Convert index clusters to string clusters; sort each cluster for stability
    grouped = []
    for idxs in clusters:
        group = [items[j] for j in idxs]
        group = sorted(set(group))
        grouped.append(group)

    # Sort clusters by size (desc) then lexicographically
    grouped.sort(key=lambda g: (-len(g), g[0] if g else ""))
    return grouped


# -----------------------------
# Main
# -----------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="in_dir", required=True, help="Input folder containing requirements/spec text files.")
    ap.add_argument("--out", dest="out_dir", required=True, help="Output folder for JSON files.")
    ap.add_argument("--spacy-model", default="en_core_web_sm", help="spaCy model name (e.g., en_core_web_sm/md/lg).")
    ap.add_argument("--recursive", action="store_true", help="Scan input folder recursively.")
    ap.add_argument("--exts", default=",".join(sorted(DEFAULT_EXTS)),
                    help="Comma-separated list of file extensions to include (default: .txt,.md,.rst,.req,.spec)")
    ap.add_argument("--prefer-observed-objects", action="store_true",
                    help="If set, keep mainly noun chunks that look like objects of verbs such as log/monitor/measure.")
    ap.add_argument("--sim-threshold", type=float, default=0.78,
                    help="Cosine similarity threshold for grouping (0.70-0.85 typical).")
    ap.add_argument("--st-model", default=None,
                    help="SentenceTransformers model name (only used if spaCy model has no vectors).")
    args = ap.parse_args()

    in_dir = Path(args.in_dir).expanduser().resolve()
    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    exts = {e.strip().lower() for e in args.exts.split(",") if e.strip()}
    if not in_dir.exists() or not in_dir.is_dir():
        raise SystemExit(f"Input directory does not exist or is not a directory: {in_dir}")

    # Load spaCy
    nlp = spacy.load(args.spacy_model)
    # Ensure sentence boundaries exist even if no parser; parser is typically present in en_core_web_*
    if "sentencizer" not in nlp.pipe_names and "parser" not in nlp.pipe_names:
        nlp.add_pipe("sentencizer")

    # Extract
    all_obs: Set[str] = set()
    files = list(iter_files(in_dir, exts=exts, recursive=args.recursive))
    for p in files:
        text = read_text_file(p)
        obs = extract_observables_from_text(nlp, text, prefer_observed_objects=args.prefer_observed_objects)
        all_obs.update(obs)

    observables = sorted(all_obs)

    # Write flat observables list
    obs_path = out_dir / "observables.json"
    obs_path.write_text(json.dumps(observables, indent=2, ensure_ascii=False), encoding="utf-8")

    # Group semantically
    embedder = build_embedder(nlp, st_model_name=args.st_model)
    vectors = embedder.embed_fn(observables)
    groups = greedy_similarity_clustering(observables, vectors, sim_threshold=args.sim_threshold)

    groups_path = out_dir / "groups.json"
    groups_path.write_text(json.dumps(groups, indent=2, ensure_ascii=False), encoding="utf-8")

    # Small console summary
    print(f"Read files: {len(files)}")
    print(f"Observables extracted: {len(observables)} -> {obs_path}")
    print(f"Groups formed: {len(groups)} (embedder={embedder.name}, threshold={args.sim_threshold}) -> {groups_path}")


if __name__ == "__main__":
    main()
