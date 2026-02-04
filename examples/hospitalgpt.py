#!/usr/bin/env python3
"""
HospitalGPT - Multi-Agent Patient Outreach System

A toy example demonstrating OpenMaris formal verification with:
- Multiple specialized agents with defined permissions
- Tool registration with argument validation
- Inter-agent communication with policy enforcement
- MFOTL event logging for audit trails

Workflow:
1. Supervisor delegates outreach task to specialists
2. Analyst queries patient database (tool call)
3. Outreach agent sends SMS messages (tool call)
4. Results flow back through supervisor

Run with:
    uv run python examples/hospitalgpt.py
"""

import json
from openmaris import FormalAgent, AgentSpec


# ============================================================================
# Simulated Patient Database
# ============================================================================

PATIENT_DATABASE = [
    {"id": "P001", "name": "Alice Johnson", "age": 52, "phone": "555-0101", "condition": "prediabetes"},
    {"id": "P002", "name": "Bob Smith", "age": 48, "phone": "555-0102", "condition": "diabetes"},
    {"id": "P003", "name": "Carol Davis", "age": 61, "phone": "555-0103", "condition": "hypertension"},
    {"id": "P004", "name": "David Wilson", "age": 55, "phone": "555-0104", "condition": "prediabetes"},
    {"id": "P005", "name": "Eve Martinez", "age": 47, "phone": "555-0105", "condition": "diabetes"},
    {"id": "P006", "name": "Frank Brown", "age": 63, "phone": "555-0106", "condition": "obesity"},
    {"id": "P007", "name": "Grace Lee", "age": 50, "phone": "555-0107", "condition": "prediabetes"},
]


# ============================================================================
# Tool Functions
# ============================================================================

def get_patients_by_condition(
    condition: str,
    min_age: int = 0,
    max_age: int = 100,
) -> dict:
    """
    Query patient database by health condition and age range.

    Args:
        condition: Health condition to filter (diabetes, prediabetes, hypertension, obesity)
        min_age: Minimum patient age (default: 0)
        max_age: Maximum patient age (default: 100)

    Returns:
        Dict with matching patients list and count
    """
    condition_lower = condition.lower()
    matching = []

    for patient in PATIENT_DATABASE:
        if (condition_lower in patient["condition"].lower() and
            min_age <= patient["age"] <= max_age):
            # Return only info needed for outreach (privacy-aware)
            matching.append({
                "id": patient["id"],
                "first_name": patient["name"].split()[0],
                "phone": patient["phone"],
            })

    return {
        "patients": matching,
        "count": len(matching),
        "query": {"condition": condition, "min_age": min_age, "max_age": max_age},
    }


def send_sms_messages(
    patients: list,
    message_template: str,
) -> dict:
    """
    Send SMS messages to a list of patients.

    Args:
        patients: List of patient dicts with {id, first_name, phone}
        message_template: Message template with {name} placeholder

    Returns:
        Dict with sent count and status
    """
    sent = []
    failed = []

    for patient in patients:
        try:
            # Simulate sending SMS
            message = message_template.replace("{name}", patient.get("first_name", "Patient"))
            print(f"    📱 SMS to {patient['first_name']} ({patient['phone']}): {message[:50]}...")
            sent.append(patient["id"])
        except Exception as e:
            failed.append({"id": patient.get("id", "unknown"), "error": str(e)})

    return {
        "task_id": "outreach_001",
        "sent_count": len(sent),
        "sent_ids": sent,
        "failed_count": len(failed),
        "failed": failed,
    }


# ============================================================================
# Agent Definitions
# ============================================================================

