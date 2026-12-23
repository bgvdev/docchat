"""Extra agent tools that come from an MCP server, found at runtime.

DocChat's own tools are written by hand in tools.py. These are different:
we ask an MCP server "what tools do you have?" and pass them to the LLM as they are.
Add a tool to the server, and the agent can use it, with no change here.
"""

import json
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import Client, StdioServerParameters

from app import config

# The server to connect to: our Step 1 server, backend/mcp_hello.py
SERVER = StdioServerParameters(
    command=sys.executable,
    args=[str(Path(__file__).resolve().parents[2] / "mcp_hello.py")],
)

# MCP tool names get this prefix, so they can't clash with DocChat's own tool names
# (two servers could both have a "search" tool). The prefix also tells us where to route a call.
PREFIX = "mcp_"


@asynccontextmanager
async def connect() -> AsyncIterator[Client | None]:
    """Start the MCP server and keep the connection open while the agent works.

    Yields None when AGENT_MCP_ENABLED is off, so the agent simply has no extra tools.
    """
    if not config.AGENT_MCP_ENABLED:
        yield None
        return

    async with Client(SERVER) as client:
        yield client


async def tool_definitions(client: Client | None) -> list[dict]:
    """The server's tools, converted to the format the LLM API expects."""
    if client is None:
        return []

    result = await client.list_tools()
    # MCP and the OpenAI API describe a tool almost the same way:
    #   MCP:    name, description, input_schema  (a JSON Schema)
    #   OpenAI: name, description, parameters    (a JSON Schema)
    # So converting is just renaming fields.
    return [
        {
            "type": "function",
            "function": {
                "name": PREFIX + tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema,
            },
        }
        for tool in result.tools
    ]


def is_mcp_tool(name: str) -> bool:
    return name.startswith(PREFIX)


async def call_tool(client: Client, name: str, arguments_json: str) -> dict:
    """Run one MCP tool call from the LLM. Like tools.execute_tool, errors are RETURNED, not raised."""
    try:
        arguments = json.loads(arguments_json or "{}")
    except json.JSONDecodeError:
        return {"error": "Arguments were not valid JSON."}

    # Remove our prefix: the server knows the tool as "add", not "mcp_add"
    result = await client.call_tool(name.removeprefix(PREFIX), arguments)

    text = "".join(block.text for block in result.content if block.type == "text")
    if result.is_error:
        return {"error": text}
    return {"result": text}
