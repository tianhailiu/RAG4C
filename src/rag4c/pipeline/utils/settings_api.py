from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from .io import read_yaml, write_yaml_human


def _ensure_section(root: Dict[str, Any], section_path: Optional[List[str]]) -> Dict[str, Any]:
    """
    Ensure nested dictionaries exist according to section_path and return the target section dict.
    If section_path is None or empty, returns root.
    """
    if not section_path:
        return root
    cur = root
    for key in section_path:
        nxt = cur.get(key)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[key] = nxt
        cur = nxt
    return cur


def _deep_merge_replace_lists(dst: Dict[str, Any], src: Dict[str, Any]) -> Dict[str, Any]:
    """
    Deep merge src into dst. Dict values are merged recursively.
    Lists in src REPLACE lists in dst (not concatenated), as this is expected
    for settings like 'entity_types'. Scalars in src overwrite dst.
    Returns dst for chaining.
    """
    for k, v in (src or {}).items():
        if isinstance(v, dict):
            dv = dst.get(k)
            if not isinstance(dv, dict):
                dst[k] = {}
                dv = dst[k]
            _deep_merge_replace_lists(dv, v)
        else:
            # For list or scalar, assign directly (replace behavior)
            dst[k] = v
    return dst


def update_settings_yaml(
    settings_path: Path,
    updates: Dict[str, Any],
    section_path: Optional[List[str]] = None,
    *,
    create_missing: bool = True,
) -> Dict[str, Any]:
    """
    Update settings.yaml with the provided updates and write back in a
    human-readable YAML format.

    Parameters
    - settings_path: Path to the settings.yaml file.
    - updates: Dict with the changes to apply. Lists will replace existing lists.
    - section_path: Optional list of keys identifying the nested section to update.
      Example: ["extract_graph"] to target the extract_graph block.
    - create_missing: If True, missing section levels will be created.

    Returns the full updated settings dict.

    Example:
        update_settings_yaml(
            Path("settings.yaml"),
            updates={"entity_types": ["organization", "person", "geo", "event"]},
            section_path=["extract_graph"],
        )
    """
    settings = read_yaml(settings_path)

    if section_path:
        if not create_missing:
            # Ensure section exists
            cur = settings
            for key in section_path:
                cur = cur.get(key)
                if not isinstance(cur, dict):
                    raise KeyError(f"Section path not found in settings: {'/'.join(section_path)}")
        target = _ensure_section(settings, section_path)
    else:
        target = settings

    _deep_merge_replace_lists(target, updates)

    write_yaml_human(settings_path, settings)
    return settings


def update_settings_leaf(
    settings_path: Path,
    key_path: List[str],
    value: Any,
    *,
    create_missing: bool = True,
) -> Dict[str, Any]:
    """
    Update a single leaf value at an arbitrary key path and write the YAML back.

    Parameters
    - settings_path: Path to settings.yaml
    - key_path: full path to the leaf as a list of keys, e.g.,
        ["models", "default_chat_model", "model"]
    - value: the value to set at the leaf (str, int, float, bool, list, dict)
    - create_missing: if True, create intermediate dicts when missing; if False, raise KeyError

    Returns the full updated settings dict.

    Example:
        update_settings_leaf(Path("settings.yaml"), ["extract_graph", "max_gleanings"], 2)
        update_settings_leaf(Path("settings.yaml"), ["extract_graph", "entity_types"], ["org"]) 
    """
    if not key_path:
        raise ValueError("key_path must be a non-empty list of keys")

    settings = read_yaml(settings_path)

    cur = settings
    for key in key_path[:-1]:
        nxt = cur.get(key)
        if nxt is None:
            if create_missing:
                nxt = {}
                cur[key] = nxt
            else:
                raise KeyError(f"Missing section in settings at: {'/'.join(key_path[:-1])}")
        if not isinstance(nxt, dict):
            if create_missing:
                nxt = {}
                cur[key] = nxt
            else:
                raise KeyError(
                    f"Expected dict at {'/'.join(key_path[:-1])}, found {type(nxt).__name__}"
                )
        cur = nxt

    # Set the leaf value (replaces existing value, including lists)
    cur[key_path[-1]] = value

    write_yaml_human(settings_path, settings)
    return settings
