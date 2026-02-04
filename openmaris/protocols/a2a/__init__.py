"""
A2A (Agent-to-Agent) Protocol support for OpenMaris.

Implements Google's A2A protocol for agent discovery and task delegation.
Reference: https://github.com/google/A2A

Features:
- Agent Card generation from AgentSpec
- A2A server for exposing agents
- A2A client for calling other agents
- Task and artifact handling
"""

from .agent_card import AgentCard, generate_agent_card
from .server import A2AServer
from .client import A2AClient

__all__ = [
    "AgentCard",
    "generate_agent_card",
    "A2AServer",
    "A2AClient",
]
