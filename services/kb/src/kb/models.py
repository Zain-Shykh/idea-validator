"""CPU ONNX model boundary. Fixtures inject the same bounded interface."""

import math
from pathlib import Path
from typing import Protocol

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"
EMBEDDING_REVISION = "aa8f8b060edb00e03bfdd08813a2949946c8ba55"
RERANK_REVISION = "a09144355adeed5f58c8ed011d209bf8ee5a1fec"
MODEL_CONFIG = ("config.json", "tokenizer.json", "special_tokens_map.json", "tokenizer_config.json")
BATCH_SIZE = 16
EMBEDDING_CHARS = 480
RERANK_CHARS = 256


class Model(Protocol):
    def embed(self, texts: list[str], *, query: bool = False) -> list[list[float]]: ...
    def rerank(self, query: str, texts: list[str]) -> list[float]: ...


class OnnxModel:
    def __init__(self, directory: Path, *, offline: bool = True) -> None:
        from fastembed import TextEmbedding
        from fastembed.rerank.cross_encoder import TextCrossEncoder
        from huggingface_hub import snapshot_download

        encoder_files = snapshot_download(
            repo_id="Qdrant/bge-small-en-v1.5-onnx-Q",
            revision=EMBEDDING_REVISION,
            cache_dir=directory,
            local_files_only=offline,
            token=False,
            allow_patterns=[*MODEL_CONFIG, "model_optimized.onnx"],
        )
        ranker_files = snapshot_download(
            repo_id=RERANK_MODEL,
            revision=RERANK_REVISION,
            cache_dir=directory,
            local_files_only=offline,
            token=False,
            allow_patterns=[*MODEL_CONFIG, "onnx/model.onnx"],
        )
        self.encoder = TextEmbedding(
            EMBEDDING_MODEL,
            cache_dir=str(directory),
            threads=2,
            local_files_only=True,
            specific_model_path=encoder_files,
        )
        self.ranker = TextCrossEncoder(
            RERANK_MODEL,
            cache_dir=str(directory),
            threads=2,
            local_files_only=True,
            specific_model_path=ranker_files,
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
        return [
            float(score)
            for score in self.ranker.rerank(
                query[:RERANK_CHARS],
                [text[:RERANK_CHARS] for text in texts],
                batch_size=BATCH_SIZE,
            )
        ]


def vector(values: list[float]) -> str:
    if len(values) != 384 or not all(math.isfinite(value) for value in values) or not any(values):
        raise ValueError("Invalid KB embedding")
    return "[" + ",".join(str(value) for value in values) + "]"
