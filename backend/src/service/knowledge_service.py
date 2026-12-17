from src.constant.knowledge import CHUNK_MAX_CHARS, SIMILARITY_MARGIN
from src.helper.embedder import Embedder
from src.model.knowledge import IngestResponse, KnowledgeHit, SourceSummary
from src.repository.knowledge_repository import KnowledgeRepository
from src.utils.text_chunker import split_text


class KnowledgeService:
    def __init__(
        self, repository: KnowledgeRepository, embedder: Embedder, top_k: int, min_similarity: float
    ) -> None:
        self.repository = repository
        self.embedder = embedder
        self.top_k = top_k
        self.min_similarity = min_similarity

    async def ingest(self, source: str, text: str) -> IngestResponse:
        chunks = split_text(text, CHUNK_MAX_CHARS)
        embeddings = await self.embedder.embed_passages(chunks)
        await self.repository.replace_source(source, chunks, embeddings)

        return IngestResponse(source=source, chunks=len(chunks))

    async def search(self, query: str) -> list[KnowledgeHit]:
        embedding = await self.embedder.embed_query(query)
        hits = await self.repository.search(embedding, self.top_k)
        if not hits:
            return []
        floor = max(self.min_similarity, max(hit.similarity for hit in hits) - SIMILARITY_MARGIN)

        return [hit for hit in hits if hit.similarity >= floor]

    async def list_sources(self) -> list[SourceSummary]:
        return await self.repository.list_sources()

    async def delete_source(self, source: str) -> int:
        return await self.repository.delete_source(source)
