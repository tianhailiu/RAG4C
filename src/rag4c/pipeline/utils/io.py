from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import yaml
import logging

logger = logging.getLogger(__name__)


def read_text_file(path: Path) -> str:
    logger.debug("io: reading text file %s", path)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def write_text_file(path: Path, content: str) -> None:
    logger.debug("io: writing text file %s (len=%d)", path, len(content or ""))
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def _convert_sets_to_lists(obj: Any) -> Any:
    """Recursively convert sets to lists in nested data structures."""
    if isinstance(obj, set):
        return list(obj)
    elif isinstance(obj, dict):
        return {key: _convert_sets_to_lists(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [_convert_sets_to_lists(item) for item in obj]
    elif isinstance(obj, tuple):
        return tuple(_convert_sets_to_lists(item) for item in obj)
    else:
        return obj


def write_json(path: Path, data: Any) -> None:
    # Convert any sets to lists before serialization
    serializable_data = _convert_sets_to_lists(data)
    logger.debug("io: writing json %s", path)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(serializable_data, f, ensure_ascii=False, indent=2)


def read_yaml(path: Path) -> Dict[str, Any]:
    """Read YAML file into a dict. Returns {} if file does not exist or is empty."""
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data or {}


def write_yaml_human(path: Path, data: Dict[str, Any]) -> None:
    """Write YAML with human-friendly formatting (no key sorting, unicode allowed)."""
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)