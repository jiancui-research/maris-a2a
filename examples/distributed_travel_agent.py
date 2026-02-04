#!/usr/bin/env python3
"""
Distributed Travel Agent Example

Demonstrates true agent-to-agent (A2A) communication where:
1. Flight Agent runs as A2A server on port 8001
2. Hotel Agent runs as A2A server on port 8002
3. Coordinator Agent binds to remote agents and sends tasks

This shows:
- A2A server setup (exposing agent via HTTP)
- A2A client binding (connecting to remote agents)
- MCP tool binding (using external tools)
- Formal verification on all communications

Run with:
    # Terminal 1: Start Flight Agent server
    uv run python examples/distributed_travel_agent.py --server flight --port 8001

    # Terminal 2: Start Hotel Agent server
    uv run python examples/distributed_travel_agent.py --server hotel --port 8002

    # Terminal 3: Run Coordinator (calls remote agents)
    uv run python examples/distributed_travel_agent.py --coordinator
"""

import argparse
import asyncio
import json
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AServer, A2AAgentBinder


# ============================================================================
# Simulated Databases
# ============================================================================

FLIGHTS_DB = [
    {"id": "FL001", "origin": "NYC", "dest": "Paris", "date": "2024-06-15", "price": 450, "airline": "Air France"},
    {"id": "FL002", "origin": "NYC", "dest": "Paris", "date": "2024-06-15", "price": 520, "airline": "Delta"},
    {"id": "FL003", "origin": "NYC", "dest": "London", "date": "2024-06-15", "price": 380, "airline": "British Airways"},
    {"id": "FL004", "origin": "LAX", "dest": "Tokyo", "date": "2024-06-20", "price": 890, "airline": "JAL"},
]

HOTELS_DB = [
    {"id": "HT001", "city": "Paris", "name": "Hotel Le Marais", "price": 180, "rating": 4.5},
    {"id": "HT002", "city": "Paris", "name": "Ibis Bastille", "price": 95, "rating": 3.8},
    {"id": "HT003", "city": "London", "name": "The Savoy", "price": 350, "rating": 4.9},
    {"id": "HT004", "city": "Tokyo", "name": "Park Hyatt", "price": 420, "rating": 4.7},
]


# ============================================================================
# Flight Agent (A2A Server)
# ============================================================================

def create_flight_agent() -> FormalAgent:
    """Create Flight Agent that can search and book flights."""
    spec = AgentSpec(
        agent_id="flight_agent",
        description="Searches and books flights",
        allowed_actions={
            "search_flights": {
                "type": "tool",
                "description": "Search available flights",
                "args": {
                    "origin": {"type": str, "required": True},
                    "destination": {"type": str, "required": True},
                    "date": {"type": str},
                },
            },
            "book_flight": {
                "type": "tool",
                "description": "Book a specific flight",
                "args": {
                    "flight_id": {"type": str, "required": True},
                    "passenger_name": {"type": str, "required": True},
                },
            },
            "send_info": {
                "to_agents": ["coordinator"],
                "allowed_fields": ["flights", "booking", "status", "error"],
            },
            "task_complete": {},
        },
    )

    agent = FormalAgent(spec=spec, llm_config={"provider": "mock"})

    @agent.tool
    def search_flights(origin: str, destination: str, date: str = None) -> dict:
        """Search flights in database."""
        results = []
        for flight in FLIGHTS_DB:
            if (flight["origin"].lower() == origin.lower() and
                flight["dest"].lower() == destination.lower()):
                if date is None or flight["date"] == date:
                    results.append(flight)
        return {"flights": results, "count": len(results)}

    @agent.tool
    def book_flight(flight_id: str, passenger_name: str) -> dict:
        """Book a flight."""
        for flight in FLIGHTS_DB:
            if flight["id"] == flight_id:
                return {
                    "booking": {
                        "confirmation": f"CONF-{flight_id}-{hash(passenger_name) % 10000:04d}",
                        "flight": flight,
                        "passenger": passenger_name,
                        "status": "confirmed",
                    }
                }
        return {"error": f"Flight {flight_id} not found"}

    return agent


# ============================================================================
# Hotel Agent (A2A Server)
# ============================================================================

