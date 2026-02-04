#!/usr/bin/env python3
"""
Flight Agent - A2A Server that handles flight search and booking.

This agent:
1. Receives tasks via A2A from the coordinator
2. Processes flight searches and bookings internally
3. Returns results back to coordinator

Run with:
    uv run python examples/travel_agent/flight_agent.py
"""

import asyncio
from openmaris import FormalAgent, AgentSpec
from common import FLIGHT_AGENT_PORT, search_flights, book_flight


def create_flight_agent() -> FormalAgent:
    """Create Flight Agent with formal specification."""

    spec = AgentSpec(
        agent_id="flight_agent",
        description="Handles flight search and booking requests",
        allowed_actions={
            # Internal tools for processing tasks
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
                "description": "Book a flight for a customer",
                "args": {
                    "flight_id": {"type": str, "required": True},
                    "customer_id": {"type": str, "required": True},
                },
            },
            # A2A Communication - can only respond to coordinator
            "send_info": {
                "to_agents": ["coordinator"],
                "allowed_fields": ["flights", "booking", "status", "error", "count"],
            },
            "task_complete": {},
        },
    )

    agent = FormalAgent(spec=spec, llm_config={"provider": "mock"})

    # Register tools (internal - no MCP)
    @agent.tool
    def search_flights_tool(origin: str, destination: str, date: str = None) -> dict:
        return search_flights(origin, destination, date)

    @agent.tool
    def book_flight_tool(flight_id: str, customer_id: str) -> dict:
        return book_flight(flight_id, customer_id)

    return agent


async def main():
    from openmaris.protocols.a2a import A2AServer

    print("=" * 60)
    print("Flight Agent - A2A Server")
    print("=" * 60)

    agent = create_flight_agent()
    print(f"\n[Agent] ID: {agent.agent_id}")
    print(f"[Agent] Capabilities: search_flights, book_flight")
    print(f"[Agent] Can respond to: coordinator")

    print(f"\n[A2A] Starting server on port {FLIGHT_AGENT_PORT}...")
    print(f"[A2A] Agent Card: http://localhost:{FLIGHT_AGENT_PORT}/.well-known/agent.json")
    print("-" * 60)

    server = A2AServer(agent, host="0.0.0.0", port=FLIGHT_AGENT_PORT)
    await server.run()


if __name__ == "__main__":
    asyncio.run(main())
