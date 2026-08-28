#!/usr/bin/env python3
"""
Call a remote A2A agent, checked before the network.

    uv run --extra a2a python examples/a2a_server.py    # in one terminal
    uv run --extra a2a python examples/a2a_client.py    # in another

The first message is allowed and answered. The second carries flight PII, and
the client's own check stops it before any HTTP request is made.
"""
import asyncio

import httpx

from openmaris.protocols.a2a import FormalA2AClient, MessageMonitor

from a2a_server import DemoEnforcer  # noqa: E402  (same directory)

BASE_URL = "http://127.0.0.1:8000"


async def main() -> None:
    client = FormalA2AClient("customer", "hotel_agent", MessageMonitor(DemoEnforcer()))
    async with httpx.AsyncClient() as http:
        # connect() refuses a URL whose card names an agent other than peer_id.
        await client.connect(BASE_URL, http)

        allowed = await client.send(
            {"message_type": "hotel_customer_info", "name": "Ada Lovelace"}
        )
        print(f"1. hotel_customer_info  -> accepted={allowed.accepted}  {allowed.text}")

        blocked = await client.send(
            {"message_type": "flight_customer_info", "passport_number": "X1234567"}
        )
        print(f"2. flight_customer_info -> accepted={blocked.accepted}  {blocked.reason}")

        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
