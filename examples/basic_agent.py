#!/usr/bin/env python3
"""
Basic Agent Example

Demonstrates creating a simple FormalAgent with tool and communication controls.

Run with:
    uv run python examples/basic_agent.py
"""

import asyncio
from openmaris import FormalAgent, AgentSpec


# Sample database for demonstration
SAMPLE_DATA = {
    "patients": [
        {"id": 1, "name": "John Doe", "condition": "diabetes"},
        {"id": 2, "name": "Jane Smith", "condition": "hypertension"},
        {"id": 3, "name": "Bob Johnson", "condition": "diabetes"},
    ],
    "medications": [
        {"id": 1, "name": "Metformin", "for_condition": "diabetes"},
        {"id": 2, "name": "Lisinopril", "for_condition": "hypertension"},
    ],
}


def main():
    """Run basic agent example."""

    # 1. Define the agent specification
    # This controls what the agent is allowed to do
    spec = AgentSpec(
        agent_id="medical_analyst",
        description="Analyzes patient data and provides summaries",
        allowed_actions={
            # Tool action with type constraints
            "query_patients": {
                "type": "tool",
                "description": "Query patient records",
                "args": {
                    "condition": str,
                    "limit": {"type": int, "range": [1, 100]},
                },
            },
            "query_medications": {
                "type": "tool",
                "description": "Query medication database",
                "args": {
                    "for_condition": str,
                },
            },
            # Communication action with field-level control
            "send_info": {
                "to_agents": ["supervisor", "pharmacist"],
                "allowed_fields": ["summary", "patient_count", "medication_list"],
                "blocked_fields": ["patient_names", "raw_data"],
            },
            # Task completion signal
            "task_complete": {},
        },
    )

    # 2. Create the agent
    # Using mock client for this example (no API key needed)
    agent = FormalAgent(
        spec=spec,
        llm_config={"provider": "mock"},
    )

    # 3. Register tools
    @agent.tool
    def query_patients(condition: str, limit: int = 10) -> list:
        """Query patient records by condition."""
        results = [
            p for p in SAMPLE_DATA["patients"]
            if p["condition"].lower() == condition.lower()
        ]
        return results[:limit]

    @agent.tool
    def query_medications(for_condition: str) -> list:
        """Query medications for a condition."""
        return [
            m for m in SAMPLE_DATA["medications"]
            if m["for_condition"].lower() == for_condition.lower()
        ]

    print("=" * 60)
    print("OpenMaris Basic Agent Example")
    print("=" * 60)
    print(f"\nAgent: {agent.agent_id}")
    print(f"Description: {agent.spec.description}")
    print(f"Allowed actions: {list(agent.spec.get_action_names())}")

    # 4. Demonstrate tool execution through reference monitor
    print("\n--- Tool Execution Tests ---\n")

    # Test 1: Allowed tool call
    print("Test 1: Query patients with diabetes (limit=10)")
    success, result = agent.execute_tool("query_patients", {"condition": "diabetes", "limit": 10})
    print(f"  Success: {success}")
    print(f"  Result: {result}")

    # Test 2: Blocked tool call (limit out of range)
    print("\nTest 2: Query patients with diabetes (limit=500 - out of range)")
    success, result = agent.execute_tool("query_patients", {"condition": "diabetes", "limit": 500})
    print(f"  Success: {success}")
    print(f"  Result: {result}")

    # Test 3: Unknown tool (not registered)
    print("\nTest 3: Delete patients (not allowed)")
    success, result = agent.execute_tool("delete_patients", {"condition": "all"})
    print(f"  Success: {success}")
    print(f"  Result: {result}")

    # 5. Demonstrate send_info through reference monitor
    print("\n--- Communication Tests ---\n")

    # Test 4: Allowed communication
    print("Test 4: Send summary to supervisor (allowed)")
    success, msg = agent.send_info("supervisor", {
        "summary": "Found 2 diabetes patients",
        "patient_count": 2,
    })
    print(f"  Success: {success}")
    print(f"  Message: {msg}")

    # Test 5: Blocked recipient
    print("\nTest 5: Send to hacker (blocked recipient)")
    success, msg = agent.send_info("hacker", {"summary": "secrets"})
    print(f"  Success: {success}")
    print(f"  Message: {msg}")

    # Test 6: Blocked field
    print("\nTest 6: Send patient_names to supervisor (blocked field)")
    success, msg = agent.send_info("supervisor", {
        "patient_names": ["John Doe", "Bob Johnson"],
    })
    print(f"  Success: {success}")
    print(f"  Message: {msg}")

    # 6. Show event log
    print("\n--- MFOTL Event Log ---\n")
    print(agent.get_event_log())

    # 7. Show blocked events
    print("\n--- Blocked Events ---\n")
    for timestamp, event_type, reason in agent.get_blocked_events():
        print(f"  [{timestamp}] {event_type}: {reason}")

    print("\n" + "=" * 60)
    print("Example complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
