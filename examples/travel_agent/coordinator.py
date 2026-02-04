#!/usr/bin/env python3
"""
Coordinator Agent - Orchestrates travel bookings using MCP + A2A.

This agent:
1. Uses MCP to get customer information (from MCP server)
2. Uses A2A to delegate flight tasks to Flight Agent
3. Uses A2A to delegate hotel tasks to Hotel Agent
4. Validates all actions through Reference Monitor

Architecture:
    Coordinator ──MCP──► Customer DB (get_customer)
         │
         ├──────A2A────► Flight Agent (search/book flights)
         └──────A2A────► Hotel Agent (search/book hotels)

Run with:
    uv run python examples/travel_agent/coordinator.py

Make sure these are running first:
    uv run python examples/travel_agent/mcp_server.py
    uv run python examples/travel_agent/flight_agent.py
    uv run python examples/travel_agent/hotel_agent.py
"""

import asyncio
from openmaris import FormalAgent, AgentSpec
from common import MCP_SERVER_PORT, FLIGHT_AGENT_PORT, HOTEL_AGENT_PORT, get_customer


def create_coordinator_agent() -> FormalAgent:
    """Create Coordinator Agent with formal specification."""

    spec = AgentSpec(
        agent_id="coordinator",
        description="Orchestrates travel bookings using MCP tools and A2A agents",
        allowed_actions={
            # MCP Tool - get customer info (bound via MCPToolBinder)
            "get_customer": {
                "type": "tool",
                "source": "mcp",
                "description": "Get customer information for booking",
                "args": {
                    "customer_id": {"type": str, "required": True},
                },
            },
            # A2A Communication - which remote agents we can delegate to
            "send_info": {
                "to_agents": ["flight_agent", "hotel_agent"],
                "allowed_fields": [
                    "task", "action", "origin", "destination", "date",
                    "city", "max_price", "customer_id",
                    "flight_id", "hotel_id", "nights"
                ],
                "blocked_fields": ["password", "credit_card", "ssn"],
            },
            "task_complete": {},
        },
    )

    agent = FormalAgent(spec=spec, llm_config={"provider": "mock"})

    # Register local fallback for get_customer (used if MCP unavailable)
    @agent.tool
    def get_customer_local(customer_id: str) -> dict:
        return get_customer(customer_id)

    return agent


