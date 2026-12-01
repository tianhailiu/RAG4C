from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any, List
import json
import shutil

from .stages.cleaning import clean_text
from .stages.merging import DEFAULT_CHUNK_SIZE, MERGED_NAME, merge_documents
from .stages.graphrag_vectorizer import build_vector_space
from .stages.graph_reading import read_graph, write_graph_reading
from .stages.glossary import separate_glossary, write_glossary
from .stages.units import analyse_units, write_units
from .stages.alignment import AlignmentConfig, align, write_alignment
from .stages.normalisation import normalise, write_normalised
from .stages.relations import build_relations, write_relations
from .stages.smt_check import SmtConfig, check as smt_check, write_report as write_smt_report
from .utils.embeddings import EmbeddingCache, openai_backend
from .utils.io import read_text_file, write_text_file, write_json as _write_json
from .utils.token_costs import TokenCosts, format_cost_report, write_cost_report
import time

DEFAULT_STEPS = ["cleaning", "vectorization", "graph_reading", "units", "alignment",
                 "constraints", "relations", "smt_check"]


def _clean_output_dir(output_dir: Path) -> None:
    """Remove all existing contents of ``output_dir`` before a fresh run."""
    output_dir.mkdir(parents=True, exist_ok=True)

    for entry in output_dir.iterdir():
        # Do not follow directory symlinks; remove the link itself instead.
        if entry.is_symlink() or not entry.is_dir():
            entry.unlink()
        else:
            shutil.rmtree(entry)


def _update_pipeline_status(output_dir: Path, stage: str, success: bool, message: str,
                            extra: Optional[Dict[str, Any]] = None) -> None:
    """
    Update (or create) a cumulative pipeline status file under the output directory.
    Each call adds/updates a stage entry with {success, message, ...}.
    """
    status_file = output_dir / "00_pipeline_status.json"
    current: Dict[str, Any] = {}
    try:
        if status_file.exists():
            # Best-effort read existing
            import json
            current = json.loads(status_file.read_text(encoding="utf-8")) or {}
    except Exception:
        current = {}

    stage_entry: Dict[str, Any] = {"success": success, "message": message}
    if extra:
        stage_entry.update(extra)

    current.setdefault("stages", {})[stage] = stage_entry
    # Also maintain a top-level last_stage field
    current["last_stage"] = stage
    current["overall_success"] = all(
        isinstance(v, dict) and v.get("success", False) for v in current.get("stages", {}).values()
    )

    _write_json(status_file, current)


def _load_previous_output(output_dir: Path, filename: str) -> Any:
    """Load previous output from JSON or text file."""
    file_path = output_dir / filename
    if not file_path.exists():
        return None

    try:
        if filename.endswith('.json'):
            return json.loads(file_path.read_text(encoding="utf-8"))
        else:
            return file_path.read_text(encoding="utf-8")
    except Exception:
        return None


def _is_stage_completed(output_dir: Path, stage: str) -> bool:
    """Check if a stage has been completed successfully."""
    status_file = output_dir / "00_pipeline_status.json"
    if not status_file.exists():
        return False

    try:
        status = json.loads(status_file.read_text(encoding="utf-8")) or {}
        stages = status.get("stages", {})
        return stages.get(stage, {}).get("success", False)
    except Exception:
        return False


