"""Command line chat with the agent.

    uv run main.py                 chat, the agent remembers the conversation
    uv run main.py "question"      one question
"""

import asyncio
import os
import sys

import truststore
from dotenv import load_dotenv
from langchain_core.messages import ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from openai import AuthenticationError, OpenAIError, RateLimitError

from agent import build_graph, create_mcp_adapter

# Picks one of the free models that support tool calling, so one busy model
# does not stop the agent.
DEFAULT_MODEL = "openrouter/free"
PREVIEW_CHARS = 300


async def ask(graph, question: str) -> None:
    """Run one question and print every step of the ReAct loop."""
    config = {"configurable": {"thread_id": "cli"}}
    inputs = {"messages": [("user", question)]}

    async for step in graph.astream(inputs, config, stream_mode="updates"):
        for output in step.values():
            for message in output["messages"]:
                if isinstance(message, ToolMessage):
                    result = " ".join(message.text.split())
                    print(f"[RESULT] {result[:PREVIEW_CHARS]}")
                    continue
                if model := message.response_metadata.get("model_name"):
                    print(f"[MODEL]  {model}")
                if message.tool_calls:
                    for call in message.tool_calls:
                        print(f"[TOOL]   {call['name']}({call['args']})")
                else:
                    print(f"\n[ANSWER] {message.text}")


async def try_ask(graph, question: str) -> bool:
    """Run one question. Print API errors as one line instead of a traceback."""
    try:
        await ask(graph, question)
        return True
    except AuthenticationError as error:
        print(f"[ERROR] OpenRouter rejected the key. Check OPENROUTER_API_KEY in .env. {error}")
    except RateLimitError as error:
        print(f"[ERROR] Rate limit. Wait, or set another OPENROUTER_MODEL in .env. {error}")
    except OpenAIError as error:
        print(f"[ERROR] {error}")
    return False


async def main() -> None:
    load_dotenv()
    truststore.inject_into_ssl()  # trust the certificates of the operating system

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        sys.exit("OPENROUTER_API_KEY is missing. Copy .env.example to .env and fill it in.")

    llm = ChatOpenAI(
        model=os.environ.get("OPENROUTER_MODEL") or DEFAULT_MODEL,
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
        max_tokens=4000,
        max_retries=5,  # free models are often rate limited
    )

    failed = False
    adapter = create_mcp_adapter()
    async with adapter:  # one MCP session per server for the whole chat
        tools = await adapter.list_tools()
        print(f"Tools: {', '.join(tool.name for tool in tools)}")
        graph = build_graph(llm, tools, InMemorySaver())

        if len(sys.argv) > 1:
            failed = not await try_ask(graph, " ".join(sys.argv[1:]))
        else:
            print("Ask a question. Empty line or 'exit' ends the chat.")
            while True:
                question = input("\n> ").strip()
                if question.lower() in {"", "exit", "quit"}:
                    break
                await try_ask(graph, question)  # the chat stays open on errors

    # Exit after the MCP sessions are closed.
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, EOFError):
        pass
