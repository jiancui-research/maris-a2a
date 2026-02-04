#!/usr/bin/env python3
"""
Distributed Travel Agent Example with A2A + MCP

Demonstrates the full OpenMaris integration:
1. MCP Server provides travel tools (search_flights, search_hotels, book_*)
2. Flight Agent & Hotel Agent bind MCP tools and run as A2A servers
3. Coordinator Agent binds remote A2A agents and delegates tasks

Architecture:
    ┌─────────────────────────────────────────────────────────────────┐
    │                        MCP Server (:10000)                       │
    │  Tools: search_flights, book_flight, search_hotels, book_hotel  │
    └─────────────────────────────────────────────────────────────────┘
                    │                              │
                    │ MCP (stdio/http)             │ MCP
                    ▼                              ▼
    ┌─────────────────────┐          ┌─────────────────────┐
    │  Flight Agent       │          │  Hotel Agent        │
    │  A2A Server (:8001) │          │  A2A Server (:8002) │
    │  + MCPToolBinder    │          │  + MCPToolBinder    │
    └─────────────────────┘          └─────────────────────┘
                    ▲                              ▲
                    │ A2A (HTTP)                   │ A2A (HTTP)
                    │                              │
    ┌─────────────────────────────────────────────────────────────────┐
    │                     Coordinator Agent                            │
    │                     + A2AAgentBinder                             │
    └─────────────────────────────────────────────────────────────────┘

Run with:
    # Terminal 1: Start MCP Server (provides travel tools)
    uv run python examples/distributed_travel_agent.py --mcp-server --port 10000

    # Terminal 2: Start Flight Agent (A2A server + MCP client)
    uv run python examples/distributed_travel_agent.py --server flight --port 8001

    # Terminal 3: Start Hotel Agent (A2A server + MCP client)
    uv run python examples/distributed_travel_agent.py --server hotel --port 8002

    # Terminal 4: Run Coordinator (A2A client)
    uv run python examples/distributed_travel_agent.py --coordinator

Or run the simple demo (all in one process, no servers):
    uv run python examples/distributed_travel_agent.py --demo
"""

import argparse
import asyncio
import json
import sys
from typing import Optional
from openmaris import FormalAgent, AgentSpec


# ============================================================================
# Simulated Databases (used by MCP Server)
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
# MCP Tool Functions (exposed by MCP Server)
# ============================================================================

def search_flights(origin: str, destination: str, date: str = None) -> dict:
    """Search flights in database."""
    results = []
    for flight in FLIGHTS_DB:
        if (flight["origin"].lower() == origin.lower() and
            flight["dest"].lower() == destination.lower()):
            if date is None or flight["date"] == date:
                results.append(flight)
    return {"flights": results, "count": len(results)}


def book_flight(flight_id: str, passenger_name: str) -> dict:
    """Book a flight."""
    for flight in FLIGHTS_DB:
        if flight["id"] == flight_id:
            return {
                "confirmation": f"CONF-{flight_id}-{hash(passenger_name) % 10000:04d}",
                "flight": flight,
                "passenger": passenger_name,
                "status": "confirmed",
            }
    return {"error": f"Flight {flight_id} not found"}


def search_hotels(city: str, max_price: int = 500) -> dict:
    """Search hotels in database."""
    results = []
    for hotel in HOTELS_DB:
        if (hotel["city"].lower() == city.lower() and
            hotel["price"] <= max_price):
            results.append(hotel)
    return {"hotels": results, "count": len(results)}


def book_hotel(hotel_id: str, guest_name: str, nights: int = 1) -> dict:
    """Book a hotel."""
    for hotel in HOTELS_DB:
        if hotel["id"] == hotel_id:
            total = hotel["price"] * nights
            return {
                "confirmation": f"HTL-{hotel_id}-{hash(guest_name) % 10000:04d}",
                "hotel": hotel,
                "guest": guest_name,
                "nights": nights,
                "total": total,
                "status": "confirmed",
            }
    return {"error": f"Hotel {hotel_id} not found"}


# ============================================================================
# MCP Server (provides travel tools)
# ============================================================================

