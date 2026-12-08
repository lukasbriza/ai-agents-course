"""MCP server: read-only SQL over the e-shop database in PostgreSQL.

The database runs in Docker (docker-compose.yml). agent.py starts this file
over stdio.
"""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from fastmcp import FastMCP
from psycopg.rows import dict_row

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

MAX_ROWS = 50
QUERY_TIMEOUT_MS = 2_000

# What the column names do not say.
NOTES = [
    "Prices and amounts are in USD.",
    "Country columns hold ISO 3166-1 alpha-2 codes.",
    "users.total_orders and users.total_spent do not match the orders table. "
    "Always compute totals from orders.",
]

mcp = FastMCP("shop")


def _connect() -> psycopg.Connection:
    try:
        connection = psycopg.connect(
            host="127.0.0.1",
            port=os.environ.get("POSTGRES_PORT") or 5434,
            dbname="ecommerce",
            user="agent_readonly",  # this role has SELECT only
            password=os.environ.get("READONLY_PASSWORD"),
            connect_timeout=5,
            options=f"-c statement_timeout={QUERY_TIMEOUT_MS}",
            row_factory=dict_row,
        )
    except psycopg.OperationalError as error:
        raise RuntimeError(
            f"Cannot connect to the database. Is `docker compose up -d` running? {error}"
        ) from error
    connection.read_only = True
    return connection


# The tools are sync on purpose: FastMCP runs them in a thread, and async
# psycopg does not work with the default event loop on Windows.
@mcp.tool
def get_schema() -> dict:
    """List the tables and columns of the e-shop database. Call it before the first query."""
    with _connect() as connection:
        columns = connection.execute(
            "SELECT table_name, column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = 'public' ORDER BY table_name, ordinal_position"
        ).fetchall()

    tables: dict[str, list[str]] = {}
    for column in columns:
        tables.setdefault(column["table_name"], []).append(
            f"{column['column_name']} {column['data_type']}"
        )
    return {"tables": tables, "notes": NOTES}


@mcp.tool(
    description=f"Run one read-only PostgreSQL SELECT against the e-shop database. "
    f"Returns at most {MAX_ROWS} rows."
)
def query(sql: str) -> dict:
    # A server-side (named) cursor accepts only a single SELECT and sends only
    # the rows that are fetched.
    with _connect() as connection, connection.cursor(name="agent") as cursor:
        cursor.execute(sql)
        rows = cursor.fetchmany(MAX_ROWS + 1)
    return {"rows": rows[:MAX_ROWS], "truncated": len(rows) > MAX_ROWS}


if __name__ == "__main__":
    mcp.run(show_banner=False)
