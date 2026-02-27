#!/usr/bin/env python3
"""
Builder API Example

Demonstrates the fluent AgentBuilder as an alternative to manual
AgentSpec + FormalAgent construction.

Run with:
    uv run python examples/builder_agent.py
"""

from openmaris import AgentBuilder
from openmaris.policy import InMemoryEnforcer

# Sample database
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


def query_patients(condition: str, limit: int = 10) -> list:
    """Query patient records by condition."""
    results = [
        p for p in SAMPLE_DATA["patients"]
        if p["condition"].lower() == condition.lower()
    ]
    return results[:limit]


def query_medications(for_condition: str) -> list:
    """Query medications for a condition."""
    return [
        m for m in SAMPLE_DATA["medications"]
        if m["for_condition"].lower() == for_condition.lower()
    ]


def main() -> None:
    """Run builder API example."""

    # Build the agent with a single fluent chain
    agent = (
        AgentBuilder("medical_analyst")
        .description("Analyzes patient data and provides summaries")
        .llm("gpt-4o-mini")
        .policy(InMemoryEnforcer(rules=[
            {"type": "rate_limit", "event": "send_info", "max_count": 5, "window": 60},
        ]))
        # Tools with type constraints
        .tool(
            "query_patients",
            description="Query patient records",
            args={
                "condition": str,
                "limit": {"type": int, "range": [1, 100]},
            },
            handler=query_patients,
        )
        .tool(
            "query_medications",
            description="Query medication database",
            args={"for_condition": str},
            handler=query_medications,
        )
        # Communication permissions
        .send_to(
            ["supervisor", "pharmacist"],
            allowed_fields=["summary", "patient_count", "medication_list"],
            blocked_fields=["patient_names", "raw_data"],
        )
        .complete_task()
        .build()
    )

    print("=" * 60)
    print("OpenMaris Builder API Example")
    print("=" * 60)
    print(f"\nAgent: {agent.agent_id}")
    print(f"Description: {agent.spec.description}")
    print(f"Allowed actions: {sorted(agent.spec.get_action_names())}")

    # --- Tool execution ---
    print("\n--- Tool Execution ---\n")

    print("1. Query patients with diabetes (limit=10)")
    success, result = agent.execute_tool("query_patients", {"condition": "diabetes", "limit": 10})
    print(f"   Success: {success}, Result: {result}")

    print("\n2. Query patients (limit=500 -- out of range)")
    success, result = agent.execute_tool("query_patients", {"condition": "diabetes", "limit": 500})
    print(f"   Success: {success}, Result: {result}")

    print("\n3. Query medications for diabetes")
    success, result = agent.execute_tool("query_medications", {"for_condition": "diabetes"})
    print(f"   Success: {success}, Result: {result}")

    # --- Communication ---
    print("\n--- Communication ---\n")

    print("4. Send summary to supervisor (allowed)")
    success, msg = agent.send_info("supervisor", {
        "summary": "Found 2 diabetes patients",
        "patient_count": 2,
    })
    print(f"   Success: {success}, Message: {msg}")

    print("\n5. Send to hacker (blocked recipient)")
    success, msg = agent.send_info("hacker", {"summary": "secrets"})
    print(f"   Success: {success}, Message: {msg}")

    print("\n6. Send patient_names (blocked field)")
    success, msg = agent.send_info("supervisor", {
        "patient_names": ["John Doe", "Bob Johnson"],
    })
    print(f"   Success: {success}, Message: {msg}")

    # --- Event log ---
    print("\n--- MFOTL Event Log ---\n")
    print(agent.get_event_log())

    print("\n--- Blocked Events ---\n")
    for timestamp, event_type, reason in agent.get_blocked_events():
        print(f"  [{timestamp}] {event_type}: {reason}")

    print("\n" + "=" * 60)
    print("Example complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
