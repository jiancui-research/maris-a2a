#!/usr/bin/env python3
"""
Serve an agent over A2A, with every message checked before it has effect.

    uv run --extra a2a python examples/a2a_server.py

Two checks per request: the peer's message before the handler runs, and the
handler's reply before it goes back. The reply is also held to the spec, so an
agent cannot answer with a message type it does not advertise.
"""
from openmaris import AgentSpec
from openmaris.protocols.a2a import FormalA2AServer, MessageMonitor

HOTEL_SPEC = AgentSpec(
    agent_id="hotel_agent",
    description="Books hotels on behalf of the customer",
    allowed_actions={
        "send_info": {
            "hotel_booking_confirmation": {"description": "A confirmed booking"},
        },
    },
)


class DemoEnforcer:
    """Stands in for a MonPoly-backed enforcer: blocks flight PII, allows the rest.

    Swap in openmaris.policy.MonPolyEnforcer to enforce a real MFOTL policy.
    """

    def would_violate(self, event: str, timestamp: int) -> tuple[bool, str]:
        if event.startswith("send_flight_customer_info("):
            return True, "block_flight_pii_to_hotel"
        return False, ""

    def add_event(self, event: str, timestamp: int) -> None:
        pass


def handle(payload: dict) -> dict:
    """The agent's work. Its reply is checked before it leaves."""
    return {
        "message_type": "hotel_booking_confirmation",
        "booking_reference": "HTL-42",
        "guest_name": payload.get("name", ""),
    }


if __name__ == "__main__":
    server = FormalA2AServer(
        "hotel_agent",
        HOTEL_SPEC,
        MessageMonitor(DemoEnforcer(), verbose=True),
        handle,
        url="http://127.0.0.1:8000/",
    )
    print("Serving hotel_agent on http://127.0.0.1:8000")
    print("Card: http://127.0.0.1:8000/.well-known/agent-card.json")
    server.run(host="127.0.0.1", port=8000)
