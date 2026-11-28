from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import json
import math
import os
import re
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
import logging

from ..utils.token_costs import TokenCosts

logger = logging.getLogger(__name__)

try:
    import faiss  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    faiss = None  # type: ignore

try:
    # OpenAI SDK v1
    from openai import OpenAI  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    OpenAI = None  # type: ignore


@dataclass
class SynonymConfig:
    entity_type: str = "observable"
    algorithm: str = "faiss"  # "faiss" (default) or "kmeans"
    n_clusters: Optional[int] = None  # if None, use heuristic
    random_state: int = 42


def _resolve_graphrag_output_dir(vector_space: Dict[str, Any]) -> Optional[Path]:
    status = (vector_space or {}).get("status", {})
    out_dir = status.get("output_dir")
    if not out_dir:
        return None
    p = Path(out_dir)
    return p if p.exists() else None


def _load_entities_df(output_dir: Path) -> Optional[pd.DataFrame]:
    """
    Load entities.parquet directly using the known GraphRAG schema.
    Expected columns: id, human_readable_id, title, type, description,
    text_unit_ids, frequency, degree, x, y.
    """
    ent_file = output_dir / "entities.parquet"
    if not ent_file.exists():
        return None
    try:
        return pd.read_parquet(ent_file)
    except Exception:
        return None


def _tfidf_embeddings(texts: List[str]) -> np.ndarray:
    vec = TfidfVectorizer(max_features=4096)
    X = vec.fit_transform(texts)
    return X.toarray().astype(np.float32)


def _semantic_embeddings(texts: List[str], token_costs: TokenCosts | None = None) -> Optional[np.ndarray]:
    """
    Build semantic embeddings for input texts using OpenAI Embeddings API (or compatible).
    Environment variables used (first non-empty wins):
      - API key: EMBEDDING_MODEL_API_KEY, OPENAI_API_KEY, GRAPHRAG_API_KEY
      - API base: EMBEDDING_MODEL_API_BASE, OPENAI_BASE_URL
      - Model:    EMBEDDING_MODEL_NAME (default: text-embedding-3-small)
    Returns None if client/model not available or on error.
    """
    if OpenAI is None:
        logger.info("semantic embeddings: OpenAI SDK not available; returning None")
        return None

    api_key = (
        os.getenv("EMBEDDING_MODEL_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or os.getenv("GRAPHRAG_API_KEY")
    )
    if not api_key:
        logger.info("semantic embeddings: no API key found in env (EMBEDDING_MODEL_API_KEY/OPENAI_API_KEY/GRAPHRAG_API_KEY)")
        return None

    base_url = os.getenv("EMBEDDING_MODEL_API_BASE") or os.getenv("OPENAI_BASE_URL")
    model = os.getenv("EMBEDDING_MODEL_NAME", "text-embedding-3-small")

    try:
        client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)
        logger.debug("semantic embeddings: requesting model=%s base_url=%s", model, base_url or "<default>")
        # The embeddings API accepts a list of inputs; handle large inputs by simple batching
        batch_size = 128
        all_vecs: List[np.ndarray] = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            resp = client.embeddings.create(model=model, input=batch)
            if token_costs is not None:
                token_costs.record(
                    f"openai/{resp.model or model}",
                    resp.usage.model_dump() if resp.usage else None,
                    api_base=str(client.base_url),
                )
            vecs = [np.asarray(d.embedding, dtype=np.float32) for d in resp.data]
            all_vecs.extend(vecs)
        if len(all_vecs) != len(texts):
            logger.warning("semantic embeddings: received %d vectors for %d inputs; returning None", len(all_vecs), len(texts))
            return None
        return np.stack(all_vecs, axis=0)
    except Exception as e:
        logger.warning("semantic embeddings: exception while fetching embeddings: %s", e)
        return None


def _unit_normalize(X: np.ndarray) -> np.ndarray:
    # L2-normalize rows; avoid divide-by-zero
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return X / norms


def _determine_clusters(n: int, override: Optional[int]) -> int:
    if override is not None and override > 0:
        return min(override, n)
    return max(1, int(round(math.sqrt(max(1, n)))))


