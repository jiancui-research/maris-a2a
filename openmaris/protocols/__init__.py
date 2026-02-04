"""
Protocol adapters for OpenMaris.

Provides A2A (Agent-to-Agent) and MCP (Model Context Protocol)
support for exposing agents and tools to external systems.
"""

from .a2a import A2AServer, A2AClient, AgentCard
from .mcp import MCPServer

__all__ = [
    # A2A
    "A2AServer",
    "A2AClient",
    "AgentCard",
    # MCP
    "MCPServer",
]
