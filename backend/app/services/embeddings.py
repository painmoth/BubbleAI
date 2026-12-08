from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from openai import OpenAI


@dataclass(frozen=True)
class EmbeddingIndex:
    ids: tuple[str, ...]
    vectors: np.ndarray
    model: str
    source_hash: str
    profile_version: str = "question-v1"

    @classmethod
    def load(cls, path: Path) -> "EmbeddingIndex | None":
        if not path.exists():
            return None
        payload = np.load(path, allow_pickle=False)
        metadata = json.loads(str(payload["metadata"].item()))
        vectors = payload["vectors"].astype(np.float32)
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        vectors = vectors / np.clip(norms, 1e-12, None)
        return cls(
            ids=tuple(str(value) for value in payload["ids"].tolist()),
            vectors=vectors,
            model=metadata["model"],
            source_hash=metadata["source_hash"],
            profile_version=metadata.get("profile_version", "question-v1"),
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        metadata = json.dumps(
            {
                "model": self.model,
                "source_hash": self.source_hash,
                "profile_version": self.profile_version,
            },
            ensure_ascii=False,
        )
        np.savez_compressed(
            path,
            ids=np.asarray(self.ids),
            vectors=self.vectors.astype(np.float32),
            metadata=np.asarray(metadata),
        )


class OpenAIEmbeddingProvider:
    def __init__(self, api_key: str, base_url: str, model: str):
        if not api_key or not model:
            raise ValueError("Embedding API key and model are required")
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model

    def embed(self, texts: list[str]) -> np.ndarray:
        response = self.client.embeddings.create(model=self.model, input=texts)
        ordered = sorted(response.data, key=lambda item: item.index)
        return np.asarray([item.embedding for item in ordered], dtype=np.float32)

