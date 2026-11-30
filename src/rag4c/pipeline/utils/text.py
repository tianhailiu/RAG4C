"""Small text normalisations shared by stages 03-05."""

from __future__ import annotations

import re
from typing import List, Optional


def singular(w: str) -> str:
    """English plural -> singular for regular nouns (no dictionary; irregular plurals stay)."""
    if len(w) <= 3 or not w.endswith("s") or w.endswith(("ss", "us", "is")):
        return w
    if w.endswith("ies"):
        return w[:-3] + "y"
    if w.endswith(("sses", "shes", "ches", "xes", "zes")):
        return w[:-2]
    return w[:-1]


def words(text: Optional[str]) -> List[str]:
    """Lower-case words; hyphens and underscores separate words; plurals reduced."""
    return [singular(w) for w in re.findall(r"[a-z0-9]+", str(text or "").lower().replace("_", " ").replace("-", " "))]


def phrase(text: Optional[str]) -> str:
    """``Take-off masses`` -> ``take off mass``."""
    return " ".join(words(text))
