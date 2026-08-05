from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List

from . import smt_consistency as smtgen


_LOGIC_WORDS = {
    "AND": "and",
    "OR": "or",
    "NOT": "not",
    "IMPLIES": "implies",
    "IFF": "if and only if",
}


def _canonical_mapping(ontology: Dict[str, str]) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    for source, target in (ontology or {}).items():
        source_symbol = smtgen.sanitize_symbol(str(source))
        target_symbol = smtgen.sanitize_symbol(str(target))
        if source_symbol and target_symbol:
            mapping[source_symbol.lower()] = target_symbol
    return mapping


def _normalise_observables(expression: str, ontology: Dict[str, str]) -> str:
    mapping = _canonical_mapping(ontology)
    return " ".join(mapping.get(token.lower(), token) for token in expression.split())


def _to_natural_language(expression: str) -> str:
    text = expression
    for operator, phrase in (("<=", " is less than or equal to "),
                             (">=", " is greater than or equal to "),
                             ("!=", " is not equal to "),
                             ("=", " is equal to "),
                             ("<", " is less than "),
                             (">", " is greater than ")):
        text = text.replace(operator, phrase)
    for operator, phrase in _LOGIC_WORDS.items():
        text = re.sub(rf"\b{operator}\b", f" {phrase} ", text)
    text = text.replace("(", " ( ").replace(")", " ) ")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:1].upper() + text[1:] if text else text


def _symbols(expression: str) -> List[str]:
    operators = set(_LOGIC_WORDS) | set(smtgen.COMPARATORS) | set(smtgen.OPERATORS) | {"(", ")", ","}
    seen = set()
    result = []
    for token in expression.split():
        if token in operators or re.fullmatch(r"\d+(?:\.\d+)?", token):
            continue
        if token not in seen:
            seen.add(token)
            result.append(token)
    return result


def generate_normalized_specification(
    vector_space_json: str,
    ontology: Dict[str, str],
    output_path: Path,
) -> int:
    """Write an inspectable normalized-NL specification using ontology names."""
    entities_parquet = smtgen.load_entities_parquet_path(vector_space_json)
    requirements = smtgen.process_requirements(entities_parquet, discarded_output_dir=None)

    lines = [
        "# Normalized natural-language specification",
        "# Observable names are replaced with their canonical ontology names.",
        "",
    ]
    for requirement in requirements:
        normalized = _normalise_observables(requirement.requirement, ontology)
        document = requirement.document or "UNKNOWN"
        identifier = requirement.id or requirement.name or "UNKNOWN"
        lines.extend([
            f"Requirement: {identifier}",
            f"Document: {document}",
            f"Normalized observables: {', '.join(_symbols(normalized)) or 'none'}",
            f"Normalized formula: {normalized}",
            f"Normalized specification: {_to_natural_language(normalized)}.",
            "",
        ])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return len(requirements)
