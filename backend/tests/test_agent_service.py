import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from src.service.agent_service import AgentService


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_reply_returns_model_text() -> None:
    model = GenericFakeChatModel(messages=iter([AIMessage("Sure, I can help with that.")]))
    agent = AgentService(model, "Be brief.")

    assert await agent.reply("s1", "Hello") == "Sure, I can help with that."


@pytest.mark.anyio
async def test_system_prompt_is_sent_before_the_user_message() -> None:
    seen: list[list[str]] = []

    class RecordingModel(GenericFakeChatModel):
        async def _agenerate(self, messages, *args, **kwargs):  # type: ignore[no-untyped-def]
            seen.append([f"{m.type}:{m.content}" for m in messages])
            return await super()._agenerate(messages, *args, **kwargs)

    agent = AgentService(RecordingModel(messages=iter([AIMessage("Hi")])), "Be brief.")
    await agent.reply("s1", "Hello")

    assert seen == [["system:Be brief.", "human:Hello"]]


@pytest.mark.anyio
async def test_history_is_kept_per_session() -> None:
    seen: list[list[str]] = []

    class RecordingModel(GenericFakeChatModel):
        async def _agenerate(self, messages, *args, **kwargs):  # type: ignore[no-untyped-def]
            seen.append([m.type for m in messages])
            return await super()._agenerate(messages, *args, **kwargs)

    replies = iter([AIMessage("One"), AIMessage("Two"), AIMessage("Three")])
    agent = AgentService(RecordingModel(messages=replies), "Be brief.")

    await agent.reply("a", "first")
    await agent.reply("a", "second")
    await agent.reply("b", "other")

    assert seen == [["system", "human"], ["system", "human", "ai", "human"], ["system", "human"]]


@pytest.mark.anyio
async def test_stream_reply_yields_tokens_and_keeps_history() -> None:
    model = GenericFakeChatModel(messages=iter([AIMessage("It is sunny today."), AIMessage("Yes")]))
    agent = AgentService(model, "Be brief.")

    tokens = [token async for token in agent.stream_reply("s1", "Weather?")]

    assert len(tokens) > 1
    assert "".join(tokens) == "It is sunny today."
    state = await agent.graph.aget_state({"configurable": {"thread_id": "s1"}})
    assert [m.content for m in state.values["messages"]] == ["Weather?", "It is sunny today."]
