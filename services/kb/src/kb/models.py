"""CPU ONNX model boundary. Fixtures inject the same bounded interface."""

import math
from pathlib import Path
from typing import Protocol

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"
BATCH_SIZE = 16
EMBEDDING_CHARS = 480


class Model(Protocol):
    def embed(self, texts: list[str], *, query: bool = False) -> list[list[float]]: ...
    def rerank(self, query: str, texts: list[str]) -> list[float]: ...


class OnnxModel:
    def __init__(self, directory: Path, *, offline: bool = True) -> None:
        from fastembed import TextEmbedding
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        self.encoder = TextEmbedding(
            EMBEDDING_MODEL, cache_dir=str(directory), threads=2, local_files_only=offline
        )
        self.ranker = TextCrossEncoder(
            RERANK_MODEL, cache_dir=str(directory), threads=2, local_files_only=offline
        )

    def embed(self, texts: list[str], *, query: bool = False) -> list[list[float]]:
        result = (
            self.encoder.query_embed(texts, batch_size=BATCH_SIZE)
            if query
            else self.encoder.embed(
                [item[:EMBEDDING_CHARS] for item in texts], batch_size=BATCH_SIZE
            )
        )
        return [item.tolist() for item in result]

    def rerank(self, query: str, texts: list[str]) -> list[float]:
        return [float(score) for score in self.ranker.rerank(query, texts, batch_size=BATCH_SIZE)]


def vector(values: list[float]) -> str:
    if len(values) != 384 or not all(math.isfinite(value) for value in values) or not any(values):
        raise ValueError("Invalid KB embedding")
    return "[" + ",".join(str(value) for value in values) + "]"
