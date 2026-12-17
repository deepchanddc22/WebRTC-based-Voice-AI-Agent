from collections.abc import AsyncIterator

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
)
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import StructuredTool
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from src.constant.agent_prompt import KNOWLEDGE_TOOL_DESCRIPTION, NO_KNOWLEDGE_FOUND
from src.model.chat_message import ChatMessage
from src.repository.chat_memory_repository import ChatMemoryRepository
from src.service.knowledge_service import KnowledgeService

GRAPH_CONFIG: RunnableConfig = {"recursion_limit": 8}


class AgentService:
    def __init__(
        self,
        model: BaseChatModel,
        system_prompt: str,
        memory: ChatMemoryRepository,
        knowledge: KnowledgeService,
    ) -> None:
        self.system_prompt = system_prompt
        self.memory = memory
        self.knowledge = knowledge
        self.search_tool = StructuredTool.from_function(
            coroutine=self.search_knowledge_base,
            name="search_knowledge_base",
            description=KNOWLEDGE_TOOL_DESCRIPTION,
        )
        self.model = model.bind_tools([self.search_tool])
        self.graph = self.build_graph()

    def build_graph(self) -> CompiledStateGraph:  # type: ignore[type-arg]
        builder = StateGraph(MessagesState)
        builder.add_node("respond", self.respond)
        builder.add_node("tools", ToolNode([self.search_tool]))
        builder.add_edge(START, "respond")
        builder.add_conditional_edges("respond", tools_condition)
        builder.add_edge("tools", "respond")

        return builder.compile()

    async def respond(self, state: MessagesState) -> dict[str, list[object]]:
        messages = [SystemMessage(self.system_prompt), *state["messages"]]
        reply = await self.model.ainvoke(messages)

        return {"messages": [reply]}

    async def search_knowledge_base(self, query: str) -> str:
        hits = await self.knowledge.search(query)
        if not hits:
            return NO_KNOWLEDGE_FOUND

        return "\n\n".join(hit.content for hit in hits)

    def to_langchain(self, message: ChatMessage) -> BaseMessage:
        return HumanMessage(message.text) if message.role == "user" else AIMessage(message.text)

    async def stream_reply(self, session_id: str, text: str) -> AsyncIterator[str]:
        history = await self.memory.load(session_id)
        await self.memory.add(session_id, "user", text)
        messages = [*map(self.to_langchain, history), HumanMessage(text)]
        stream = self.graph.astream({"messages": messages}, GRAPH_CONFIG, stream_mode="messages")
        async for chunk, _ in stream:
            if (
                isinstance(chunk, AIMessageChunk)
                and isinstance(chunk.content, str)
                and chunk.content
            ):
                yield chunk.content

    async def remember_reply(self, session_id: str, spoken_text: str) -> None:
        if spoken_text:
            await self.memory.add(session_id, "assistant", spoken_text)
