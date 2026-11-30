"""
Pipeline package exposing orchestrator and stages for the rag4c tool.

Stages 01-02 call GraphRAG; stages 03-08 are deterministic (design note
docs/design/units-and-implicit-relations.md).
"""
from .runner import run_pipeline, PipelineConfig, PipelineArtifacts

__all__ = [
    "run_pipeline",
    "PipelineConfig",
    "PipelineArtifacts",
]
