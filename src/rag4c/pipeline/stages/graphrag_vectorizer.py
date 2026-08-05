from __future__ import annotations

import json
import os
import random
import string
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import yaml
import asyncio
import pandas as pd
import logging

# GraphRAG imports graspologic/hyppo, whose Numba-decorated functions may fail
# when Poetry's site-packages tree is not writable. Keep compiled caches in a
# writable temporary location unless the caller explicitly configured one.
if not os.environ.get("NUMBA_CACHE_DIR"):
    numba_cache_dir = Path("/tmp") / "rag4c-numba-cache"
    numba_cache_dir.mkdir(parents=True, exist_ok=True)
    os.environ["NUMBA_CACHE_DIR"] = str(numba_cache_dir)

from rag4c.pipeline.utils.settings_api import update_settings_leaf

logger = logging.getLogger(__name__)

try:
    import graphrag.api as graphrag_api  # type: ignore
    from graphrag.config.load_config import load_config  # type: ignore
    from graphrag.config.enums import IndexingMethod, ReportingType, CacheType  # type: ignore
    from graphrag.logger.standard_logging import init_loggers  # type: ignore
except Exception as exc:
    logger.warning("GraphRAG Python API import failed: %s", exc)
    graphrag_api = None  # type: ignore
    load_config = None  # type: ignore
    IndexingMethod = None  # type: ignore
    ReportingType = None  # type: ignore
    CacheType = None  # type: ignore
    init_loggers = None  # type: ignore

try:
    # Prefer the Python API when available
    from graphrag.cli.initialize import initialize_project_at  # type: ignore
except Exception:  # pragma: no cover - fallback to CLI
    initialize_project_at = None  # type: ignore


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


def _configure_provider_compatibility(api_cfg: Dict[str, Any]) -> None:
    """Remove unset and provider-incompatible parameters before API requests."""
    bases = [
        str((api_cfg or {}).get("chat_model_api_base", "")),
        str((api_cfg or {}).get("embedding_model_api_base", "")),
    ]
    is_gemini = any("generativelanguage.googleapis.com" in base for base in bases)

    try:
        import graphrag.language_model.providers.fnllm.utils as fnllm_utils

        if getattr(fnllm_utils, "_rag4c_parameter_compat", False):
            return

        original = fnllm_utils.get_openai_model_parameters_from_dict

        def filtered_parameters(config: Dict[str, Any]) -> Dict[str, Any]:
            params = original(config)
            # GraphRAG's adapter includes optional parameters with a None
            # value. The OpenAI API rejects null max_tokens, so omit all
            # unset parameters instead of serializing them as JSON null.
            params = {key: value for key, value in params.items() if value is not None}
            model = str(config.get("model", "")).lower()
            if model.startswith(("gpt-5", "o1", "o3", "o4")):
                # GPT-5 and o-series reasoning models do not accept the
                # legacy sampling controls used by GraphRAG (for example,
                # temperature=0). Let the model use its documented defaults.
                for key in ("temperature", "top_p", "frequency_penalty", "presence_penalty"):
                    params.pop(key, None)
            if is_gemini:
                params.pop("frequency_penalty", None)
                params.pop("presence_penalty", None)
            return params

        fnllm_utils.get_openai_model_parameters_from_dict = filtered_parameters
        fnllm_utils._rag4c_parameter_compat = True
        logger.info("vectorizer: enabled provider-compatible parameter filtering")
    except Exception as exc:
        raise RuntimeError(f"Could not configure provider compatibility: {exc}") from exc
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


def _init_graphrag_project(run_root: Path) -> None:
    if initialize_project_at is not None:
        initialize_project_at(run_root, force=True)  # use API
    else:
        # Fallback to CLI
        subprocess.run(
            ["python", "-m", "graphrag", "init", "--root", str(run_root), "--force"],
            check=True,
            capture_output=False,
        )


