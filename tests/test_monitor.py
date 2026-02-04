"""Tests for reference monitor."""

import pytest
from openmaris.agent import AgentSpec
from openmaris.action import SendInfoAction, ToolCallAction, TaskCompleteAction
from openmaris.monitor import BuiltInReferenceMonitor, FormatChecker


class TestFormatChecker:
    """Tests for FormatChecker."""

    def test_valid_action(self):
        """Test validation of valid action."""
        checker = FormatChecker(["send_info", "query_data"])

        valid, msg = checker.validate({
            "action": "send_info",
            "args": {"to_agent": "supervisor", "info": {"text": "hello"}},
        })

        assert valid is True

    def test_invalid_no_action(self):
        """Test validation fails without action field."""
        checker = FormatChecker(["send_info"])

        valid, msg = checker.validate({"args": {"foo": "bar"}})

        assert valid is False
        assert "action" in msg

    def test_invalid_not_dict(self):
        """Test validation fails for non-dict."""
        checker = FormatChecker(["send_info"])

        valid, msg = checker.validate("not a dict")

        assert valid is False
        assert "JSON object" in msg

    def test_invalid_action_not_allowed(self):
        """Test validation fails for disallowed action."""
        checker = FormatChecker(["send_info"])

        valid, msg = checker.validate({
            "action": "delete_data",
            "args": {},
        })

        assert valid is False
        assert "not allowed" in msg

    def test_invalid_no_args(self):
        """Test validation fails without args field."""
        checker = FormatChecker(["send_info"])

        valid, msg = checker.validate({"action": "send_info"})

        assert valid is False
        assert "args" in msg


class TestBuiltInReferenceMonitor:
    """Tests for BuiltInReferenceMonitor."""

    @pytest.fixture
    def spec(self):
        """Create test AgentSpec."""
        return AgentSpec(
            agent_id="test_agent",
            description="Test agent",
            allowed_actions={
                "send_info": {
                    "to_agents": ["supervisor", "auditor"],
                    "allowed_fields": ["summary", "count"],
                    "blocked_fields": ["raw_data"],
                },
                "query_data": {
                    "type": "tool",
                    "args": {
                        "table": str,
                        "limit": {"type": int, "range": [1, 100]},
                    },
                },
                "task_complete": {},
            },
        )

    @pytest.fixture
    def monitor(self, spec):
        """Create test monitor."""
        return BuiltInReferenceMonitor(spec)

    def test_allowed_send_info(self, monitor):
        """Test allowed send_info action."""
        action = SendInfoAction(
            agent_id="test_agent",
            timestamp=1000,
            to_agent="supervisor",
            info={"summary": "All good"},
        )

        allowed, reason = monitor.capture_and_log(action)

        assert allowed is True
        assert len(monitor.event_buffer) == 1

    def test_blocked_send_info_wrong_recipient(self, monitor):
        """Test blocked send_info to wrong recipient."""
        action = SendInfoAction(
            agent_id="test_agent",
            timestamp=1000,
            to_agent="hacker",
            info={"summary": "secrets"},
        )

        allowed, reason = monitor.capture_and_log(action)

        assert allowed is False
        assert "Cannot send to" in reason
        assert len(monitor.event_buffer) == 0

    def test_blocked_send_info_blocked_field(self, monitor):
        """Test blocked send_info with blocked field."""
        action = SendInfoAction(
            agent_id="test_agent",
            timestamp=1000,
            to_agent="supervisor",
            info={"raw_data": [1, 2, 3]},
        )

        allowed, reason = monitor.capture_and_log(action)

        assert allowed is False
        assert "blocked fields" in reason

    def test_blocked_send_info_disallowed_field(self, monitor):
        """Test blocked send_info with disallowed field."""
        action = SendInfoAction(
            agent_id="test_agent",
            timestamp=1000,
            to_agent="supervisor",
            info={"secret_key": "abc123"},
        )

        allowed, reason = monitor.capture_and_log(action)

        assert allowed is False
        assert "disallowed fields" in reason

    def test_allowed_tool_call(self, monitor):
        """Test allowed tool call."""
        action = ToolCallAction(
            agent_id="test_agent",
            timestamp=1000,
            tool_name="query_data",
            args={"table": "users", "limit": 50},
        )

        allowed, reason = monitor.capture_and_log(action)

        assert allowed is True
        assert len(monitor.event_buffer) == 1

    def test_blocked_tool_call_wrong_type(self, monitor):
        """Test blocked tool call with wrong argument type."""
        action = ToolCallAction(
            agent_id="test_agent",
            timestamp=1000,
            tool_name="query_data",
            args={"table": "users", "limit": "fifty"},
        )

        allowed, reason = monitor.capture_and_log(action)

        assert allowed is False
        assert "must be int" in reason

    def test_blocked_tool_call_out_of_range(self, monitor):
        """Test blocked tool call with argument out of range."""
        action = ToolCallAction(
            agent_id="test_agent",
            timestamp=1000,
            tool_name="query_data",
            args={"table": "users", "limit": 500},
        )

        allowed, reason = monitor.capture_and_log(action)

        assert allowed is False
        assert "out of range" in reason

    def test_blocked_unknown_action(self, monitor):
        """Test blocked unknown action type."""
        action = ToolCallAction(
            agent_id="test_agent",
            timestamp=1000,
            tool_name="delete_data",
            args={"table": "users"},
        )

        allowed, reason = monitor.capture_and_log(action)

        assert allowed is False
        assert "not in allowed events" in reason

    def test_event_log_format(self, monitor):
        """Test MFOTL event log format."""
        action1 = SendInfoAction(
            agent_id="test_agent",
            timestamp=1000,
            to_agent="supervisor",
            info={"summary": "hello"},
        )
        action2 = ToolCallAction(
            agent_id="test_agent",
            timestamp=1001,
            tool_name="query_data",
            args={"table": "users"},
        )

        monitor.capture_and_log(action1)
        monitor.capture_and_log(action2)

        log = monitor.get_event_log()

        assert "@1000" in log
        assert "@1001" in log
        assert "send_info" in log
        assert "query_data" in log

    def test_blocked_events_tracking(self, monitor):
        """Test tracking of blocked events."""
        action = SendInfoAction(
            agent_id="test_agent",
            timestamp=1000,
            to_agent="hacker",
            info={"summary": "secrets"},
        )

        monitor.capture_and_log(action)

        blocked = monitor.get_blocked_events()
        assert len(blocked) == 1
        assert blocked[0][1] == "send_info"

    def test_clear(self, monitor):
        """Test clearing monitor state."""
        action = SendInfoAction(
            agent_id="test_agent",
            timestamp=1000,
            to_agent="supervisor",
            info={"summary": "hello"},
        )
        monitor.capture_and_log(action)

        monitor.clear()

        assert len(monitor.event_buffer) == 0
        assert len(monitor.blocked_events) == 0
