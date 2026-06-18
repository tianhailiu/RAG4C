from __future__ import annotations

from typing import List, Set, Union, Dict, Iterable
import logging

logger = logging.getLogger(__name__)


def generate_ontology(synonyms: Union[List[Set[str]], List[List[str]], List], *, namespace: str | None = None) -> Dict[str, str]:
    """
    Build a simple ontology mapping from synonym clusters.

    Input
    - synonyms: list of clusters, where each cluster is a list or set of strings
                (each string is an observable/synonym). Empty clusters are ignored.
    - namespace: unused (kept for backward compatibility with runner signature)

    Behavior
    - For each cluster, the first element (iteration order for sets is arbitrary) is
      considered the ontology term (representative).
    - For every element in the cluster, create a mapping {element: representative}.

    Returns
    - dict mapping every synonym (element) to its ontology representative (first element).
    """
    logger.info("generate_ontology: start with %d cluster(s)", len(synonyms or []))
    mapping: Dict[str, str] = {}
    if not synonyms:
        logger.info("generate_ontology: no clusters provided; returning empty mapping")
        return mapping

    def iter_cluster_elems(cluster: Union[Iterable[str], Set[str], List[str]]) -> List[str]:
        # Normalize cluster to a stable list of strings
        if isinstance(cluster, list):
            return [str(x).strip() for x in cluster if str(x).strip()]
        if isinstance(cluster, set):
            # Sets have no order; sort for stability
            return sorted([str(x).strip() for x in cluster if str(x).strip()])
        # Fallback: try to iterate
        try:
            return [str(x).strip() for x in cluster if str(x).strip()]
        except Exception:
            return []

    total_pairs = 0
    for cluster in synonyms:
        elems = iter_cluster_elems(cluster)
        if not elems:
            continue
        representative = elems[0]
        for e in elems:
            # Only save entries where the key differs from the value
            if e != representative:
                mapping[e] = representative
                total_pairs += 1

    logger.info("generate_ontology: produced %d mapping pair(s)", total_pairs)
    return mapping
