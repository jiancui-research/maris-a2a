"""
A2A Client Example (using a2a-sdk)

Demonstrates sending tasks to a remote A2A agent,
with all messages validated through the local Reference Monitor
BEFORE making any network calls.

Usage:
    # First, start the server in another terminal:
    uv run python examples/a2a_jsonrpc_server.py

    # Then run the client:
    uv run python examples/a2a_jsonrpc_client.py
"""

import asyncio
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AAgentBinder, A2AClient


async def verified_client_example():
    """Example using A2AAgentBinder with formal verification."""
    print("=== Verified A2A Client (with Reference Monitor) ===\n")

    # 1. Create local agent with policy constraints
    spec = AgentSpec(
        agent_id="coordinator",
        description="Coordinator that delegates to analyst",
        allowed_actions={
            "send_info": {
                "to_agents": ["analyst"],  # Can only talk to analyst
                "allowed_fields": ["task", "input"],  # Can only send these fields
            },
            "task_complete": {},
        },
    )
    local_agent = FormalAgent(spec=spec)

    # 2. Bind remote A2A agent (auto-discovers via Agent Card)
    binder = A2AAgentBinder(local_agent)

    try:
        remote = await binder.bind_agent(
            "http://localhost:9999",
            alias="analyst",
        )

        print(f"Bound remote agent: {remote.agent_id}")
        print(f"  URL: {remote.url}")
        caps = await remote.get_capabilities()
        print(f"  Skills: {[c['name'] for c in caps]}")
        print()

        # 3. Send task (validated through reference monitor)
        print("Sending task: 'Analyze Q4 revenue data'...")
        success, result = await remote.send_task(
            "Analyze Q4 revenue data",
            input_data={"quarter": "Q4", "year": 2024},
            wait=False,  # Don't wait (server may not have LLM configured)
        )

        if success:
            print(f"  Task ID: {result.id}")
            print(f"  Status: {result.status}")
        else:
            print(f"  Blocked: {result.error}")
        print()

        # 4. Try sending to unauthorized agent (should be blocked)
        print("Trying to send to unauthorized agent 'hacker'...")
        blocked_success, blocked_result = local_agent.send_info(
            "hacker",
            {"task": "steal data"},
        )
        print(f"  Allowed: {blocked_success}")
        if not blocked_success:
            print(f"  Reason: {blocked_result}")
        print()

        # 5. Show event log
        print("MFOTL Event Log:")
        print(local_agent.get_event_log())
        print()

        if local_agent.get_blocked_events():
            print("Blocked Events:")
            for ts, event, reason in local_agent.get_blocked_events():
                print(f"  @{ts}: {event} - {reason}")

    except Exception as e:
        print(f"Connection error: {e}")
        print("Make sure the server is running: uv run python examples/a2a_jsonrpc_server.py")

    await binder.close()


async def simple_client_example():
    """Example using standalone A2AClient (no verification)."""
    print("\n=== Simple A2A Client (no verification) ===\n")

    client = A2AClient("http://localhost:9999")

    try:
        # Get agent card
        card = await client.get_agent_card()
        print(f"Agent: {card.name}")
        print(f"Skills: {[s.name for s in card.skills]}")
        print(f"Capabilities: streaming={card.capabilities.streaming if card.capabilities else 'N/A'}")
        print()

        # Send task
        print("Sending task...")
        result = await client.send_task(
            "Summarize the latest data",
            wait=False,
        )
        print(f"  Task ID: {result.id}")
        print(f"  Status: {result.status}")

    except Exception as e:
        print(f"Connection error: {e}")
        print("Make sure the server is running: uv run python examples/a2a_jsonrpc_server.py")


async def main():
    await verified_client_example()
    await simple_client_example()


if __name__ == "__main__":
    asyncio.run(main())
