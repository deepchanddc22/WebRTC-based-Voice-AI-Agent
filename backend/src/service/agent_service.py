from collections.abc import AsyncIterator

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessageChunk, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph


class AgentService:
    def __init__(self, model: BaseChatModel, system_prompt: str) -> None:
        self.model = model
        self.system_prompt = system_prompt
        self.checkpointer = MemorySaver()
        self.graph = self.build_graph()

    def build_graph(self) -> CompiledStateGraph:  # type: ignore[type-arg]
        builder = StateGraph(MessagesState)
        builder.add_node("respond", self.respond)
        builder.add_edge(START, "respond")
        builder.add_edge("respond", END)

        return builder.compile(checkpointer=self.checkpointer)

    async def respond(self, state: MessagesState) -> dict[str, list[object]]:
        messages = [SystemMessage(self.system_prompt), *state["messages"]]
        reply = await self.model.ainvoke(messages)

        return {"messages": [reply]}

    async def reply(self, session_id: str, text: str) -> str:
        config: RunnableConfig = {"configurable": {"thread_id": session_id}}
        result = await self.graph.ainvoke({"messages": [HumanMessage(text)]}, config)

        return str(result["messages"][-1].content)

    async def stream_reply(self, session_id: str, text: str) -> AsyncIterator[str]:
        config: RunnableConfig = {"configurable": {"thread_id": session_id}}
        stream = self.graph.astream(
            {"messages": [HumanMessage(text)]}, config, stream_mode="messages"
        )
        async for chunk, _ in stream:
            if (
                isinstance(chunk, AIMessageChunk)
                and isinstance(chunk.content, str)
                and chunk.content
            ):
                yield chunk.content
