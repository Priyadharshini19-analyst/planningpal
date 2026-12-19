"""PlanningPal MCP server: lets AI assistants (Claude Desktop, VS Code Copilot, ...) query Irish planning data.

The assistant is the AI here. This server only gives it safe, read-only tools over our SQLite database,
so the assistant gets exact counts instead of guessing.
Run it with:  python mcp_server.py   (it talks over stdin/stdout, the assistant starts it for you)
"""
import os

from mcp.server.mcpserver import MCPServer

import db

DB_FILE = os.environ.get("PLANNINGPAL_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "planning.sqlite3"))

server = MCPServer(
    name="planningpal",
    instructions=(
        "Tools over Irish planning applications (open data, CC BY 4.0). "
        "Call list_councils first to get exact council names. Use planning_stats for any counts or "
        "grant rates, never count search results yourself. Cite applications as [Council AppNumber]."
    ),
)


def _con():
    return db.connect(DB_FILE)


@server.tool()
def list_councils() -> list[str]:
    """List the councils whose planning applications are loaded. Use these exact names in other tools."""
    return db.authorities(_con())


@server.tool()
def search_applications(
    text: str | None = None,
    council: str | None = None,
    decision: str | None = None,
    received_from: str | None = None,
    received_to: str | None = None,
    limit: int = 10,
) -> dict:
    """Search planning applications by keywords in the description.

    text: keywords, e.g. "apartments" or "solar farm" (word forms are matched: apartment = apartments).
    council: exact name from list_councils. decision: granted, refused, pending, withdrawn, invalid or other.
    received_from / received_to: dates as YYYY-MM-DD. limit: how many examples to return (max 50).
    Returns the total number of matches and up to `limit` example applications.
    """
    total, rows = db.search(_con(), text, council, decision, min(limit, 50), received_from, received_to)
    keep = ("authority", "app_number", "description", "decision", "received", "decision_date", "units", "link")
    return {"total_matches": total, "applications": [{k: r[k] for k in keep} for r in rows]}


@server.tool()
def planning_stats(
    group_by: str = "authority",
    text: str | None = None,
    council: str | None = None,
    received_from: str | None = None,
    received_to: str | None = None,
) -> list[dict]:
    """Count applications and grant rates, grouped by "authority", "year" or "decision".

    grant_rate = granted / (granted + refused); pending applications are not counted as refusals.
    Same filters as search_applications. Use this for every number you report.
    """
    return db.stats(_con(), group_by, text, council, None, received_from, received_to)


if __name__ == "__main__":
    server.run()   # stdio: the AI assistant starts this script and talks to it through stdin/stdout
