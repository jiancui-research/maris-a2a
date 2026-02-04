#!/usr/bin/env python3
"""
Hotel Agent - A2A Server that handles hotel search and booking.

This agent:
1. Receives tasks via A2A from the coordinator
2. Processes hotel searches and bookings internally
3. Returns results back to coordinator

Run with:
    uv run python examples/travel_agent/hotel_agent.py
"""

import asyncio
from openmaris import FormalAgent, AgentSpec
from common import HOTEL_AGENT_PORT, search_hotels, book_hotel


def create_hotel_agent() -> FormalAgent:
    """Create Hotel Agent with formal specification."""

    spec = AgentSpec(
        agent_id="hotel_agent",
        description="Handles hotel search and booking requests",
        allowed_actions={
            # Internal tools for processing tasks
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
                "description": "Book a hotel for a customer",
                "args": {
                    "hotel_id": {"type": str, "required": True},
                    "customer_id": {"type": str, "required": True},
                    "nights": {"type": int, "range": [1, 30]},
                },
            },
            # A2A Communication - can only respond to coordinator
            "send_info": {
                "to_agents": ["coordinator"],
                "allowed_fields": ["hotels", "booking", "status", "error", "count"],
            },
            "task_complete": {},
        },
    )

    agent = FormalAgent(spec=spec, llm_config={"provider": "mock"})

    # Register tools (internal - no MCP)
    @agent.tool
    def search_hotels_tool(city: str, max_price: int = 500) -> dict:
        return search_hotels(city, max_price)

    @agent.tool
    def book_hotel_tool(hotel_id: str, customer_id: str, nights: int = 1) -> dict:
        return book_hotel(hotel_id, customer_id, nights)

    return agent


async def main():
    from openmaris.protocols.a2a import A2AServer

    print("=" * 60)
    print("Hotel Agent - A2A Server")
    print("=" * 60)

    agent = create_hotel_agent()
    print(f"\n[Agent] ID: {agent.agent_id}")
    print(f"[Agent] Capabilities: search_hotels, book_hotel")
    print(f"[Agent] Can respond to: coordinator")

    print(f"\n[A2A] Starting server on port {HOTEL_AGENT_PORT}...")
    print(f"[A2A] Agent Card: http://localhost:{HOTEL_AGENT_PORT}/.well-known/agent.json")
    print("-" * 60)

    server = A2AServer(agent, host="0.0.0.0", port=HOTEL_AGENT_PORT)
    await server.run()


if __name__ == "__main__":
    asyncio.run(main())
