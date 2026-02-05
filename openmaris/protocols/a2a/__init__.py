"""
A2A (Agent-to-Agent) Protocol support for OpenMaris.

Wraps the official a2a-sdk with OpenMaris Reference Monitor integration
for policy-enforced agent communication.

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

# OpenMaris wrappers (add Reference Monitor)
from .server import A2AServer, FormalAgentExecutor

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
    # OpenMaris server
    "A2AServer",
    "FormalAgentExecutor",
    # OpenMaris client (with formal verification)
    "A2AAgentBinder",
    "A2ACallError",
    "FormalA2AClient",
    "TaskResult",
    "bind_a2a_agents",
    # Standalone client (without formal verification)
    "A2AClient",
    # Agent card generation
    "generate_agent_card",
]
