"""Step 1: the smallest possible MCP server.

It has one tool, add(a, b), and no DocChat code yet.
The point is to see how an MCP server starts and how a client finds its tools.
"""

from mcp.server.mcpserver import MCPServer  # mcp 2.x (in 1.x this was called FastMCP)

# 1. Create the server and give it a name.
#    Clients (Claude, the Inspector) show this name to the user.
mcp = MCPServer("hello")


# 2. Turn a normal Python function into an MCP tool with @mcp.tool().
#    The SDK reads three things from the function and sends them to the client:
#      - the name        -> "add"
#      - the docstring   -> the tool's description (the AI reads it to decide WHEN to use the tool)
#      - the type hints  -> the input schema (a: int, b: int), so the AI knows WHAT to send
@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two numbers and return the sum."""
    return a + b


# 3. Start the server.
#    transport="stdio" means: talk to the client through standard input/output.
#    The client starts this script itself, so we never run it "on a port".
if __name__ == "__main__":
    mcp.run(transport="stdio")