def _choose_k_via_silhouette(X: np.ndarray, *, min_k: int = 2, max_k: Optional[int] = None) -> int:
    n = X.shape[0]
    if max_k is None:
        max_k = max(2, min(10, n - 1))
    # If not enough samples for 2 clusters, fall back to 1
    if n < 3 or min_k >= max_k:
        return 1
    best_k = None
    best_score = -1.0
    for k in range(min_k, max_k + 1):
        try:
            model = AgglomerativeClustering(n_clusters=k, metric="cosine", linkage="average")
            labels = model.fit_predict(X)
            # Ensure at least 2 labels
            if len(set(labels)) < 2:
                continue
            score = silhouette_score(X, labels, metric="cosine")
            if score > best_score:
                best_score = score
                best_k = k
        except Exception:
            continue
    return best_k if best_k is not None else 1


def _cluster_faiss(X: np.ndarray, k: int, random_state: int) -> np.ndarray:
    if faiss is None:
        km = KMeans(n_clusters=k, n_init=10, random_state=random_state)
        return km.fit_predict(X)
    d = X.shape[1]
    Xf = X.astype(np.float32, copy=False)
    clus = faiss.Kmeans(d, k, niter=20, verbose=False, spherical=False, seed=random_state)
    clus.train(Xf)
    D, I = clus.index.search(Xf, 1)
    labels = I.reshape(-1)
    return labels


def _cluster_kmeans(X: np.ndarray, k: int, random_state: int) -> np.ndarray:
    km = KMeans(n_clusters=k, n_init=10, random_state=random_state)
    labels = km.fit_predict(X)
    return labels


def _cluster_agglomerative(X: np.ndarray, k: int, distance_threshold: Optional[float] = None) -> np.ndarray:
    if distance_threshold is not None:
        # Use distance threshold instead of fixed number of clusters
        model = AgglomerativeClustering(
            n_clusters=None, 
            distance_threshold=distance_threshold, 
            metric="cosine", 
            linkage="average"
        )
    else:
        # Keep the original behavior with fixed k
        model = AgglomerativeClustering(n_clusters=k, metric="cosine", linkage="average")
    labels = model.fit_predict(X)
    return labels


def _build_synonym_map(names: List[str], labels: np.ndarray) -> List[set]:
    clusters: Dict[int, Set[str]] = {}
    # Collect canonical names per label
    for n, lab in zip(names, labels):
        clusters.setdefault(int(lab), set()).add(_canonical_name(n))
    # Return list of sets (canonicalized), only multi-member clusters
    synonym_groups: List[set] = []
    for members in clusters.values():
        if len(members) >= 2:
            synonym_groups.append(set(members))
    return synonym_groups

def _tokenize_name(name: str) -> List[str]:
    """
    Generic name tokenizer: splits on underscores/dashes and case boundaries,
    returns uppercase tokens without any domain-specific replacements.
    This avoids altering semantics while enabling general token-based similarity.
    """
    n = str(name or "").strip()
    if not n:
        return []
    # Split by separators
    parts: List[str] = []
    for p in n.replace("-", "_").split("_"):
        p = p.strip()
        if not p:
            continue
        # Further split camelCase or PascalCase boundaries
        buf = []
        start = 0
        for i in range(1, len(p)):
            if p[i].isalpha() and p[i-1].islower() and p[i].isupper():
                buf.append(p[start:i])
                start = i
        buf.append(p[start:])
        parts.extend(buf)
    # Uppercase tokens and filter empty
    return [t.upper() for t in parts if t]


def _canonical_name(name: str) -> str:
    """
    Normalize any observable/entity name to snake_lowercase.
    This treats SNAKE_UPPER and other casings uniformly so clustering
    is case-insensitive and output is consistent.
    """
    n = str(name or "").strip()
    if not n:
        return ""
    # Replace dashes with underscores first
    n = n.replace("-", "_")
    # If already contains underscores, just lower-case it
    if "_" in n:
        return n.lower()
    # Otherwise, split camel/Pascal and join with underscores, then lower
    tokens = _tokenize_name(n)
    if not tokens:
        return n.lower()
    return "_".join(t.lower() for t in tokens)


