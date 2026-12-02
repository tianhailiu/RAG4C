from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import string
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pandas as pd
import yaml
from graphrag import api as graphrag_api
from graphrag.cli.initialize import initialize_project_at
from graphrag.config.defaults import (
    DEFAULT_COMPLETION_MODEL,
    DEFAULT_COMPLETION_MODEL_ID,
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_EMBEDDING_MODEL_ID,
)
from graphrag.config.enums import IndexingMethod
from graphrag.config.models.graph_rag_config import GraphRagConfig
from graphrag.index.operations.extract_graph.graph_extractor import (
    COMPLETION_DELIMITER,
    RECORD_DELIMITER,
    TUPLE_DELIMITER,
)

from ..utils.token_costs import METRICS_TYPE, TokenCosts

logger = logging.getLogger(__name__)


@dataclass
class VectorizeStatus:
    success: bool
    message: str
    project_root: Path
    settings_path: Path
    env_path: Path
    prompts_dir: Path
    data_dir: Path
    output_dir: Path
    logs_dir: Path
    cache_dir: Path
    return_code: Optional[int] = None
    stdout: Optional[str] = None
    stderr: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "message": self.message,
            "project_root": str(self.project_root),
            "settings_path": str(self.settings_path),
            "env_path": str(self.env_path),
            "prompts_dir": str(self.prompts_dir),
            "data_dir": str(self.data_dir),
            "output_dir": str(self.output_dir),
            "logs_dir": str(self.logs_dir),
            "cache_dir": str(self.cache_dir),
            "return_code": self.return_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
        }


def _read_root_config(project_root: Path) -> Dict[str, Any]:
    """Load the root config with the same environment expansion as the CLI.

    GraphRAG is initialized from the root config independently of the CLI's
    already-expanded ``PipelineConfig``.  Without expanding here, values such
    as ``${OPENAI_API_KEY}`` were written literally into GraphRAG's settings
    and ``.env`` files, causing the embedding client to receive the placeholder
    instead of the working chat-model key.
    """
    def expand(value: Any) -> Any:
        if isinstance(value, dict):
            return {key: expand(item) for key, item in value.items()}
        if isinstance(value, list):
            return [expand(item) for item in value]
        if isinstance(value, str):
            return os.path.expandvars(value)
        return value

    cfg_path = project_root / "config.yaml"
    if not cfg_path.exists():
        return {}
    with cfg_path.open("r", encoding="utf-8") as f:
        return expand(yaml.safe_load(f) or {})


def _unique_run_dir(base: Path, prefix: str = "rag4c_graphrag") -> Path:
    ts = int(time.time())
    pid = os.getpid()
    rand = "".join(random.choices(string.hexdigits.lower(), k=8))
    return base / f"{prefix}_{ts}_{pid}_{rand}"


def _ensure_dirs(run_root: Path) -> Dict[str, Path]:
    # Create input/output/cache/logs directly under the run root (no data/ folder)
    input_dir = run_root / "input"
    output_dir = run_root / "output"
    cache_dir = run_root / "cache"
    logs_dir = run_root / "logs"
    for d in [run_root, input_dir, output_dir, cache_dir, logs_dir]:
        d.mkdir(parents=True, exist_ok=True)
    # Keep a backward-compatible mapping for "data" pointing to run_root
    return {
        "data": run_root,
        "input": input_dir,
        "output": output_dir,
        "cache": cache_dir,
        "logs": logs_dir,
    }


