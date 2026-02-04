"""
OpenMaris - Framework-agnostic formal verification for multi-agent systems

Provides pre-execution validation using MFOTL policies with support for
A2A and MCP protocols.
"""

from .agent import FormalAgent, AgentSpec, Message, ChatResult
from .action import Action, SendInfoAction, ToolCallAction, TaskCompleteAction, ReceiveInfoAction
from .monitor import BuiltInReferenceMonitor, FormatChecker, PolicyEnforcer

__version__ = "0.1.0"

__all__ = [
    # Core
    "FormalAgent",
    "AgentSpec",
    "Message",
    "ChatResult",
    # Actions
    "Action",
    "SendInfoAction",
    "ToolCallAction",
    "TaskCompleteAction",
    "ReceiveInfoAction",
    # Monitor
    "BuiltInReferenceMonitor",
    "FormatChecker",
    "PolicyEnforcer",
]
