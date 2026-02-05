"""Tests for A2A SDK integration with OpenMaris Reference Monitor."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import time

from a2a.types import (
    AgentCard,
    AgentCapabilities,
    AgentSkill,
    Task,
    TaskState,
    TaskStatus,
    Message,
    TextPart,
    FilePart,
    DataPart,
    Part,
    Artifact,
)

from openmaris.protocols.a2a.agent_card import generate_agent_card
from openmaris.protocols.a2a.server import A2AServer, FormalAgentExecutor
from openmaris.protocols.a2a.client import TaskResult, A2ACallError
from openmaris.action import A2AMessageAction
from openmaris.agent import FormalAgent, AgentSpec


# ── SDK Type Re-export Tests ────────────────────────────────


class TestSdkTypeReexports:
    """Verify SDK types are accessible through openmaris.protocols.a2a."""

    def test_import_agent_card(self):
        from openmaris.protocols.a2a import AgentCard
        assert AgentCard is not None

    def test_import_task_state(self):
        from openmaris.protocols.a2a import TaskState
        assert TaskState.completed is not None
        assert TaskState.failed is not None

    def test_import_message_parts(self):
        from openmaris.protocols.a2a import TextPart, FilePart, DataPart, Part
        assert TextPart is not None
        assert Part is not None

    def test_import_server(self):
        from openmaris.protocols.a2a import A2AServer, FormalAgentExecutor
        assert A2AServer is not None
        assert FormalAgentExecutor is not None

    def test_import_client(self):
        from openmaris.protocols.a2a import (
            A2AClient, A2AAgentBinder, FormalA2AClient, TaskResult,
        )
        assert A2AClient is not None
        assert TaskResult is not None


# ── Agent Card Tests ──────────────────────────────────────


class TestGenerateAgentCard:
    """Tests for generate_agent_card with SDK types."""

    def test_basic_generation(self):
        spec = AgentSpec(
            agent_id="analyst",
            description="Data analyst",
            allowed_actions={
                "query_data": {"args": {"table": str}, "description": "Query data"},
                "send_info": {"to_agents": ["supervisor"]},
                "task_complete": {},
            },
        )
        card = generate_agent_card(spec, url="http://localhost:8080")
        assert card.name == "analyst"
        assert card.capabilities is not None
        # Only query_data should be a skill (send_info, task_complete are filtered)
        assert len(card.skills) == 1
        assert card.skills[0].id == "query_data"

    def test_returns_sdk_agent_card_type(self):
        spec = AgentSpec(agent_id="test", allowed_actions={})
        card = generate_agent_card(spec)
        assert isinstance(card, AgentCard)

    def test_with_capabilities(self):
        spec = AgentSpec(agent_id="streamer", allowed_actions={})
        caps = AgentCapabilities(streaming=True)
        card = generate_agent_card(spec, capabilities=caps)
        assert card.capabilities.streaming is True

    def test_multiple_skills(self):
        spec = AgentSpec(
            agent_id="multi",
            allowed_actions={
                "search": {"args": {"query": str}, "description": "Search"},
                "analyze": {"args": {"data": dict}, "description": "Analyze"},
                "task_complete": {},
            },
        )
        card = generate_agent_card(spec)
        assert len(card.skills) == 2
        skill_ids = {s.id for s in card.skills}
        assert "search" in skill_ids
        assert "analyze" in skill_ids

    def test_card_has_default_modes(self):
        spec = AgentSpec(agent_id="test", allowed_actions={})
        card = generate_agent_card(spec)
        assert card.default_input_modes == ["text/plain"]
        assert card.default_output_modes == ["text/plain"]


# ── FormalAgentExecutor Tests ──────────────────────────


class TestFormalAgentExecutor:
    """Tests for FormalAgentExecutor Reference Monitor integration."""

    def _make_agent(self, allowed_actions: dict) -> FormalAgent:
        spec = AgentSpec(
            agent_id="test_agent",
            description="Test agent",
            allowed_actions=allowed_actions,
        )
        return FormalAgent(spec=spec)

    @pytest.mark.asyncio
    async def test_blocks_when_receive_info_not_allowed(self):
        """If receive_info is not in allowed_actions, executor should block."""
        agent = self._make_agent({
            "task_complete": {},
            # Note: no receive_info
        })
        executor = FormalAgentExecutor(agent)

        # Create mock context and event_queue
        mock_message = MagicMock()
        mock_message.parts = [MagicMock()]
        mock_message.parts[0].root = MagicMock()
        mock_message.parts[0].root.text = "Hello"
        mock_message.metadata = None

        mock_context = MagicMock()
        mock_context.get_user_input.return_value = mock_message
        mock_context.task_id = "task-1"
        mock_context.context_id = "ctx-1"

        mock_queue = MagicMock()
        mock_queue.enqueue_event = AsyncMock()

        await executor.execute(mock_context, mock_queue)

        # Should have enqueued a failed status event
        assert mock_queue.enqueue_event.called
        calls = mock_queue.enqueue_event.call_args_list
        assert len(calls) >= 1

    @pytest.mark.asyncio
    async def test_passes_when_receive_info_allowed(self):
        """If receive_info is in allowed_actions, executor should proceed."""
        agent = self._make_agent({
            "receive_info": {},
            "task_complete": {},
        })

        # Mock the LLM client
        mock_llm = AsyncMock()
        mock_llm.chat = AsyncMock(
            return_value='{"action": "task_complete", "args": {"summary": "done"}}'
        )
        agent._llm_client = mock_llm

        executor = FormalAgentExecutor(agent)

        mock_message = MagicMock()
        mock_message.parts = [MagicMock()]
        mock_message.parts[0].root = MagicMock()
        mock_message.parts[0].root.text = "Hello"
        mock_message.metadata = None

        mock_context = MagicMock()
        mock_context.get_user_input.return_value = mock_message
        mock_context.task_id = "task-1"
        mock_context.context_id = "ctx-1"

        mock_queue = MagicMock()
        mock_queue.enqueue_event = AsyncMock()

        await executor.execute(mock_context, mock_queue)

        # Should have enqueued events (working, then completed or failed)
        assert mock_queue.enqueue_event.called

    @pytest.mark.asyncio
    async def test_cancel(self):
        """Cancel should publish canceled status."""
        agent = self._make_agent({"receive_info": {}})
        executor = FormalAgentExecutor(agent)

        mock_context = MagicMock()
        mock_context.task_id = "task-1"
        mock_context.context_id = "ctx-1"

        mock_queue = MagicMock()
        mock_queue.enqueue_event = AsyncMock()

        await executor.cancel(mock_context, mock_queue)

        assert mock_queue.enqueue_event.called


# ── A2A Server Tests ─────────────────────────────────────


class TestA2AServer:
    """Tests for A2AServer setup."""

    def test_creates_with_agent(self):
        spec = AgentSpec(
            agent_id="test_agent",
            description="Test agent",
            allowed_actions={"receive_info": {}, "task_complete": {}},
        )
        agent = FormalAgent(spec=spec)
        server = A2AServer(agent=agent, port=9999)
        assert server.agent is agent
        assert server.agent_card.name == "test_agent"

    def test_agent_card_is_sdk_type(self):
        spec = AgentSpec(agent_id="test", allowed_actions={})
        agent = FormalAgent(spec=spec)
        server = A2AServer(agent=agent)
        assert isinstance(server.agent_card, AgentCard)

    def test_builds_starlette_app(self):
        spec = AgentSpec(agent_id="test", allowed_actions={})
        agent = FormalAgent(spec=spec)
        server = A2AServer(agent=agent)
        app = server.build()
        # Should return a Starlette app
        assert app is not None

    def test_agent_card_has_skills(self):
        spec = AgentSpec(
            agent_id="skilled_agent",
            description="Agent with skills",
            allowed_actions={
                "analyze": {"args": {"query": str}, "description": "Run analysis"},
                "task_complete": {},
            },
        )
        agent = FormalAgent(spec=spec)
        server = A2AServer(agent=agent)
        assert len(server.agent_card.skills) == 1
        assert server.agent_card.skills[0].id == "analyze"


# ── A2AMessageAction Tests ───────────────────────────────


class TestA2AMessageAction:
    """Tests for A2AMessageAction (stays in action.py)."""

    def test_basic_creation(self):
        action = A2AMessageAction(
            agent_id="agent1",
            timestamp=1000,
            method="message/send",
            task_id="task-1",
            to_agent="agent2",
        )
        assert action.agent_id == "agent1"
        assert action.method == "message/send"
        assert action.task_id == "task-1"
        assert action.to_agent == "agent2"
        assert action.action_type == "a2a_message"

    def test_to_mfotl(self):
        action = A2AMessageAction(
            agent_id="agent1",
            timestamp=1000,
            method="message/send",
            task_id="task-1",
            to_agent="agent2",
        )
        mfotl = action.to_mfotl()
        assert len(mfotl) == 1
        assert mfotl[0] == 'a2a_message("agent1","agent2","message/send","task-1")'

    def test_to_mfotl_escaping(self):
        action = A2AMessageAction(
            agent_id="agent1",
            timestamp=1000,
            method='method/"test',
            task_id="task-1",
            to_agent="agent2",
        )
        mfotl = action.to_mfotl()[0]
        assert '\\"' in mfotl


# ── Client Tests ─────────────────────────────────────────


class TestTaskResult:
    """Tests for TaskResult."""

    def test_success(self):
        r = TaskResult(id="t1", status="completed", result={"data": "ok"})
        assert r.success is True

    def test_failure(self):
        r = TaskResult(id="t1", status="failed", error="Something went wrong")
        assert r.success is False

    def test_blocked(self):
        r = TaskResult(id="", status="blocked", error="Policy blocked")
        assert r.success is False


class TestA2ACallError:
    """Tests for A2ACallError."""

    def test_basic(self):
        err = A2ACallError(code=-32001, message="Task not found")
        assert err.code == -32001
        assert "Task not found" in str(err)
