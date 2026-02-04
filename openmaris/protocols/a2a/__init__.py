"""
A2A (Agent-to-Agent) Protocol support for OpenMaris.

Implements Google's A2A protocol for agent discovery and task delegation.
Reference: https://github.com/google/A2A

Features:
- Agent Card generation from AgentSpec
- A2A server for exposing agents
- A2A client for calling other agents with formal verification
- All inter-agent communication goes through the reference monitor
"""

from .agent_card import AgentCard, AgentCapability, generate_agent_card
from .server import A2AServer
from .client import (
    A2AClient,
    A2AAgentBinder,
    BoundA2AAgent,
    TaskResult,
    bind_a2a_agents,
)

__all__ = [
    # Agent Card
    "AgentCard",
    "AgentCapability",
    "generate_agent_card",
    # Server
    "A2AServer",
    # Client (with formal verification)
    "A2AAgentBinder",
    "BoundA2AAgent",
    "bind_a2a_agents",
    # Legacy client (without formal verification)
    "A2AClient",
    "TaskResult",
]