def _merge_settings_with_config(
    settings: Dict[str, Any], cfg: Dict[str, Any], settings_overrides: Optional[Dict[str, Any]]
) -> Dict[str, Any]:
    api_cfg = (cfg or {}).get("api", {})
    app_cfg = (cfg or {}).get("app", {})

    models = settings.setdefault("models", {})

    chat = models.setdefault("default_chat_model", {})
    emb = models.setdefault("default_embedding_model", {})

    # Apply values from config.yaml if present
    if api_cfg.get("chat_model_name"):
        chat["model"] = api_cfg["chat_model_name"]
    if api_cfg.get("chat_model_api_base"):
        chat["api_base"] = api_cfg["chat_model_api_base"]
    if api_cfg.get("chat_model_api_key"):
        chat["api_key"] = api_cfg["chat_model_api_key"]
    # Add tokenizer specification support
    if api_cfg.get("chat_model_tokenizer"):
        # Provide safe defaults; these can be overridden later
        chat.setdefault("tokens_per_minute", 28000)
        chat["encoding_model"] = api_cfg["chat_model_tokenizer"]

    if api_cfg.get("embedding_model_name"):
        emb["model"] = api_cfg["embedding_model_name"]
    if api_cfg.get("embedding_model_api_base"):
        emb["api_base"] = api_cfg["embedding_model_api_base"]
    if api_cfg.get("embedding_model_api_key"):
        emb["api_key"] = api_cfg["embedding_model_api_key"]

    # Add tokenizer specification support
    if api_cfg.get("embedding_model_tokenizer"):
        emb.setdefault("tokens_per_minute", 28000)
        emb["encoding_model"] = api_cfg["embedding_model_tokenizer"]

    # Optional app concurrency and rate-limit overrides
    max_req = app_cfg.get("max_concurrent_requests")
    if isinstance(max_req, int) and max_req > 0:
        # Clamp to a safe max to avoid 429s unless explicitly disabled via env
        safe_max = 4
        if os.getenv("RAG4C_DISABLE_CONCURRENCY_CLAMP", "").lower() in ("1", "true", "yes"):
            safe_max = max_req
        else:
            safe_max = min(max_req, safe_max)
        for m in (chat, emb):
            m["concurrent_requests"] = safe_max

    # Ensure base dirs align with data/ subfolders
    input_cfg = settings.setdefault("input", {}).setdefault("storage", {})
    input_cfg["type"] = input_cfg.get("type", "file")
    input_cfg["base_dir"] = "input"

    settings.setdefault("output", {}).setdefault("base_dir", "output")
    settings.setdefault("cache", {}).setdefault("base_dir", "cache")
    settings.setdefault("reporting", {}).setdefault("base_dir", "logs")

    # Apply optional runtime overrides coming from the pipeline runner
    if settings_overrides:
        llm = settings_overrides.get("llm")
        if llm:
            for k, v in llm.items():
                chat[k] = v
        embov = settings_overrides.get("embedding")
        if embov:
            for k, v in embov.items():
                emb[k] = v

    return settings


def _write_yaml(path: Path, data: Dict[str, Any]) -> None:
    with path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)


def _update_env(env_path: Path, cfg: Dict[str, Any]) -> None:
    api_cfg = (cfg or {}).get("api", {})
    # Starting content: preserve existing .env keys that GraphRAG might rely on
    existing: Dict[str, str] = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.strip().startswith("#"):
                continue
            if "=" in line:
                k, v = line.split("=", 1)
                existing[k.strip()] = v.strip()

    # Choose a best-effort API key for GRAPHRAG_API_KEY
    graphrag_key = api_cfg.get("chat_model_api_key") or api_cfg.get("embedding_model_api_key")

    existing["GRAPHRAG_API_KEY"] = graphrag_key or existing.get("GRAPHRAG_API_KEY", "")

    # Also expose explicit variables that might be useful for templates or future use
    if api_cfg.get("chat_model_api_base"):
        existing["CHAT_MODEL_API_BASE"] = api_cfg["chat_model_api_base"]
    if api_cfg.get("chat_model_api_key"):
        existing["CHAT_MODEL_API_KEY"] = api_cfg["chat_model_api_key"]
    if api_cfg.get("embedding_model_api_base"):
        existing["EMBEDDING_MODEL_API_BASE"] = api_cfg["embedding_model_api_base"]
    if api_cfg.get("embedding_model_api_key"):
        existing["EMBEDDING_MODEL_API_KEY"] = api_cfg["embedding_model_api_key"]

    # Write back
    lines = [f"{k}={v}" for k, v in existing.items()]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _update_prompts(prompts_dir: Path, prompts: Optional[Dict[str, str]]) -> None:
    if not prompts:
        return
    for name, content in prompts.items():
        # Ensure we write to <name>.txt
        if not name.endswith(".txt"):
            filename = f"{name}.txt"
        else:
            filename = name
        (prompts_dir / filename).write_text(content or "", encoding="utf-8")


