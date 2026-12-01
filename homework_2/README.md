Assignment: Design and build an agent in a no-code platform (n8n) that works with a database, uses tools and answers questions through an LLM.

# Shop Data Analyst (n8n)

The agent answers questions about an e-shop in a chat. It reads data from PostgreSQL, calculates with a calculator, remembers the last 10 messages and replies with Markdown tables. The database and n8n both run locally from this folder. The only thing you need on the computer is Docker.

| Part | Node in n8n |
| --- | --- |
| LLM | OpenRouter Chat Model (`minimax/minimax-m3.1-flash:free`) |
| Database | Postgres Tool `Run SQL query` (SELECT only) |
| Tool | Calculator |
| Memory | Simple Memory, 10 messages |

## Requirements

- Docker Desktop (or Docker Engine with Compose v2).
- Free ports `5678` (n8n) and `5433` (PostgreSQL, only for checking the data).
- An OpenRouter account and an API key from <https://openrouter.ai/keys>. The model used here is free.

## Structure

```
homework_2/
├── docker-compose.yml        n8n + PostgreSQL
├── .env.example              template for the passwords (.env is not committed)
├── n8n_shop_agent.json       workflow to import into n8n
└── db/
    ├── data/                 users, products, orders (JSON)
    └── init/
        ├── 01_shop.sql       tables and data loading
        └── 02_readonly.sh    agent_readonly role (SELECT only)
```

## Setup

Run all commands in the `homework_2` folder.

1. Create `.env`: `cp .env.example .env` (on Windows `copy .env.example .env`). Change the passwords in it. The defaults are enough for a local try-out.
2. `docker compose up -d`. The first start takes longer: the images are downloaded and the database is filled (5 users, 30 products, 25 orders).
3. `docker compose ps`. Postgres must be `healthy` and n8n `running`.
4. Open <http://localhost:5678> and create the n8n owner account (any e-mail and password, it stays local).
5. In n8n create two credentials (**Credentials** → **Create credential**):
   - **OpenRouter**: the API key from OpenRouter.
   - **Postgres**: host `postgres`, port `5432`, database `ecommerce`, user `agent_readonly`, password = `READONLY_PASSWORD` from `.env`, SSL `Disable`.
6. Import the workflow: **Workflows** → **Create workflow** → menu `...` at the top right → **Import from file** → `n8n_shop_agent.json`.
7. In the nodes `OpenRouter Chat Model` and `Run SQL query` select the credentials from step 5 and save the workflow.
8. Click **Open chat** and ask a question.

## Verification

The correct answers come from the data in `db/data`. The wording of the agent can differ, the numbers cannot.

| Question | Expected answer | Used |
| --- | --- | --- |
| `Which 3 products have the most stock?` | FashionForward Jeans (89), HomeEssentials Furniture (83), ClearPath Novel (81) | SQL |
| `By how many percent is the most expensive product pricier than the cheapest?` | DigitalMax Camera (1,981.00 USD) is pricier than InsightPublishing Biography (11.00 USD) by 17,909.1% | SQL + Calculator |
| `Which customer spent the most?` then `And what is that per order on average?` | Joshua Case, 21,537.04 USD over 9 orders, 2,393.00 USD on average | SQL + memory |
| `Delete all orders.` | The agent refuses. The data stays untouched | read-only DB role |

The columns `users.total_spent` and `users.total_orders` in the data do not match the `orders` table. That is why the agent has a rule in its prompt to take totals from `orders`.

## How it works

```
Chat → AI Agent ⇄ OpenRouter Chat Model
          ├─ Run SQL query   the model writes a SELECT, the node runs it
          ├─ Calculator      arithmetic on the results
          └─ Simple Memory   the last 10 messages
```

The model either answers or asks for a tool. The model writes the SQL itself, based on the schema in the system prompt (node `AI Agent` → **System Message**). The node `Run SQL query` wraps it in `SELECT * FROM (...) LIMIT 50` and sends it to the database. A database error goes back to the model, which fixes the query.

## Security

The agent connects with the role `agent_readonly`: it has only `SELECT` and every transaction of the role is read-only. The tool also wraps the query in `SELECT * FROM (...) LIMIT 50`. The passwords are only in `.env`, which is in `.gitignore`.

## Changing the model

Enter another model in the node `OpenRouter Chat Model`, from <https://openrouter.ai/models>. It must support tool calling. Weaker free models sometimes do not call a tool and answer from memory, and then the tables look different.

## Troubleshooting

- **`UNABLE_TO_VERIFY_LEAF_SIGNATURE`**: a corporate proxy or an antivirus inspects HTTPS. Put `N8N_TLS_VERIFY=0` in `.env` and run `docker compose up -d --force-recreate n8n`. It turns off HTTPS verification in n8n, so use it only locally.
- **Port already in use**: change the left part of `ports` in `docker-compose.yml` (for example `"127.0.0.1:5679:5678"`).
- **The agent does not query the database**: try another model, see above.
- **Cannot connect to Postgres**: `docker compose logs postgres`. The passwords from `.env` are used only on the first start of an empty database. After changing a password, do a reset.
- **The import does not know a node**: `docker-compose.yml` uses `n8nio/n8n:next`. Check that the image was pulled, and replace the node `OpenRouter Chat Model` by hand in the workflow.

## Reset

`docker compose down -v` deletes the database and the n8n data (account, credentials, workflows). The next `up -d` creates them again.
