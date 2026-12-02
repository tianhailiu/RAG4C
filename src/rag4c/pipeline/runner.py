from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any, List
import json
import shutil

from .stages.cleaning import clean_text
from .stages.merging import MERGED_NAME, context, merge_documents
from .stages.graphrag_vectorizer import build_vector_space
from .stages.reading import read, write_reading
from .stages.dimensions import analyse, write_dimensions
from .stages.align import align_observables, align_systems
from .stages.relation_checks import check_relations
from .stages.solve import Checker, build, write_report as write_smt_report
from .utils.embeddings import EmbeddingCache, openai_backend
from .utils.io import read_text_file, write_text_file, write_json as _write_json
from .utils.token_costs import TokenCosts, format_cost_report, write_cost_report
import time

DEFAULT_STEPS = ["cleaning", "vectorization", "graph_reading", "units", "alignment", "smt_check"]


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
    alignment: Dict[str, Any] = field(default_factory=dict)  # system_distance, observable_distance, embedding_cache
    smt: Dict[str, Any] = field(default_factory=dict)  # timeout_ms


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
    Run the pipeline: cleaning, GraphRAG extraction of the merged input files
    (raw snapshot), then reading, dimensions, alignment with the relation
    checks, and the SMT check. Only the alignment calls a model (embeddings).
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
            if cfg.graphrag.get("merge_inputs", True):
                # One document with a section per input file (see stages/merging.py).
                docs = {p.name: read_text_file(p) for p in sorted(cleaned_dir.glob("*.txt"))}
                write_text_file(output_dir / "01_merged.txt", merge_documents(docs.items()))
                source = {"cleaned_dir": None, "input_name": MERGED_NAME}
                # The system description goes in front of every text unit.
                sd = cfg.graphrag.get("system_description", "des.txt")
                if sd in docs and len(docs) > 1:
                    source["context"] = context(sd, docs.pop(sd))
                text = merge_documents(docs.items())
            if chunk_size:
                settings_overrides["chunking"] = {"size": int(chunk_size)}
            if cfg.graphrag.get("max_gleanings") is not None:
                settings_overrides["max_gleanings"] = int(cfg.graphrag["max_gleanings"])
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

    # 3-8) The stages after extraction; each needs the ones before it.
    reading = dims = systems = relation_checks = observables = None

    def stage(key: str, title: str, name: str, needs, run) -> None:
        """Run one stage, report its issues and record its status."""
        if name not in enabled_steps:
            return
        print(f"Running: {title}...")
        t0 = time.perf_counter()
        try:
            if any(x is None for x in needs):
                raise RuntimeError(f"the step {name} needs the steps before it in the same run")
            message, issues, extra = run()
        except Exception as e:
            _update_pipeline_status(output_dir, key, False, f"{title} failed: {e}")
            raise
        timings[key] = time.perf_counter() - t0
        _update_pipeline_status(output_dir, key, True, message,
                                {"duration_sec": round(timings[key], 3), "issues": issues, **extra})
        for issue in issues:
            print(f"  issue: {issue}")
        print(f"  {message}")

    def run_reading():
        nonlocal reading
        reading = read(Path((vector_space or {}).get("status", {}).get("output_dir", "")))
        path = write_reading(reading, output_dir)
        return (f"{len(reading.systems)} systems, {len(reading.observables)} observables, "
                f"{len(reading.requirements)} requirements, {len(reading.relations)} relations",
                reading.issues, {"output": str(path)})

    def run_dimensions():
        nonlocal dims
        dims = analyse(reading)
        path = write_dimensions(dims, output_dir)
        return f"{len(dims.of)} dimensions, {len(dims.rejected)} statements rejected", dims.issues, {"output": str(path)}

    def run_alignment():
        nonlocal systems, relation_checks, observables
        api = cfg.api or {}
        model = api.get("embedding_model_name") or "text-embedding-3-small"
        embedder = EmbeddingCache(
            Path(cfg.alignment.get("embedding_cache") or output_dir / "05_embeddings.json"), model, openai_backend(
                model, api.get("embedding_model_api_base"), api.get("embedding_model_api_key"), token_costs))
        systems = align_systems(reading, embedder, float(cfg.alignment.get("system_distance", 0.10)))
        relation_checks = check_relations(reading, dims, systems, bool(cfg.alignment.get("check_relations", True)))
        observables = align_observables(reading, dims, systems,
                                        [c.relation.bindings for c in relation_checks.accepted], embedder,
                                        float(cfg.alignment.get("observable_distance", 0.10)))
        path = output_dir / "05_alignment.json"
        _write_json(path, {"systems": systems.to_dict(), "relations": relation_checks.to_dict(),
                           "observables": observables.to_dict()})
        joined = [v.members for v in observables.variables if len(v.members) > 1]
        return (f"{len(systems.entities)} systems, {len(observables.variables)} variables, "
                f"{len(relation_checks.accepted)} relations accepted, {len(relation_checks.rejected)} rejected",
                systems.issues + relation_checks.issues, {"output": str(path), "joined": joined})

    def run_smt():
        problem = build(reading, dims, relation_checks, observables, cfg.smt.get("exclude_relation_forms") or (),
                        bool(cfg.smt.get("convert_units", True)))
        checks = Checker(problem, int(cfg.smt.get("timeout_ms", 60000))).run()
        path = write_smt_report(problem, checks, output_dir)
        summary.update({(c.scenario or "all"): c.summary for c in checks})
        issues = problem.issues + [f"not checked: {k}: {v}" for k, v in problem.not_checked.items()]
        return ", ".join(f"{k}: {v}" for k, v in summary.items()), issues, {
            "output": str(path), "checks": dict(summary),
            "cores": {(c.scenario or "all"): c.core for c in checks if c.result == "unsat"}}

    stage("03_graph_reading", "Graph reading", "graph_reading", (), run_reading)
    stage("04_dimensions", "Dimensions", "units", (reading,), run_dimensions)
    stage("05_alignment", "Alignment and relation checks", "alignment", (reading, dims), run_alignment)
    stage("08_smt", "SMT check", "smt_check", (observables,), run_smt)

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