def _combine_text_for_embedding(names: List[str], descriptions: List[str]) -> List[str]:
    """
    Combine entity names and descriptions for better semantic embeddings.
    Format: "name: description" or just "name" if description is empty.
    Also augment with tokenized name tokens (general, no replacements) to help similarity.
    """
    combined_texts = []
    for name, desc in zip(names, descriptions):
        raw_name = str(name).strip()
        tokens = _tokenize_name(raw_name)
        token_str = " ".join(tokens)
        desc = str(desc or "").strip()
        if desc and desc.lower() not in ["", "nan", "none", "null"]:
            combined_text = f"{raw_name} | {token_str}: {desc}"
        else:
            combined_text = f"{raw_name} | {token_str}" if token_str else raw_name
        combined_texts.append(combined_text)
    return combined_texts


def detect_synonyms(
    vector_space: Dict[str, Any],
    *,
    entity_type: str = "observable",
    exclude_names: Optional[Set[str]] = None,
    algorithm: str = "faiss",
    n_clusters: Optional[int] = None,
    distance_threshold: Optional[float] = None,
    random_state: int = 42,
    token_costs: TokenCosts | None = None,
) -> List[set]:  # Changed return type
    """
    Detect synonyms by clustering semantic embeddings of entity descriptions
    (OpenAI Embeddings API), with TF-IDF fallback when semantic embeddings
    are unavailable. Uses the fixed entities.parquet schema.

    Assumptions:
    - entities.parquet has columns: id, human_readable_id, title, type, description,
      text_unit_ids, frequency, degree, x, y.

    Parameters
    - vector_space: the dict produced by build_vector_space (02_vector_space.json content)
    - entity_type: filter entities by df['type'] value (default: "observable")
    - exclude_names: canonical entity names already assigned by authoritative evidence
    - algorithm: "agglomerative" (hierarchical, cosine/average), "faiss" (KMeans), or "kmeans" (sklearn)
    - n_clusters: optional number of clusters; if None and algorithm=="agglomerative", use silhouette-based auto-k; otherwise sqrt(n) heuristic
    - distance_threshold: cosine distance threshold for agglomerative clustering (if specified, overrides n_clusters)

    Returns
    - List of sets, each containing synonymous terms from df['title']
    """
    logger.info("detect_synonyms: start (entity_type=%s, algorithm=%s, n_clusters=%s, distance_threshold=%s, random_state=%s)", entity_type, algorithm, str(n_clusters), str(distance_threshold), random_state)
    out_dir = _resolve_graphrag_output_dir(vector_space)
    if out_dir is None:
        logger.warning("detect_synonyms: GraphRAG output_dir not found in vector_space.status; returning empty result")
        return []  # Changed from {} to []

    logger.debug("detect_synonyms: using GraphRAG output_dir=%s", str(out_dir))
    df = _load_entities_df(out_dir)
    if df is None or df.empty:
        logger.warning("detect_synonyms: entities.parquet missing or empty; returning empty result")
        return []  # Changed from {} to []

    # Ensure required columns exist
    required_cols = {"title", "type", "description"}
    if not required_cols.issubset(set(df.columns)):
        # If schema is unexpectedly different, fail gracefully
        logger.warning("detect_synonyms: entities.parquet missing required columns %s (have=%s)", sorted(list(required_cols)), list(df.columns))
        return []  # Changed from {} to []

    # Filter by entity type
    pre_n = len(df)
    df = df[df["type"].astype(str).str.lower() == str(entity_type).lower()].copy()
    if exclude_names:
        excluded = {_canonical_name(name) for name in exclude_names}
        df = df[~df["title"].astype(str).map(_canonical_name).isin(excluded)].copy()
    logger.info("detect_synonyms: filtered entities by type '%s': %d -> %d", entity_type, pre_n, len(df))
    if df.empty:
        logger.info("detect_synonyms: no entities of requested type; returning empty result")
        return []  # Changed from {} to []

    names_orig = df["title"].astype(str).fillna("").tolist()
    descriptions = df["description"].astype(str).fillna("").tolist()

    # Build a canonicalized view for grouping to avoid case-induced splits
    names = [_canonical_name(n) for n in names_orig]
    if len(names) < 2:
        logger.info("detect_synonyms: only %d samples available (<2); returning empty result", len(names))
        return []

    # Combine names and descriptions for better semantic understanding (use original name for readability)
    combined_texts = _combine_text_for_embedding(names_orig, descriptions)
    logger.debug("detect_synonyms: prepared combined texts for %d entities", len(combined_texts))

    # Build embeddings from combined text via semantic model; fallback to TF-IDF
    emb = _semantic_embeddings(combined_texts, token_costs)
    if emb is None:
        logger.info("detect_synonyms: semantic embeddings unavailable; falling back to TF-IDF embeddings")
        # If semantic embeddings fail, try with combined texts using TF-IDF
        emb = _tfidf_embeddings(combined_texts)
    else:
        logger.info("detect_synonyms: using semantic embeddings (shape=%s)", str(emb.shape))
    if emb.shape[0] != len(names):
        logger.warning("detect_synonyms: embedding count (%d) != names (%d); returning empty result", emb.shape[0], len(names))
        return []  # Changed from {} to []

    # Normalize for cosine-based clustering/silhouette
    X = _unit_normalize(emb)
    logger.debug("detect_synonyms: normalized embeddings shape=%s", str(X.shape))

    algo = (algorithm or "").lower()
    logger.info("detect_synonyms: clustering algorithm='%s'", algo or "kmeans")

    if algo == "agglomerative":
        if distance_threshold is not None:
            logger.info("detect_synonyms: Agglomerative with distance_threshold=%s (metric=cosine, linkage=average)", str(distance_threshold))
            labels = _cluster_agglomerative(X, k=0, distance_threshold=distance_threshold)
        elif n_clusters is None:
            k = _choose_k_via_silhouette(X, min_k=2, max_k=max(2, min(10, n - 1)))
            logger.info("detect_synonyms: Agglomerative with auto-selected k via silhouette -> k=%d", k)
            labels = _cluster_agglomerative(X, k)
        else:
            k = max(2, _determine_clusters(n, n_clusters))
            logger.info("detect_synonyms: Agglomerative with fixed k=%d", k)
            labels = _cluster_agglomerative(X, k)
    elif algo == "faiss":
        k = _determine_clusters(n, n_clusters)
        k = max(1, k)
        logger.info("detect_synonyms: FAISS/KMeans with k=%d (random_state=%d)", k, random_state)
        labels = _cluster_faiss(X, k, random_state)
    else:  # "kmeans"
        k = _determine_clusters(n, n_clusters)
        k = max(1, k)
        logger.info("detect_synonyms: sklearn KMeans with k=%d (n_init=10, random_state=%d)", k, random_state)
        labels = _cluster_kmeans(X, k, random_state)

    groups = _build_synonym_map(names, labels)
    logger.info("detect_synonyms: formed %d clusters (multi-member only)", len(groups))
    return groups