async def run_mcp_server(port: int):
    """Run MCP server that provides travel tools."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError:
        print("ERROR: MCP SDK not installed. Install with: pip install mcp")
        print("\nRunning in demo mode instead (no actual MCP server)...")
        return

    print("=" * 70)
    print(f"Travel Tools MCP Server (port {port})")
    print("=" * 70)

    mcp = FastMCP("travel-tools", host="localhost", port=port)

    @mcp.tool(name="search_flights", description="Search for available flights")
    def mcp_search_flights(origin: str, destination: str, date: str = None) -> str:
        result = search_flights(origin, destination, date)
        return json.dumps(result)

    @mcp.tool(name="book_flight", description="Book a specific flight")
    def mcp_book_flight(flight_id: str, passenger_name: str) -> str:
        result = book_flight(flight_id, passenger_name)
        return json.dumps(result)

    @mcp.tool(name="search_hotels", description="Search for available hotels")
    def mcp_search_hotels(city: str, max_price: int = 500) -> str:
        result = search_hotels(city, max_price)
        return json.dumps(result)

    @mcp.tool(name="book_hotel", description="Book a specific hotel")
    def mcp_book_hotel(hotel_id: str, guest_name: str, nights: int = 1) -> str:
        result = book_hotel(hotel_id, guest_name, nights)
        return json.dumps(result)

    print("\nAvailable MCP Tools:")
    print("  - search_flights(origin, destination, date)")
    print("  - book_flight(flight_id, passenger_name)")
    print("  - search_hotels(city, max_price)")
    print("  - book_hotel(hotel_id, guest_name, nights)")
    print(f"\nMCP Server running on http://localhost:{port}")
    print("-" * 70)

    mcp.run(transport="sse")


# ============================================================================
# Flight Agent (A2A Server + MCP Client)
# ============================================================================

def create_flight_agent() -> FormalAgent:
    """Create Flight Agent that uses MCP tools."""
    spec = AgentSpec(
        agent_id="flight_agent",
        description="Searches and books flights using MCP tools",
        allowed_actions={
            # MCP Tools (will be bound via MCPToolBinder)
            "search_flights": {
                "type": "tool",
                "source": "mcp",
                "description": "Search available flights",
                "args": {
                    "origin": {"type": str, "required": True},
                    "destination": {"type": str, "required": True},
                    "date": {"type": str},
                },
            },
            "book_flight": {
                "type": "tool",
                "source": "mcp",
                "description": "Book a specific flight",
                "args": {
                    "flight_id": {"type": str, "required": True},
                    "passenger_name": {"type": str, "required": True},
                },
            },
            # A2A Communication
            "send_info": {
                "to_agents": ["coordinator"],
                "allowed_fields": ["flights", "booking", "status", "error", "count"],
            },
            "task_complete": {},
        },
    )

    agent = FormalAgent(spec=spec, llm_config={"provider": "mock"})

    # Register local tool implementations (used when MCP not available)
    @agent.tool
    def search_flights_local(origin: str, destination: str, date: str = None) -> dict:
        return search_flights(origin, destination, date)

    @agent.tool
    def book_flight_local(flight_id: str, passenger_name: str) -> dict:
        return book_flight(flight_id, passenger_name)

    return agent


# ============================================================================
# Hotel Agent (A2A Server + MCP Client)
# ============================================================================

def create_hotel_agent() -> FormalAgent:
    """Create Hotel Agent that uses MCP tools."""
    spec = AgentSpec(
        agent_id="hotel_agent",
        description="Searches and books hotels using MCP tools",
        allowed_actions={
            # MCP Tools
            "search_hotels": {
                "type": "tool",
                "source": "mcp",
                "description": "Search available hotels",
                "args": {
                    "city": {"type": str, "required": True},
                    "max_price": {"type": int, "range": [0, 1000]},
                },
            },
            "book_hotel": {
                "type": "tool",
                "source": "mcp",
                "description": "Book a specific hotel",
                "args": {
                    "hotel_id": {"type": str, "required": True},
                    "guest_name": {"type": str, "required": True},
                    "nights": {"type": int, "range": [1, 30]},
                },
            },
            # A2A Communication
            "send_info": {
                "to_agents": ["coordinator"],
                "allowed_fields": ["hotels", "booking", "status", "error", "count"],
            },
            "task_complete": {},
        },
    )

    agent = FormalAgent(spec=spec, llm_config={"provider": "mock"})

    # Register local tool implementations
    @agent.tool
    def search_hotels_local(city: str, max_price: int = 500) -> dict:
        return search_hotels(city, max_price)

    @agent.tool
    def book_hotel_local(hotel_id: str, guest_name: str, nights: int = 1) -> dict:
        return book_hotel(hotel_id, guest_name, nights)

    return agent


# ============================================================================
# Coordinator Agent (A2A Client)
# ============================================================================

def create_coordinator_agent() -> FormalAgent:
    """Create Coordinator Agent that calls remote agents via A2A."""
    spec = AgentSpec(
        agent_id="coordinator",
        description="Coordinates travel bookings by delegating to specialized agents via A2A",
        allowed_actions={
            # A2A Communication - can talk to flight and hotel agents
            "send_info": {
                "to_agents": ["flight_agent", "hotel_agent"],
                "allowed_fields": [
                    "task", "input", "origin", "destination", "date",
                    "city", "max_price", "guest_name", "passenger_name",
                    "flight_id", "hotel_id", "nights"
                ],
            },
            "task_complete": {},
        },
    )

    return FormalAgent(spec=spec, llm_config={"provider": "mock"})


# ============================================================================
# A2A Server Mode
# ============================================================================

async def run_a2a_server(agent_type: str, port: int, mcp_url: Optional[str] = None):
    """Run an agent as an A2A server, optionally binding MCP tools."""
    from openmaris.protocols.a2a import A2AServer

    if agent_type == "flight":
        agent = create_flight_agent()
        agent_name = "Flight Agent"
    elif agent_type == "hotel":
        agent = create_hotel_agent()
        agent_name = "Hotel Agent"
    else:
        raise ValueError(f"Unknown agent type: {agent_type}")

    print("=" * 70)
    print(f"{agent_name} - A2A Server (port {port})")
    print("=" * 70)

    # Bind MCP tools if MCP server URL provided
    if mcp_url:
        try:
            from openmaris.protocols.mcp import MCPToolBinder

            print(f"\n[MCP] Binding tools from {mcp_url}...")
            binder = MCPToolBinder(agent)
            await binder.bind_http_server(mcp_url)
            print(f"[MCP] Bound tools: {list(binder.tools.keys())}")
        except ImportError:
            print("[MCP] MCP SDK not installed, using local tools")
        except Exception as e:
            print(f"[MCP] Could not connect to MCP server: {e}")
            print("[MCP] Using local tools instead")

    print(f"\n[A2A] Starting server on port {port}...")
    print(f"[A2A] Agent Card: http://localhost:{port}/.well-known/agent.json")
    print("-" * 70)

    server = A2AServer(agent, host="0.0.0.0", port=port)
    await server.run()


# ============================================================================
# Coordinator Mode (A2A Client)
# ============================================================================

async def run_coordinator(flight_url: str = "http://localhost:8001",
                          hotel_url: str = "http://localhost:8002"):
    """Run coordinator that connects to remote agents via A2A."""
    from openmaris.protocols.a2a import A2AAgentBinder

    print("=" * 70)
    print("Coordinator Agent - A2A Client")
    print("=" * 70)
    print()

    # Create coordinator agent
    coordinator = create_coordinator_agent()
    print("[Setup] Created coordinator agent")
    print(f"[Setup] Allowed to communicate with: {coordinator.spec.allowed_actions['send_info']['to_agents']}")

    # Bind remote A2A agents
    print("\n[A2A] Binding remote agents...")
    binder = A2AAgentBinder(coordinator)

    try:
        flight_agent = await binder.bind_agent(flight_url, alias="flight_agent")
        print(f"  ✓ flight_agent bound at {flight_url}")
    except Exception as e:
        print(f"  ✗ Could not connect to flight_agent: {e}")
        print(f"    Run: uv run python examples/distributed_travel_agent.py --server flight --port 8001")
        return

    try:
        hotel_agent = await binder.bind_agent(hotel_url, alias="hotel_agent")
        print(f"  ✓ hotel_agent bound at {hotel_url}")
    except Exception as e:
        print(f"  ✗ Could not connect to hotel_agent: {e}")
        print(f"    Run: uv run python examples/distributed_travel_agent.py --server hotel --port 8002")
        return

    print()

    # =========================================================================
    # Step 1: Search for flights via A2A
    # =========================================================================
    print("=" * 70)
    print("STEP 1: Coordinator → Flight Agent (A2A)")
    print("        Flight Agent uses MCP tool: search_flights")
    print("=" * 70)

    print("\n📤 Sending task via A2A to flight_agent:")
    print("   Task: Search flights from NYC to Paris")

    success, result = await flight_agent.send_task(
        description="Search for flights from NYC to Paris on 2024-06-15",
        input_data={
            "origin": "NYC",
            "destination": "Paris",
            "date": "2024-06-15",
        },
    )

    print(f"\n   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success:
        print(f"   A2A Response: {result}")
    else:
        print(f"   Blocked: {result}")
    print()

    # =========================================================================
    # Step 2: Search for hotels via A2A
    # =========================================================================
    print("=" * 70)
    print("STEP 2: Coordinator → Hotel Agent (A2A)")
    print("        Hotel Agent uses MCP tool: search_hotels")
    print("=" * 70)

    print("\n📤 Sending task via A2A to hotel_agent:")
    print("   Task: Search hotels in Paris under $200/night")

    success, result = await hotel_agent.send_task(
        description="Search for hotels in Paris with max price $200",
        input_data={
            "city": "Paris",
            "max_price": 200,
        },
    )

    print(f"\n   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success:
        print(f"   A2A Response: {result}")
    else:
        print(f"   Blocked: {result}")
    print()

    # =========================================================================
    # Step 3: Book flight via A2A
    # =========================================================================
    print("=" * 70)
    print("STEP 3: Coordinator → Flight Agent (A2A)")
    print("        Flight Agent uses MCP tool: book_flight")
    print("=" * 70)

    print("\n📤 Sending booking task via A2A:")
    print("   Task: Book flight FL001 for John Doe")

    success, result = await flight_agent.send_task(
        description="Book flight FL001 for passenger John Doe",
        input_data={
            "flight_id": "FL001",
            "passenger_name": "John Doe",
        },
    )

    print(f"\n   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success:
        print(f"   A2A Response: {result}")
    print()

    # =========================================================================
    # Demo: Policy Enforcement
    # =========================================================================
    print("=" * 70)
    print("DEMO: Policy Enforcement (Blocked Actions)")
    print("=" * 70)

    print("\n❌ Coordinator tries to send to 'malicious_agent':")
    success, result = await binder.send_message(
        "malicious_agent",
        {"task": "steal_data", "target": "customer_database"}
    )
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Result: {result}")

    print("\n❌ Coordinator tries to send blocked field 'password':")
    # This would be blocked if 'password' is not in allowed_fields
    success, msg = coordinator.send_info("flight_agent", {
        "task": "search",
        "password": "secret123"  # Not in allowed_fields
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Result: {msg}")
    print()

    # =========================================================================
    # Summary
    # =========================================================================
    print("=" * 70)
    print("Architecture Summary")
    print("=" * 70)
    print("""
    ┌─────────────────────────────────────────────────────────────────┐
    │                    MCP Server (:10000)                          │
    │  Provides: search_flights, book_flight, search_hotels, book_hotel│
    └─────────────────────────────────────────────────────────────────┘
                        │                           │
                        │ MCP Protocol              │ MCP Protocol
                        ▼                           ▼
    ┌─────────────────────────┐     ┌─────────────────────────┐
    │  Flight Agent (:8001)   │     │  Hotel Agent (:8002)    │
    │  ├─ MCPToolBinder       │     │  ├─ MCPToolBinder       │
    │  │  └─ search_flights   │     │  │  └─ search_hotels    │
    │  │  └─ book_flight      │     │  │  └─ book_hotel       │
    │  └─ A2AServer           │     │  └─ A2AServer           │
    └─────────────────────────┘     └─────────────────────────┘
                        ▲                           ▲
                        │ A2A Protocol              │ A2A Protocol
                        │ (HTTP + JSON-RPC)         │
    ┌─────────────────────────────────────────────────────────────────┐
    │                     Coordinator Agent                            │
    │  ├─ A2AAgentBinder                                              │
    │  │  ├─ flight_agent (bound)                                     │
    │  │  └─ hotel_agent (bound)                                      │
    │  └─ Reference Monitor (validates ALL outgoing messages)         │
    └─────────────────────────────────────────────────────────────────┘

    Flow:
    1. Coordinator calls flight_agent.send_task(...)
    2. Reference Monitor validates (recipient allowed? fields allowed?)
    3. If BLOCKED → return error, no HTTP call
    4. If ALLOWED → HTTP POST to Flight Agent A2A server
    5. Flight Agent receives task
    6. Flight Agent calls MCP tool (search_flights)
    7. MCP tool validated by Flight Agent's Reference Monitor
    8. MCP Server executes tool, returns result
    9. Result flows back: MCP → Flight Agent → A2A → Coordinator
