import os
import json
from pathlib import Path
from typing import Dict, Set, Tuple

import pandas as pd
import logging

from .smt_consistency import load_entities_parquet_path

logger = logging.getLogger(__name__)


def _load_parquet_paths(vector_space_json: str) -> Tuple[str, str]:
    with open(vector_space_json, "r", encoding="utf-8") as f:
        data = json.load(f)
    pq = data.get("artifacts", {}).get("parquet_files", [])
    # Match the exact file name: the raw snapshot adds raw_entities.parquet.
    entities = next((p for p in pq if Path(p).name == "entities.parquet"), None)
    rels = next((p for p in pq if Path(p).name == "relationships.parquet"), None)
    if not entities or not rels:
        raise FileNotFoundError("entities.parquet or relationships.parquet not found in 02_vector_space.json")
    return entities, rels


def _infer_columns(df: pd.DataFrame, candidates) -> str | None:
    for c in candidates:
        if c in df.columns:
            return c
    # try case-insensitive
    lower_map = {c.lower(): c for c in df.columns}
    for c in candidates:
        if c.lower() in lower_map:
            return lower_map[c.lower()]
    return None


def build_class_diagram_puml(vector_space_json: str) -> str:
    logger.info("visualization: building class diagram from %s", vector_space_json)
    entities_path, rels_path = _load_parquet_paths(vector_space_json)
    df_e = pd.read_parquet(entities_path)
    df_r = pd.read_parquet(rels_path)

    # Columns in entities
    name_col = _infer_columns(df_e, ["name", "title", "label"])
    logger.debug("visualization: inferred name_col=%s", name_col)
    type_col = _infer_columns(df_e, ["type", "entity_type", "category"])
    if not name_col or not type_col:
        raise ValueError("Could not infer entity name/type columns from entities.parquet")

    # Normalize types
    df_e["__type_upper__"] = df_e[type_col].astype(str).str.upper()
    df_e["__name__"] = df_e[name_col].astype(str)

    systems: Set[str] = set(df_e[df_e["__type_upper__"] == "SYSTEM"]["__name__"].tolist())
    observables: Set[str] = set(df_e[df_e["__type_upper__"] == "OBSERVABLE"]["__name__"].tolist())

    # Relationship columns
    src_col = _infer_columns(df_r, ["source", "src", "from", "source_entity", "source_id", "start"])
    dst_col = _infer_columns(df_r, ["target", "dst", "to", "target_entity", "target_id", "end"])
    desc_col = _infer_columns(df_r, ["description", "relation", "relationship_description", "type"])
    if not src_col or not dst_col:
        raise ValueError("Could not infer source/target columns from relationships.parquet")

    # Parse relationship type from description (expect starts with TYPE: ... or equals TYPE)
    def rel_type(text: str) -> str:
        t = str(text or "").strip()
        if ":" in t:
            t0 = t.split(":", 1)[0]
        else:
            t0 = t
        return t0.strip().upper()

    # Build attributes map from PRODUCES
    attrs: Dict[str, Set[str]] = {s: set() for s in systems}
    contains_pairs: Set[Tuple[str, str]] = set()
    consumes_pairs: Set[Tuple[str, str]] = set()
    produces_pairs: Set[Tuple[str, str]] = set()

    for _, r in df_r.iterrows():
        s = str(r[src_col])
        t = str(r[dst_col])
        rt = rel_type(r[desc_col] if desc_col else "")
        if rt == "PRODUCES":
            produces_pairs.add((s, t))
            if s in systems and t in observables:
                attrs.setdefault(s, set()).add(t)
        elif rt == "CONSUMES":
            consumes_pairs.add((s, t))
        elif rt == "CONTAINS":
            contains_pairs.add((s, t))

    # Start PlantUML
    lines = []
    lines.append("@startuml")
    lines.append("skinparam classAttributeIconSize 0")
    lines.append("' Auto-generated class diagram: Systems as classes; produced Observables as attributes")

    # Classes for systems
    for s in sorted(systems):
        lines.append(f"class {s} {{")
        for a in sorted(attrs.get(s, [])):
            lines.append(f"  +{a}")
        lines.append("}")

    # Optionally, show observables as classes or data types? Not required; we already add as attributes.

    # Relations
    # CONTAINS -> composition (filled diamond): container *-- contained
    for src, dst in sorted(contains_pairs):
        if src in systems and dst in systems:
            lines.append(f"{src} *-- {dst} : contains")
    # CONSUMES -> dashed dependency: ..>
    for src, dst in sorted(consumes_pairs):
        if src in systems:
            lines.append(f"{src} ..> {dst} : consumes")
    # PRODUCES edges are intentionally omitted to avoid creating observable classes.

    lines.append("@enduml")
    return "\n".join(lines) + "\n"


def run(vector_space_json: str = "output/02_vector_space.json", out_dir: str = "output/09_visualization") -> Tuple[str, str]:
    logger.info("visualization: start (out_dir=%s)", out_dir)
    os.makedirs(out_dir, exist_ok=True)
    puml_text = build_class_diagram_puml(vector_space_json)
    puml_path = os.path.join(out_dir, "class_diagram.puml")
    with open(puml_path, "w", encoding="utf-8") as f:
        f.write(puml_text)
    logger.info("visualization: wrote PUML to %s", puml_path)

    # Prefer SVG rendering; fallback to PNG if needed
    svg_path = os.path.join(out_dir, "class_diagram.svg")
    png_path = os.path.join(out_dir, "class_diagram.png")
    svg_rendered = False

    # Try SVG via plantuml python library (public server supports /svg endpoint)
    try:
        from plantuml import PlantUML
        server = PlantUML(url="http://www.plantuml.com/plantuml/svg/")
        server.processes_file(puml_path, outfile=svg_path)
        svg_rendered = True
    except Exception:
        # Fallback to local plantuml CLI
        try:
            import subprocess
            subprocess.run(["plantuml", "-tsvg", puml_path, "-o", out_dir], check=True)
            if os.path.exists(svg_path):
                svg_rendered = True
        except Exception:
            svg_rendered = False

    # Optional PNG for compatibility if SVG failed
    if not svg_rendered:
        try:
            from plantuml import PlantUML
            server_img = PlantUML(url="http://www.plantuml.com/plantuml/img/")
            server_img.processes_file(puml_path, outfile=png_path)
        except Exception:
            try:
                import subprocess
                subprocess.run(["plantuml", "-tpng", puml_path, "-o", out_dir], check=True)
            except Exception:
                pass

    # Return PUML path and preferred image path (svg if rendered else png if exists else empty)
    image_path = svg_path if svg_rendered and os.path.exists(svg_path) else (png_path if os.path.exists(png_path) else "")
    logger.info("visualization: done (image=%s)", image_path or "<none>")
    return puml_path, image_path
