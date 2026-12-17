import re
from collections.abc import AsyncIterator

SENTENCE_END = re.compile(r"[.!?]+[\"')\]]*\s")
ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "prof", "st", "vs", "sr", "jr"}
MIN_CHUNK_CHARS = 12


class SentenceChunker:
    def __init__(self, min_chars: int = MIN_CHUNK_CHARS) -> None:
        self.min_chars = min_chars
        self.buffer = ""

    def push(self, token: str) -> list[str]:
        self.buffer += token
        chunks: list[str] = []
        search_from = 0
        while match := SENTENCE_END.search(self.buffer, search_from):
            candidate = self.buffer[: match.end()].strip()
            if self.is_complete(candidate):
                chunks.append(candidate)
                self.buffer = self.buffer[match.end() :]
                search_from = 0
            else:
                search_from = match.end()

        return chunks

    def flush(self) -> list[str]:
        rest = self.buffer.strip()
        self.buffer = ""

        return [rest] if rest else []

    def is_complete(self, candidate: str) -> bool:
        if len(candidate) < self.min_chars:
            return False
        last_word = re.findall(r"[A-Za-z]+", candidate)[-1:] or [""]

        return not (candidate.endswith(".") and last_word[0].lower() in ABBREVIATIONS)


async def chunk_sentences(tokens: AsyncIterator[str]) -> AsyncIterator[str]:
    chunker = SentenceChunker()
    async for token in tokens:
        for chunk in chunker.push(token):
            yield chunk
    for chunk in chunker.flush():
        yield chunk