def _context_synonym_groups(observable_names: Set[str], context_text: str) -> List[Set[str]]:
    """Extract authoritative synonym groups stated in the system context.

    The embedding model is useful for discovering candidates, but it can miss
    an explicit synonym pair when the descriptions are short or asymmetric.
    System-model statements such as "A and B name the same ...", "A and B
    are exact synonyms", or descriptions of an unchanged transmission are
    deterministic evidence and must take precedence.
    """
    if not context_text or len(observable_names) < 2:
        return []

    phrases = {
        name: re.sub(r"[_-]+", " ", name).lower()
        for name in observable_names
    }
    groups: List[Set[str]] = []
    # Evidence is local to a sentence or semicolon-delimited clause. This keeps
    # an unchanged transmission separate from a later scaling or command action.
    sentences = re.split(r"(?:\r?\n+)|(?<=[.!?;])\s+", context_text)
    evidence = re.compile(
        r"\b(?:exact\s+synonyms?|synonyms?|same\s+(?:quantity|force|interval|distance|torque|current|temperature|displacement|potential|value)|name\s+the\s+same|unchanged|without\s+(?:transformation|alteration|conversion))\b",
        flags=re.IGNORECASE,
    )
    for sentence in sentences:
        if not evidence.search(sentence):
            continue
        members = {
            name for name, phrase in phrases.items()
            # Permit natural possessives such as "driver's pedal effort".
            if re.search(
                r"\b" + re.escape(phrase).replace(r"\ ", r"(?:'s)?\s+") + r"\b",
                sentence.lower(),
            )
        }
        if len(members) < 2:
            continue
        # Merge overlapping declarations into one equivalence group.
        merged = set(members)
        remaining: List[Set[str]] = []
        for group in groups:
            if group & merged:
                merged.update(group)
            else:
                remaining.append(group)
        remaining.append(merged)
        groups = remaining
    return groups