def _create_custom_extract_graph_prompt() -> str:
    """
    Create a custom entity extraction prompt that preserves original casing.
    Reads the prompt content from <project-root>/prompt/extract_graph.txt.
    Raises FileNotFoundError if the file doesn't exist.
    """
    # Get the project root (4 levels up from this file)
    project_root = Path(__file__).resolve().parents[4]
    prompt_file = project_root / "prompts" / "extract_graph.txt"

    if not prompt_file.exists():
        raise FileNotFoundError(f"Required prompt file not found: {prompt_file}")

    try:
        return prompt_file.read_text(encoding="utf-8")
    except Exception as e:
        raise RuntimeError(f"Failed to read prompt file {prompt_file}: {e}")


def _create_custom_extract_claims_prompt() -> str:
    """
    Create a custom claim extraction prompt that preserves original casing.
    Reads the prompt content from prompt/extract_claims.txt.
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
    use_default_prompts: bool = True,
) -> Dict[str, Any]:
    """
    Build the GraphRAG vector space for the provided text or a folder of cleaned .txt files.

    Steps:
      1) Create a temp GraphRAG project under tmp/graphrag
      2) Initialize the project to generate settings.yaml, .env, and prompts
      3) Update .env and settings.yaml using the root config.yaml and optional overrides
      4) Write/override prompt txt files
      5) If cleaned_dir is provided, copy all .txt files from it to the project's input/ folder;
         otherwise, save the given text into input/input.txt
      6) Run GraphRAG index via Python API and report status
    """
    logger.info("vectorizer: start (cleaned_dir=%s, overrides=%s, use_default_prompts=%s)", 
                str(cleaned_dir) if cleaned_dir else "<none>", bool(settings_overrides), use_default_prompts)
    project_root = Path(__file__).resolve().parents[4]  # repo root
    tmp_root = project_root / "tmp" / "graphrag"
    run_root = _unique_run_dir(tmp_root)

    # Prepare directories
    dirs = _ensure_dirs(run_root)

    # Initialize GraphRAG project
    _init_graphrag_project(run_root)

    settings_path = run_root / "settings.yaml"
    env_path = run_root / ".env"
    prompts_dir = run_root / "prompts"

    # Load defaults produced by GraphRAG
    settings: Dict[str, Any] = {}
    if settings_path.exists():
        with settings_path.open("r", encoding="utf-8") as f:
            settings = yaml.safe_load(f) or {}

    # Merge with our app config and optional overrides
    root_cfg = _read_root_config(project_root)
    _configure_provider_compatibility((root_cfg or {}).get("api", {}))
    settings = _merge_settings_with_config(settings, root_cfg, settings_overrides)
    _write_yaml(settings_path, settings)
    logger.debug("vectorizer: wrote settings.yaml at %s", settings_path)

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

    # Update settings.yaml
    update_settings_leaf(settings_path, ["extract_graph", "max_gleanings"], 0)
    
    # Use entity types from config if available, otherwise use defaults
    gr_cfg = (root_cfg or {}).get("graphrag", {})
    synonym_cfg = (root_cfg or {}).get("synonyms", {})
    
    entity_types = gr_cfg.get("entity_types")
    if not isinstance(entity_types, list):
        if entity_types and isinstance(entity_types, str):
            entity_types = [entity_types]
        else:
            # default RAG4C types
            entity_types = ["System", "Observable", "Requirement", "EnumType"]

    # When using default prompts, we must ensure synonyms.entity_type is included 
    # so GraphRAG extracts it for the downstream synonym stage.
    # When using RAG4C prompts (use_default_prompts=False), they are hardcoded in the prompt file,
    # and we only override entity_types in settings.yaml if explicitly provided in config.
    if use_default_prompts:
        entity_type_from_syn = synonym_cfg.get("entity_type")
        if entity_type_from_syn and isinstance(entity_type_from_syn, str):
            # Ensure it's in the list, respecting user's casing if it matches case-insensitively
            found = False
            for i, et in enumerate(entity_types):
                if et.lower() == entity_type_from_syn.lower():
                    entity_types[i] = entity_type_from_syn
                    found = True
                    break
            if not found:
                entity_types.append(entity_type_from_syn)
    
    update_settings_leaf(settings_path, ["extract_graph", "entity_types"],  entity_types)
    update_settings_leaf(settings_path, ["embed_graph", "enabled"], "false")
    update_settings_leaf(settings_path, ["workflows"], ["load_input_documents", "create_base_text_units", "create_final_documents", "extract_graph", "finalize_graph", "extract_covariates", "create_communities", "create_final_text_units", "create_community_reports"])
    # Reduce LLM concurrency by default to mitigate 429s; can be overridden via config app.max_concurrent_requests
    # Note: we also clamp config.app.max_concurrent_requests via RAG4C_DISABLE_CONCURRENCY_CLAMP env guard
    update_settings_leaf(settings_path, ["models", "default_chat_model", "concurrent_requests"], 4)
    update_settings_leaf(settings_path, ["models", "default_embedding_model", "concurrent_requests"], 4)
    # Provide conservative token and request caps to activate fnllm/graphrag rate limiter
    update_settings_leaf(settings_path, ["models", "default_chat_model", "tokens_per_minute"], 28000)
    update_settings_leaf(settings_path, ["models", "default_chat_model", "requests_per_minute"], 200)
    update_settings_leaf(settings_path, ["models", "default_embedding_model", "tokens_per_minute"], 28000)
    update_settings_leaf(settings_path, ["models", "default_embedding_model", "requests_per_minute"], 200)

    update_settings_leaf(settings_path, ["community_detection", "max_cluster_size"], 10)
    update_settings_leaf(settings_path, ["community_detection", "use_lcc"], True)
    update_settings_leaf(settings_path, ["community_detection", "seed"], 0)

    # Update .env from config
    _update_env(env_path, root_cfg)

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
    if cleaned_dir and isinstance(cleaned_dir, Path) and cleaned_dir.exists():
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
            (in_dir / "input.txt").write_text(text, encoding="utf-8")
    else:
        (in_dir / "input.txt").write_text(text, encoding="utf-8")

    # Execute GraphRAG index via Python API
    api_success = False
    api_message = "Indexing failed"
    return_code = None
    std_out = None
    std_err = None

    try:
        # Ensure .env variables are also present in process env for API runtime
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                if not line.strip() or line.strip().startswith("#"):
                    continue
                if "=" in line:
                    k, v = line.split("=", 1)
                    os.environ[k.strip()] = v.strip()

        if graphrag_api is None or load_config is None or init_loggers is None or IndexingMethod is None:
            raise RuntimeError("GraphRAG Python API not available")

        # Load configuration similar to CLI
        config = load_config(run_root, None, {})

        # Initialize logging (will also keep file logs under logs base dir)
        init_loggers(
            config=config,
            root_dir=str(config.root_dir) if getattr(config, "root_dir", None) else None,
            verbose=True,
        )

        # Optionally adjust cache/reporting based on settings if needed; keep defaults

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
                        memory_profile=False,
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

        encountered_errors = any(getattr(o, "errors", None) for o in (outputs or []))
        api_success = not encountered_errors
        api_message = "Indexing completed" if api_success else "Indexing completed with errors"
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
