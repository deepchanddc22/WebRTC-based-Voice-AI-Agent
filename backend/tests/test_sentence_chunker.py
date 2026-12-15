from collections.abc import AsyncIterator

import pytest

from src.utils.sentence_chunker import SentenceChunker, chunk_sentences


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def run(tokens: list[str]) -> list[str]:
    chunker = SentenceChunker()
    chunks = [chunk for token in tokens for chunk in chunker.push(token)]

    return chunks + chunker.flush()


def test_splits_sentences_when_the_space_after_the_period_arrives():
    tokens = ["It is", " sunny", " today", ".", " Do you", " want", " a", " forecast", "?"]

    assert run(tokens) == ["It is sunny today.", "Do you want a forecast?"]


def test_a_sentence_is_not_released_before_the_following_space():
    chunker = SentenceChunker()

    assert chunker.push("It is sunny today.") == []
    assert chunker.push(" Next") == ["It is sunny today."]


def test_short_sentences_are_merged_with_the_next_one():
    assert run(["Hi. ", "How can I help you today?"]) == ["Hi. How can I help you today?"]


def test_abbreviations_and_decimals_do_not_split():
    tokens = ["Dr. Rao said the price is 3.5 dollars today. ", "Thanks!"]

    assert run(tokens) == ["Dr. Rao said the price is 3.5 dollars today.", "Thanks!"]


def test_several_sentences_in_one_token():
    assert run(["First sentence here. Second sentence here. Third"]) == [
        "First sentence here.",
        "Second sentence here.",
        "Third",
    ]


def test_flush_returns_remaining_text_once_and_ignores_blank():
    chunker = SentenceChunker()
    chunker.push("   ")

    assert chunker.flush() == []
    chunker.push("trailing words")

    assert chunker.flush() == ["trailing words"]
    assert chunker.flush() == []


@pytest.mark.anyio
async def test_chunk_sentences_over_an_async_stream():
    async def tokens() -> AsyncIterator[str]:
        for token in ["Hello", " there", " friend", ".", " How", " are", " you", "?"]:
            yield token

    assert [chunk async for chunk in chunk_sentences(tokens())] == [
        "Hello there friend.",
        "How are you?",
    ]
