#!/usr/bin/env python3
"""
A2A Server Example

Demonstrates exposing a FormalAgent as an A2A-compatible service.

Requires: pip install openmaris[a2a]

Run with:
    uv run python examples/a2a_server.py

Then test with:
    curl http://localhost:8080/.well-known/agent.json
    curl -X POST http://localhost:8080/tasks -H "Content-Type: application/json" \
         -d '{"description": "Analyze patient data", "input": {"condition": "diabetes"}}'
"""

import sys

# Check for required dependencies
try:
    from fastapi import FastAPI
    import uvicorn
except ImportError:
    print("A2A server requires FastAPI and uvicorn.")
    print("Install with: uv add openmaris[a2a]")
    sys.exit(1)

from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AServer, generate_agent_card


# Sample data
SAMPLE_PATIENTS = [
    {"id": 1, "name": "John Doe", "condition": "diabetes"},
    {"id": 2, "name": "Jane Smith", "condition": "hypertension"},
    {"id": 3, "name": "Bob Johnson", "condition": "diabetes"},
]


def main():
    """Run A2A server example."""

    # Create agent spec
    spec = AgentSpec(
        agent_id="medical_analyst",
        description="Analyzes patient data and provides medical insights",
        allowed_actions={
            "query_patients": {
                "type": "tool",
                "description": "Query patient records by condition",
                "args": {
                    "condition": str,
                },
            },
            "analyze_trends": {
                "type": "tool",
                "description": "Analyze trends in patient data",
                "args": {
                    "metric": str,
                },
            },
            "send_info": {
                "to_agents": ["supervisor"],
            },
            "task_complete": {},
        },
    )

    # Create agent (using mock LLM for demo)
    agent = FormalAgent(
        spec=spec,
        llm_config={"provider": "mock"},
    )

    # Register tools
    @agent.tool
    def query_patients(condition: str) -> list:
        """Query patients by condition."""
        return [p for p in SAMPLE_PATIENTS if p["condition"].lower() == condition.lower()]

    @agent.tool
    def analyze_trends(metric: str) -> dict:
        """Analyze trends in patient data."""
        return {
            "metric": metric,
            "total_patients": len(SAMPLE_PATIENTS),
            "conditions": {
                "diabetes": 2,
                "hypertension": 1,
            },
        }

    # Generate Agent Card
    card = generate_agent_card(spec, url="http://localhost:8080")

    print("=" * 60)
    print("OpenMaris A2A Server Example")
    print("=" * 60)

    print("\nAgent Card:")
    print(card.to_json())

    print("\n" + "-" * 60)
    print("Starting A2A Server on http://localhost:8080")
    print("-" * 60)
    print("\nEndpoints:")
    print("  GET  /.well-known/agent.json  - Agent discovery")
    print("  POST /tasks                    - Create task")
    print("  GET  /tasks/{id}              - Get task status")
    print("  POST /tasks/{id}/cancel       - Cancel task")
    print("  GET  /health                  - Health check")

    print("\nTest with:")
    print("  curl http://localhost:8080/.well-known/agent.json")
    print("")

    # Create and run server
    server = A2AServer(agent, host="0.0.0.0", port=8080)
    server.run()


if __name__ == "__main__":
    main()
