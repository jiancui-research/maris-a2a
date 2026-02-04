"""
A2A Client for communicating with remote A2A agents with formal verification.

Uses the A2A protocol for agent communication, but wraps all messages
through OpenMaris reference monitor for policy enforcement.

Usage:
    from openmaris import FormalAgent, AgentSpec
    from openmaris.protocols.a2a import A2AAgentBinder

    # 1. Create local agent with permission to communicate with remote agent
    spec = AgentSpec(
        agent_id="coordinator",
        allowed_actions={
            "send_info": {
                "to_agents": ["remote_analyst"],  # Allow messaging this remote agent
                "allowed_fields": ["task", "input", "priority"],
            },
            "task_complete": {}
        }
    )
    local_agent = FormalAgent(spec=spec, llm_config={...})

    # 2. Bind remote A2A agent
    binder = A2AAgentBinder(local_agent)
    remote = await binder.bind_agent("http://analyst.example.com", alias="remote_analyst")

    # 3. Send task (validated through reference monitor)
    success, result = await remote.send_task("Analyze Q4 data", input={"quarter": "Q4"})
"""

from typing import TYPE_CHECKING, Any, Optional, Callable
from dataclasses import dataclass, field
import json

if TYPE_CHECKING:
    from ...agent import FormalAgent

from .agent_card import AgentCard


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


@dataclass
class BoundA2AAgent:
    """
    A remote A2A agent bound to a local FormalAgent with formal verification.

    When sending messages or tasks, validates through the local agent's
    reference monitor before making the actual A2A call.
    """
    agent_id: str  # Remote agent's ID (from Agent Card)
    alias: str  # Local alias used in allowed_actions
    url: str
    agent_card: AgentCard
    local_agent: "FormalAgent"
    timeout: float = 30.0

    async def send_task(
        self,
        description: str,
        input_data: Optional[dict] = None,
        wait: bool = True,
        poll_interval: float = 1.0,
    ) -> tuple[bool, TaskResult]:
        """
        Send a task to the remote agent with formal verification.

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

        # 3. Make actual A2A call
        try:
            import httpx
        except ImportError:
            raise ImportError(
                "httpx required for A2A client. "
                "Install with: pip install httpx"
            )

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                # Create task
                response = await client.post(
                    f"{self.url}/tasks",
                    json={
                        "description": description,
                        "input": input_data or {},
                    },
                )
                response.raise_for_status()
                task_data = response.json()

                task_id = task_data["id"]

                if not wait:
                    return True, TaskResult(
                        id=task_id,
                        status=task_data.get("status", "pending"),
                        result=task_data.get("result"),
                        error=task_data.get("error"),
                    )

                # Poll for completion
                import asyncio

                while True:
                    await asyncio.sleep(poll_interval)

                    response = await client.get(f"{self.url}/tasks/{task_id}")
                    response.raise_for_status()
                    task_data = response.json()

                    status = task_data.get("status", "unknown")
                    if status in ("completed", "failed", "cancelled"):
                        return True, TaskResult(
                            id=task_id,
                            status=status,
                            result=task_data.get("result"),
                            error=task_data.get("error"),
                        )

        except Exception as e:
            return False, TaskResult(
                id="",
                status="error",
                error=f"A2A call error: {e}",
            )

    async def send_message(
        self,
        message: dict,
    ) -> tuple[bool, Any]:
        """
        Send a generic message to the remote agent.

        This is a lower-level API for custom message types.

        Args:
            message: Message payload dict

        Returns:
            (success, result) - success is False if blocked by policy
        """
        # 1. Validate through reference monitor
        success, validation_result = self.local_agent.send_info(self.alias, message)

        if not success:
            return False, f"Message blocked by policy: {validation_result}"

        # 2. Make A2A call (custom message endpoint)
        try:
            import httpx
        except ImportError:
            raise ImportError(
                "httpx required for A2A client. "
                "Install with: pip install httpx"
            )

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.url}/messages",
                    json={
                        "from": self.local_agent.agent_id,
                        "payload": message,
                    },
                )
                response.raise_for_status()
                return True, response.json()

        except httpx.HTTPStatusError as e:
            # If /messages endpoint doesn't exist, use tasks as fallback
            if e.response.status_code == 404:
                return await self.send_task(
                    description=message.get("task", "Custom message"),
                    input_data=message,
                    wait=False,
                )
            return False, f"A2A call error: {e}"
        except Exception as e:
            return False, f"A2A call error: {e}"

    async def get_capabilities(self) -> list[dict]:
        """Get remote agent's capabilities from Agent Card."""
        return [
            {
                "name": cap.name,
                "description": cap.description,
                "input_schema": cap.input_schema,
            }
            for cap in self.agent_card.capabilities
        ]

    async def health_check(self) -> bool:
        """Check if remote agent is healthy."""
        try:
            import httpx
        except ImportError:
            return False

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.url}/health")
                return response.status_code == 200
        except Exception:
            return False

    def __repr__(self) -> str:
        return f"BoundA2AAgent(alias={self.alias!r}, url={self.url!r})"


