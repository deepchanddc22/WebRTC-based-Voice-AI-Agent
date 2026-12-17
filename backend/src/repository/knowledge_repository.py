import math

from pinecone.db_data import IndexAsyncio

from src.constant.knowledge import DELETE_BATCH_SIZE, HYBRID_ALPHA
from src.model.knowledge import KnowledgeHit, SourceSummary, TextEmbedding


def make_id(source: str, position: int) -> str:
    return f"{source}#{position}"


def read_source(vector_id: str) -> str:
    return vector_id.rsplit("#", 1)[0]


def compute_cosine(first: list[float], second: list[float]) -> float:
    dot = sum(a * b for a, b in zip(first, second, strict=True))
    length = math.sqrt(sum(a * a for a in first)) * math.sqrt(sum(b * b for b in second))

    return dot / length if length else 0.0


class KnowledgeRepository:
    def __init__(self, index: IndexAsyncio) -> None:
        self.index = index

    async def list_ids(self, prefix: str | None = None) -> list[str]:
        ids: list[str] = []
        async for page in self.index.list(prefix=prefix):
            ids.extend(item.id for item in page.vectors if item.id)

        return ids

    async def delete_ids(self, ids: list[str]) -> None:
        for start in range(0, len(ids), DELETE_BATCH_SIZE):
            await self.index.delete(ids=ids[start : start + DELETE_BATCH_SIZE])

    async def replace_source(
        self, source: str, chunks: list[str], embeddings: list[TextEmbedding]
    ) -> None:
        old_ids = await self.list_ids(f"{source}#")
        vectors = [
            {
                "id": make_id(source, position),
                "values": embedding.dense,
                "sparse_values": {
                    "indices": embedding.sparse_indices,
                    "values": embedding.sparse_values,
                },
                "metadata": {"source": source, "position": position, "content": chunk},
            }
            for position, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True))
        ]
        await self.index.upsert(vectors=vectors, show_progress=False)
        new_ids = {vector["id"] for vector in vectors}
        await self.delete_ids([vector_id for vector_id in old_ids if vector_id not in new_ids])

    async def search(self, embedding: TextEmbedding, limit: int) -> list[KnowledgeHit]:
        response = await self.index.query(
            top_k=limit,
            vector=[value * HYBRID_ALPHA for value in embedding.dense],
            sparse_vector={
                "indices": embedding.sparse_indices,
                "values": [value * (1 - HYBRID_ALPHA) for value in embedding.sparse_values],
            },
            include_values=True,
            include_metadata=True,
        )

        return [
            KnowledgeHit(
                source=str((match.metadata or {}).get("source", "")),
                content=str((match.metadata or {}).get("content", "")),
                similarity=compute_cosine(embedding.dense, match.values),
            )
            for match in response.matches
        ]

    async def list_sources(self) -> list[SourceSummary]:
        counts: dict[str, int] = {}
        for vector_id in await self.list_ids():
            source = read_source(vector_id)
            counts[source] = counts.get(source, 0) + 1

        return [SourceSummary(source=s, chunks=n) for s, n in sorted(counts.items())]

    async def delete_source(self, source: str) -> int:
        ids = await self.list_ids(f"{source}#")
        await self.delete_ids(ids)

        return len(ids)