def create_hotel_agent() -> FormalAgent:
    """Create Hotel Agent that can search and book hotels."""
    spec = AgentSpec(
        agent_id="hotel_agent",
        description="Searches and books hotels",
        allowed_actions={
            "search_hotels": {
                "type": "tool",
                "description": "Search available hotels",
                "args": {
                    "city": {"type": str, "required": True},
                    "max_price": {"type": int, "range": [0, 1000]},
                },
            },
            "book_hotel": {
                "type": "tool",
                "description": "Book a specific hotel",
                "args": {
                    "hotel_id": {"type": str, "required": True},
                    "guest_name": {"type": str, "required": True},
                    "nights": {"type": int, "range": [1, 30]},
                },
            },
            "send_info": {
                "to_agents": ["coordinator"],
                "allowed_fields": ["hotels", "booking", "status", "error"],
            },
            "task_complete": {},
        },
    )

    agent = FormalAgent(spec=spec, llm_config={"provider": "mock"})

    @agent.tool
    def search_hotels(city: str, max_price: int = 500) -> dict:
        """Search hotels in database."""
        results = []
        for hotel in HOTELS_DB:
            if (hotel["city"].lower() == city.lower() and
                hotel["price"] <= max_price):
                results.append(hotel)
        return {"hotels": results, "count": len(results)}

    @agent.tool
    def book_hotel(hotel_id: str, guest_name: str, nights: int = 1) -> dict:
        """Book a hotel."""
        for hotel in HOTELS_DB:
            if hotel["id"] == hotel_id:
                total = hotel["price"] * nights
                return {
                    "booking": {
                        "confirmation": f"HTL-{hotel_id}-{hash(guest_name) % 10000:04d}",
                        "hotel": hotel,
                        "guest": guest_name,
                        "nights": nights,
                        "total": total,
                        "status": "confirmed",
                    }
                }
        return {"error": f"Hotel {hotel_id} not found"}

    return agent


# ============================================================================
# Coordinator Agent (A2A Client)
# ============================================================================

def create_coordinator_agent() -> FormalAgent:
    """Create Coordinator Agent that calls remote agents."""
    spec = AgentSpec(
        agent_id="coordinator",
        description="Coordinates travel bookings by delegating to specialized agents",
        allowed_actions={
            # Permission to communicate with remote agents
            "send_info": {
                "to_agents": ["flight_agent", "hotel_agent"],
                "allowed_fields": ["task", "input", "origin", "destination", "date", "city", "guest_name", "passenger_name"],
            },
            "task_complete": {},
        },
    )

    return FormalAgent(spec=spec, llm_config={"provider": "mock"})


# ============================================================================
# Server Mode: Run agent as A2A server
# ============================================================================

async def run_server(agent_type: str, port: int):
    """Run an agent as an A2A server."""
    if agent_type == "flight":
        agent = create_flight_agent()
        print(f"Starting Flight Agent on port {port}...")
    elif agent_type == "hotel":
        agent = create_hotel_agent()
        print(f"Starting Hotel Agent on port {port}...")
    else:
        raise ValueError(f"Unknown agent type: {agent_type}")

    # Create A2A server
    server = A2AServer(agent, host="0.0.0.0", port=port)

    print(f"Agent Card available at: http://localhost:{port}/.well-known/agent.json")
    print(f"Ready to receive tasks...")
    print("-" * 60)

    # Run server
    await server.run()


# ============================================================================
# Coordinator Mode: Connect to remote agents
# ============================================================================

