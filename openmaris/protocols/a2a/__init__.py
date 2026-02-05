"""
A2A (Agent-to-Agent) Protocol support for OpenMaris.

Extends the official a2a-sdk with OpenMaris Reference Monitor for
policy-enforced agent communication.

Main classes:
    - FormalA2AServer: Expose a FormalAgent as an A2A server (validates incoming)
    - FormalA2AClient: Call remote A2A agents (validates outgoing)

Reference: https://github.com/google/A2A
"""

# SDK types (re-exported for convenience)
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentSkill,
    Artifact,
    DataPart,
    FilePart,
    Message,
    Part,
    Task,
    TaskState,
    TaskStatus,
    TextPart,
)

from .agent_card import generate_agent_card
from .client import (
    A2AAgentBinder,
    A2ACallError,
    A2AClient,
    FormalA2AClient,
    TaskResult,
    bind_a2a_agents,
)

# OpenMaris wrappers (extend SDK with Reference Monitor)
from .server import FormalA2AServer, FormalAgentExecutor

# Backward compatibility alias
A2AServer = FormalA2AServer

__all__ = [
    # SDK types
    "AgentCard",
    "AgentSkill",
    "AgentCapabilities",
    "Task",
    "TaskState",
    "TaskStatus",
    "Message",
    "TextPart",
    "FilePart",
    "DataPart",
    "Part",
    "Artifact",
    # OpenMaris server (extends SDK)
    "FormalA2AServer",
    "FormalAgentExecutor",
    "A2AServer",  # backward compat alias
    # OpenMaris client (extends SDK)
    "FormalA2AClient",
    "A2AAgentBinder",
    "A2ACallError",
    "TaskResult",
    "bind_a2a_agents",
    # Standalone client (SDK wrapper, no formal verification)
    "A2AClient",
    # Agent card generation
    "generate_agent_card",
]
