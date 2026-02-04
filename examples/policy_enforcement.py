#!/usr/bin/env python3
"""
Policy Enforcement Example

Demonstrates MFOTL temporal policy enforcement using InMemoryEnforcer.

Scenario: Healthcare data system where:
- Patient data must be queried before it can be sent
- Rate limiting prevents excessive data exports

Run with:
    uv run python examples/policy_enforcement.py
"""

from openmaris import FormalAgent, AgentSpec
from openmaris.policy import InMemoryEnforcer


def main():
    """Run policy enforcement example."""

    # Define temporal rules
    rules = [
        # Rule 1: Must query patient data before sending it
        {
            "type": "requires_predecessor",
            "event": "send_info",
            "predecessor": "query_patients",
            "window": 300,  # 5 minutes
        },
        # Rule 2: Rate limit: max 5 data exports per minute
        {
            "type": "rate_limit",
            "event": "send_info",
            "max_count": 5,
            "window": 60,
        },
    ]

    # Create policy enforcer
    enforcer = InMemoryEnforcer(rules=rules)

    # Create agent spec
    spec = AgentSpec(
        agent_id="data_analyst",
        description="Analyzes and exports patient data",
        allowed_actions={
            "query_patients": {
                "type": "tool",
                "args": {"condition": str},
            },
            "send_info": {
                "to_agents": ["supervisor", "external_system"],
            },
            "task_complete": {},
        },
    )

    # Create agent with policy enforcer
    agent = FormalAgent(
        spec=spec,
        llm_config={"provider": "mock"},
        policy_enforcer=enforcer,
    )

    # Register tools
    @agent.tool
    def query_patients(condition: str) -> list:
        return [{"id": 1, "condition": condition}]

    print("=" * 60)
    print("OpenMaris Policy Enforcement Example")
    print("=" * 60)

    print("\nPolicies in effect:")
    print("  1. Must query patients before sending data (5 min window)")
    print("  2. Max 5 data exports per minute")

    print("\n" + "-" * 60)
    print("Scenario 1: Trying to send data without querying first")
    print("-" * 60)

    # Try to send data without querying first (should fail)
    success, msg = agent.send_info("supervisor", {"patient_data": "some data"})
    print(f"\nsend_info without query: {'✓' if success else '✗'}")
    print(f"  Result: {msg}")

    print("\n" + "-" * 60)
    print("Scenario 2: Query first, then send data")
    print("-" * 60)

    # First query the data
    success, result = agent.execute_tool("query_patients", {"condition": "diabetes"})
    print(f"\nquery_patients: {'✓' if success else '✗'}")
    print(f"  Result: {result}")

    # Now send data (should succeed)
    success, msg = agent.send_info("supervisor", {"patient_data": "diabetes patients"})
    print(f"\nsend_info after query: {'✓' if success else '✗'}")
    print(f"  Result: {msg}")

    print("\n" + "-" * 60)
    print("Scenario 3: Testing rate limits")
    print("-" * 60)

    # Send multiple messages to test rate limit
    print("\nSending multiple messages (rate limit: 5/minute)...")

    for i in range(7):
        # Query before each send to satisfy predecessor rule
        agent.execute_tool("query_patients", {"condition": f"test{i}"})

        success, msg = agent.send_info("external_system", {"export": f"batch_{i}"})
        status = "✓" if success else "✗"
        print(f"  Message {i+1}: {status} - {msg}")

    print("\n" + "-" * 60)
    print("Event Log (MFOTL format)")
    print("-" * 60)
    print(agent.get_event_log())

    print("\n" + "-" * 60)
    print("Blocked Events")
    print("-" * 60)
    for ts, event_type, reason in agent.get_blocked_events():
        print(f"  [{ts}] {event_type}: {reason}")

    print("\n" + "=" * 60)
    print("Example complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
