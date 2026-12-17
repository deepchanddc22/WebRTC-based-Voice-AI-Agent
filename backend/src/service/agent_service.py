from collections.abc import AsyncIterator

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
)
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph

from src.model.chat_message import ChatMessage
from src.repository.chat_memory_repository import ChatMemoryRepository


class AgentService:
    def __init__(
        self, model: BaseChatModel, system_prompt: str, memory: ChatMemoryRepository
    ) -> None:
        self.model = model
        self.system_prompt = system_prompt
        self.memory = memory
        self.graph = self.build_graph()

    def build_graph(self) -> CompiledStateGraph:  # type: ignore[type-arg]
        builder = StateGraph(MessagesState)
        builder.add_node("respond", self.respond)
        builder.add_edge(START, "respond")
        builder.add_edge("respond", END)

        return builder.compile()

    async def respond(self, state: MessagesState) -> dict[str, list[object]]:
        messages = [SystemMessage(self.system_prompt), *state["messages"]]
        reply = await self.model.ainvoke(messages)

        return {"messages": [reply]}

    def to_langchain(self, message: ChatMessage) -> BaseMessage:
        return HumanMessage(message.text) if message.role == "user" else AIMessage(message.text)

    async def stream_reply(self, session_id: str, text: str) -> AsyncIterator[str]:
        history = await self.memory.load(session_id)
        await self.memory.add(session_id, "user", text)
        messages = [*map(self.to_langchain, history), HumanMessage(text)]
        async for chunk, _ in self.graph.astream({"messages": messages}, stream_mode="messages"):
            if (
                isinstance(chunk, AIMessageChunk)
                and isinstance(chunk.content, str)
                and chunk.content
            ):
                yield chunk.content

    async def remember_reply(self, session_id: str, spoken_text: str) -> None:
        if spoken_text:
            await self.memory.add(session_id, "assistant", spoken_text)
