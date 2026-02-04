#!/usr/bin/env python3
"""
MCP Server Example

Demonstrates exposing FormalAgent tools via Model Context Protocol.
All tool calls go through the reference monitor for verification.

Requires: pip install openmaris[mcp]

Run with:
    uv run python examples/mcp_server.py

Add to Claude Desktop config (~/Library/Application Support/Claude/claude_desktop_config.json):
    {
      "mcpServers": {
        "openmaris_data": {
          "command": "python",
          "args": ["/path/to/examples/mcp_server.py"]
        }
      }
    }
"""

import sys

# Check for MCP dependency
try:
    from mcp.server import Server
except ImportError:
    print("MCP server requires the mcp package.")
    print("Install with: uv add openmaris[mcp]")
    print("")
    print("For demo purposes, showing what would be exposed:")
    print("")

    from openmaris import FormalAgent, AgentSpec
    from openmaris.protocols.mcp import MCPServer

    spec = AgentSpec(
        agent_id="data_tools",
        description="Verified data access tools",
        allowed_actions={
            "query_database": {
                "type": "tool",
                "description": "Execute SQL query",
                "args": {"sql": str, "limit": {"type": int, "range": [1, 1000]}},
            },
            "read_file": {
                "type": "tool",
                "description": "Read file contents",
                "args": {"path": str},
            },
        },
    )

    agent = FormalAgent(spec=spec, llm_config={"provider": "mock"})
    server = MCPServer(agent)

    print(f"Server: {server}")
    print(f"\nTools that would be exposed:")
    for schema in server._get_tool_schemas():
        print(f"  - {schema['name']}: {schema['description']}")

    print(f"\nClaude Desktop config:")
    import json
    print(json.dumps(server.get_config(script_path="examples/mcp_server.py"), indent=2))
    sys.exit(0)


from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.mcp import MCPServer


# Sample data for demo
SAMPLE_DATA = {
    "users": [
        {"id": 1, "name": "Alice", "role": "admin"},
        {"id": 2, "name": "Bob", "role": "user"},
    ],
    "logs": [
        {"id": 1, "action": "login", "user": "Alice"},
        {"id": 2, "action": "query", "user": "Bob"},
    ],
}


def main():
    """Run MCP server."""

    # Create agent spec with tool definitions
    spec = AgentSpec(
        agent_id="data_tools",
        description="Verified data access tools with reference monitor",
        allowed_actions={
            "query_database": {
                "type": "tool",
                "description": "Execute a query against the database",
                "args": {
                    "table": str,
                    "limit": {"type": int, "range": [1, 100], "required": False},
                },
            },
            "get_user": {
                "type": "tool",
                "description": "Get user by ID",
                "args": {
                    "user_id": {"type": int, "required": True},
                },
            },
            "analyze_logs": {
                "type": "tool",
                "description": "Analyze activity logs",
                "args": {
                    "action_filter": str,
                },
            },
        },
    )

    # Create agent with mock LLM (tools don't need LLM)
    agent = FormalAgent(
        spec=spec,
        llm_config={"provider": "mock"},
    )

    # Register tools
    @agent.tool
    def query_database(table: str, limit: int = 10) -> list:
        """Query database table."""
        if table not in SAMPLE_DATA:
            return []
        return SAMPLE_DATA[table][:limit]

    @agent.tool
    def get_user(user_id: int) -> dict:
        """Get user by ID."""
        for user in SAMPLE_DATA["users"]:
            if user["id"] == user_id:
                return user
        return {"error": "User not found"}

    @agent.tool
    def analyze_logs(action_filter: str = "") -> dict:
        """Analyze activity logs."""
        logs = SAMPLE_DATA["logs"]
        if action_filter:
            logs = [l for l in logs if l["action"] == action_filter]
        return {
            "total": len(logs),
            "logs": logs,
        }

    # Create MCP server
    server = MCPServer(
        agent,
        name="openmaris_data",
        description="OpenMaris verified data tools",
    )

    # Run server (uses stdio transport)
    server.run()


if __name__ == "__main__":
    main()
