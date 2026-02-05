"""
A2A Server implementation.

Wraps the official a2a-sdk with OpenMaris Reference Monitor integration.
Implements AgentExecutor to validate all incoming messages through MFOTL
policies BEFORE processing.
"""

import logging
import time
from typing import TYPE_CHECKING, Optional

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.apps import A2AStarletteApplication
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import AgentCard, TaskState
from a2a.utils import new_agent_text_message

from ...action import ReceiveInfoAction
from .agent_card import generate_agent_card

if TYPE_CHECKING:
    from ...agent import FormalAgent

logger = logging.getLogger(__name__)


class FormalAgentExecutor(AgentExecutor):
    """AgentExecutor that routes through OpenMaris Reference Monitor.

    All incoming A2A messages are validated against the agent's MFOTL
    policies BEFORE execution. If the policy denies the message, the
    task is marked as failed.
    """

    def __init__(self, agent: "FormalAgent"):
        self.agent = agent

    async def execute(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        """Execute a task request after Reference Monitor validation."""
        # 1. Extract user input text
        user_input = context.get_user_input()
        input_text = ""
        if user_input and user_input.parts:
            text_parts = []
            for part in user_input.parts:
                root = part.root if hasattr(part, "root") else part
                if hasattr(root, "text"):
                    text_parts.append(root.text)
            input_text = " ".join(text_parts)

        # 2. Reference Monitor check (BEFORE execution)
        from_agent = "a2a_client"
        if user_input and user_input.metadata:
            from_agent = user_input.metadata.get("from_agent", "a2a_client")

        action = ReceiveInfoAction(
            agent_id=self.agent.agent_id,
            timestamp=int(time.time()),
            from_agent=from_agent,
            info_type="a2a_message",
            info={"text": input_text, "role": "user"},
        )
        allowed, reason = self.agent.monitor.capture_and_log(action)

        updater = TaskUpdater(event_queue, context.task_id, context.context_id)

        if not allowed:
            await updater.update_status(
                TaskState.failed,
                new_agent_text_message(f"Policy violation: {reason}"),
            )
            return

        # 3. Execute agent
        try:
            await updater.update_status(TaskState.working)
            result = await self.agent.run(input_text)

            await updater.add_artifact(
                [{"type": "text", "text": result.response}],
                name="response",
            )
            await updater.update_status(
                TaskState.completed,
                new_agent_text_message(result.response),
            )
        except Exception as e:
            logger.exception("Agent execution failed")
            await updater.update_status(
                TaskState.failed,
                new_agent_text_message(str(e)),
            )

    async def cancel(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        """Cancel a running task."""
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        await updater.update_status(TaskState.canceled)


class FormalA2AServer:
    """A2A Protocol server with formal verification.

    Extends a2a-sdk's A2AStarletteApplication with OpenMaris Reference Monitor.
    All incoming requests are validated through FormalAgentExecutor before
    the agent processes them.

    Example:
        from openmaris import FormalAgent, AgentSpec
        from openmaris.protocols.a2a import FormalA2AServer

        agent = FormalAgent(spec=my_spec, llm_config={...})
        server = FormalA2AServer(agent, port=8001)
        server.run()

    Requires: pip install openmaris[a2a]
    """

    def __init__(
        self,
        agent: "FormalAgent",
        host: str = "0.0.0.0",
        port: int = 8080,
        agent_card: Optional[AgentCard] = None,
    ):
        self.agent = agent
        self.host = host
        self.port = port
        self.agent_card = agent_card or generate_agent_card(
            agent.spec,
            url=f"http://{host}:{port}",
        )
        self._executor = FormalAgentExecutor(agent)
        self._task_store = InMemoryTaskStore()
        self._handler = DefaultRequestHandler(
            agent_executor=self._executor,
            task_store=self._task_store,
        )
        self._app = A2AStarletteApplication(
            agent_card=self.agent_card,
            http_handler=self._handler,
        )

    def build(self):
        """Build the Starlette ASGI application."""
        return self._app.build()

    def run(self, host: Optional[str] = None, port: Optional[int] = None) -> None:
        """Start the A2A server.

        Args:
            host: Override host
            port: Override port
        """
        try:
            import uvicorn
        except ImportError:
            raise ImportError(
                "uvicorn required for A2A server. "
                "Install with: pip install openmaris[a2a]"
            )

        uvicorn.run(
            self.build(),
            host=host or self.host,
            port=port or self.port,
        )


# Backward compatibility alias
A2AServer = FormalA2AServer