async def run_coordinator():
    """Run coordinator that connects to remote agents via A2A."""
    print("=" * 70)
    print("Distributed Travel Agent - Coordinator")
    print("=" * 70)
    print()

    # Create coordinator agent
    coordinator = create_coordinator_agent()
    print("[Setup] Created coordinator agent")

    # Bind remote A2A agents
    print("[Setup] Binding remote agents...")
    binder = A2AAgentBinder(coordinator)

    try:
        flight_agent = await binder.bind_agent(
            "http://localhost:8001",
            alias="flight_agent"
        )
        print(f"  ✓ Bound flight_agent at http://localhost:8001")
    except Exception as e:
        print(f"  ✗ Could not connect to flight_agent: {e}")
        print("    Make sure to run: uv run python examples/distributed_travel_agent.py --server flight --port 8001")
        return

    try:
        hotel_agent = await binder.bind_agent(
            "http://localhost:8002",
            alias="hotel_agent"
        )
        print(f"  ✓ Bound hotel_agent at http://localhost:8002")
    except Exception as e:
        print(f"  ✗ Could not connect to hotel_agent: {e}")
        print("    Make sure to run: uv run python examples/distributed_travel_agent.py --server hotel --port 8002")
        return

    print()

    # =========================================================================
    # Step 1: Search for flights (via A2A)
    # =========================================================================
    print("=" * 70)
    print("STEP 1: Coordinator → Flight Agent (Search Flights)")
    print("=" * 70)

    print("\n📤 Sending task to flight_agent via A2A:")
    print("   Task: Search flights from NYC to Paris")

    success, result = await flight_agent.send_task(
        description="Search for flights",
        input_data={
            "origin": "NYC",
            "destination": "Paris",
            "date": "2024-06-15",
        },
    )

    print(f"\n   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success and result.success:
        print(f"   A2A Task ID: {result.id}")
        print(f"   Status: {result.status}")
        print(f"   Result: {json.dumps(result.result, indent=4)}")
    else:
        print(f"   Error: {result.error if hasattr(result, 'error') else result}")
    print()

    # =========================================================================
    # Step 2: Search for hotels (via A2A)
    # =========================================================================
    print("=" * 70)
    print("STEP 2: Coordinator → Hotel Agent (Search Hotels)")
    print("=" * 70)

    print("\n📤 Sending task to hotel_agent via A2A:")
    print("   Task: Search hotels in Paris under $200")

    success, result = await hotel_agent.send_task(
        description="Search for hotels",
        input_data={
            "city": "Paris",
            "max_price": 200,
        },
    )

    print(f"\n   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success and result.success:
        print(f"   A2A Task ID: {result.id}")
        print(f"   Status: {result.status}")
        print(f"   Result: {json.dumps(result.result, indent=4)}")
    else:
        print(f"   Error: {result.error if hasattr(result, 'error') else result}")
    print()

    # =========================================================================
    # Step 3: Try to send to unauthorized agent (BLOCKED)
    # =========================================================================
    print("=" * 70)
    print("DEMO: Policy Enforcement")
    print("=" * 70)

    print("\n❌ Coordinator tries to send to 'hacker_agent' (not in allowed list):")
    success, result = await binder.send_message(
        "hacker_agent",
        {"task": "steal data", "target": "patient_records"}
    )
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Result: {result}")
    print()

    # =========================================================================
    # Summary
    # =========================================================================
    print("=" * 70)
    print("Summary")
    print("=" * 70)
    print("""
This example demonstrated:

1. A2A Server Setup:
   - Flight Agent running on port 8001
   - Hotel Agent running on port 8002
   - Each exposes /.well-known/agent.json (Agent Card)

2. A2A Client Binding:
   - Coordinator discovers agents via Agent Card
   - Uses A2AAgentBinder to bind remote agents
   - send_task() sends work to remote agent via HTTP

3. Formal Verification:
   - All outgoing messages validated by Reference Monitor
   - Coordinator can ONLY talk to flight_agent, hotel_agent
   - Unauthorized recipients are BLOCKED before HTTP call

Communication Flow:
   Coordinator                    Flight Agent (port 8001)
       │                                   │
       │  1. validate send_info locally    │
       │  2. if ALLOWED, HTTP POST ────────►
       │                                   │ 3. execute tool
       │  ◄────────────────────────────────  4. return result
       │
       │                          Hotel Agent (port 8002)
       │                                   │
       │  HTTP POST ───────────────────────►
       │  ◄────────────────────────────────
""")

    # Cleanup
    await binder.close()


# ============================================================================
# Main
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description="Distributed Travel Agent Example")
    parser.add_argument("--server", choices=["flight", "hotel"], help="Run as A2A server")
    parser.add_argument("--port", type=int, default=8000, help="Server port")
    parser.add_argument("--coordinator", action="store_true", help="Run as coordinator")

    args = parser.parse_args()

    if args.server:
        asyncio.run(run_server(args.server, args.port))
    elif args.coordinator:
        asyncio.run(run_coordinator())
    else:
        print("Usage:")
        print("  # Terminal 1: Start Flight Agent")
        print("  uv run python examples/distributed_travel_agent.py --server flight --port 8001")
        print()
        print("  # Terminal 2: Start Hotel Agent")
        print("  uv run python examples/distributed_travel_agent.py --server hotel --port 8002")
        print()
        print("  # Terminal 3: Run Coordinator")
        print("  uv run python examples/distributed_travel_agent.py --coordinator")


if __name__ == "__main__":
    main()
