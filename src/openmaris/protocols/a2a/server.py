"""
A2A Server implementation.

Exposes a FormalAgent as an A2A-compatible service using FastAPI.
"""

from typing import TYPE_CHECKING, Any, Optional
import json
import uuid

if TYPE_CHECKING:
    from ...agent import FormalAgent

from .agent_card import AgentCard, generate_agent_card


class A2AServer:
    """
    A2A Protocol server for exposing agents.

    Implements the A2A protocol endpoints:
    - GET /.well-known/agent.json - Agent Card discovery
    - POST /tasks - Create new task
    - GET /tasks/{id} - Get task status
    - POST /tasks/{id}/cancel - Cancel task

    Requires FastAPI: pip install openmaris[a2a]
    """

    def __init__(
        self,
        agent: "FormalAgent",
        host: str = "0.0.0.0",
        port: int = 8080,
        agent_card: Optional[AgentCard] = None,
    ):
        """
        Initialize A2A server.

        Args:
            agent: FormalAgent to expose
            host: Host to bind to
            port: Port to listen on
            agent_card: Custom AgentCard (auto-generated if not provided)
        """
        self.agent = agent
        self.host = host
        self.port = port
        self.agent_card = agent_card or generate_agent_card(
            agent.spec,
            url=f"http://{host}:{port}",
        )

        # Task storage
        self._tasks: dict[str, dict] = {}

        # FastAPI app (created on run)
        self._app = None

    def _create_app(self) -> Any:
        """Create FastAPI application."""
        try:
            from fastapi import FastAPI, HTTPException
            from fastapi.responses import JSONResponse
            from pydantic import BaseModel
        except ImportError:
            raise ImportError(
                "FastAPI required for A2A server. "
                "Install with: pip install openmaris[a2a]"
            )

        app = FastAPI(
            title=f"{self.agent.agent_id} - A2A Agent",
            description=self.agent.spec.description,
        )

        # Define request models
        class TaskInput(BaseModel):
            description: str
            input: dict = {}

        class TaskResponse(BaseModel):
            id: str
            status: str
            result: Optional[dict] = None
            error: Optional[str] = None

        # Agent Card endpoint
        @app.get("/.well-known/agent.json")
        async def get_agent_card():
            return JSONResponse(content=self.agent_card.to_dict())

        # Create task
        @app.post("/tasks")
        async def create_task(task_input: TaskInput):
            task_id = str(uuid.uuid4())

            # Store task
            self._tasks[task_id] = {
                "id": task_id,
                "status": "pending",
                "description": task_input.description,
                "input": task_input.input,
                "result": None,
                "error": None,
            }

            # Execute task asynchronously
            try:
                self._tasks[task_id]["status"] = "running"

                # Build task prompt
                prompt = task_input.description
                if task_input.input:
                    prompt += f"\n\nInput: {json.dumps(task_input.input)}"

                # Run agent
                result = await self.agent.run(prompt)

                self._tasks[task_id]["status"] = "completed"
                self._tasks[task_id]["result"] = {
                    "response": result.response,
                    "success": result.success,
                }

            except Exception as e:
                self._tasks[task_id]["status"] = "failed"
                self._tasks[task_id]["error"] = str(e)

            return TaskResponse(**self._tasks[task_id])

        # Get task status
        @app.get("/tasks/{task_id}")
        async def get_task(task_id: str):
            if task_id not in self._tasks:
                raise HTTPException(status_code=404, detail="Task not found")
            return TaskResponse(**self._tasks[task_id])

        # Cancel task
        @app.post("/tasks/{task_id}/cancel")
        async def cancel_task(task_id: str):
            if task_id not in self._tasks:
                raise HTTPException(status_code=404, detail="Task not found")

            task = self._tasks[task_id]
            if task["status"] in ("completed", "failed", "cancelled"):
                raise HTTPException(
                    status_code=400,
                    detail=f"Cannot cancel task with status: {task['status']}"
                )

            task["status"] = "cancelled"
            return TaskResponse(**task)

        # Health check
        @app.get("/health")
        async def health_check():
            return {"status": "healthy", "agent": self.agent.agent_id}

        return app

    def run(self, host: Optional[str] = None, port: Optional[int] = None) -> None:
        """
        Start the A2A server.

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

        self._app = self._create_app()

        uvicorn.run(
            self._app,
            host=host or self.host,
            port=port or self.port,
        )

    async def handle_request(self, request: dict) -> dict:
        """
        Handle a single A2A request (for testing/embedding).

        Args:
            request: Request dict with 'method', 'path', 'body'

        Returns:
            Response dict
        """
        method = request.get("method", "GET").upper()
        path = request.get("path", "/")
        body = request.get("body", {})

        if path == "/.well-known/agent.json" and method == "GET":
            return self.agent_card.to_dict()

        elif path == "/tasks" and method == "POST":
            task_id = str(uuid.uuid4())
            self._tasks[task_id] = {
                "id": task_id,
                "status": "pending",
                "description": body.get("description", ""),
                "input": body.get("input", {}),
                "result": None,
                "error": None,
            }
            return self._tasks[task_id]

        elif path.startswith("/tasks/") and method == "GET":
            task_id = path.split("/")[2]
            if task_id in self._tasks:
                return self._tasks[task_id]
            return {"error": "Task not found"}

        return {"error": "Unknown endpoint"}
