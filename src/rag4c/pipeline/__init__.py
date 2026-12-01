"""
Pipeline package exposing orchestrator and stages for the rag4c tool.

Stages 01-02 call GraphRAG; the later stages call no chat model (alignment uses
embeddings).
"""
from .runner import run_pipeline, PipelineConfig, PipelineArtifacts

__all__ = [
    "run_pipeline",
    "PipelineConfig",
    "PipelineArtifacts",
]
