from __future__ import annotations

import re
import logging

logger = logging.getLogger(__name__)


def clean_text(text: str, *, language: str = "en") -> str:
    """
    Basic text cleaning placeholder.
    - Strips BOM/whitespace
    - Normalizes multiple spaces/newlines
    - Leaves a TODO for language-specific cleaning
    """
    try:
        logger.debug("clean_text: start (len=%d, language=%s)", len(text or ""), language)
    except Exception:
        logger.debug("clean_text: start (language=%s)", language)
    # Remove potential BOM and surrounding whitespace
    cleaned = text.replace("\ufeff", "").strip()
    # Normalize whitespace
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    # TODO: language-specific cleaning rules based on `language`
    logger.debug("clean_text: done (len=%d)", len(cleaned or ""))
    return cleaned
