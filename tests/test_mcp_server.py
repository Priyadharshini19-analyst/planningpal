"""Tests for the MCP server: an in-memory MCP client calls the tools like an AI assistant would."""
import asyncio
import json
import sqlite3

import mcp

import mcp_server


def call(tool, args, con, monkeypatch, tmp_path):
    # The server runs tools in a worker thread, so give it a copy of the fake database as a file.
    db_file = tmp_path / "test.sqlite3"
    file_con = sqlite3.connect(db_file)
    con.backup(file_con)
    file_con.close()
    monkeypatch.setattr(mcp_server, "DB_FILE", str(db_file))

    async def run():
        async with mcp.Client(mcp_server.server) as client:
            return await client.call_tool(tool, args)
    return asyncio.run(run())


def test_server_offers_three_read_only_tools():
    async def names():
        async with mcp.Client(mcp_server.server) as client:
            return sorted(t.name for t in (await client.list_tools()).tools)
    assert asyncio.run(names()) == ["list_councils", "planning_stats", "search_applications"]


def test_stats_tool_gives_exact_counts(con, monkeypatch, tmp_path):
    result = call("planning_stats", {"group_by": "authority"}, con, monkeypatch, tmp_path)
    county = {r["key"]: r for r in result.structured_content["result"]}["Galway County Council"]
    assert (county["granted"], county["refused"], county["pending"]) == (1, 2, 1)


def test_search_tool_never_returns_personal_data(con, monkeypatch, tmp_path):
    result = call("search_applications", {"text": "apartments"}, con, monkeypatch, tmp_path)
    data = json.loads(result.content[0].text)          # read the JSON, don't compare spacing
    assert data["total_matches"] == 3
    assert all("address" not in app for app in data["applications"])
