from langchain_core.language_models.chat_models import BaseChatModel
from langchain_groq import ChatGroq
from pydantic import SecretStr


def create_chat_model(api_key: SecretStr, model: str) -> BaseChatModel:
    return ChatGroq(
        model_name=model, api_key=api_key, temperature=0.4, reasoning_effort="low", max_retries=1
    )