def build_synonyms_payload(
    vector_space: Dict[str, Any],
    observables: List[Dict[str, Any]],
    *,
    context_text: str = "",
    entity_type: str = "observable",
    algorithm: str = "agglomerative",
    n_clusters: Optional[int] = None,
    distance_threshold: Optional[float] = 0.35,
    random_state: int = 42,
    token_costs: TokenCosts | None = None,
) -> List[List[str]]:
    """
    Build clusters of observables for step 04_synonym.
    Returns: List of clusters, where each cluster is a list of observables (strings) belonging to that cluster.
    Singletons are included as clusters of length 1 as well.
    """
    logger.info("build_synonyms_payload: start with %d observables (algorithm=%s, entity_type=%s, n_clusters=%s, distance_threshold=%s, random_state=%d)", len(observables or []), algorithm, entity_type, str(n_clusters), str(distance_threshold), random_state)
    # Prepare lookup from name -> info (using canonical names)
    name_info: Dict[str, Dict[str, Any]] = {}
    original_to_canon: Dict[str, str] = {}
    for ob in observables or []:
        nm_raw = str(ob.get("name", "") or "").strip()
        if not nm_raw:
            continue
        nm = _canonical_name(nm_raw)
        name_info[nm] = {**ob, "name": nm}
        original_to_canon[nm_raw] = nm
    logger.info("build_synonyms_payload: canonicalized %d observable name(s)", len(name_info))

    # Explicit synonym declarations in the system model are authoritative and
    # must be incorporated before embedding-based clustering.
    explicit_groups = _context_synonym_groups(set(name_info), context_text)
    if explicit_groups:
        logger.info("build_synonyms_payload: found %d explicit context synonym group(s)", len(explicit_groups))

    # Cluster names using existing synonym detection; if fails/empty, we still return entries with ontology==observable
    explicit_members = set().union(*explicit_groups) if explicit_groups else set()
    groups = detect_synonyms(
        vector_space,
        entity_type=entity_type,
        exclude_names=explicit_members,
        algorithm=algorithm,
        n_clusters=n_clusters,
        distance_threshold=distance_threshold,
        random_state=random_state,
        token_costs=token_costs,
    )
    logger.info("build_synonyms_payload: detect_synonyms returned %d groups", len(groups or []))

    # Build a map name -> group members for quick lookup (canonical)
    name_to_group: Dict[str, Set[str]] = {}
    for grp in groups or []:
        # ensure set
        if not isinstance(grp, set):
            grp = set(grp)
        # canonicalize members just in case
        canon_grp = { _canonical_name(n) for n in grp }
        for n in canon_grp:
            name_to_group[n] = set(canon_grp)
    logger.debug("build_synonyms_payload: names assigned to initial groups=%d", len(name_to_group))

    # Helper to choose ontology (representative) for a group
    def choose_ontology(members: Set[str]) -> str:
        if not members:
            return ""
        # Prefer the member with the longest non-empty description; fall back to longest name
        best = None
        best_len = -1
        for m in members:
            info = name_info.get(m, {})
            desc = str(info.get("description", "") or "")
            score = len(desc.strip())
            if score <= 0:
                score = len(str(m))
            if score > best_len:
                best = m
                best_len = score
        return best or next(iter(members))

    # General post-merge similarity refinement (no hardcoded replacements or domain words)
    # General similarity post-processing: merge groups if names are highly similar
    # using token Jaccard and character 3-gram TF-IDF cosine, without word replacements.
    def jaccard(a: Set[str], b: Set[str]) -> float:
        if not a and not b:
            return 1.0
        inter = len(a & b)
        union = len(a | b)
        return inter / union if union else 0.0

    # Precompute token sets and char 3-gram strings
    name_tokens: Dict[str, Set[str]] = {nm: set(_tokenize_name(nm)) for nm in name_info.keys()}
    char_texts: List[str] = []
    idx_of: Dict[str, int] = {}
    for i, nm in enumerate(sorted(name_info.keys())):
        idx_of[nm] = i
        s = nm.replace("_", " ").replace("-", " ")
        # Build overlapping trigrams as a bag by sliding window over characters
        grams = [s[j:j+3] for j in range(max(0, len(s)-2))]
        char_texts.append(" ".join(grams) if grams else s)

    # TF-IDF over char 3-grams for cosine similarity
    try:
        tfv = TfidfVectorizer(analyzer="char", ngram_range=(3,3))
        C = tfv.fit_transform(char_texts)
        C = C.todense()
        # Normalize rows
        C = np.asarray(C, dtype=float)
        Cn = _unit_normalize(C)
    except Exception:
        Cn = None

    # Start with groups produced by clustering
    cluster_list: List[List[str]] = []
    assigned: Set[str] = set()

    # Add explicit context groups first; these are stronger evidence than
    # approximate/semantic similarity and must not be split by clustering.
    for grp in explicit_groups:
        cand = sorted(grp)
        cluster_list.append(cand)
        assigned.update(cand)

    # Add multi-member groups from existing clustering next
    init_groups = 0
    for grp in groups or []:
        cand = sorted(list(grp)) if isinstance(grp, (set, list)) else [str(grp)]
        if len(cand) >= 2:
            if set(cand) & assigned:
                # Do not override an explicit context group. Any unassigned
                # member will be handled as a singleton below.
                continue
            cluster_list.append(cand)
            assigned.update(cand)
            init_groups += 1
    logger.info("build_synonyms_payload: seeded %d multi-member clusters from detect_synonyms (%d explicit context groups)", init_groups, len(explicit_groups))

    # Merge singletons with nearest neighbor if overall similarity is high
    names_sorted = sorted(name_info.keys())
    weight_emb = 0.3  # embedding weight
    weight_tok = 0.2  # token jaccard weight
    weight_chr = 0.1  # char-3gram weight

    # Build a quick name->embedding index using detect_synonyms inputs if available.
    # For generality, we cannot access internal embedding matrix here; therefore,
    # we recompute a lightweight TF-IDF embedding over combined texts to approximate.
    # This keeps the module general and self-contained without special cases.
    approx_texts = _combine_text_for_embedding(list(name_info.keys()), [name_info[n].get("description", "") for n in name_info.keys()])
    try:
        approx_emb = _tfidf_embeddings(approx_texts)
        approx_emb = _unit_normalize(approx_emb)
        logger.debug("build_synonyms_payload: built approx TF-IDF embeddings for names (shape=%s)", str(approx_emb.shape))
    except Exception as e:
        logger.debug("build_synonyms_payload: failed building approx embeddings: %s", e)
        approx_emb = None
    # Description-only TF-IDF for semantic similarity between definitions
    try:
        descs = [str(name_info[n].get("description", "") or "") for n in name_info.keys()]
        tfidf_desc = TfidfVectorizer(max_features=4096)
        Dm = tfidf_desc.fit_transform(descs).todense()
        Dm = np.asarray(Dm, dtype=float)
        Dn = _unit_normalize(Dm)
        logger.debug("build_synonyms_payload: built TF-IDF description matrix (shape=%s)", str(Dn.shape))
    except Exception as e:
        logger.debug("build_synonyms_payload: failed building description matrix: %s", e)
        Dn = None

    name_list = list(name_info.keys())
    name_index = {n: i for i, n in enumerate(name_list)}

    def emb_sim(a: str, b: str) -> float:
        if approx_emb is None:
            return 0.0
        try:
            ia, ib = name_index[a], name_index[b]
            va, vb = approx_emb[ia], approx_emb[ib]
            return float(np.clip(np.dot(va, vb), -1.0, 1.0))
        except Exception:
            return 0.0

    def desc_sim(a: str, b: str) -> float:
        if Dn is None:
            return 0.0
        ia, ib = name_index[a], name_index[b]
        return float(np.clip(np.dot(Dn[ia], Dn[ib]), -1.0, 1.0))

    def chr_sim(a: str, b: str) -> float:
        if Cn is None:
            return 0.0
        ia, ib = idx_of[a], idx_of[b]
        return float(np.clip(np.dot(Cn[ia], Cn[ib]), -1.0, 1.0))

    def total_sim(a: str, b: str) -> float:
        t = jaccard(name_tokens.get(a, set()), name_tokens.get(b, set()))
        e = emb_sim(a, b)
        c = chr_sim(a, b)
        d = desc_sim(a, b)
        return weight_emb * e + weight_tok * t + weight_chr * c + 0.6 * d

    # Prepare initial singleton pool (not assigned yet)
    merges = 0
    for nm in names_sorted:
        if nm in assigned:
            continue
        # find best match among others
        best, best_s = None, 0.0
        for other in names_sorted:
            if other == nm:
                continue
            s = total_sim(nm, other)
            if s > best_s:
                best, best_s = other, s
        # Threshold for merging; general default 0.6 (tunable). Additionally,
        # apply a generic rule: if descriptions are highly similar and there is at least
        # one shared name token, merge as well. This avoids any domain-specific mapping.
        force_pair = False
        if best is not None:
            # compute desc sim and token overlap
            try:
                ia, ib = name_index[nm], name_index[best]
                dsim = desc_sim(nm, best)
            except Exception:
                dsim = 0.0
            tok_overlap = len(name_tokens.get(nm, set()) & name_tokens.get(best, set()))
            if dsim >= 0.4 and tok_overlap >= 1:
                force_pair = True
        if best is not None and (best_s >= 0.6 or force_pair):
            # Try to attach nm to an existing cluster containing best
            attached = False
            for cl in cluster_list:
                if best in cl:
                    cl.append(nm)
                    attached = True
                    break
            if not attached:
                cluster_list.append(sorted([nm, best]))
            assigned.add(nm)
            assigned.add(best)
            merges += 1

    logger.info("build_synonyms_payload: merged %d singleton(s) based on similarity", merges)

    # Add any remaining as singletons
    singles = 0
    for nm in names_sorted:
        if nm not in assigned:
            cluster_list.append([nm])
            singles += 1
    logger.info("build_synonyms_payload: added %d singleton cluster(s)", singles)

    # Deduplicate members within clusters and sort
    cluster_list = [sorted(list(dict.fromkeys(cl))) for cl in cluster_list]
    logger.info("build_synonyms_payload: finalized %d cluster(s)", len(cluster_list))
    return cluster_list