def _build_graphrag_overrides_from_api_cfg(api_cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Translate the app API configuration into GraphRAG model overrides."""
    api_cfg = api_cfg or {}
    overrides: Dict[str, Any] = {}
    for role, section in (("chat", "llm"), ("embedding", "embedding")):
        model: Dict[str, Any] = {}
        for field, suffix in (
            ("model", "name"),
            ("api_base", "api_base"),
            ("api_key", "api_key"),
            ("model_provider", "provider"),
        ):
            value = api_cfg.get(f"{role}_model_{suffix}")
            if value:
                model[field] = value
        if role == "chat" and api_cfg.get("chat_model_tokenizer"):
            model["encoding_model"] = api_cfg["chat_model_tokenizer"]
        if model:
            overrides[section] = model
    return overrides


@dataclass
class PipelineConfig:
    """Minimal pipeline configuration.

    Extend with additional configuration fields as needed. Real values can be loaded
    from a YAML file in the CLI layer.
    """

    language: str = "en"
    use_default_prompts: bool = False
    api: Dict[str, Any] = field(default_factory=dict)  # raw api config from YAML
    workflow: Dict[str, Any] = field(default_factory=dict)  # workflow config from YAML
    graphrag: Dict[str, Any] = field(default_factory=dict)  # merge_inputs, chunk_size
    units: Dict[str, Any] = field(default_factory=dict)  # stage 04 settings from YAML
    alignment: Dict[str, Any] = field(default_factory=dict)  # alignment settings from YAML
    normalisation: Dict[str, Any] = field(default_factory=dict)  # stage 06 settings from YAML
    smt: Dict[str, Any] = field(default_factory=dict)  # stage 08 settings from YAML


@dataclass
class PipelineArtifacts:
    """Holds high-level artifacts produced by the pipeline."""

    cleaned_text: str
    vector_space_info: Dict[str, Any]
    files_processed: int = 0
    checks: Dict[str, str] = field(default_factory=dict)  # stage 08: scenario -> sat | unsat | unknown


def run_pipeline(
        input_dir_path: Path,
        output_dir: Path,
        config: Optional[PipelineConfig] = None,
) -> PipelineArtifacts:
    """
    Run the pipeline: cleaning, GraphRAG extraction (raw snapshot), then the
    deterministic stages 03-08 of the design note (graph reading, units,
    alignment, constraints in SI, relations, SMT check).
    Starts each invocation with a clean output directory and applies the
    configured workflow stages.
    Measures and reports time spent per step and total according to workflow config.

    Parameters
    - input_dir_path: directory with the input .txt files
    - output_dir: directory where outputs will be written
    - config: optional PipelineConfig

    Returns PipelineArtifacts with in-memory results.
    """
    _clean_output_dir(output_dir)
    cfg = config or PipelineConfig()
    token_costs = TokenCosts()

    # Get workflow configuration
    workflow_config = cfg.workflow or {}
    explicit_steps = "steps" in workflow_config
    # If steps are explicitly defined in config, default behavior is to rerun them regardless of previous success
    skip_completed = workflow_config.get("skip_completed", False if explicit_steps else True)
    enabled_steps = workflow_config.get("steps", DEFAULT_STEPS)
    force_rerun = workflow_config.get("force_rerun", [])

    print(f"Pipeline configuration:")
    print(f"  Skip completed steps: {skip_completed}")
    print(f"  Enabled steps: {enabled_steps}")
    print(f"  Force rerun: {force_rerun}")

    # Timing accumulators
    timings: Dict[str, float] = {}
    t0_total = time.perf_counter()

    # Initialize variables for all artifacts
    cleaned = None
    vector_space = None
    summary: Dict[str, str] = {}

    # 1) Text cleaning for multiple input files
    cleaned_dir = output_dir / "01_cleaned"
    files_processed = 0
    if "cleaning" in enabled_steps:
        stage_completed = _is_stage_completed(output_dir, "01_cleaning")
        should_run = not skip_completed or not stage_completed or "cleaning" in force_rerun

        if should_run:
            print("Running: Text cleaning for multiple files...")
            t0 = time.perf_counter()
            cleaned_dir.mkdir(parents=True, exist_ok=True)
            cleaned_texts: List[str] = []
            for path in sorted(input_dir_path.glob("*.txt")):
                try:
                    raw_text = read_text_file(path)
                    c = clean_text(raw_text, language=cfg.language)
                    write_text_file(cleaned_dir / path.name, c)
                    cleaned_texts.append(c)
                    files_processed += 1
                except Exception as e:
                    print(f"Warning: Failed to clean {path.name}: {e}")
            cleaned = "\n\n".join(cleaned_texts)
            timings["01_cleaning"] = time.perf_counter() - t0
            _update_pipeline_status(output_dir, "01_cleaning", True, f"Cleaning completed for {files_processed} files", {"duration_sec": round(timings["01_cleaning"], 3)})
        else:
            print("Skipping: Text cleaning (already completed)")
            # Concatenate previously cleaned files if present
            cleaned_texts: List[str] = []
            if cleaned_dir.exists():
                for path in sorted(cleaned_dir.glob("*.txt")):
                    try:
                        cleaned_texts.append(read_text_file(path))
                        files_processed += 1
                    except Exception:
                        pass
            cleaned = "\n\n".join(cleaned_texts)
            if not cleaned and input_dir_path.exists():
                print("Warning: No cleaned files found; proceeding with empty cleaned text")
    else:
        print("Skipping: Text cleaning (disabled in workflow)")
        # If cleaning is disabled, still read raw files and concatenate for downstream stages
        cleaned_texts: List[str] = []
        if input_dir_path.exists():
            for path in sorted(input_dir_path.glob("*.txt")):
                try:
                    cleaned_texts.append(read_text_file(path))
                    files_processed += 1
                except Exception:
                    pass
        cleaned = "\n\n".join(cleaned_texts)

    # 2) GraphRAG vector space construction with provider resolution
    if "vectorization" in enabled_steps:
        stage_completed = _is_stage_completed(output_dir, "02_vector_space")
        should_run = not skip_completed or not stage_completed or "vectorization" in force_rerun

        if should_run:
            print("Running: GraphRAG vectorization...")
            t0 = time.perf_counter()
            settings_overrides = _build_graphrag_overrides_from_api_cfg(cfg.api)
            chunk_size = cfg.graphrag.get("chunk_size")
            source: Dict[str, Any] = {"cleaned_dir": cleaned_dir}
            text = cleaned
            if cfg.graphrag.get("merge_inputs"):
                # One document with a section per input file (see stages/merging.py).
                text = merge_documents((p.name, read_text_file(p)) for p in sorted(cleaned_dir.glob("*.txt")))
                write_text_file(output_dir / "01_merged.txt", text)
                source = {"cleaned_dir": None, "input_name": MERGED_NAME}
                chunk_size = chunk_size or DEFAULT_CHUNK_SIZE
            if chunk_size:
                settings_overrides["chunking"] = {"size": int(chunk_size)}
            vector_space = build_vector_space(
                text,
                settings_overrides=settings_overrides,
                **source,
                use_default_prompts=cfg.use_default_prompts,
                token_costs=token_costs,
            )
            _write_json(output_dir / "02_vector_space.json", vector_space)
            vec_status = (vector_space or {}).get("status", {})
            vec_success = bool(vec_status.get("success", False))
            vec_message = vec_status.get("message",
                                         "Vectorization completed" if vec_success else "Vectorization failed")
            timings["02_vector_space"] = time.perf_counter() - t0
            _update_pipeline_status(output_dir, "02_vector_space", vec_success, vec_message,
                                    {"return_code": vec_status.get("return_code"), "duration_sec": round(timings["02_vector_space"], 3)})
            if not vec_success:
                raise RuntimeError(f"Pipeline stopped at 02_vector_space: {vec_message}")
        else:
            print("Skipping: GraphRAG vectorization (already completed)")
            vector_space = _load_previous_output(output_dir, "02_vector_space.json")
            if vector_space is None:
                raise RuntimeError(
                    "Cannot proceed: No vector space data available and vectorization is disabled/completed")
    else:
        print("Skipping: GraphRAG vectorization (disabled in workflow)")
        vector_space = _load_previous_output(output_dir, "02_vector_space.json")
        if vector_space is None:
            raise RuntimeError("Cannot proceed: No vector space data available and vectorization is disabled")

    # 3) Graph reading: occurrences, system structure and statements from
    #    GraphRAG's raw snapshot (design note §6.1.4). Deterministic.
    reading = None
    units_result = None
    alignment = None
    constraints = None
    rels = None
    glossary = None  # used by stages 04-06 only if alignment.use_glossary
    embedder_box: List[EmbeddingCache] = []

    def embedder() -> EmbeddingCache:
        """One embedding cache for stages 04 and 05 (created on first use)."""
        if not embedder_box:
            api = cfg.api or {}
            model = api.get("embedding_model_name") or "text-embedding-3-small"
            cache_path = Path(cfg.alignment.get("embedding_cache") or output_dir / "05_embeddings.json")
            embedder_box.append(EmbeddingCache(cache_path, model, openai_backend(
                model, api.get("embedding_model_api_base"), api.get("embedding_model_api_key"), token_costs)))
        return embedder_box[0]
    if "graph_reading" in enabled_steps:
        print("Running: Graph reading...")
        t0 = time.perf_counter()
        try:
            graphrag_out = Path((vector_space or {}).get("status", {}).get("output_dir", ""))
            reading = read_graph(graphrag_out, list(cfg.alignment.get("system_descriptions") or []),
                                 list(cfg.alignment.get("glossaries") or []))
            paths = write_graph_reading(reading, output_dir)
            issues = reading.issues()
            gls_files = list(cfg.alignment.get("glossaries") or [])
            if gls_files:
                # A glossary defines terms; its records are not statements about the system.
                reading, gls = separate_glossary(reading, gls_files)
                paths["glossary"] = write_glossary(gls, output_dir)
                issues += [f"glossary: {i}" for i in gls.issues]
                if cfg.alignment.get("use_glossary", True):
                    glossary = gls
            timings["03_graph_reading"] = time.perf_counter() - t0
            _update_pipeline_status(
                output_dir, "03_graph_reading", True,
                f"{len(reading.occurrences)} occurrences, {len(reading.requirements)} requirements, "
                f"{len(reading.relations)} relations, {len(issues)} issues",
                {"duration_sec": round(timings["03_graph_reading"], 3),
                 "outputs": [str(p) for p in paths.values()], "issues": issues},
            )
            for issue in issues:
                print(f"  issue: {issue}")
        except Exception as e:
            _update_pipeline_status(output_dir, "03_graph_reading", False, f"Graph reading failed: {e}")
            raise

    # 4) Units, kinds of quantity and dimensions (design note §6.2). Deterministic.
    if "units" in enabled_steps:
        print("Running: Units and dimensions...")
        t0 = time.perf_counter()
        try:
            if reading is None:
                raise RuntimeError("the units stage needs graph_reading in the same run")
            units_result = analyse_units(
                reading, glossary.kind_hints() if glossary else None,
                embedder=embedder() if cfg.units.get("kind_embedding", True) else None,
                kind_margin=float(cfg.units.get("kind_margin", 0.05)))
            path = write_units(units_result, output_dir)
            issues = units_result.issues()
            timings["04_units"] = time.perf_counter() - t0
            _update_pipeline_status(
                output_dir, "04_units", True,
                f"{len(units_result.occurrences)} occurrences, {len(units_result.units)} units, "
                f"{len(issues)} issues",
                {"duration_sec": round(timings["04_units"], 3), "output": str(path), "issues": issues},
            )
            for issue in issues:
                print(f"  issue: {issue}")
        except Exception as e:
            _update_pipeline_status(output_dir, "04_units", False, f"Units stage failed: {e}")
            raise

    # 5) Alignment of systems and observables (design note §6.3, §6.4).
    if "alignment" in enabled_steps:
        print("Running: Alignment...")
        t0 = time.perf_counter()
        try:
            if reading is None or units_result is None:
                raise RuntimeError("the alignment stage needs graph_reading and units in the same run")
            align_cfg = AlignmentConfig.from_dict(cfg.alignment)
            alignment = align(reading, units_result, embedder(), align_cfg, glossary=glossary)
            path = write_alignment(alignment, output_dir)
            issues = alignment.issues
            merged = [g for g in alignment.observables if len(g["members"]) > 1]
            timings["05_alignment"] = time.perf_counter() - t0
            _update_pipeline_status(
                output_dir, "05_alignment", True,
                f"{len(alignment.observables)} observables from {len(alignment.owners)} occurrences, "
                f"{len(merged)} merged groups, {len(issues)} issues",
                {"duration_sec": round(timings["05_alignment"], 3), "output": str(path), "issues": issues,
                 "merged": [{"members": g["members"], "confidence": g["confidence"]} for g in merged]},
            )
            for issue in issues:
                print(f"  issue: {issue}")
        except Exception as e:
            _update_pipeline_status(output_dir, "05_alignment", False, f"Alignment failed: {e}")
            raise

    # 6) Solver variables and literals in exact SI (design note §6.5).
    if "constraints" in enabled_steps:
        print("Running: Constraints in SI...")
        t0 = time.perf_counter()
        try:
            if alignment is None:
                raise RuntimeError("the constraints stage needs alignment in the same run")
            constraints = normalise(reading, units_result, alignment,
                                    convert_units=bool(cfg.normalisation.get("convert_units", True)),
                                    glossary=glossary)
            path = write_normalised(constraints, output_dir)
            timings["06_constraints"] = time.perf_counter() - t0
            _update_pipeline_status(
                output_dir, "06_constraints", True,
                f"{len(constraints.variables)} variables, {len(constraints.aliases)} aliases, "
                f"{len(constraints.scenarios)} scenarios, {len(constraints.issues)} issues",
                {"duration_sec": round(timings["06_constraints"], 3), "output": str(path),
                 "issues": constraints.issues},
            )
            for issue in constraints.issues:
                print(f"  issue: {issue}")
        except Exception as e:
            _update_pipeline_status(output_dir, "06_constraints", False, f"Constraints stage failed: {e}")
            raise

    # 7) Stated, aggregation, compositional and definitional relations (design note §6.6).
    if "relations" in enabled_steps:
        print("Running: Relations...")
        t0 = time.perf_counter()
        try:
            if constraints is None:
                raise RuntimeError("the relations stage needs constraints in the same run")
            rels = build_relations(reading, units_result, alignment, constraints)
            path = write_relations(rels, output_dir)
            timings["07_relations"] = time.perf_counter() - t0
            _update_pipeline_status(
                output_dir, "07_relations", True,
                f"{len(rels.relations)} relations, {len(rels.axioms)} domain axioms, {len(rels.issues)} issues",
                {"duration_sec": round(timings["07_relations"], 3), "output": str(path), "issues": rels.issues,
                 "relations": [r["id"] for r in rels.relations]},
            )
            for issue in rels.issues:
                print(f"  issue: {issue}")
        except Exception as e:
            _update_pipeline_status(output_dir, "07_relations", False, f"Relations stage failed: {e}")
            raise

    # 8) SMT encoding and checking per scenario, with cores (design note §6.7).
    if "smt_check" in enabled_steps:
        print("Running: SMT check...")
        t0 = time.perf_counter()
        try:
            if rels is None:
                raise RuntimeError("the smt_check stage needs relations in the same run")
            report = smt_check(reading, units_result, constraints, rels, SmtConfig.from_dict(cfg.smt))
            paths = write_smt_report(report, output_dir)
            timings["08_smt"] = time.perf_counter() - t0
            summary = {(c["scenario"] or "all"): c["result"] for c in report.checks}
            _update_pipeline_status(
                output_dir, "08_smt", not report.issues,
                ", ".join(f"{k}: {v}" for k, v in summary.items()),
                {"duration_sec": round(timings["08_smt"], 3), "outputs": [str(p) for p in paths.values()],
                 "checks": summary, "not_encoded": report.not_encoded, "issues": report.issues,
                 "cores": {(c["scenario"] or "all"): [k["labels"] for k in c.get("cores", [])]
                           for c in report.checks if c["result"] == "unsat"}},
            )
            print(f"  {', '.join(f'{k}: {v}' for k, v in summary.items())} (see {paths['text']})")
        except Exception as e:
            _update_pipeline_status(output_dir, "08_smt", False, f"SMT check failed: {e}")
            raise

    # 9) Class diagram of GraphRAG's merged graph (PlantUML, optional)
    if "visualization" in enabled_steps:
        stage_completed = _is_stage_completed(output_dir, "09_visualization")
        should_run = not skip_completed or not stage_completed or "visualization" in force_rerun
        if should_run:
            print("Running: Class diagram visualization (PlantUML)...")
            t0 = time.perf_counter()
            try:
                from .stages import visualization as viz
                puml_path, image_path = viz.run(vector_space_json=str(output_dir / "02_vector_space.json"),
                                              out_dir=str(output_dir / "09_visualization"))
                timings["09_visualization"] = time.perf_counter() - t0
                _update_pipeline_status(output_dir, "09_visualization", True,
                                        "Visualization generated",
                                        {"puml": puml_path, "image": image_path or "", "duration_sec": round(timings["09_visualization"], 3)})
            except Exception as e:
                _update_pipeline_status(output_dir, "09_visualization", False, f"Visualization failed: {e}")
                raise
        else:
            print("Skipping: Class diagram visualization (already completed)")
    else:
        print("Skipping: Class diagram visualization (disabled in workflow)")

    # Final timing summary
    total_time = time.perf_counter() - t0_total
    timings["total"] = total_time
    # Persist timing report alongside pipeline status
    try:
        _write_json(output_dir / "00_timings.json", {k: round(v, 3) for k, v in timings.items()})
    except Exception:
        pass
    cost_summary = token_costs.summary()
    cost_report = format_cost_report(cost_summary)
    write_cost_report(output_dir / "08_smt" / "report.txt", cost_report)  # appended if the report exists

    _update_pipeline_status(output_dir, "99_summary", True, "Pipeline finished",
                            {"timings_sec": {k: round(v, 3) for k, v in timings.items()},
                             "api_cost": cost_summary})

    # Print human-readable timing summary
    print("\nTiming summary (seconds):")
    for k in sorted(timings.keys()):
        print(f"  {k}: {timings[k]:.3f}")
    print(f"\n{cost_report}")

    return PipelineArtifacts(
        cleaned_text=cleaned or "",
        vector_space_info=vector_space or {},
        files_processed=files_processed,
        checks=summary,
    )
