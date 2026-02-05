"""
A2A Client for communicating with remote A2A agents with formal verification.

Wraps the official a2a-sdk client with OpenMaris Reference Monitor
for policy enforcement on all outgoing messages.
"""

import logging
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Optional

import httpx
from a2a.client import A2ACardResolver
from a2a.client import A2AClient as SdkA2AClient
from a2a.types import (
    AgentCard,
    DataPart,
    GetTaskRequest,
    Message,
    MessageSendParams,
    Part,
    SendMessageRequest,
    TaskQueryParams,
    TaskState,
    TextPart,
)

if TYPE_CHECKING:
    from ...agent import FormalAgent

logger = logging.getLogger(__name__)


@dataclass
class TaskResult:
    """Result from A2A task execution."""
    id: str
    status: str
    result: Optional[dict] = None
    error: Optional[str] = None

    @property
    def success(self) -> bool:
        """Check if task completed successfully."""
        return self.status == "completed" and self.error is None


class A2ACallError(Exception):
    """Error from an A2A call."""

    def __init__(self, code: int, message: str, data: Any = None):
        self.code = code
        self.message = message
        self.data = data
        super().__init__(f"A2A error {code}: {message}")


# Map SDK TaskState to simple status strings
_STATE_TO_STATUS = {
    TaskState.submitted: "pending",
    TaskState.working: "running",
    TaskState.input_required: "running",
    TaskState.completed: "completed",
    TaskState.failed: "failed",
    TaskState.canceled: "cancelled",
    TaskState.rejected: "failed",
}

_TERMINAL_STATES = {
    TaskState.completed,
    TaskState.failed,
    TaskState.canceled,
    TaskState.rejected,
}


def _extract_task_result(task_data: dict) -> TaskResult:
    """Convert an A2A Task dict to a TaskResult."""
    task_id = task_data.get("id", "")
    status_data = task_data.get("status", {})
    state_str = status_data.get("state", "unknown")

    try:
        state = TaskState(state_str)
        status = _STATE_TO_STATUS.get(state, state_str)
    except ValueError:
        status = state_str

    # Extract response text from artifacts
    result_dict = None
    artifacts = task_data.get("artifacts", [])
    if artifacts:
        parts = artifacts[0].get("parts", [])
        text_parts = [
            p.get("text", "")
            for p in parts
            if p.get("kind") == "text" or p.get("type") == "text"
        ]
        if text_parts:
            result_dict = {"response": " ".join(text_parts)}

    # Extract error from status message
    error_str = None
    if state_str == "failed":
        status_msg = status_data.get("message", {})
        if status_msg:
            msg_parts = status_msg.get("parts", [])
            error_parts = [
                p.get("text", "")
                for p in msg_parts
                if p.get("kind") == "text" or p.get("type") == "text"
            ]
            if error_parts:
                error_str = " ".join(error_parts)

    return TaskResult(
        id=task_id,
        status=status,
        result=result_dict,
        error=error_str,
    )


