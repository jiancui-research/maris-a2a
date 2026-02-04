"""
MCP (Model Context Protocol) support for OpenMaris.

Implements Anthropic's MCP protocol for exposing and consuming verified tools.
Reference: https://modelcontextprotocol.io/

Features:
- MCPServer: Expose agent tools via MCP (for Claude Desktop, etc.)
- MCPClient: Consume external MCP tools with formal verification
- Tool schema generation from AgentSpec
- All tool calls go through the reference monitor
"""

from .server import MCPServer
from .client import MCPToolBinder, BoundMCPTool, bind_mcp_tools

__all__ = [
    "MCPServer",
    "MCPToolBinder",
    "BoundMCPTool",
    "bind_mcp_tools",
]