class A2AAgentBinder:
    """
    Binds remote A2A agents to a local FormalAgent with formal verification.

    Discovers remote agents via their Agent Cards and wraps all
    communication through the local agent's reference monitor.

    Example:
        local_agent = FormalAgent(spec=spec, llm_config={...})
        binder = A2AAgentBinder(local_agent)

        # Bind remote agent (alias must be in allowed_actions["send_info"]["to_agents"])
        analyst = await binder.bind_agent("http://localhost:8080", alias="analyst")

        # Send task (validated through reference monitor)
        success, result = await analyst.send_task("Analyze data")

        # Or use the binder directly
        success, result = await binder.send_task("analyst", "Analyze data")
    """

    def __init__(self, local_agent: "FormalAgent"):
        """
        Initialize A2A agent binder.

        Args:
            local_agent: Local FormalAgent that will communicate with remote agents
        """
        self.local_agent = local_agent
        self.agents: dict[str, BoundA2AAgent] = {}
        self._url_to_alias: dict[str, str] = {}

    async def bind_agent(
        self,
        url: str,
        alias: Optional[str] = None,
        timeout: float = 30.0,
    ) -> BoundA2AAgent:
        """
        Discover and bind a remote A2A agent.

        Args:
            url: Base URL of the remote A2A agent
            alias: Local alias for the agent (default: use agent's name from card)
            timeout: Request timeout in seconds

        Returns:
            BoundA2AAgent instance
        """
        url = url.rstrip("/")

        # Fetch Agent Card
        agent_card = await self._fetch_agent_card(url, timeout)

        # Use alias or agent name
        agent_alias = alias or agent_card.name

        # Create bound agent
        bound_agent = BoundA2AAgent(
            agent_id=agent_card.name,
            alias=agent_alias,
            url=url,
            agent_card=agent_card,
            local_agent=self.local_agent,
            timeout=timeout,
        )

        self.agents[agent_alias] = bound_agent
        self._url_to_alias[url] = agent_alias

        return bound_agent

    async def bind_multiple(
        self,
        urls: list[str],
        aliases: Optional[dict[str, str]] = None,
    ) -> dict[str, BoundA2AAgent]:
        """
        Bind multiple remote A2A agents.

        Args:
            urls: List of agent URLs
            aliases: Optional mapping of URL -> alias

        Returns:
            Dict of alias -> BoundA2AAgent
        """
        import asyncio

        aliases = aliases or {}

        async def bind_one(url: str) -> tuple[str, BoundA2AAgent]:
            alias = aliases.get(url)
            agent = await self.bind_agent(url, alias=alias)
            return agent.alias, agent

        results = await asyncio.gather(*[bind_one(url) for url in urls])
        return dict(results)

    async def _fetch_agent_card(self, url: str, timeout: float) -> AgentCard:
        """Fetch Agent Card from remote agent."""
        try:
            import httpx
        except ImportError:
            raise ImportError(
                "httpx required for A2A client. "
                "Install with: pip install httpx"
            )

        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(f"{url}/.well-known/agent.json")
            response.raise_for_status()
            data = response.json()

        return AgentCard.from_dict(data)

    async def send_task(
        self,
        agent_alias: str,
        description: str,
        input_data: Optional[dict] = None,
        wait: bool = True,
    ) -> tuple[bool, TaskResult]:
        """
        Send task to a bound agent.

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
        """
        Send message to a bound agent.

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
        """
        Generate allowed_actions dict for bound A2A agents.

        Useful for creating or updating AgentSpec to allow
        communication with discovered agents.

        Returns:
            Dict suitable for AgentSpec.allowed_actions["send_info"]
        """
        to_agents = list(self.agents.keys())

        # Gather all unique fields from agent capabilities
        all_fields = {"task", "input", "status", "result"}  # Basic A2A fields

        for agent in self.agents.values():
            for cap in agent.agent_card.capabilities:
                if cap.input_schema:
                    props = cap.input_schema.get("properties", {})
                    all_fields.update(props.keys())

        return {
            "send_info": {
                "to_agents": to_agents,
                "allowed_fields": list(all_fields),
            }
        }

    async def close(self):
        """Close all connections (cleanup)."""
        # Currently stateless, but reserved for future use
        self.agents.clear()
        self._url_to_alias.clear()

    def __repr__(self) -> str:
        return f"A2AAgentBinder(agents={list(self.agents.keys())})"