class FormalA2AClient:
    """A remote A2A agent bound to a local FormalAgent with formal verification.

    When sending messages or tasks, validates through the local agent's
    reference monitor before making the actual A2A call via the SDK client.
    """

    def __init__(
        self,
        agent_id: str,
        alias: str,
        url: str,
        agent_card: AgentCard,
        local_agent: "FormalAgent",
        sdk_client: SdkA2AClient,
        timeout: float = 30.0,
    ):
        self.agent_id = agent_id
        self.alias = alias
        self.url = url
        self.agent_card = agent_card
        self.local_agent = local_agent
        self._sdk_client = sdk_client
        self.timeout = timeout

    async def send_task(
        self,
        description: str,
        input_data: Optional[dict] = None,
        wait: bool = True,
        poll_interval: float = 1.0,
    ) -> tuple[bool, TaskResult]:
        """Send a task to the remote agent with formal verification.

        Args:
            description: Task description
            input_data: Input data for the task
            wait: Wait for task completion
            poll_interval: Polling interval when waiting

        Returns:
            (success, TaskResult) - success is False if blocked by policy
        """
        # 1. Build message payload
        payload = {
            "task": description,
            "input": input_data or {},
        }

        # 2. Validate through reference monitor
        success, validation_result = self.local_agent.send_info(self.alias, payload)

        if not success:
            return False, TaskResult(
                id="",
                status="blocked",
                error=f"Message blocked by policy: {validation_result}",
            )

        # 3. Build SDK message
        parts: list[Part] = [Part(root=TextPart(text=description))]
        if input_data:
            parts.append(Part(root=DataPart(data=input_data)))

        msg_id = str(uuid.uuid4())
        message = Message(
            message_id=msg_id,
            role="user",
            parts=parts,
            metadata={"from_agent": self.local_agent.agent_id},
        )

        try:
            request = SendMessageRequest(
                id=str(uuid.uuid4()),
                params=MessageSendParams(message=message),
            )
            response = await self._sdk_client.send_message(request)

            # The response contains a result which is a Task or Message
            task_dict = {}
            if hasattr(response, "result"):
                result_obj = response.result
                if hasattr(result_obj, "model_dump"):
                    task_dict = result_obj.model_dump()
                elif isinstance(result_obj, dict):
                    task_dict = result_obj

            task_result = _extract_task_result(task_dict)

            if not wait or task_result.status in ("completed", "failed", "cancelled"):
                return True, task_result

            # Poll for completion
            import asyncio
            task_id = task_result.id

            while True:
                await asyncio.sleep(poll_interval)
                get_request = GetTaskRequest(
                    id=str(uuid.uuid4()),
                    params=TaskQueryParams(id=task_id),
                )
                poll_response = await self._sdk_client.get_task(get_request)

                poll_dict = {}
                if hasattr(poll_response, "result"):
                    result_obj = poll_response.result
                    if hasattr(result_obj, "model_dump"):
                        poll_dict = result_obj.model_dump()
                    elif isinstance(result_obj, dict):
                        poll_dict = result_obj

                task_result = _extract_task_result(poll_dict)
                if task_result.status in ("completed", "failed", "cancelled"):
                    return True, task_result

        except Exception as e:
            return False, TaskResult(
                id="",
                status="error",
                error=f"A2A call error: {e}",
            )

    async def send_message(
        self,
        message_payload: dict,
    ) -> tuple[bool, Any]:
        """Send a generic message to the remote agent.

        Args:
            message_payload: Message payload dict

        Returns:
            (success, result) - success is False if blocked by policy
        """
        # 1. Validate through reference monitor
        success, validation_result = self.local_agent.send_info(
            self.alias, message_payload
        )

        if not success:
            return False, f"Message blocked by policy: {validation_result}"

        # 2. Make A2A SDK call
        try:
            message = Message(
                message_id=str(uuid.uuid4()),
                role="user",
                parts=[Part(root=DataPart(data=message_payload))],
                metadata={"from_agent": self.local_agent.agent_id},
            )

            request = SendMessageRequest(
                id=str(uuid.uuid4()),
                params=MessageSendParams(message=message),
            )
            response = await self._sdk_client.send_message(request)

            result_data = {}
            if hasattr(response, "result"):
                result_obj = response.result
                if hasattr(result_obj, "model_dump"):
                    result_data = result_obj.model_dump()
                elif isinstance(result_obj, dict):
                    result_data = result_obj

            return True, result_data

        except Exception as e:
            return False, f"A2A call error: {e}"

    async def get_capabilities(self) -> list[dict]:
        """Get remote agent's capabilities from Agent Card."""
        return [
            {
                "id": skill.id,
                "name": skill.name,
                "description": skill.description,
            }
            for skill in self.agent_card.skills
        ]

    async def health_check(self) -> bool:
        """Check if remote agent is healthy."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.url}/health")
                return response.status_code == 200
        except Exception:
            return False

    def __repr__(self) -> str:
        return f"FormalA2AClient(alias={self.alias!r}, url={self.url!r})"


class A2AAgentBinder:
    """Binds remote A2A agents to a local FormalAgent with formal verification.

    Discovers remote agents via their Agent Cards (using SDK's A2ACardResolver)
    and wraps all communication through the local agent's reference monitor.
    """

    def __init__(self, local_agent: "FormalAgent"):
        self.local_agent = local_agent
        self.agents: dict[str, FormalA2AClient] = {}
        self._url_to_alias: dict[str, str] = {}

    async def bind_agent(
        self,
        url: str,
        alias: Optional[str] = None,
        timeout: float = 30.0,
    ) -> FormalA2AClient:
        """Discover and bind a remote A2A agent.

        Args:
            url: Base URL of the remote A2A agent
            alias: Local alias for the agent (default: use agent's name from card)
            timeout: Request timeout in seconds

        Returns:
            FormalA2AClient instance
        """
        url = url.rstrip("/")

        # Fetch Agent Card using SDK resolver
        async with httpx.AsyncClient(timeout=timeout) as http_client:
            resolver = A2ACardResolver(httpx_client=http_client, base_url=url)
            agent_card = await resolver.get_agent_card()

        # Use alias or agent name
        agent_alias = alias or agent_card.name

        # Create SDK client
        async_client = httpx.AsyncClient(timeout=timeout)
        sdk_client = SdkA2AClient(
            httpx_client=async_client,
            agent_card=agent_card,
        )

        # Create bound agent
        bound_agent = FormalA2AClient(
            agent_id=agent_card.name,
            alias=agent_alias,
            url=url,
            agent_card=agent_card,
            local_agent=self.local_agent,
            sdk_client=sdk_client,
            timeout=timeout,
        )

        self.agents[agent_alias] = bound_agent
        self._url_to_alias[url] = agent_alias

        return bound_agent

    async def bind_multiple(
        self,
        urls: list[str],
        aliases: Optional[dict[str, str]] = None,
    ) -> dict[str, FormalA2AClient]:
        """Bind multiple remote A2A agents.

        Args:
            urls: List of agent URLs
            aliases: Optional mapping of URL -> alias

        Returns:
            Dict of alias -> FormalA2AClient
        """
        import asyncio

        aliases = aliases or {}

        async def bind_one(url: str) -> tuple[str, FormalA2AClient]:
            agent_alias = aliases.get(url)
            agent = await self.bind_agent(url, alias=agent_alias)
            return agent.alias, agent

        results = await asyncio.gather(*[bind_one(url) for url in urls])
        return dict(results)

    async def send_task(
        self,
        agent_alias: str,
        description: str,
        input_data: Optional[dict] = None,
        wait: bool = True,
    ) -> tuple[bool, TaskResult]:
        """Send task to a bound agent.

        Args:
            agent_alias: Alias of bound agent
            description: Task description
            input_data: Input data for the task
            wait: Wait for task completion

        Returns:
            (success, TaskResult)
        """
        if agent_alias not in self.agents:
            return False, TaskResult(
                id="",
                status="error",
                error=f"Agent '{agent_alias}' not bound",
            )

        return await self.agents[agent_alias].send_task(
            description=description,
            input_data=input_data,
            wait=wait,
        )

    async def send_message(
        self,
        agent_alias: str,
        message: dict,
    ) -> tuple[bool, Any]:
        """Send message to a bound agent.

        Args:
            agent_alias: Alias of bound agent
            message: Message payload

        Returns:
            (success, result)
        """
        if agent_alias not in self.agents:
            return False, f"Agent '{agent_alias}' not bound"

        return await self.agents[agent_alias].send_message(message)

    def generate_allowed_actions(self) -> dict:
        """Generate allowed_actions dict for bound A2A agents."""
        to_agents = list(self.agents.keys())

        all_fields = {"task", "input", "status", "result"}

        for agent in self.agents.values():
            for skill in agent.agent_card.skills:
                # Skills may have examples but not necessarily inputSchema
                pass

        return {
            "send_info": {
                "to_agents": to_agents,
                "allowed_fields": list(all_fields),
            }
        }

    async def close(self):
        """Close all connections (cleanup)."""
        self.agents.clear()
        self._url_to_alias.clear()

    def __repr__(self) -> str:
        return f"A2AAgentBinder(agents={list(self.agents.keys())})"


class A2AClient:
    """Standalone A2A client for calling A2A-compatible agents.

    Wraps the SDK's A2AClient without formal verification.
    For formal verification, use A2AAgentBinder instead.
    """

    def __init__(
        self,
        base_url: str,
        timeout: float = 30.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._agent_card: Optional[AgentCard] = None
        self._sdk_client: Optional[SdkA2AClient] = None

    async def _ensure_client(self) -> SdkA2AClient:
        """Lazily initialize the SDK client."""
        if self._sdk_client is None:
            card = await self.get_agent_card()
            http_client = httpx.AsyncClient(timeout=self.timeout)
            self._sdk_client = SdkA2AClient(
                httpx_client=http_client,
                agent_card=card,
            )
        return self._sdk_client

    async def get_agent_card(self, force_refresh: bool = False) -> AgentCard:
        """Get the agent's Agent Card."""
        if self._agent_card and not force_refresh:
            return self._agent_card

        async with httpx.AsyncClient(timeout=self.timeout) as http_client:
            resolver = A2ACardResolver(
                httpx_client=http_client,
                base_url=self.base_url,
            )
            self._agent_card = await resolver.get_agent_card()

        return self._agent_card

    async def send_task(
        self,
        description: str,
        input_data: Optional[dict] = None,
        wait: bool = True,
        poll_interval: float = 1.0,
    ) -> TaskResult:
        """Send a task to the agent."""
        sdk_client = await self._ensure_client()

        parts: list[Part] = [Part(root=TextPart(text=description))]
        if input_data:
            parts.append(Part(root=DataPart(data=input_data)))

        message = Message(
            message_id=str(uuid.uuid4()),
            role="user",
            parts=parts,
        )

        request = SendMessageRequest(
            id=str(uuid.uuid4()),
            params=MessageSendParams(message=message),
        )
        response = await sdk_client.send_message(request)

        task_dict = {}
        if hasattr(response, "result"):
            result_obj = response.result
            if hasattr(result_obj, "model_dump"):
                task_dict = result_obj.model_dump()
            elif isinstance(result_obj, dict):
                task_dict = result_obj

        task_result = _extract_task_result(task_dict)

        if not wait or task_result.status in ("completed", "failed", "cancelled"):
            return task_result

        import asyncio
        task_id = task_result.id

        while True:
            await asyncio.sleep(poll_interval)
            get_request = GetTaskRequest(
                id=str(uuid.uuid4()),
                params=TaskQueryParams(id=task_id),
            )
            poll_response = await sdk_client.get_task(get_request)

            poll_dict = {}
            if hasattr(poll_response, "result"):
                result_obj = poll_response.result
                if hasattr(result_obj, "model_dump"):
                    poll_dict = result_obj.model_dump()
                elif isinstance(result_obj, dict):
                    poll_dict = result_obj

            task_result = _extract_task_result(poll_dict)
            if task_result.status in ("completed", "failed", "cancelled"):
                return task_result

    async def get_task_status(self, task_id: str) -> TaskResult:
        """Get status of a task."""
        sdk_client = await self._ensure_client()
        get_request = GetTaskRequest(
            id=str(uuid.uuid4()),
            params=TaskQueryParams(id=task_id),
        )
        response = await sdk_client.get_task(get_request)

        task_dict = {}
        if hasattr(response, "result"):
            result_obj = response.result
            if hasattr(result_obj, "model_dump"):
                task_dict = result_obj.model_dump()
            elif isinstance(result_obj, dict):
                task_dict = result_obj

        return _extract_task_result(task_dict)

    async def health_check(self) -> bool:
        """Check if agent is healthy."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/health")
                return response.status_code == 200
        except Exception:
            return False

    def __repr__(self) -> str:
        return f"A2AClient(url={self.base_url!r})"


# Convenience function for quick binding
async def bind_a2a_agents(
    local_agent: "FormalAgent",
    urls: list[str],
    aliases: Optional[dict[str, str]] = None,
) -> A2AAgentBinder:
    """Convenience function to bind multiple A2A agents."""
    binder = A2AAgentBinder(local_agent)
    await binder.bind_multiple(urls, aliases)
    return binder
