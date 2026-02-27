#!/usr/bin/env python3
"""
MFOTL Policy Demo — End-to-End Allow/Block Behavior

Demonstrates the full MFOTL policy flow:
  1. Define an agent with AgentSpec
  2. Generate MFOTL signature from the spec
  3. Create temporal policies (InMemoryEnforcer rules)
  4. See BLOCK and ALLOW behavior in action

Scenario: Healthcare data system where:
  - Patient data must be queried before it can be exported
  - Patient data must be queried before it can be sent to other agents
  - Exports are rate-limited to prevent bulk exfiltration

No API key needed — uses mock LLM provider.

Run with:
    uv run python examples/mfotl_policy_demo.py
"""

from openmaris import FormalAgent, AgentSpec
from openmaris.policy import InMemoryEnforcer, MFOTLPolicy, generate_signature_from_spec
from openmaris.policy.mfotl import generate_signature


def main():
    # ── Step 1: Define the agent ────────────────────────────────────
    spec = AgentSpec(
        agent_id="data_analyst",
        description="Queries and exports patient data under policy controls",
        allowed_actions={
            "query_patients": {
                "type": "tool",
                "args": {
                    "condition": str,
                    "limit": {"type": int, "range": [1, 100]},
                },
            },
            "export_records": {
                "type": "tool",
                "args": {
                    "format": str,
                    "limit": {"type": int, "range": [1, 500]},
                },
            },
            "send_info": {
                "to_agents": ["supervisor"],
                "allowed_fields": ["summary", "patient_count"],
                "blocked_fields": ["raw_data", "patient_names"],
            },
            "task_complete": {},
        },
    )

    # ── Step 2: Generate MFOTL signature ────────────────────────────
    predicates = generate_signature_from_spec(spec)
    signature = generate_signature(predicates)

    print("=" * 64)
    print("  OpenMaris — MFOTL Policy Demo")
    print("=" * 64)

    print("\n── Generated MFOTL Signature ──\n")
    print(signature)

    # ── Step 3: Show equivalent MFOTL formula ───────────────────────
    policy = MFOTLPolicy("""
        # Data Accuracy: exporting requires a recent query
        ALWAYS (
            export_records(agent, format, limit)
            IMPLIES
            ONCE[0,300] query_patients(agent, condition, limit)
        )
    """)
    valid, msg = policy.validate()

    print("\n── MFOTL Policy Formula ──\n")
    print(f"  {policy.get_formula()}")
    print(f"  Valid: {valid} ({msg})")

    # ── Step 4: Create enforcer with matching rules ─────────────────
    rules = [
        {
            "type": "requires_predecessor",
            "event": "export_records",
            "predecessor": "query_patients",
            "window": 300,
        },
        {
            "type": "requires_predecessor",
            "event": "send_info",
            "predecessor": "query_patients",
            "window": 300,
        },
        {
            "type": "rate_limit",
            "event": "export_records",
            "max_count": 3,
            "window": 60,
        },
    ]
    enforcer = InMemoryEnforcer(rules=rules)

    # ── Step 5: Create agent with enforcer ──────────────────────────
    agent = FormalAgent(
        spec=spec,
        llm_config={"provider": "mock"},
        policy_enforcer=enforcer,
    )

    @agent.tool
    def query_patients(condition: str, limit: int = 10) -> list:
        return [{"id": 1, "name": "Alice", "condition": condition}]

    @agent.tool
    def export_records(format: str, limit: int = 100) -> dict:
        return {"exported": limit, "format": format}

    # ── Scenario A: BLOCK — export without querying first ───────────
    print("\n── Scenario A: Export without querying first ──\n")
    success, result = agent.execute_tool("export_records", {"format": "csv", "limit": 50})
    print(f"  export_records → {'ALLOW' if success else 'BLOCK'}")
    print(f"  Reason: {result}")

    # ── Scenario B: ALLOW — query first, then export ────────────────
    print("\n── Scenario B: Query first, then export ──\n")
    success, result = agent.execute_tool("query_patients", {"condition": "diabetes", "limit": 10})
    print(f"  query_patients → {'ALLOW' if success else 'BLOCK'}")
    print(f"  Result: {result}")

    success, result = agent.execute_tool("export_records", {"format": "csv", "limit": 50})
    print(f"  export_records → {'ALLOW' if success else 'BLOCK'}")
    print(f"  Result: {result}")

    # ── Scenario C: ALLOW — send allowed fields to supervisor ───────
    print("\n── Scenario C: Send allowed fields to supervisor ──\n")
    success, msg = agent.send_info("supervisor", {"summary": "2 patients found", "patient_count": 2})
    print(f"  send_info(supervisor, summary+count) → {'ALLOW' if success else 'BLOCK'}")
    print(f"  Result: {msg}")

    # ── Scenario D: BLOCK — send blocked fields ─────────────────────
    print("\n── Scenario D: Send blocked fields ──\n")
    success, msg = agent.send_info("supervisor", {"raw_data": "[PII data]"})
    print(f"  send_info(supervisor, raw_data) → {'ALLOW' if success else 'BLOCK'}")
    print(f"  Reason: {msg}")

    # ── Scenario E: BLOCK — send to unauthorized recipient ──────────
    print("\n── Scenario E: Send to unauthorized recipient ──\n")
    success, msg = agent.send_info("external_api", {"summary": "data"})
    print(f"  send_info(external_api) → {'ALLOW' if success else 'BLOCK'}")
    print(f"  Reason: {msg}")

    # ── Scenario F: BLOCK — exceed rate limit ───────────────────────
    # Reset enforcer history so prior exports don't count toward limit
    enforcer.clear()
    print("\n── Scenario F: Exceed export rate limit (3/min) ──\n")
    for i in range(4):
        agent.execute_tool("query_patients", {"condition": f"test{i}", "limit": 5})
        success, result = agent.execute_tool("export_records", {"format": "json", "limit": 10})
        print(f"  export #{i+1} → {'ALLOW' if success else 'BLOCK'}: {result}")

    # ── Print event log and blocked events ──────────────────────────
    print("\n── MFOTL Event Log ──\n")
    print(agent.get_event_log())

    print("\n── Blocked Events ──\n")
    for ts, event_type, reason in agent.get_blocked_events():
        print(f"  [{ts}] {event_type}: {reason}")

    print("\n" + "=" * 64)
    print("  Demo complete!")
    print("=" * 64)


if __name__ == "__main__":
    main()
