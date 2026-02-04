#!/usr/bin/env python3
"""
MCP Server - Provides customer information tool via Model Context Protocol.

This server exposes the customer database tool that the coordinator
uses to get customer info before booking.

Run with:
    uv run python examples/travel_agent/mcp_server.py
"""

import json
from common import MCP_SERVER_PORT, get_customer, CUSTOMERS_DB


def main():
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError:
        print("ERROR: MCP SDK not installed.")
        print("Install with: uv add mcp")
        return

    print("=" * 60)
    print("Customer Database MCP Server")
    print("=" * 60)

    mcp = FastMCP("customer-db", host="localhost", port=MCP_SERVER_PORT)

    @mcp.tool(
        name="get_customer",
        description="Get customer information by ID for booking"
    )
    def mcp_get_customer(customer_id: str) -> str:
        """
        Get customer information.

        Args:
            customer_id: Customer ID (e.g., "C001", "C002")

        Returns:
            JSON with customer details (name, email, phone, loyalty_tier)
        """
        result = get_customer(customer_id)
        return json.dumps(result, indent=2)

    @mcp.tool(
        name="list_customers",
        description="List all available customers"
    )
    def mcp_list_customers() -> str:
        """List all customers in the database."""
        return json.dumps({
            "customers": [{"id": c["id"], "name": c["name"]} for c in CUSTOMERS_DB]
        }, indent=2)

    print(f"\nMCP Tools available:")
    print("  - get_customer(customer_id) - Get customer info for booking")
    print("  - list_customers() - List all customers")
    print(f"\nCustomers in database:")
    for c in CUSTOMERS_DB:
        print(f"  - {c['id']}: {c['name']} ({c['loyalty_tier']})")
    print(f"\nServer running on http://localhost:{MCP_SERVER_PORT}")
    print("-" * 60)

    mcp.run(transport="sse")


if __name__ == "__main__":
    main()
