"""
A2A Client implementation.

Client for calling other A2A-compatible agents.
"""

from typing import Any, Optional
from dataclasses import dataclass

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


class A2AClient:
    """
    Client for calling A2A-compatible agents.

    Provides methods for:
    - Discovering agent capabilities
    - Sending tasks to agents
    - Checking task status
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

        # Cached agent card
        self._agent_card: Optional[AgentCard] = None

    async def get_agent_card(self, force_refresh: bool = False) -> AgentCard:
        """
        Get the agent's Agent Card.

        Args:
            force_refresh: Force refresh from server

        Returns:
            AgentCard instance
        """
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
        """
        Send a task to the agent.

        Args:
            description: Task description
            input_data: Input data for the task
            wait: Wait for task completion
            poll_interval: Polling interval when waiting

        Returns:
            TaskResult with status and result
        """
        try:
            import httpx
        except ImportError:
            raise ImportError(
                "httpx required for A2A client. "
                "Install with: pip install httpx"
            )

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            # Create task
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

            # Poll for completion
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
        """
        Get status of a task.

        Args:
            task_id: Task ID

        Returns:
            TaskResult with current status
        """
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

    async def cancel_task(self, task_id: str) -> TaskResult:
        """
        Cancel a running task.

        Args:
            task_id: Task ID

        Returns:
            TaskResult with updated status
        """
        try:
            import httpx
        except ImportError:
            raise ImportError(
                "httpx required for A2A client. "
                "Install with: pip install httpx"
            )

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/tasks/{task_id}/cancel"
            )
            response.raise_for_status()
            task_data = response.json()

        return TaskResult(
            id=task_id,
            status=task_data.get("status", "cancelled"),
            result=task_data.get("result"),
            error=task_data.get("error"),
        )

    async def health_check(self) -> bool:
        """
        Check if agent is healthy.

        Returns:
            True if healthy, False otherwise
        """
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