def extract_graphrag_clusters_from_csv(
    vector_space: Dict[str, Any],
    *,
    entity_type: Optional[str] = "observable",
    min_community_level: int = 0,
) -> List[List[str]]:
    """
    Extract GraphRAG's Leiden-based clusters from communities and entities files.
    
    Parameters:
    - vector_space: the dict produced by build_vector_space
    - entity_type: filter entities by type or None for all types
    - min_community_level: only use communities at this level or higher (0=most granular)
    """
    logger.info("extract_graphrag_clusters_from_csv: start (entity_type=%s, min_community_level=%d)", entity_type, min_community_level)
    out_dir = _resolve_graphrag_output_dir(vector_space)
    if out_dir is None:
        logger.warning("extract_graphrag_clusters_from_csv: GraphRAG output_dir not found; returning empty result")
        return []

    # Load entities
    df_entities = _load_entities_df(out_dir)
    if df_entities is None or df_entities.empty:
        logger.warning("extract_graphrag_clusters_from_csv: entities.parquet not found; returning empty result")
        return []

    # Filter by entity_type if specified
    if entity_type is not None:
        df_entities_filtered = df_entities[df_entities["type"].astype(str).str.lower() == str(entity_type).lower()].copy()
        logger.info("extract_graphrag_clusters_from_csv: filtered entities by type '%s': %d -> %d", entity_type, len(df_entities), len(df_entities_filtered))
    else:
        df_entities_filtered = df_entities.copy()
        logger.info("extract_graphrag_clusters_from_csv: using all entities (no type filter): %d entities", len(df_entities_filtered))

    if df_entities_filtered.empty:
        logger.info("extract_graphrag_clusters_from_csv: no entities available")
        return []

    # Build id -> title mapping
    entity_id_to_title: Dict[str, str] = {}
    for idx, row in df_entities_filtered.iterrows():
        entity_id = str(row.get("id", ""))
        entity_title = _canonical_name(str(row.get("title", "")))
        entity_id_to_title[entity_id] = entity_title
    
    logger.debug("extract_graphrag_clusters_from_csv: built mapping for %d entities", len(entity_id_to_title))

    # Load communities
    communities_file_csv = out_dir / "communities.csv"
    communities_file_parquet = out_dir / "communities.parquet"
    df_communities = None

    if communities_file_csv.exists():
        try:
            df_communities = pd.read_csv(communities_file_csv)
            logger.debug("extract_graphrag_clusters_from_csv: loaded communities from CSV")
        except Exception as e:
            logger.warning("extract_graphrag_clusters_from_csv: failed to load communities.csv: %s", e)
    
    if df_communities is None and communities_file_parquet.exists():
        try:
            df_communities = pd.read_parquet(communities_file_parquet)
            logger.debug("extract_graphrag_clusters_from_csv: loaded communities from parquet")
        except Exception as e:
            logger.warning("extract_graphrag_clusters_from_csv: failed to load communities.parquet: %s", e)

    if df_communities is None or df_communities.empty:
        logger.warning("extract_graphrag_clusters_from_csv: communities file not found or empty")
        return []

    logger.debug("extract_graphrag_clusters_from_csv: communities columns: %s", list(df_communities.columns))
    logger.debug("extract_graphrag_clusters_from_csv: available community levels: %s", sorted(df_communities["level"].unique().tolist()))

    # Filter by community level if column exists
    if "level" in df_communities.columns:
        df_communities = df_communities[df_communities["level"] >= min_community_level].copy()
        logger.info("extract_graphrag_clusters_from_csv: filtered communities by level >= %d: %d communities remaining", min_community_level, len(df_communities))

    if df_communities.empty:
        logger.warning("extract_graphrag_clusters_from_csv: no communities at level >= %d", min_community_level)
        return []

    # Extract clusters
    cluster_list: List[List[str]] = []
    
    for idx, row in df_communities.iterrows():
        entity_ids_raw = row.get("entity_ids", "")
        
        # Parse entity_ids
        entity_ids = []
        if isinstance(entity_ids_raw, str):
            if entity_ids_raw.startswith("["):
                try:
                    entity_ids = json.loads(entity_ids_raw)
                except Exception:
                    cleaned = entity_ids_raw.replace("[", "").replace("]", "").replace("\n", " ").strip()
                    parts = cleaned.split("'")
                    entity_ids = [p.strip() for p in parts if p.strip() and len(p.strip()) > 10]
            else:
                delimiter = "|" if "|" in entity_ids_raw else ","
                entity_ids = [u.strip() for u in entity_ids_raw.split(delimiter) if u.strip()]
        elif isinstance(entity_ids_raw, list):
            entity_ids = entity_ids_raw
        
        if not entity_ids:
            continue
        
        # Look up entity titles
        entity_titles = []
        for ent_id in entity_ids:
            if ent_id in entity_id_to_title:
                entity_titles.append(entity_id_to_title[ent_id])
        
        if entity_titles:
            entity_titles = sorted(list(set(entity_titles)))
            cluster_list.append(entity_titles)
            logger.debug("extract_graphrag_clusters_from_csv: community level %s has %d entities", row.get("level", "?"), len(entity_titles))

    logger.info("extract_graphrag_clusters_from_csv: formed %d clusters from GraphRAG communities", len(cluster_list))
    return cluster_list
