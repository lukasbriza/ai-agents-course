"""MCP server: search and read Wikipedia. No API key. agent.py starts it over stdio."""

import re

import httpx
import truststore
from fastmcp import FastMCP

# Use the certificate store of the operating system. This keeps HTTPS working
# behind an antivirus or a corporate proxy, with verification still on.
truststore.inject_into_ssl()

# Wikimedia asks API clients to identify themselves.
USER_AGENT = "ai-agents-course-homework/1.0 (https://github.com/lukasbriza/ai-agents-course)"
MAX_CHARS = 6_000

mcp = FastMCP("wikipedia")


async def _api(language: str, **params) -> dict:
    # The language becomes part of the host name, so accept only a language code.
    if not re.fullmatch(r"[a-z]{2,3}", language):
        raise ValueError("language must be a code such as 'en' or 'cs'")
    async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=15) as client:
        response = await client.get(
            f"https://{language}.wikipedia.org/w/api.php",
            params={"action": "query", "format": "json", "formatversion": "2", **params},
        )
        response.raise_for_status()
        return response.json()


@mcp.tool
async def search(query: str, language: str = "en") -> list[dict]:
    """Find Wikipedia articles. Returns titles and short snippets.

    Use a returned title with the get_article tool.
    """
    data = await _api(language, list="search", srsearch=query, srlimit=5)
    return [
        {"title": hit["title"], "snippet": re.sub(r"<[^>]+>", "", hit["snippet"])}
        for hit in data["query"]["search"]
    ]


@mcp.tool
async def get_article(title: str, language: str = "en") -> str:
    """Read the beginning of a Wikipedia article as plain text."""
    data = await _api(language, prop="extracts", explaintext=1, redirects=1, titles=title)
    page = data["query"]["pages"][0]
    if not page.get("extract"):
        raise ValueError(f"No article '{title}'. Find the exact title with search.")
    return f"{page['title']}\n\n{page['extract'][:MAX_CHARS]}"


if __name__ == "__main__":
    mcp.run(show_banner=False)
