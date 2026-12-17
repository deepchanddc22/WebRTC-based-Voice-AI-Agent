import asyncio
import math

import numpy as np
from fastembed import SparseTextEmbedding
from fastembed import TextEmbedding as DenseTextEmbedding
from fastembed.sparse.sparse_embedding_base import SparseEmbedding

from src.constant.knowledge import DENSE_MODEL, SPARSE_MODEL
from src.model.knowledge import TextEmbedding


class Embedder:
    def __init__(self, dense: DenseTextEmbedding, sparse: SparseTextEmbedding) -> None:
        self.dense = dense
        self.sparse = sparse

    @classmethod
    async def load(cls) -> "Embedder":
        dense = await asyncio.to_thread(DenseTextEmbedding, DENSE_MODEL)
        sparse = await asyncio.to_thread(SparseTextEmbedding, SPARSE_MODEL)

        return cls(dense, sparse)

    async def embed_passages(self, texts: list[str]) -> list[TextEmbedding]:
        return await asyncio.to_thread(self.embed_passages_now, texts)

    async def embed_query(self, text: str) -> TextEmbedding:
        return await asyncio.to_thread(self.embed_query_now, text)

    def embed_passages_now(self, texts: list[str]) -> list[TextEmbedding]:
        dense = list(self.dense.passage_embed(texts))
        sparse = list(self.sparse.passage_embed(texts))

        return [self.combine(d, s) for d, s in zip(dense, sparse, strict=True)]

    def embed_query_now(self, text: str) -> TextEmbedding:
        dense = next(iter(self.dense.query_embed([text])))
        sparse = next(iter(self.sparse.query_embed(text)))

        return self.combine(dense, sparse)

    def combine(self, dense: np.ndarray, sparse: SparseEmbedding) -> TextEmbedding:
        values = [float(v) for v in sparse.values]
        length = math.sqrt(sum(v * v for v in values)) or 1.0

        return TextEmbedding(
            dense=[float(v) for v in dense],
            sparse_indices=[int(i) for i in sparse.indices],
            sparse_values=[v / length for v in values],
        )
