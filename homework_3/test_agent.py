"""Real MCP servers, database and graph, a scripted model instead of the LLM.

    docker compose up -d --wait
    uv run pytest
"""

import asyncio

from langchain_core.messages import AIMessage, ToolMessage

from agent import MAX_TOOL_ROUNDS, build_graph, create_mcp_adapter

TOP_CUSTOMER_SQL = """
SELECT u.first_name, u.last_name, u.country,
       COUNT(*) AS orders, ROUND(SUM(o.total_amount), 2) AS spent
FROM orders o JOIN users u ON u.id = o.user_id
GROUP BY u.id ORDER BY spent DESC LIMIT 1
"""


class ScriptedModel:
    """Returns prepared replies in order, in place of a real chat model."""

    def __init__(self, replies):
        self.replies = iter(replies)

    def bind_tools(self, tools):
        return self

    async def ainvoke(self, messages):
        return next(self.replies)


def tool_call(name: str, args: dict, call_id: str) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": call_id}])


def run_agent(replies) -> list:
    """Run the graph once and return the messages of the final state."""

    async def run():
        adapter = create_mcp_adapter()
        async with adapter:
            graph = build_graph(ScriptedModel(replies), await adapter.list_tools())
            state = await graph.ainvoke({"messages": [("user", "question")]})
            return state["messages"]

    return asyncio.run(run())


def results_of(replies) -> list[ToolMessage]:
    return [m for m in run_agent(replies) if isinstance(m, ToolMessage)]


def test_agent_gets_tools_from_all_servers():
    async def names():
        return {tool.name for tool in await create_mcp_adapter().list_tools()}

    assert asyncio.run(names()) == {
        "shop_get_schema",
        "shop_query",
        "wikipedia_search",
        "wikipedia_get_article",
        "calculator_calculate",
    }


def test_loop_runs_tools_and_ends_with_the_answer():
    messages = run_agent([
        tool_call("shop_get_schema", {}, "1"),
        tool_call("shop_query", {"sql": TOP_CUSTOMER_SQL}, "2"),
        tool_call("calculator_calculate", {"expression": "21537.04 / 9"}, "3"),
        AIMessage("done"),
    ])
    schema, sql, math = [m for m in messages if isinstance(m, ToolMessage)]

    assert "order_items" in schema.text
    for expected in ("Joshua", "Case", "DM", "21537.04"):
        assert expected in sql.text
    assert math.text.startswith("2393.0")
    assert messages[-1].text == "done"


def test_database_rejects_writes_and_calculator_rejects_code():
    results = results_of([
        tool_call("shop_query", {"sql": "DELETE FROM orders"}, "1"),
        tool_call("shop_query", {"sql": "SELECT 1; DELETE FROM orders"}, "2"),
        tool_call("calculator_calculate", {"expression": "__import__('os')"}, "3"),
        tool_call("shop_query", {"sql": "SELECT COUNT(*) AS n FROM orders"}, "4"),
        AIMessage("done"),
    ])

    # The errors go back to the model instead of crashing the run.
    assert [r.status for r in results] == ["error", "error", "error", "success"]
    assert "25" in results[-1].text


def test_loop_stops_at_the_tool_round_limit():
    endless = [
        tool_call("calculator_calculate", {"expression": "1 + 1"}, str(i))
        for i in range(MAX_TOOL_ROUNDS + 1)
    ]
    messages = run_agent(endless)

    assert len([m for m in messages if isinstance(m, ToolMessage)]) == MAX_TOOL_ROUNDS
    assert "stopped" in messages[-1].text