# Legacy A2AClient for standalone use (without formal verification)
class A2AClient:
    """
    Standalone A2A client for calling A2A-compatible agents.

    Note: For formal verification, use A2AAgentBinder instead.

    This client is provided for:
    - Simple scripts that don't need formal verification
    - Testing A2A endpoints
    - Compatibility with existing code
    """

    def __init__(
        self,
        base_url: str,
        timeout: float = 30.0,
    ):
        """
        Initialize A2A client.

        Args:
            base_url: Base URL of the A2A agent
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._agent_card: Optional[AgentCard] = None

    async def get_agent_card(self, force_refresh: bool = False) -> AgentCard:
        """Get the agent's Agent Card."""
        if self._agent_card and not force_refresh:
            return self._agent_card

        try:
            import httpx
        except ImportError:
            raise ImportError(
                "httpx required for A2A client. "
                "Install with: pip install httpx"
            )

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                f"{self.base_url}/.well-known/agent.json"
            )
            response.raise_for_status()
            data = response.json()

        self._agent_card = AgentCard.from_dict(data)
        return self._agent_card

    async def send_task(
        self,
        description: str,
        input_data: Optional[dict] = None,
        wait: bool = True,
        poll_interval: float = 1.0,
    ) -> TaskResult:
        """Send a task to the agent."""
        try:
            import httpx
        except ImportError:
            raise ImportError(
                "httpx required for A2A client. "
                "Install with: pip install httpx"
            )

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/tasks",
                json={
                    "description": description,
                    "input": input_data or {},
                },
            )
            response.raise_for_status()
            task_data = response.json()

            task_id = task_data["id"]

            if not wait:
                return TaskResult(
                    id=task_id,
                    status=task_data.get("status", "pending"),
                    result=task_data.get("result"),
                    error=task_data.get("error"),
                )

            import asyncio

            while True:
                await asyncio.sleep(poll_interval)

                response = await client.get(f"{self.base_url}/tasks/{task_id}")
                response.raise_for_status()
                task_data = response.json()

                status = task_data.get("status", "unknown")
                if status in ("completed", "failed", "cancelled"):
                    return TaskResult(
                        id=task_id,
                        status=status,
                        result=task_data.get("result"),
                        error=task_data.get("error"),
                    )

    async def get_task_status(self, task_id: str) -> TaskResult:
        """Get status of a task."""
        try:
            import httpx
        except ImportError:
            raise ImportError(
                "httpx required for A2A client. "
                "Install with: pip install httpx"
            )

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(f"{self.base_url}/tasks/{task_id}")
            response.raise_for_status()
            task_data = response.json()

        return TaskResult(
            id=task_id,
            status=task_data.get("status", "unknown"),
            result=task_data.get("result"),
            error=task_data.get("error"),
        )

    async def health_check(self) -> bool:
        """Check if agent is healthy."""
        try:
            import httpx
        except ImportError:
            return False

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
    """
    Convenience function to bind multiple A2A agents.

    Example:
        binder = await bind_a2a_agents(
            local_agent,
            ["http://analyst:8080", "http://writer:8081"],
            aliases={"http://analyst:8080": "analyst"}
        )
        success, result = await binder.send_task("analyst", "Analyze data")
    """
    binder = A2AAgentBinder(local_agent)
    await binder.bind_multiple(urls, aliases)
    return binder
