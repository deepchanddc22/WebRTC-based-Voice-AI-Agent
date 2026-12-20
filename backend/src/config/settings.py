from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    deepgram_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "openai/gpt-oss-120b"
    redis_url: str
    database_url: str
    pinecone_api_key: SecretStr
    pinecone_index_name: str = "voicebot-knowledge"
    pinecone_index_host: str = ""
    rag_top_k: int = 3
    rag_min_similarity: float = 0.55
    memory_ttl_minutes: int = 1440
    max_context_messages: int = 40
    cloudflare_turn_key_id: str = ""
    cloudflare_turn_api_token: SecretStr = SecretStr("")
    turn_credential_ttl_seconds: int = 86400
    eot_threshold: float = 0.6
    eot_timeout_ms: int = 5000
    interrupt_min_words: int = 3
    cors_allowed_origins: list[str] = ["http://localhost:3000"]
    port: int = 8000


@lru_cache
def get_settings() -> Settings:
    return Settings()


SettingsDep = Annotated[Settings, Depends(get_settings)]
