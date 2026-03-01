"""Tests for MCP client sync/async wrapper behavior."""

import inspect
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any, Optional

import pytest

from openmaris import AgentSpec, FormalAgent

_MCP_CLIENT_PATH = Path(__file__).resolve().parents[1] / "openmaris" / "protocols" / "mcp" / "client.py"
_MCP_CLIENT_SPEC = spec_from_file_location("openmaris_mcp_client_for_tests", _MCP_CLIENT_PATH)
assert _MCP_CLIENT_SPEC is not None
assert _MCP_CLIENT_SPEC.loader is not None
_MCP_CLIENT_MODULE = module_from_spec(_MCP_CLIENT_SPEC)
sys.modules[_MCP_CLIENT_SPEC.name] = _MCP_CLIENT_MODULE
_MCP_CLIENT_SPEC.loader.exec_module(_MCP_CLIENT_MODULE)
MCPToolBinder = _MCP_CLIENT_MODULE.MCPToolBinder


class _FakeToolResult:
    def __init__(
        self,
        structured_content: Optional[dict[str, Any]] = None,
        content: Optional[list[Any]] = None,
    ) -> None:
        self.structured_content = structured_content
        self.content = content or []


class _FakeTextPart:
    def __init__(self, text: str) -> None:
        self.text = text


class _FakeSession:
    def __init__(self, result: Optional[_FakeToolResult] = None, error: Optional[Exception] = None) -> None:
        self._result = result
        self._error = error

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> _FakeToolResult:
        if self._error is not None:
            raise self._error
        if self._result is None:
            raise RuntimeError("No fake result configured")
        return self._result


def _make_agent() -> FormalAgent:
    spec = AgentSpec(
        agent_id="mcp_test_agent",
        allowed_actions={
            "query_data": {"type": "tool", "args": {"query": str}},
            "task_complete": {},
        },
    )
    return FormalAgent(spec=spec)


def test_sync_wrapper_returns_resolved_result_not_coroutine() -> None:
    agent = _make_agent()
    binder = MCPToolBinder(agent)
    binder._session = _FakeSession(result=_FakeToolResult(structured_content={"ok": True}))

    wrapper = binder._make_sync_wrapper("query_data")
    result = wrapper(query="SELECT 1")

    assert result == {"ok": True}
    assert not inspect.iscoroutine(result)


@pytest.mark.asyncio
async def test_sync_wrapper_inside_running_loop_returns_resolved_result() -> None:
    agent = _make_agent()
    binder = MCPToolBinder(agent)
    binder._session = _FakeSession(result=_FakeToolResult(structured_content={"ok": True}))

    wrapper = binder._make_sync_wrapper("query_data")
    result = wrapper(query="SELECT 1")

    assert result == {"ok": True}
    assert not inspect.iscoroutine(result)


@pytest.mark.asyncio
async def test_async_call_fn_remains_correct() -> None:
    agent = _make_agent()
    binder = MCPToolBinder(agent)
    binder._session = _FakeSession(result=_FakeToolResult(content=[_FakeTextPart("done")]))

    call_fn = binder._make_call_fn()
    result = await call_fn("query_data", {"query": "SELECT 1"})

    assert result == "done"


def test_sync_wrapper_error_path_is_explicit() -> None:
    agent = _make_agent()
    binder = MCPToolBinder(agent)
    binder._session = _FakeSession(error=ValueError("boom"))
    agent._tools["query_data"] = binder._make_sync_wrapper("query_data")

    success, result = agent.execute_tool("query_data", {"query": "SELECT 1"})

    assert success is False
    assert "Tool execution error" in result
    assert "MCP sync wrapper failed for tool 'query_data'" in result