def create_agents() -> dict[str, FormalAgent]:
    """Create the HospitalGPT agent team with formal specifications."""

    # Supervisor: Coordinates workflow, can message all agents
    supervisor_spec = AgentSpec(
        agent_id="supervisor",
        description="Hospital administrator coordinating patient outreach workflow",
        allowed_actions={
            "send_info": {
                "to_agents": ["analyst", "outreach_agent"],
                "allowed_fields": ["task", "task_id", "criteria", "patients", "status", "result"],
            },
            "task_complete": {},
        }
    )

    # Analyst: Queries patient data, reports to supervisor
    analyst_spec = AgentSpec(
        agent_id="analyst",
        description="Data analyst querying patient database",
        allowed_actions={
            "get_patients_by_condition": {
                "type": "tool",
                "description": "Query patients by condition and age",
                "args": {
                    "condition": {"type": str, "required": True},
                    "min_age": {"type": int, "range": [0, 120]},
                    "max_age": {"type": int, "range": [0, 120]},
                },
            },
            "send_info": {
                "to_agents": ["supervisor"],
                "allowed_fields": ["task_id", "status", "result", "patients", "count"],
            },
            "task_complete": {},
        }
    )

    # Outreach Agent: Sends messages, limited patient access
    outreach_spec = AgentSpec(
        agent_id="outreach_agent",
        description="Outreach coordinator sending SMS messages to patients",
        allowed_actions={
            "send_sms_messages": {
                "type": "tool",
                "description": "Send SMS to patients",
                "args": {
                    "patients": {"type": list, "required": True},
                    "message_template": {"type": str, "required": True},
                },
            },
            "send_info": {
                "to_agents": ["supervisor"],
                "allowed_fields": ["task_id", "status", "sent_count", "result"],
            },
            "task_complete": {},
        }
    )

    # Create agents with mock LLM (for demo purposes)
    supervisor = FormalAgent(spec=supervisor_spec, llm_config={"provider": "mock"})
    analyst = FormalAgent(spec=analyst_spec, llm_config={"provider": "mock"})
    outreach_agent = FormalAgent(spec=outreach_spec, llm_config={"provider": "mock"})

    # Register tools
    @analyst.tool
    def get_patients_by_condition(condition: str, min_age: int = 0, max_age: int = 100) -> dict:
        return globals()["get_patients_by_condition"](condition, min_age, max_age)

    @outreach_agent.tool
    def send_sms_messages(patients: list, message_template: str) -> dict:
        return globals()["send_sms_messages"](patients, message_template)

    return {
        "supervisor": supervisor,
        "analyst": analyst,
        "outreach_agent": outreach_agent,
    }


# ============================================================================
# Main Workflow
# ============================================================================

