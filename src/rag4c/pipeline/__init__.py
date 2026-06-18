"""
Pipeline package exposing orchestrator and stages for the rag4c tool.

All implementations are placeholders; concrete logic should be filled in by the user.
"""
from .runner import run_pipeline, PipelineConfig, PipelineArtifacts

__all__ = [
    "run_pipeline",
    "PipelineConfig",
    "PipelineArtifacts",
]
