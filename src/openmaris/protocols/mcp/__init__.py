"""
MCP (Model Context Protocol) support for OpenMaris.

Implements Anthropic's MCP protocol for exposing verified tools.
Reference: https://modelcontextprotocol.io/

Features:
- MCP server for exposing agent tools
- Tool schema generation from AgentSpec
- Resource providers for agent data
- All tool calls go through the reference monitor
"""

from .server import MCPServer

__all__ = [
    "MCPServer",
]