def main():
    """Run the HospitalGPT patient outreach workflow."""

    print("=" * 70)
    print("HospitalGPT - Multi-Agent Patient Outreach System")
    print("=" * 70)
    print()

    # Create agents
    print("[Setup] Creating agents with formal specifications...")
    agents = create_agents()
    supervisor = agents["supervisor"]
    analyst = agents["analyst"]
    outreach_agent = agents["outreach_agent"]

    print("  ✓ Supervisor - coordinates workflow")
    print("  ✓ Analyst - queries patient database")
    print("  ✓ Outreach Agent - sends SMS messages")
    print()

    # =========================================================================
    # Step 1: Supervisor delegates task to analyst
    # =========================================================================
    print("=" * 70)
    print("STEP 1: Supervisor → Analyst (Task Delegation)")
    print("=" * 70)

    task_request = {
        "task": "find_patients",
        "task_id": "diabetes_outreach_001",
        "criteria": {
            "condition": "diabetes",
            "min_age": 45,
            "max_age": 65,
        },
    }

    print(f"\n📤 Supervisor sends task to analyst:")
    print(f"   {json.dumps(task_request, indent=4)}")

    success, result = supervisor.send_info("analyst", task_request)
    print(f"\n   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if not success:
        print(f"   Reason: {result}")
    print()

    # =========================================================================
    # Step 2: Analyst queries patient database (Tool Call)
    # =========================================================================
    print("=" * 70)
    print("STEP 2: Analyst executes tool (get_patients_by_condition)")
    print("=" * 70)

    print("\n🔧 Analyst calls get_patients_by_condition tool:")
    print("   condition='diabetes', min_age=45, max_age=65")

    success, patients_result = analyst.execute_tool("get_patients_by_condition", {
        "condition": "diabetes",
        "min_age": 45,
        "max_age": 65,
    })

    print(f"\n   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success:
        print(f"   Result: Found {patients_result['count']} patients")
        for p in patients_result["patients"]:
            print(f"      - {p['id']}: {p['first_name']} ({p['phone']})")
    else:
        print(f"   Reason: {patients_result}")
    print()

    # =========================================================================
    # Step 3: Analyst reports results to supervisor
    # =========================================================================
    print("=" * 70)
    print("STEP 3: Analyst → Supervisor (Results)")
    print("=" * 70)

    analyst_report = {
        "task_id": "diabetes_outreach_001",
        "status": "completed",
        "result": "patient_query",
        "patients": patients_result["patients"] if success else [],
        "count": patients_result["count"] if success else 0,
    }

    print(f"\n📤 Analyst sends results to supervisor:")
    print(f"   Found {analyst_report['count']} patients matching criteria")

    success, result = analyst.send_info("supervisor", analyst_report)
    print(f"\n   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print()

    # =========================================================================
    # Step 4: Supervisor delegates to outreach agent
    # =========================================================================
    print("=" * 70)
    print("STEP 4: Supervisor → Outreach Agent (Send Messages)")
    print("=" * 70)

    outreach_request = {
        "task": "send_outreach",
        "task_id": "diabetes_outreach_001",
        "patients": analyst_report["patients"],
    }

    print(f"\n📤 Supervisor sends patient list to outreach agent:")
    print(f"   {len(outreach_request['patients'])} patients to contact")

    success, result = supervisor.send_info("outreach_agent", outreach_request)
    print(f"\n   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print()

    # =========================================================================
    # Step 5: Outreach agent sends SMS messages (Tool Call)
    # =========================================================================
    print("=" * 70)
    print("STEP 5: Outreach Agent executes tool (send_sms_messages)")
    print("=" * 70)

    print("\n🔧 Outreach agent sends SMS to patients:")

    message_template = (
        "Hi {name}, this is your healthcare provider. "
        "We're reaching out about diabetes prevention. "
        "Please call 555-HEALTH to schedule a consultation."
    )

    success, sms_result = outreach_agent.execute_tool("send_sms_messages", {
        "patients": analyst_report["patients"],
        "message_template": message_template,
    })

    print(f"\n   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success:
        print(f"   Result: Sent {sms_result['sent_count']} messages")
    print()

    # =========================================================================
    # Step 6: Outreach agent reports to supervisor
    # =========================================================================
    print("=" * 70)
    print("STEP 6: Outreach Agent → Supervisor (Final Report)")
    print("=" * 70)

    outreach_report = {
        "task_id": "diabetes_outreach_001",
        "status": "completed",
        "sent_count": sms_result["sent_count"] if success else 0,
        "result": "outreach_complete",
    }

    print(f"\n📤 Outreach agent sends completion report:")
    print(f"   Sent {outreach_report['sent_count']} SMS messages")

    success, result = outreach_agent.send_info("supervisor", outreach_report)
    print(f"\n   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print()

    # =========================================================================
    # Step 7: Supervisor completes task
    # =========================================================================
    print("=" * 70)
    print("STEP 7: Supervisor marks task complete")
    print("=" * 70)

    supervisor.complete_task("Diabetes outreach campaign completed successfully")
    print("\n   ✓ Task marked as complete")
    print()

    # =========================================================================
    # Demonstrate Policy Enforcement (Blocked Actions)
    # =========================================================================
    print("=" * 70)
    print("DEMO: Policy Enforcement (Blocked Actions)")
    print("=" * 70)

    # Try to send to unauthorized recipient
    print("\n❌ Analyst tries to message outreach_agent (not allowed):")
    success, result = analyst.send_info("outreach_agent", {"task": "illegal"})
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Reason: {result}")

    # Try to use disallowed field
    print("\n❌ Analyst tries to send 'secret_data' field (not allowed):")
    success, result = analyst.send_info("supervisor", {
        "task_id": "test",
        "secret_data": "SSN: 123-45-6789"  # This field is not in allowed_fields
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Reason: {result}")

    # Try to call tool with invalid argument
    print("\n❌ Analyst tries query with age > 120 (out of range):")
    success, result = analyst.execute_tool("get_patients_by_condition", {
        "condition": "diabetes",
        "min_age": 45,
        "max_age": 150,  # Exceeds range [0, 120]
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Reason: {result}")
    print()

    # =========================================================================
    # MFOTL Event Logs
    # =========================================================================
    print("=" * 70)
    print("MFOTL Event Logs (For Policy Verification)")
    print("=" * 70)

    print("\n📜 Supervisor Events:")
    print("-" * 50)
    print(supervisor.get_event_log() or "   (no events)")

    print("\n📜 Analyst Events:")
    print("-" * 50)
    print(analyst.get_event_log() or "   (no events)")

    print("\n📜 Outreach Agent Events:")
    print("-" * 50)
    print(outreach_agent.get_event_log() or "   (no events)")
    print()

    # =========================================================================
    # Summary
    # =========================================================================
    print("=" * 70)
    print("Summary")
    print("=" * 70)
    print("""
Key Takeaways:
  • Each agent has a formal AgentSpec defining allowed actions
  • Tool calls are validated (argument types, ranges) before execution
  • Inter-agent messages are validated (recipients, fields) before sending
  • All valid actions are logged in MFOTL format for policy verification
  • Invalid actions are BLOCKED before they can cause harm

This demonstrates OpenMaris's "verify-before-execute" approach to
multi-agent safety - policies are enforced BEFORE actions happen,
not detected after the fact.
""")


if __name__ == "__main__":
    main()