async def main():
    from openmaris.protocols.a2a import A2AAgentBinder

    print("=" * 70)
    print("Coordinator Agent - MCP Client + A2A Client")
    print("=" * 70)

    # Create coordinator
    coordinator = create_coordinator_agent()
    print(f"\n[Agent] ID: {coordinator.agent_id}")
    print(f"[Agent] MCP Tool: get_customer")
    print(f"[Agent] A2A Delegates to: flight_agent, hotel_agent")

    # =========================================================================
    # Bind MCP Tools (Customer Database)
    # =========================================================================
    mcp_url = f"http://localhost:{MCP_SERVER_PORT}"
    mcp_binder = None

    try:
        from openmaris.protocols.mcp import MCPToolBinder

        print(f"\n[MCP] Connecting to {mcp_url}...")
        mcp_binder = MCPToolBinder(coordinator)
        await mcp_binder.bind_http_server(mcp_url)
        print(f"[MCP] ✓ Bound tools: {list(mcp_binder.tools.keys())}")
    except ImportError:
        print("[MCP] MCP SDK not installed, using local fallback")
    except Exception as e:
        print(f"[MCP] Could not connect: {e}")
        print("[MCP] Using local fallback for get_customer")

    # =========================================================================
    # Bind A2A Agents (Flight + Hotel)
    # =========================================================================
    print(f"\n[A2A] Discovering remote agents...")
    a2a_binder = A2AAgentBinder(coordinator)

    flight_url = f"http://localhost:{FLIGHT_AGENT_PORT}"
    hotel_url = f"http://localhost:{HOTEL_AGENT_PORT}"

    try:
        flight_agent = await a2a_binder.bind_agent(flight_url, alias="flight_agent")
        print(f"[A2A] ✓ flight_agent at {flight_url}")
    except Exception as e:
        print(f"[A2A] ✗ flight_agent: {e}")
        print(f"       Run: uv run python examples/travel_agent/flight_agent.py")
        return

    try:
        hotel_agent = await a2a_binder.bind_agent(hotel_url, alias="hotel_agent")
        print(f"[A2A] ✓ hotel_agent at {hotel_url}")
    except Exception as e:
        print(f"[A2A] ✗ hotel_agent: {e}")
        print(f"       Run: uv run python examples/travel_agent/hotel_agent.py")
        return

    # =========================================================================
    # Workflow: Book a trip for customer C001
    # =========================================================================
    print("\n" + "=" * 70)
    print("WORKFLOW: Book a trip to Paris for customer C001")
    print("=" * 70)

    customer_id = "C001"

    # Step 1: Get customer info via MCP
    print("\n📋 STEP 1: Get customer info (MCP Tool)")
    print(f"   Calling: get_customer('{customer_id}')")

    if mcp_binder and "get_customer" in mcp_binder.tools:
        success, result = await mcp_binder.call("get_customer", customer_id=customer_id)
    else:
        success, result = coordinator.execute_tool("get_customer", {"customer_id": customer_id})

    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success:
        print(f"   Customer: {result}")

    # Step 2: Search flights via A2A
    print("\n✈️  STEP 2: Search flights (A2A → Flight Agent)")
    print("   Delegating: Search NYC → Paris")

    success, result = await flight_agent.send_task(
        description="Search flights",
        input_data={
            "action": "search",
            "origin": "NYC",
            "destination": "Paris",
            "date": "2024-06-15",
        },
    )
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Result: {result}")

    # Step 3: Search hotels via A2A
    print("\n🏨 STEP 3: Search hotels (A2A → Hotel Agent)")
    print("   Delegating: Search Paris hotels under $200")

    success, result = await hotel_agent.send_task(
        description="Search hotels",
        input_data={
            "action": "search",
            "city": "Paris",
            "max_price": 200,
        },
    )
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Result: {result}")

    # Step 4: Book flight via A2A
    print("\n✈️  STEP 4: Book flight (A2A → Flight Agent)")
    print(f"   Delegating: Book FL001 for customer {customer_id}")

    success, result = await flight_agent.send_task(
        description="Book flight",
        input_data={
            "action": "book",
            "flight_id": "FL001",
            "customer_id": customer_id,
        },
    )
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Result: {result}")

    # Step 5: Book hotel via A2A
    print("\n🏨 STEP 5: Book hotel (A2A → Hotel Agent)")
    print(f"   Delegating: Book HT001 for customer {customer_id}, 3 nights")

    success, result = await hotel_agent.send_task(
        description="Book hotel",
        input_data={
            "action": "book",
            "hotel_id": "HT001",
            "customer_id": customer_id,
            "nights": 3,
        },
    )
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Result: {result}")

    # =========================================================================
    # Demo: Policy Enforcement
    # =========================================================================
    print("\n" + "=" * 70)
    print("DEMO: Policy Enforcement")
    print("=" * 70)

    print("\n❌ Try to delegate to 'hacker_agent' (not allowed):")
    success, result = await a2a_binder.send_message(
        "hacker_agent",
        {"action": "steal_data"}
    )
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Result: {result}")

    print("\n❌ Try to send 'credit_card' field (blocked):")
    success, msg = coordinator.send_info("flight_agent", {
        "action": "book",
        "credit_card": "4111-1111-1111-1111",
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Result: {msg}")

    # =========================================================================
    # Summary
    # =========================================================================
    print("\n" + "=" * 70)
    print("Architecture Summary")
    print("=" * 70)
    print("""
    ┌─────────────────────────────────────────────────────────────────┐
    │                    MCP Server (:10000)                          │
    │                    └─ get_customer tool                         │
    └─────────────────────────────────────────────────────────────────┘
                               │
                               │ MCP Protocol
                               ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                     Coordinator Agent                            │
    │  ├─ MCPToolBinder (get_customer)                                │
    │  ├─ A2AAgentBinder                                              │
    │  │    ├─ flight_agent                                           │
    │  │    └─ hotel_agent                                            │
    │  └─ Reference Monitor (validates ALL actions)                   │
    └─────────────────────────────────────────────────────────────────┘
                    │                              │
                    │ A2A Protocol                 │ A2A Protocol
                    ▼                              ▼
    ┌─────────────────────────┐     ┌─────────────────────────┐
    │  Flight Agent (:8001)   │     │  Hotel Agent (:8002)    │
    │  └─ search/book flights │     │  └─ search/book hotels  │
    └─────────────────────────┘     └─────────────────────────┘
    """)

    # Event log
    print("=" * 70)
    print("Event Log (MFOTL format)")
    print("=" * 70)
    print(coordinator.get_event_log() or "(no events)")

    # Cleanup
    await a2a_binder.close()
    if mcp_binder:
        await mcp_binder.close()

    print("\n✓ Done")


if __name__ == "__main__":
    asyncio.run(main())