""")

    # Event logs
    print("=" * 70)
    print("Coordinator Event Log (MFOTL format)")
    print("=" * 70)
    print(coordinator.get_event_log() or "(no events logged)")
    print()

    await binder.close()


# ============================================================================
# Demo Mode (All in one process, no servers needed)
# ============================================================================

async def run_demo():
    """Run a simplified demo without actual servers."""
    print("=" * 70)
    print("OpenMaris A2A + MCP Demo (In-Process)")
    print("=" * 70)
    print()
    print("This demo shows the concepts without running actual servers.")
    print("For the full distributed setup, use --mcp-server, --server, --coordinator")
    print()

    # Create agents
    coordinator = create_coordinator_agent()
    flight_agent = create_flight_agent()
    hotel_agent = create_hotel_agent()

    print("[Setup] Created agents:")
    print(f"  - Coordinator (can talk to: {coordinator.spec.allowed_actions['send_info']['to_agents']})")
    print(f"  - Flight Agent (tools: search_flights, book_flight)")
    print(f"  - Hotel Agent (tools: search_hotels, book_hotel)")
    print()

    # =========================================================================
    # Demo 1: MCP Tool Calls (with validation)
    # =========================================================================
    print("=" * 70)
    print("DEMO 1: MCP Tool Calls (validated by Reference Monitor)")
    print("=" * 70)

    print("\n🔧 Flight Agent calls search_flights tool:")
    success, result = flight_agent.execute_tool("search_flights", {
        "origin": "NYC",
        "destination": "Paris",
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success:
        print(f"   Result: Found {result['count']} flights")
        for f in result['flights']:
            print(f"     - {f['id']}: {f['airline']} ${f['price']}")

    print("\n🔧 Hotel Agent calls search_hotels tool:")
    success, result = hotel_agent.execute_tool("search_hotels", {
        "city": "Paris",
        "max_price": 200,
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    if success:
        print(f"   Result: Found {result['count']} hotels")
        for h in result['hotels']:
            print(f"     - {h['id']}: {h['name']} ${h['price']}/night")

    print("\n❌ Hotel Agent tries max_price=2000 (out of range [0,1000]):")
    success, result = hotel_agent.execute_tool("search_hotels", {
        "city": "Paris",
        "max_price": 2000,  # Exceeds range
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Reason: {result}")
    print()

    # =========================================================================
    # Demo 2: A2A Communication (with validation)
    # =========================================================================
    print("=" * 70)
    print("DEMO 2: A2A Communication (validated by Reference Monitor)")
    print("=" * 70)

    print("\n📤 Coordinator sends to flight_agent:")
    success, msg = coordinator.send_info("flight_agent", {
        "task": "search_flights",
        "origin": "NYC",
        "destination": "Paris",
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")

    print("\n📤 Coordinator sends to hotel_agent:")
    success, msg = coordinator.send_info("hotel_agent", {
        "task": "search_hotels",
        "city": "Paris",
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")

    print("\n❌ Coordinator tries to send to 'hacker_agent' (not allowed):")
    success, msg = coordinator.send_info("hacker_agent", {
        "task": "steal_data",
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Reason: {msg}")

    print("\n❌ Flight Agent tries to send to 'hotel_agent' (not in its allowed list):")
    success, msg = flight_agent.send_info("hotel_agent", {
        "status": "sharing data",
    })
    print(f"   Reference Monitor: {'✓ ALLOWED' if success else '✗ BLOCKED'}")
    print(f"   Reason: {msg}")
    print()

    # =========================================================================
    # Summary
    # =========================================================================
    print("=" * 70)
    print("Key Takeaways")
    print("=" * 70)
    print("""
    MCP (Model Context Protocol):
      - Provides TOOLS that agents can call
      - MCPToolBinder validates tool arguments before calling MCP server
      - Example: search_flights(origin, dest) → validated → MCP call

    A2A (Agent-to-Agent Protocol):
      - Enables COMMUNICATION between remote agents
      - A2AAgentBinder validates messages before sending HTTP request
      - Example: coordinator → flight_agent → validated → HTTP POST

    OpenMaris Reference Monitor:
      - Validates ALL actions BEFORE execution
      - MCP tool calls: check argument types, ranges
      - A2A messages: check recipients, allowed fields
      - Blocked actions NEVER reach the network

    Communication Matrix:
                      Can send to:
                      coordinator  flight  hotel  external
        coordinator       -          ✓       ✓       ✗
        flight_agent      ✓          -       ✗       ✗
        hotel_agent       ✓          ✗       -       ✗