def _merge_settings_with_config(
    settings: Dict[str, Any],
    cfg: Dict[str, Any],
    settings_overrides: Optional[Dict[str, Any]],
    run_root: Path,
) -> Dict[str, Any]:
    api_cfg = cfg.get("api") or {}
    app_cfg = cfg.get("app") or {}
    overrides = settings_overrides or {}
    chat = settings["completion_models"][DEFAULT_COMPLETION_MODEL_ID]
    embedding = settings["embedding_models"][DEFAULT_EMBEDDING_MODEL_ID]

    for role, model, override_name in (
        ("chat", chat, "llm"),
        ("embedding", embedding, "embedding"),
    ):
        override = overrides.get(override_name, {})
        for field, suffix in (("model", "name"), ("api_base", "api_base"), ("api_key", "api_key")):
            value = override.get(field) or api_cfg.get(f"{role}_model_{suffix}")
            if value:
                model[field] = value
        provider = (
            os.getenv(f"{role.upper()}_MODEL_PROVIDER")
            or override.get("model_provider")
            or api_cfg.get(f"{role}_model_provider")
        )
        if provider:
            model["model_provider"] = "openai" if provider == "openai-compatible" else provider
        # Extra arguments for the provider's API, e.g. {"reasoning_effort": "none"} for a model
        # whose reasoning can be switched off (api.<role>_model_call_args).
        call_args = override.get("call_args") or api_cfg.get(f"{role}_model_call_args")
        if call_args:
            model["call_args"] = {**(model.get("call_args") or {}), **dict(call_args)}
        model["rate_limit"] = {"tokens_per_period": 28000, "requests_per_period": 200}

    tokenizer = overrides.get("llm", {}).get("encoding_model") or api_cfg.get("chat_model_tokenizer")
    if tokenizer:
        settings["chunking"]["encoding_model"] = tokenizer
    settings["chunking"].update(overrides.get("chunking") or {})

    max_requests = app_cfg.get("max_concurrent_requests", 4)
    if not isinstance(max_requests, int) or max_requests < 1:
        max_requests = 4
    clamp_disabled = os.getenv("RAG4C_DISABLE_CONCURRENCY_CLAMP", "").lower() in {"1", "true", "yes"}
    settings["concurrent_requests"] = max_requests if clamp_disabled else min(max_requests, 4)

    # GraphRAG 3 resolves paths against the process directory. Use absolute
    # paths so indexing does not change the caller's working directory.
    for section, directory in (
        ("input_storage", "input"),
        ("output_storage", "output"),
        ("reporting", "logs"),
    ):
        settings[section]["base_dir"] = str(run_root / directory)
    settings["cache"]["storage"]["base_dir"] = str(run_root / "cache")
    settings["vector_store"]["db_uri"] = str(run_root / "output" / "lancedb")
    for section in settings.values():
        if isinstance(section, dict):
            for name, value in section.items():
                if isinstance(value, str) and value.startswith("prompts/"):
                    section[name] = str(run_root / value)

    return settings


def _write_yaml(path: Path, data: Dict[str, Any]) -> None:
    with path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)


def _update_prompts(prompts_dir: Path, prompts: Optional[Dict[str, str]]) -> None:
    if not prompts:
        return
    for name, content in prompts.items():
        # Ensure we write to <name>.txt
        if not name.endswith(".txt"):
            filename = f"{name}.txt"
        else:
            filename = name
        # GraphRAG 3 formats input and entity types but uses fixed delimiters.
        prompt = (content or "").replace("{tuple_delimiter}", TUPLE_DELIMITER)
        prompt = prompt.replace("{record_delimiter}", RECORD_DELIMITER)
        prompt = prompt.replace("{completion_delimiter}", COMPLETION_DELIMITER)
        (prompts_dir / filename).write_text(prompt, encoding="utf-8")


def _create_custom_extract_graph_prompt() -> str:
    """
    Create a custom entity extraction prompt that preserves original casing.
    Reads the prompt content from <project-root>/prompts/extract_graph_implicit.txt.
    Raises FileNotFoundError if the file doesn't exist.
    """
    # Get the project root (4 levels up from this file)
    project_root = Path(__file__).resolve().parents[4]
    prompt_file = project_root / "prompts" / "extract_graph_implicit.txt"

    if not prompt_file.exists():
        raise FileNotFoundError(f"Required prompt file not found: {prompt_file}")

    try:
        prompt = prompt_file.read_text(encoding="utf-8")
    except Exception as e:
        raise RuntimeError(f"Failed to read prompt file {prompt_file}: {e}")
    return fill_prompt(prompt)


def fill_prompt(prompt: str) -> str:
    """Fill RAG4C's own placeholders: ``{kind_list}`` (old prompt only) from the kind table."""
    if "{kind_list}" not in prompt:
        return prompt
    from .units import prompt_kind_list

    return prompt.replace("{kind_list}", prompt_kind_list())


