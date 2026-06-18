from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import logging

logger = logging.getLogger(__name__)


@dataclass
class Observable:
    name: str
    description: str
    document: str
    constraints: List[Dict[str, str]]


def _resolve_graphrag_output_dir(vector_space: Dict[str, Any]) -> Optional[Path]:
    status = (vector_space or {}).get("status", {})
    out_dir = status.get("output_dir")
    if not out_dir:
        return None
    p = Path(out_dir)
    return p if p.exists() else None


def _load_entities_df(output_dir: Path) -> Optional[pd.DataFrame]:
    ent_file = output_dir / "entities.parquet"
    if not ent_file.exists():
        return None
    try:
        return pd.read_parquet(ent_file)
    except Exception:
        return None


def _load_text_units_df(output_dir: Path) -> Optional[pd.DataFrame]:
    # Best-effort: GraphRAG typically writes text_units.parquet
    tu_file = output_dir / "text_units.parquet"
    if not tu_file.exists():
        return None
    try:
        return pd.read_parquet(tu_file)
    except Exception:
        return None


def _guess_document_name(text_units_df: Optional[pd.DataFrame], text_unit_ids_value: Any) -> str:
    """
    Attempt to infer a human-friendly document name from text_units dataframe,
    given an entity's text_unit_ids (which can be list-like, str, or None).
    Fallback to empty string when unavailable.
    """
    if text_units_df is None or text_units_df.empty or text_unit_ids_value is None:
        return ""

    # Normalize ids into a list of ids
    ids: List[str] = []
    try:
        if isinstance(text_unit_ids_value, list):
            ids = [str(x) for x in text_unit_ids_value]
        else:
            # Some engines store it as a string like "[1,2,3]" or comma-separated
            s = str(text_unit_ids_value).strip()
            if s.startswith("[") and s.endswith("]"):
                # Try to parse as Python literal list
                s2 = s.strip("[]")
                ids = [x.strip().strip("'\"") for x in s2.split(",") if x.strip()]
            elif "," in s:
                ids = [x.strip() for x in s.split(",") if x.strip()]
            elif s:
                ids = [s]
    except Exception:
        ids = []

    if not ids:
        return ""

    # Try common column names to get document label/name
    candidate_cols = [
        ("id", "document"),
        ("id", "document_id"),
        ("text_unit_id", "document"),
        ("text_unit_id", "document_id"),
        ("id", "source"),
        ("id", "file"),
        ("id", "path"),
        ("id", "filename"),
        ("id", "title"),
        ("text_unit_id", "title"),
    ]

    try:
        for id_col, doc_col in candidate_cols:
            if id_col in text_units_df.columns and doc_col in text_units_df.columns:
                # Find first matching id
                sub = text_units_df[text_units_df[id_col].astype(str).isin(ids)]
                if not sub.empty:
                    # Return the most common or first non-empty document label
                    first_val = sub[doc_col].astype(str).dropna().replace("nan", "").replace("None", "").head(1)
                    if not first_val.empty:
                        return str(first_val.iloc[0])
    except Exception:
        pass

    return ""


def generate_observables(vector_space: Dict[str, Any], *, entity_type: str = "observable") -> List[Dict[str, Any]]:
    """
    Extract observables from GraphRAG entities.parquet.
    Save only the required fields for step 03:
    - name: lowercased observable title
    - description: original description text
    """
    logger.info("generate_observables: start (entity_type=%s)", entity_type)
    out_dir = _resolve_graphrag_output_dir(vector_space)
    if out_dir is None:
        logger.warning("generate_observables: GraphRAG output_dir not found; returning empty list")
        return []

    df = _load_entities_df(out_dir)
    if df is None or df.empty:
        logger.warning("generate_observables: entities.parquet missing or empty; returning empty list")
        return []

    # Ensure minimally required columns
    for col in ["title", "type", "description"]:
        if col not in df.columns:
            logger.warning("generate_observables: required column '%s' missing; returning empty list", col)
            return []

    # Filter entity type
    pre_n = len(df)
    fdf = df[df["type"].astype(str).str.lower() == str(entity_type).lower()].copy()
    logger.info("generate_observables: filtered entities by type '%s': %d -> %d", entity_type, pre_n, len(fdf))
    if fdf.empty:
        return []

    results: List[Dict[str, Any]] = []
    for _, row in fdf.iterrows():
        name = str(row.get("title", "") or "").strip()
        desc = str(row.get("description", "") or "").strip()
        results.append({
            "name": name.lower(),
            "description": desc,
        })

    logger.info("generate_observables: produced %d entries", len(results))
    return results