""")

    # Event logs
    print("=" * 70)
    print("Event Logs (MFOTL format for policy verification)")
    print("=" * 70)
    print("\n[Coordinator]")
    print(coordinator.get_event_log() or "  (no events)")
    print("\n[Flight Agent]")
    print(flight_agent.get_event_log() or "  (no events)")
    print("\n[Hotel Agent]")
    print(hotel_agent.get_event_log() or "  (no events)")


# ============================================================================
# Main
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Distributed Travel Agent with A2A + MCP",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Simple demo (no servers needed)
  uv run python examples/distributed_travel_agent.py --demo

  # Full distributed setup (4 terminals):
  Terminal 1: uv run python examples/distributed_travel_agent.py --mcp-server --port 10000
  Terminal 2: uv run python examples/distributed_travel_agent.py --server flight --port 8001
  Terminal 3: uv run python examples/distributed_travel_agent.py --server hotel --port 8002
  Terminal 4: uv run python examples/distributed_travel_agent.py --coordinator
        """
    )

    parser.add_argument("--demo", action="store_true",
                        help="Run simplified demo (all in one process)")
    parser.add_argument("--mcp-server", action="store_true",
                        help="Run as MCP server (provides travel tools)")
    parser.add_argument("--server", choices=["flight", "hotel"],
                        help="Run as A2A server")
    parser.add_argument("--coordinator", action="store_true",
                        help="Run as coordinator (A2A client)")
    parser.add_argument("--port", type=int, default=8000,
                        help="Server port (default: 8000)")
    parser.add_argument("--mcp-url", type=str, default=None,
                        help="MCP server URL for A2A agents to bind tools")

    args = parser.parse_args()

    if args.demo:
        asyncio.run(run_demo())
    elif args.mcp_server:
        asyncio.run(run_mcp_server(args.port))
    elif args.server:
        asyncio.run(run_a2a_server(args.server, args.port, args.mcp_url))
    elif args.coordinator:
        asyncio.run(run_coordinator())
    else:
        # Default: run demo
        print("No mode specified. Running --demo mode.\n")
        print("For full distributed setup, see --help\n")
        print("-" * 70)
        asyncio.run(run_demo())


if __name__ == "__main__":
    main()
