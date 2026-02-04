#!/usr/bin/env python3
"""
Multi-Agent Example

Demonstrates communication control between multiple agents.
Each agent can only communicate with authorized recipients.

Run with:
    uv run python examples/multi_agent.py
"""

from openmaris import FormalAgent, AgentSpec


def main():
    """Run multi-agent example."""

    # Define three agents with different communication permissions

    # 1. Supervisor agent - can talk to analyst and reporter
    supervisor_spec = AgentSpec(
        agent_id="supervisor",
        description="Coordinates analysis tasks and reviews results",
        allowed_actions={
            "send_info": {
                "to_agents": ["analyst", "reporter"],
                "allowed_fields": ["task", "feedback", "approval"],
            },
            "task_complete": {},
        },
    )

    # 2. Analyst agent - can only talk to supervisor
    analyst_spec = AgentSpec(
        agent_id="analyst",
        description="Analyzes data and reports findings",
        allowed_actions={
            "query_data": {
                "type": "tool",
                "args": {"query": str},
            },
            "send_info": {
                "to_agents": ["supervisor"],
                "allowed_fields": ["analysis", "findings", "recommendations"],
                "blocked_fields": ["raw_data"],
            },
            "task_complete": {},
        },
    )

    # 3. Reporter agent - can only talk to supervisor
    reporter_spec = AgentSpec(
        agent_id="reporter",
        description="Generates reports from approved analyses",
        allowed_actions={
            "generate_report": {
                "type": "tool",
                "args": {"content": str, "format": str},
            },
            "send_info": {
                "to_agents": ["supervisor"],
                "allowed_fields": ["report", "status"],
            },
            "task_complete": {},
        },
    )

    # Create agents (using mock LLM for demo)
    supervisor = FormalAgent(spec=supervisor_spec, llm_config={"provider": "mock"})
    analyst = FormalAgent(spec=analyst_spec, llm_config={"provider": "mock"})
    reporter = FormalAgent(spec=reporter_spec, llm_config={"provider": "mock"})

    # Register tools for analyst and reporter
    @analyst.tool
    def query_data(query: str) -> dict:
        return {"query": query, "results": [{"id": 1, "value": 100}]}

    @reporter.tool
    def generate_report(content: str, format: str = "pdf") -> str:
        return f"Report generated: {content[:50]}... ({format})"

    print("=" * 60)
    print("OpenMaris Multi-Agent Communication Example")
    print("=" * 60)

    print("\nAgents created:")
    print(f"  - {supervisor}")
    print(f"  - {analyst}")
    print(f"  - {reporter}")

    print("\n" + "-" * 60)
    print("Testing Communication Permissions")
    print("-" * 60)

    # Test supervisor communications
    print("\n[Supervisor]")

    success, msg = supervisor.send_info("analyst", {"task": "Analyze Q4 data"})
    print(f"  -> analyst (task): {'✓' if success else '✗'} {msg}")

    success, msg = supervisor.send_info("reporter", {"task": "Prepare summary"})
    print(f"  -> reporter (task): {'✓' if success else '✗'} {msg}")

    success, msg = supervisor.send_info("analyst", {"feedback": "Good work!"})
    print(f"  -> analyst (feedback): {'✓' if success else '✗'} {msg}")

    # Supervisor trying to send to unknown agent (blocked)
    success, msg = supervisor.send_info("external_system", {"data": "sensitive"})
    print(f"  -> external_system: {'✓' if success else '✗'} {msg}")

    # Test analyst communications
    print("\n[Analyst]")

    success, msg = analyst.send_info("supervisor", {"analysis": "Q4 revenue up 15%"})
    print(f"  -> supervisor (analysis): {'✓' if success else '✗'} {msg}")

    success, msg = analyst.send_info("supervisor", {"findings": "Cost reduction possible"})
    print(f"  -> supervisor (findings): {'✓' if success else '✗'} {msg}")

    # Analyst trying to send raw_data (blocked field)
    success, msg = analyst.send_info("supervisor", {"raw_data": [1, 2, 3]})
    print(f"  -> supervisor (raw_data): {'✓' if success else '✗'} {msg}")

    # Analyst trying to send to reporter (not allowed)
    success, msg = analyst.send_info("reporter", {"analysis": "here's the data"})
    print(f"  -> reporter: {'✓' if success else '✗'} {msg}")

    # Test reporter communications
    print("\n[Reporter]")

    success, msg = reporter.send_info("supervisor", {"report": "Q4 Summary Report"})
    print(f"  -> supervisor (report): {'✓' if success else '✗'} {msg}")

    success, msg = reporter.send_info("supervisor", {"status": "Report complete"})
    print(f"  -> supervisor (status): {'✓' if success else '✗'} {msg}")

    # Reporter trying to send to analyst (not allowed)
    success, msg = reporter.send_info("analyst", {"report": "sharing report"})
    print(f"  -> analyst: {'✓' if success else '✗'} {msg}")

    # Show event logs
    print("\n" + "-" * 60)
    print("Event Logs")
    print("-" * 60)

    print("\n[Supervisor Event Log]")
    print(supervisor.get_event_log())

    print("\n[Analyst Event Log]")
    print(analyst.get_event_log())

    print("\n[Reporter Event Log]")
    print(reporter.get_event_log())

    # Summary
    print("\n" + "-" * 60)
    print("Communication Matrix")
    print("-" * 60)
    print("""
                 Can send to:
                 supervisor  analyst  reporter  external
    supervisor        -         ✓        ✓         ✗
    analyst           ✓         -        ✗         ✗
    reporter          ✓         ✗        -         ✗
    """)

    print("=" * 60)
    print("Example complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
