"""Embeddings with a file cache.

The cache maps text to vector for one model. Tests run on a cache file only
(no backend), so they make no API calls; a pipeline run uses the OpenAI-
compatible backend for texts missing from the cache and saves them.
Vectors are stored as base64-encoded float32.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

import numpy as np

Backend = Callable[[List[str]], List[np.ndarray]]


class MissingEmbedding(KeyError):
    pass


class EmbeddingCache:
    def __init__(self, path: Optional[Path], model: str, backend: Optional[Backend] = None):
        self.path = Path(path) if path else None
        self.model = model
        self.backend = backend
        self.vectors: Dict[str, np.ndarray] = {}
        if self.path and self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("model") != model:
                raise ValueError(f"embedding cache {self.path} is for model {data.get('model')!r}, not {model!r}")
            for text, b64 in data["vectors"].items():
                self.vectors[text] = np.frombuffer(base64.b64decode(b64), dtype=np.float32)

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        missing = sorted({t for t in texts if t not in self.vectors})
        if missing:
            if self.backend is None:
                raise MissingEmbedding(f"{len(missing)} text(s) not in the embedding cache, e.g. {missing[0]!r}")
            for text, vec in zip(missing, self.backend(missing)):
                self.vectors[text] = np.asarray(vec, dtype=np.float32)
            self.save()
        return np.stack([self.vectors[t] for t in texts]) if texts else np.zeros((0, 0), dtype=np.float32)

    def save(self) -> None:
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "model": self.model,
            "vectors": {t: base64.b64encode(v.astype(np.float32).tobytes()).decode("ascii")
                        for t, v in sorted(self.vectors.items())},
        }
        self.path.write_text(json.dumps(data, indent=1), encoding="utf-8")


def openai_backend(model: str, api_base: Optional[str] = None, api_key: Optional[str] = None,
                   token_costs=None) -> Backend:
    """Backend for an OpenAI-compatible embeddings endpoint."""
    clients: list = []  # created on the first call, so a full cache needs no key

    def client_():
        if not clients:
            from openai import OpenAI

            key = api_key if api_key and not api_key.startswith("$") else None
            key = key or os.getenv("EMBEDDING_MODEL_API_KEY") or os.getenv("OPENAI_API_KEY")
            if not key:
                raise ValueError("no API key for embeddings (EMBEDDING_MODEL_API_KEY or OPENAI_API_KEY)")
            clients.append(OpenAI(api_key=key, base_url=api_base) if api_base else OpenAI(api_key=key))
        return clients[0]

    def embed(texts: List[str]) -> List[np.ndarray]:
        client = client_()
        out: List[np.ndarray] = []
        for i in range(0, len(texts), 128):
            resp = client.embeddings.create(model=model, input=texts[i:i + 128])
            if token_costs is not None:
                token_costs.record(f"openai/{resp.model or model}",
                                   resp.usage.model_dump() if resp.usage else None,
                                   api_base=str(client.base_url))
            out += [np.asarray(d.embedding, dtype=np.float32) for d in resp.data]
        return out

    return embed


def cosine_distances(x: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    unit = x / np.where(norms == 0, 1, norms)
    d = 1.0 - unit @ unit.T
    np.fill_diagonal(d, 0.0)
    return np.clip(d, 0.0, 2.0)
