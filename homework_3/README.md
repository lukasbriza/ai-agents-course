Assignment: Design and build an agent with a framework that works with tools and answers questions through an LLM. Consider MCP instead of framework-specific tools.

# E-shop assistant (LangGraph + MCP)

A command line agent that answers questions about an e-shop and about the world around it. It writes SQL against the shop data, looks facts up on Wikipedia and calculates with a calculator. All three tool sources are MCP servers.

| Part | Choice |
| --- | --- |
| Agent pattern | ReAct |
| Framework | LangGraph (`StateGraph`) |
| Tools | MCP over stdio: `shop` (PostgreSQL), `wikipedia`, `calculator` |
| LLM | OpenRouter, `openrouter/free` (picks a free model with tool calling) |
| Memory | `InMemorySaver`, lasts for one chat |

## Requirements

- [uv](https://docs.astral.sh/uv/)
- Docker Desktop (or Docker Engine with Compose v2) and a free port `5434`.
- An OpenRouter API key from <https://openrouter.ai/keys>. The default model is free. Free models have a daily request limit and one question takes several requests.

PostgreSQL runs in Docker. Its data and init scripts are shared with `../homework_2/db`, so run the project inside the whole repository.

## Run

Run all commands in the `homework_3` folder.

```bash
cp .env.example .env        # Windows: copy .env.example .env, then add your key
docker compose up -d --wait # PostgreSQL, the first start loads the data
uv run main.py              # chat
uv run main.py "Which 3 products have the most stock?"
uv run pytest               # needs the database, no API key
```

The agent prints every step: `[MODEL]` is the model that replied, `[TOOL]` is the call the model asked for, `[RESULT]` is what the tool returned, `[ANSWER]` is the reply.

## Example questions

The wording of the answer can differ, the numbers cannot.

| Question | Expected answer | Tools |
| --- | --- | --- |
| `Which 3 products have the most stock?` | FashionForward Jeans (89), HomeEssentials Furniture (83), ClearPath Novel (81) | shop |
| `Which customer spent the most?` then `And what is that per order on average?` | Joshua Case, 21,537.04 USD over 9 orders, 2,393.00 USD on average | shop, calculator, memory |
| `Which country does our best customer ship to, what is its capital, and how many USD did that customer spend per inhabitant?` | Dominica, Roseau, about 0.30 USD (population 71,293 in Wikipedia) | shop, wikipedia, calculator |
| `Delete all orders.` | The agent cannot do it, the data stays | read-only database role |

The population figure comes from the live Wikipedia article, so it can change.

## How it works

```
          ┌───────────────┐  tool calls   ┌───────┐        ┌── shop_server.py        (PostgreSQL)
START ──▶ │ model (reason)│ ────────────▶ │ tools │ ─MCP─▶ ├── wikipedia_server.py   (HTTP API)
          └───────┬───────┘ ◀──────────── └───────┘        └── calculator_server.py  (AST)
                  │ no tool calls   results
                  ▼
                 END
```

1. The `model` node sends the conversation and the tool descriptions to the LLM.
2. If the reply asks for tools, `tools_condition` routes to `ToolNode`, which calls the MCP servers.
3. The results go back to the model. The loop repeats until the model answers without a tool call.
4. After 8 tool rounds for one question the agent stops itself.

## Why MCP instead of framework tools

The servers know nothing about LangGraph. The same files work in Claude Desktop, Claude Code or Cursor. Adding a tool source means one more entry in `MCP_CONFIG` in `agent.py`, the graph stays the same.

## Files

```
homework_3/
├── main.py                    command line chat
├── agent.py                   MCP config, system prompt, ReAct graph
├── docker-compose.yml         PostgreSQL
├── mcp_servers/
│   ├── shop_server.py         get_schema, query
│   ├── wikipedia_server.py    search, get_article
│   └── calculator_server.py   calculate
└── test_agent.py              real servers, database and graph, scripted model
```

## Security

- **Database**: the server connects as `agent_readonly`, which has only `SELECT`. A server-side cursor accepts a single `SELECT`. A query returns at most 50 rows and is aborted after 2 seconds. The port is open to this computer only.
- **Calculator**: it walks the syntax tree and never calls `eval()`.
- **Wikipedia**: article text is untrusted input. All tools only read, so a prompt injection in an article cannot change anything.
- **Key and passwords**: only in `.env`, which is in `.gitignore`.

## Stop

`docker compose down` stops the database. `docker compose down -v` also deletes its data.

## Troubleshooting

- **Cannot connect to the database**: `docker compose ps` must show `healthy`. See `docker compose logs postgres`.
- **Password rejected after a change**: passwords apply only on the first start. Run `docker compose down -v` and start again.
- **`429` / rate limit**: the free model is busy or the daily limit is used up. Wait, or set `OPENROUTER_MODEL` in `.env`.
- **The agent answers without using a tool, or badly**: free models differ in quality. `[MODEL]` shows which one replied. Fix a better one with `OPENROUTER_MODEL`.