def _create_custom_extract_claims_prompt() -> str:
    """
    Create a custom claim extraction prompt that preserves original casing.
    Reads the prompt content from prompts/extract_claims.txt.
    Raises FileNotFoundError if the file doesn't exist.
    """
    # Get the project root (4 levels up from this file)
    project_root = Path(__file__).resolve().parents[4]
    prompt_file = project_root / "prompts" / "extract_claims.txt"

    if not prompt_file.exists():
        raise FileNotFoundError(f"Required prompt file not found: {prompt_file}")

    try:
        return prompt_file.read_text(encoding="utf-8")
    except Exception as e:
        raise RuntimeError(f"Failed to read prompt file {prompt_file}: {e}")


def _convert_parquet_to_csv(output_dir: Path) -> Tuple[int, int]:
    """
    Convert all .parquet files under output_dir (recursively) into .csv files next to them.
    Returns (converted_count, error_count).
    """
    converted = 0
    errors = 0
    if not output_dir.exists():
        return (0, 0)
    for pq in output_dir.rglob("*.parquet"):
        try:
            df = pd.read_parquet(pq)
            csv_path = pq.with_suffix(".csv")
            df.to_csv(csv_path, index=False)
            converted += 1
        except Exception:
            errors += 1
    return (converted, errors)


