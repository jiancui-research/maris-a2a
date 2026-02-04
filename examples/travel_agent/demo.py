#!/usr/bin/env python3
"""
Travel Agent Demo - Shows A2A + MCP concepts without running servers.

Architecture demonstrated:
    Coordinator ──MCP──► Customer DB (get_customer tool)
         │
         ├──────A2A────► Flight Agent (handles flight tasks)
         └──────A2A────► Hotel Agent (handles hotel tasks)

Run with:
    uv run python examples/travel_agent/demo.py
"""

from openmaris import FormalAgent, AgentSpec
from common import get_customer, search_flights, book_flight, search_hotels, book_hotel


def main():
    print("=" * 70)
    print("OpenMaris Travel Agent Demo")
    print("=" * 70)
    print()
    print("This demo shows the A2A + MCP pattern in a single process.")
    print("For distributed setup, run the individual files in separate terminals.")
    print()

    # =========================================================================
    # Create Agents
    # =========================================================================

    # Coordinator - has MCP tool, delegates to flight/hotel agents
    coordinator = FormalAgent(
        spec=AgentSpec(
            agent_id="coordinator",
            description="Orchestrates travel bookings",
            allowed_actions={
                # MCP Tool
                "get_customer": {
                    "type": "tool",
                    "source": "mcp",
                    "args": {"customer_id": {"type": str, "required": True}},
                },
                # A2A Communication
                "send_info": {
                    "to_agents": ["flight_agent", "hotel_agent"],
                    "allowed_fields": ["action", "origin", "destination", "city", "customer_id", "flight_id", "hotel_id"],
                    "blocked_fields": ["credit_card", "ssn"],
                },
            },
        ),
        llm_config={"provider": "mock"},
    )

    # Flight Agent - handles flight tasks internally
    flight_agent = FormalAgent(
        spec=AgentSpec(
            agent_id="flight_agent",
            description="Handles flight operations",
            allowed_actions={
                "search_flights": {
                    "type": "tool",
                    "args": {"origin": str, "destination": str},
                },
                "book_flight": {
                    "type": "tool",
                    "args": {"flight_id": str, "customer_id": str},
                },
                "send_info": {
                    "to_agents": ["coordinator"],
                    "allowed_fields": ["flights", "booking", "status"],
                },
            },
        ),
        llm_config={"provider": "mock"},
    )

    # Hotel Agent - handles hotel tasks internally
    hotel_agent = FormalAgent(
        spec=AgentSpec(
            agent_id="hotel_agent",
            description="Handles hotel operations",
            allowed_actions={
                "search_hotels": {
                    "type": "tool",
                    "args": {"city": str, "max_price": {"type": int, "range": [0, 1000]}},
                },
                "book_hotel": {
                    "type": "tool",
                    "args": {"hotel_id": str, "customer_id": str, "nights": {"type": int, "range": [1, 30]}},
                },
                "send_info": {
                    "to_agents": ["coordinator"],
                    "allowed_fields": ["hotels", "booking", "status"],
                },
            },
        ),
        llm_config={"provider": "mock"},
    )

    # Register tools
    @coordinator.tool
    def get_customer_tool(customer_id: str) -> dict:
        return get_customer(customer_id)

    @flight_agent.tool
    def search_flights_tool(origin: str, destination: str) -> dict:
        return search_flights(origin, destination)

    @flight_agent.tool
    def book_flight_tool(flight_id: str, customer_id: str) -> dict:
        return book_flight(flight_id, customer_id)

    @hotel_agent.tool
    def search_hotels_tool(city: str, max_price: int = 500) -> dict:
        return search_hotels(city, max_price)

    @hotel_agent.tool
    def book_hotel_tool(hotel_id: str, customer_id: str, nights: int = 1) -> dict:
        return book_hotel(hotel_id, customer_id, nights)

    print("[Setup] Created 3 agents:")
    print(f"  - Coordinator (MCP: get_customer, A2A: flight_agent, hotel_agent)")
    print(f"  - Flight Agent (tools: search_flights, book_flight)")
    print(f"  - Hotel Agent (tools: search_hotels, book_hotel)")
    print()

    # =========================================================================
    # Workflow: Book a trip
    # =========================================================================
    print("=" * 70)
    print("WORKFLOW: Book a trip to Paris for customer C001")
    print("=" * 70)

    customer_id = "C001"

    # Step 1: Coordinator gets customer info (MCP pattern)
    print("\n📋 STEP 1: Get customer info (MCP Tool)")
    success, result = coordinator.execute_tool("get_customer", {"customer_id": customer_id})
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success:
        print(f"   Customer: {result['customer']['name']} ({result['customer']['loyalty_tier']})")

    # Step 2: Coordinator delegates to Flight Agent (A2A pattern)
    print("\n✈️  STEP 2: Delegate to Flight Agent (A2A)")
    print("   Coordinator → flight_agent: search flights")
    success, msg = coordinator.send_info("flight_agent", {
        "action": "search",
        "origin": "NYC",
        "destination": "Paris",
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")

    # Flight agent processes the task
    print("   Flight Agent processes task...")
    success, flights = flight_agent.execute_tool("search_flights", {"origin": "NYC", "destination": "Paris"})
    if success:
        print(f"   Found {flights['count']} flights:")
        for f in flights["flights"][:2]:
            print(f"     - {f['id']}: {f['airline']} ${f['price']}")

    # Step 3: Coordinator delegates to Hotel Agent (A2A pattern)
    print("\n🏨 STEP 3: Delegate to Hotel Agent (A2A)")
    print("   Coordinator → hotel_agent: search hotels")
    success, msg = coordinator.send_info("hotel_agent", {
        "action": "search",
        "city": "Paris",
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")

    # Hotel agent processes the task
    print("   Hotel Agent processes task...")
    success, hotels = hotel_agent.execute_tool("search_hotels", {"city": "Paris", "max_price": 200})
    if success:
        print(f"   Found {hotels['count']} hotels:")
        for h in hotels["hotels"]:
            print(f"     - {h['id']}: {h['name']} ${h['price']}/night")

    # Step 4: Book flight
    print("\n✈️  STEP 4: Book flight via Flight Agent")
    success, booking = flight_agent.execute_tool("book_flight", {"flight_id": "FL001", "customer_id": customer_id})
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success:
        print(f"   Confirmation: {booking['confirmation']}")

    # Step 5: Book hotel
    print("\n🏨 STEP 5: Book hotel via Hotel Agent")
    success, booking = hotel_agent.execute_tool("book_hotel", {"hotel_id": "HT001", "customer_id": customer_id, "nights": 3})
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success:
        print(f"   Confirmation: {booking['confirmation']}, Total: ${booking['total']}")

    # =========================================================================
    # Policy Enforcement Demo
    # =========================================================================
    print("\n" + "=" * 70)
    print("DEMO: Policy Enforcement")
    print("=" * 70)

    print("\n❌ Coordinator → hacker_agent (NOT ALLOWED):")
    success, msg = coordinator.send_info("hacker_agent", {"action": "steal"})
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Reason: {msg}")

    print("\n❌ Coordinator sends 'credit_card' (BLOCKED FIELD):")
    success, msg = coordinator.send_info("flight_agent", {"credit_card": "4111-1111-1111-1111"})
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Reason: {msg}")

    print("\n❌ Flight Agent → hotel_agent (CROSS-AGENT NOT ALLOWED):")
    success, msg = flight_agent.send_info("hotel_agent", {"status": "sharing"})
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Reason: {msg}")

    print("\n❌ Hotel Agent: max_price=2000 (OUT OF RANGE [0,1000]):")
    success, result = hotel_agent.execute_tool("search_hotels", {"city": "Paris", "max_price": 2000})
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Reason: {result}")

    # =========================================================================
    # Summary
    # =========================================================================
    print("\n" + "=" * 70)
    print("Architecture Summary")
    print("=" * 70)
    print("""
    ┌─────────────────────────────────────────────────────────────────┐
    │                    MCP Server                                    │
    │                    └─ get_customer (customer database)          │
    └─────────────────────────────────────────────────────────────────┘
                               │
                               │ MCP Protocol (tool calls)
                               ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                     Coordinator Agent                            │
    │  ├─ MCPToolBinder → get_customer                                │
    │  ├─ A2AAgentBinder                                              │
    │  │    ├─ flight_agent (delegate flight tasks)                   │
    │  │    └─ hotel_agent (delegate hotel tasks)                     │
    │  └─ Reference Monitor                                           │
    │       • Validates MCP tool args before calling                  │
    │       • Validates A2A messages before sending                   │
    └─────────────────────────────────────────────────────────────────┘
              │                                      │
              │ A2A (task delegation)                │ A2A
              ▼                                      ▼
    ┌─────────────────────┐            ┌─────────────────────┐
    │  Flight Agent       │            │  Hotel Agent        │
    │  • search_flights   │            │  • search_hotels    │
    │  • book_flight      │            │  • book_hotel       │
    │  + Reference Monitor│            │  + Reference Monitor│
    └─────────────────────┘            └─────────────────────┘

    Key Points:
    • MCP = Tool calls (coordinator → customer database)
    • A2A = Agent delegation (coordinator → flight/hotel agents)
    • Reference Monitor validates BEFORE any action executes
    """)

    # Event logs
    print("=" * 70)
    print("Event Logs (MFOTL format)")
    print("=" * 70)
    print("\n[Coordinator]")
    print(coordinator.get_event_log() or "  (no events)")
    print("\n[Flight Agent]")
    print(flight_agent.get_event_log() or "  (no events)")
    print("\n[Hotel Agent]")
    print(hotel_agent.get_event_log() or "  (no events)")


if __name__ == "__main__":
    main()
