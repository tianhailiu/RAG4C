# File: src/rag4c/cli.py
import sys
from pathlib import Path
from typing import Optional

import click
import logging
import os
import sys as _sys

from . import __version__
from .pipeline import run_pipeline, PipelineConfig
import yaml


def _expand_environment_variables(value):
    """Expand ${VAR} and $VAR references in YAML-loaded configuration values."""
    if isinstance(value, dict):
        return {key: _expand_environment_variables(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_expand_environment_variables(item) for item in value]
    if isinstance(value, str):
        return os.path.expandvars(value)
    return value


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, prog_name="rag4c")
@click.option("--log-level", default=lambda: os.getenv("RAG4C_LOG_LEVEL", "INFO"), show_default=True,
              type=click.Choice(["CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"], case_sensitive=False),
              help="Console log level for pipeline run (or set RAG4C_LOG_LEVEL env var).")
def main(log_level: str):
    """
    GraphRAG-driven AI Ontology and Constraints Generation Tool.
    """
    # Configure root logging to print to stdout once
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=getattr(logging, str(log_level).upper(), logging.INFO),
            format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
            datefmt="%H:%M:%S",
            stream=_sys.stdout,
        )
    else:
        logging.getLogger().setLevel(getattr(logging, str(log_level).upper(), logging.INFO))
    # This is the root command group. Subcommands are defined below.


@main.command()
@click.option("--input-dir", "-i", "input_path", type=click.Path(exists=True, file_okay=False, path_type=Path), default=Path("input"), show_default=True, help="Path to input directory containing .txt files.")
@click.option("--output-dir", "-o", "output_dir", type=click.Path(file_okay=False, path_type=Path), default=Path("output"), show_default=True, help="Directory to write pipeline artifacts.")
@click.option("--config", "-c", "config_path", type=click.Path(exists=True, dir_okay=False, path_type=Path), required=False, help="Optional YAML config file.")
@click.option("--use-default-prompts", is_flag=True, default=None, help="Use GraphRAG default prompts instead of custom RAG4C prompts.")
def run(input_path: Path, output_dir: Path, config_path: Optional[Path], use_default_prompts: Optional[bool]):
    """
    Run the processing pipeline on the given input directory containing text files.
    Produces artifacts in the output directory.
    """
    cfg = _load_config(config_path)
    if use_default_prompts is not None:
        cfg.use_default_prompts = use_default_prompts
    artifacts = run_pipeline(input_dir_path=input_path, output_dir=output_dir, config=cfg)
    # Print a brief summary
    click.echo("Pipeline completed.")
    click.echo(f"Processed {artifacts.files_processed} files")
    click.echo(f"Total cleaned text length: {len(artifacts.cleaned_text)} chars")
    click.echo(f"Outputs written under: {output_dir}")


def _load_config(path: Optional[Path]) -> PipelineConfig:
    # If no path provided, try to find default config files
    if not path:
        # Look for common config file names in current directory
        default_config_names = ["config.yaml"]
        for config_name in default_config_names:
            default_path = Path(config_name)
            if default_path.exists():
                print(f"Using default config file: {config_name}")
                path = default_path
                break
    
    # If still no config file found, use defaults
    if not path:
        return PipelineConfig()
    
    # Load the config file
    with open(path, "r", encoding="utf-8") as f:
        yml = _expand_environment_variables(yaml.safe_load(f) or {})
    app_cfg = (yml or {}).get("app", {})
    api_cfg = (yml or {}).get("api", {})
    workflow_cfg = (yml or {}).get("workflow", {})
    gr_cfg = (yml or {}).get("graphrag", {})
    synonyms_cfg = (yml or {}).get("synonyms", {}) or (app_cfg.get("synonyms", {}) if isinstance(app_cfg, dict) else {})
    
    use_default_prompts = gr_cfg.get("use_default_prompts", app_cfg.get("use_default_graphrag_prompts", False))

    return PipelineConfig(
        owl_namespace=app_cfg.get("owl_namespace", "https://example.com/"),
        language=app_cfg.get("doc_language", "en"),
        use_default_prompts=use_default_prompts,
        api=api_cfg,
        workflow=workflow_cfg,
        synonyms=synonyms_cfg,
        alignment=(yml or {}).get("alignment", {}) or {},
        normalisation=(yml or {}).get("normalisation", {}) or {},
        smt=(yml or {}).get("smt", {}) or {},
    )


@main.command()
def doctor():
    """
    Quick environment checks to help with setup.
    """
    click.echo(f"Python: {sys.version.split()[0]}")
    click.echo(f"Package version: {__version__}")
    # Add more diagnostics if needed (e.g., optional dependency presence).