def build_vector_space(
    text: str,
    *,
    settings_overrides: Optional[Dict[str, Any]] = None,
    cleaned_dir: Optional[Path] = None,
    input_name: str = "input.txt",
    context: Optional[str] = None,
    use_default_prompts: bool = True,
    token_costs: TokenCosts | None = None,
) -> Dict[str, Any]:
    """
    Build the GraphRAG vector space for the provided text or a folder of cleaned .txt files.

    Steps:
      1) Create a temp GraphRAG project under tmp/graphrag
      2) Initialize the project to generate settings.yaml, .env, and prompts
      3) Update .env and settings.yaml using the root config.yaml and optional overrides
      4) Write/override prompt txt files
      5) If cleaned_dir is provided, copy all .txt files from it to the project's input/ folder;
         otherwise, save the given text into input/<input_name>; ``context`` is put in front of
         every text unit (GraphRAG's chunking.prepend_metadata)
      6) Run GraphRAG index via Python API and report status
    """
    logger.info("vectorizer: start (cleaned_dir=%s, overrides=%s, use_default_prompts=%s)", 
                str(cleaned_dir) if cleaned_dir else "<none>", bool(settings_overrides), use_default_prompts)
    project_root = Path(__file__).resolve().parents[4]  # repo root
    tmp_root = project_root / "tmp" / "graphrag"
    run_root = _unique_run_dir(tmp_root)

    # Prepare directories
    dirs = _ensure_dirs(run_root)

    initialize_project_at(
        run_root,
        force=True,
        model=DEFAULT_COMPLETION_MODEL,
        embedding_model=DEFAULT_EMBEDDING_MODEL,
    )

    settings_path = run_root / "settings.yaml"
    env_path = run_root / ".env"
    prompts_dir = run_root / "prompts"

    with settings_path.open(encoding="utf-8") as f:
        settings = yaml.safe_load(f)
    root_cfg = _read_root_config(project_root)
    settings = _merge_settings_with_config(settings, root_cfg, settings_overrides, run_root)

    # Optionally use default GraphRAG prompts (no overrides) when requested via config/env
    # Priority: Argument use_default_prompts -> ENV RAG4C_USE_DEFAULT_GRAPHRAG_PROMPTS=true -> skip overrides
    # Otherwise look for config flags:
    #   - app.use_default_graphrag_prompts: true|false
    #   - graphrag.use_default_prompts: true|false
    use_default_prompts_env = os.getenv("RAG4C_USE_DEFAULT_GRAPHRAG_PROMPTS", "").strip().lower()

    if use_default_prompts is not None:
        # already passed from runner (derived from CLI or config)
        pass
    elif use_default_prompts_env in {"1", "true", "yes", "y"}:
        use_default_prompts = True
    elif use_default_prompts_env in {"0", "false", "no", "n"}:
        use_default_prompts = False
    else:
        # derive from config; default to True to favor upstream GraphRAG defaults
        app_cfg = (root_cfg or {}).get("app", {}) or {}
        gr_cfg = (root_cfg or {}).get("graphrag", {}) or {}
        use_default_prompts = bool(
            gr_cfg.get("use_default_prompts",
                app_cfg.get("use_default_graphrag_prompts", True)
            )
        )

    if "max_gleanings" in (settings_overrides or {}):
        settings["extract_graph"]["max_gleanings"] = settings_overrides["max_gleanings"]

    # Use entity types from config if available, otherwise use defaults
    gr_cfg = (root_cfg or {}).get("graphrag", {})
    entity_types = gr_cfg.get("entity_types")
    if not isinstance(entity_types, list):
        if entity_types and isinstance(entity_types, str):
            entity_types = [entity_types]
        else:
            # default RAG4C types, as listed in prompts/extract_graph_implicit.txt
            entity_types = ["SYSTEM", "OBSERVABLE", "REQUIREMENT", "RELATION"]

    settings["extract_graph"]["entity_types"] = entity_types
    # Keep the per-text-unit records before GraphRAG merges entities by
    # (title, type) and summarises their descriptions. Graph reading uses
    # raw_entities.parquet and raw_relationships.parquet: they keep the
    # attributes of every observable occurrence and its text unit.
    settings.setdefault("snapshots", {})["raw_graph"] = True
    # Covariates (claims) and community reports are never read by RAG4C and
    # each costs LLM calls. Communities are kept for diagnostics only.
    settings["workflows"] = [
        "load_input_documents",
        "create_base_text_units",
        "create_final_documents",
        "extract_graph",
        "finalize_graph",
        "create_communities",
        "create_final_text_units",
    ]
    settings["cluster_graph"].update(max_cluster_size=10, use_lcc=True, seed=0)

    if context:  # metadata needs a structured input file
        settings["input"] = {**(settings.get("input") or {}), "type": "json", "title_column": "title"}
        settings["chunking"]["prepend_metadata"] = ["system_description"]

    # Keep credentials in the runtime settings only. The generated .env still
    # contains GraphRAG's placeholder, so both run files can be inspected safely.
    saved_settings = dict(settings)
    for section in ("completion_models", "embedding_models"):
        saved_settings[section] = {
            name: {**model, "api_key": "${GRAPHRAG_API_KEY}"}
            for name, model in settings[section].items()
        }
    _write_yaml(settings_path, saved_settings)

    if use_default_prompts:
        logger.info("vectorizer: using default GraphRAG prompts (no overrides)")
    else:
        # Update prompt files with custom extraction prompts that preserve casing
        custom_prompts = {
            "extract_graph": _create_custom_extract_graph_prompt(),
            "extract_claims": _create_custom_extract_claims_prompt(),
        }
        _update_prompts(prompts_dir, custom_prompts)

    # Write or copy the input text files where GraphRAG expects them
    in_dir = dirs["input"]
    if context:
        document = {"title": input_name, "text": text, "system_description": context}
        (in_dir / Path(input_name).with_suffix(".json")).write_text(
            json.dumps(document, ensure_ascii=False), encoding="utf-8")
    elif cleaned_dir and isinstance(cleaned_dir, Path) and cleaned_dir.exists():
        copied = 0
        for p in sorted(cleaned_dir.glob("*.txt")):
            try:
                dest = in_dir / p.name
                dest.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
                copied += 1
            except Exception:
                pass
        if copied == 0:
            # Fallback to single file if folder empty/unreadable
            (in_dir / input_name).write_text(text, encoding="utf-8")
    else:
        (in_dir / input_name).write_text(text, encoding="utf-8")

    # Execute GraphRAG index via Python API
    api_success = False
    api_message = "Indexing failed"
    return_code = None
    std_out = None
    std_err = None

    try:
        for section in ("completion_models", "embedding_models"):
            for model in settings[section].values():
                if model.get("api_key") == "${GRAPHRAG_API_KEY}":
                    model["api_key"] = os.getenv("GRAPHRAG_API_KEY") or os.getenv("OPENAI_API_KEY")
                api_key = model.get("api_key")
                if not api_key or api_key.startswith("$"):
                    raise ValueError(f"Missing API credential for {section}")
                if token_costs is not None:
                    model["metrics"] = {
                        "type": METRICS_TYPE,
                        "store": METRICS_TYPE,
                        "token_costs": token_costs,
                    }
        config = GraphRagConfig(**settings)

        # Run indexing with basic retry/backoff to handle transient 429s from the underlying OpenAI client
        logger.info("vectorizer: invoking GraphRAG API to build index")
        max_retries = int(os.environ.get("RAG4C_GRAPHRAG_MAX_RETRIES", "5"))
        base_delay = float(os.environ.get("RAG4C_GRAPHRAG_BASE_DELAY", "3.0"))
        attempt = 0
        last_exc: Optional[Exception] = None
        while attempt <= max_retries:
            try:
                outputs = asyncio.run(
                    graphrag_api.build_index(
                        config=config,
                        method=IndexingMethod.Standard,
                        is_update_run=False,
                    )
                )
                last_exc = None
                break
            except Exception as ex:  # catch-and-retry for transient rate limits
                msg = str(ex)
                is_429 = "429" in msg or "rate limit" in msg.lower() or "RateLimit" in type(ex).__name__
                if not is_429 or attempt >= max_retries:
                    last_exc = ex
                    break
                # exponential backoff with jitter
                delay = base_delay * (2 ** attempt) + random.uniform(0, 1.5)
                logger.warning("vectorizer: GraphRAG build_index hit rate limit (attempt %d/%d). Backing off for %.1fs...", attempt + 1, max_retries + 1, delay)
                time.sleep(delay)
                attempt += 1
                continue
        if last_exc is not None:
            raise last_exc

        failed_workflow = next((result.workflow for result in outputs if result.error is not None), None)
        api_success = failed_workflow is None
        api_message = "Indexing completed" if api_success else f"Indexing failed in workflow {failed_workflow}"
        logger.info("vectorizer: %s", api_message)
        return_code = 0 if api_success else 1

        # On success, convert all parquet outputs to CSV for human readability
        if api_success:
            conv_count, conv_errs = _convert_parquet_to_csv(dirs["output"])
            # Provide a brief terminal note; avoid failing the run if conversion errs
            try:
                print(f"Converted {conv_count} parquet files to CSV under {dirs['output']} (errors: {conv_errs}).")
            except Exception:
                pass
    except Exception as e:
        api_success = False
        api_message = f"Indexing failed: {e}"
        return_code = 1

    logger.info("vectorizer: summarizing outputs (output_dir=%s)", str(dirs["output"]))
    status = VectorizeStatus(
        success=api_success,
        message=api_message,
        project_root=run_root,
        settings_path=settings_path,
        env_path=env_path,
        prompts_dir=prompts_dir,
        data_dir=run_root,
        output_dir=dirs["output"],
        logs_dir=dirs["logs"],
        cache_dir=dirs["cache"],
        return_code=return_code,
        stdout=std_out,
        stderr=std_err,
    )

    # Prepare a compact dict for the pipeline output
    result: Dict[str, Any] = {
        "status": status.to_dict(),
        "artifacts": {},
    }

    # Best-effort: include a few known output files if present
    try:
        # For example, LanceDB location and any report logs
        result["artifacts"]["vector_db"] = str((dirs["output"] / "lancedb").resolve())

        # Include all parquet file paths produced by GraphRAG for downstream consumption
        parquet_files = [str(p.resolve()) for p in dirs["output"].rglob("*.parquet")] if dirs["output"].exists() else []
        result["artifacts"]["parquet_files"] = parquet_files

        # Copy a small log summary
        log_dir = dirs["logs"]
        if log_dir.exists():
            for log_file in log_dir.glob("*.log"):
                # Only embed small logs inline to avoid huge JSON
                content = log_file.read_text(encoding="utf-8")
                if len(content) < 50_000:
                    result.setdefault("logs", {})[log_file.name] = content
    except Exception:
        pass

    return result
