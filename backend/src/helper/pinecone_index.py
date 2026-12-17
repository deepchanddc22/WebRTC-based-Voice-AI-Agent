from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from pinecone import PineconeAsyncio, ServerlessSpec
from pinecone.db_data import IndexAsyncio

from src.constant.knowledge import DENSE_DIMENSIONS, PINECONE_CLOUD, PINECONE_REGION


async def find_host(pinecone: PineconeAsyncio, name: str) -> str:
    if not await pinecone.has_index(name):
        spec = ServerlessSpec(cloud=PINECONE_CLOUD, region=PINECONE_REGION)
        await pinecone.create_index(
            name, spec=spec, dimension=DENSE_DIMENSIONS, metric="dotproduct"
        )
    description = await pinecone.describe_index(name)
    if description.host is None:
        raise RuntimeError(f"Pinecone index {name} has no host")

    return description.host


@asynccontextmanager
async def open_index(api_key: str, name: str, host: str) -> AsyncIterator[IndexAsyncio]:
    async with PineconeAsyncio(api_key=api_key) as pinecone:
        index_host = host or await find_host(pinecone, name)
        async with pinecone.IndexAsyncio(host=index_host) as index:
            yield index
