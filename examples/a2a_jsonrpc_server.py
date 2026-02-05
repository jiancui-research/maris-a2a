"""
A2A Server Example (using a2a-sdk)

Exposes a FormalAgent as an A2A-compliant service.
The Reference Monitor validates all incoming messages against MFOTL policies
BEFORE they are processed.

Usage:
    uv run python examples/a2a_jsonrpc_server.py

Test with curl:
    # Get Agent Card
    curl http://localhost:9999/.well-known/agent.json

    # Send a message (JSON-RPC 2.0)
    curl -X POST http://localhost:9999/ \
      -H "Content-Type: application/json" \
      -d '{
        "jsonrpc": "2.0",
        "method": "message/send",
        "params": {
          "message": {
            "role": "user",
            "parts": [{"kind": "text", "text": "Hello, agent!"}],
            "messageId": "msg1"
          }
        },
        "id": "1"
      }'
"""

from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AServer


def main():
    # 1. Define agent specification with allowed actions
    spec = AgentSpec(
        agent_id="analyst",
        description="Data analyst agent that can answer questions about data",
        allowed_actions={
            # Allow receiving incoming A2A messages
            "receive_info": {},
            # Allow completing tasks
            "task_complete": {},
            # Custom tool
            "analyze_data": {
                "args": {"query": str},
                "description": "Analyze data based on a query",
            },
        },
    )

    # 2. Create agent
    agent = FormalAgent(spec=spec)

    # Register a tool
    @agent.tool
    def analyze_data(query: str) -> dict:
        return {"result": f"Analysis for: {query}", "rows": 42}

    # 3. Create A2A server (wraps a2a-sdk with Reference Monitor)
    server = A2AServer(
        agent=agent,
        host="0.0.0.0",
        port=9999,
    )

    print(f"Starting A2A server for agent '{spec.agent_id}'...")
    print(f"Agent Card: http://localhost:9999/.well-known/agent.json")
    print(f"JSON-RPC endpoint: POST http://localhost:9999/")
    print()
    print("Skills:")
    for skill in server.agent_card.skills:
        print(f"  - {skill.name}: {skill.description}")
    print()

    # 4. Run server
    server.run()


if __name__ == "__main__":
    main()
