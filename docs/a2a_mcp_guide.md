# A2A and MCP Integration Guide

This guide explains how to use the **A2A (Agent-to-Agent) Protocol** and **MCP (Model Context Protocol)** based on the official implementations, and how OpenMaris integrates with these protocols.

> **a2a-sdk 1.1.2.** The SDK removed `A2AStarletteApplication`, `A2ACardResolver`
> and the pydantic `a2a.types`; apps are assembled from `a2a.server.routes`
> factories and clients from `a2a.client.create_client`. The OpenMaris wrappers
> (`FormalA2AServer`, `FormalA2AClient`) hide that: see the README and
> `examples/a2a_server.py`. The raw-SDK snippets below predate 1.1.2 and are
> kept only to show what the wrappers stand in for.

## Table of Contents

- [A2A Protocol Overview](#a2a-protocol-overview)
- [MCP Protocol Overview](#mcp-protocol-overview)
- [Defining an A2A Agent](#defining-an-a2a-agent)
- [Calling an A2A Agent (Client)](#calling-an-a2a-agent-client)
- [Exposing MCP Tools](#exposing-mcp-tools)
- [Binding MCP Tools to an Agent](#binding-mcp-tools-to-an-agent)
- [Combined A2A + MCP Architecture](#combined-a2a--mcp-architecture)
- [OpenMaris Integration](#openmaris-integration)

---

## A2A Protocol Overview

The **Agent-to-Agent (A2A) Protocol** enables communication between AI agents built on different frameworks. Key concepts:

| Concept | Description |
|---------|-------------|
| **Agent Card** | JSON schema describing agent's identity, capabilities, and endpoints |
| **Skills** | Specific capabilities an agent can perform |
| **Tasks** | Units of work delegated between agents |
| **Streaming** | Real-time response streaming via SSE |

### Installation

```bash
# Core SDK
pip install a2a-sdk

# With HTTP server (FastAPI/Starlette)
pip install "a2a-sdk[http-server]"
```

---

## MCP Protocol Overview

The **Model Context Protocol (MCP)** standardizes how applications discover and use tools and resources.

| Concept | Description |
|---------|-------------|
| **Tools** | Functions that can be called (like `find_agent`, `query_database`) |
| **Resources** | Data endpoints (like `resource://agent_cards/list`) |
| **Server** | Exposes tools and resources |
| **Client** | Consumes tools and resources |

### Installation

```bash
pip install mcp
```

---

## Defining an A2A Agent

An A2A agent consists of three parts:

### 1. Agent Card (Identity + Capabilities)

```python
from a2a.types import AgentCard, AgentCapabilities, AgentSkill

# Define what the agent can do
skill = AgentSkill(
    id='book_flight',
    name='Book Flight Tickets',
    description='Searches and books flight tickets',
    tags=['travel', 'flights'],
    examples=['Book a flight to Paris', 'Find flights on June 15'],
)

# Create the agent card
agent_card = AgentCard(
    name='Flight Booking Agent',
    description='Agent that handles flight searches and bookings',
    url='http://localhost:8080/',
    version='1.0.0',
    default_input_modes=['text'],
    default_output_modes=['text'],
    capabilities=AgentCapabilities(streaming=True),
    skills=[skill],
)
```

### 2. Agent Executor (Business Logic)

```python
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.utils import new_agent_text_message

class FlightAgentExecutor(AgentExecutor):
    """Handles incoming requests to the flight agent."""

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        # Get user's message
        user_message = context.message.parts[0].root.text

        # Process the request (your business logic)
        result = await self.search_flights(user_message)

        # Send response back
        await event_queue.enqueue_event(new_agent_text_message(result))

    async def cancel(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        raise Exception('cancel not supported')

    async def search_flights(self, query: str) -> str:
        # Your flight search logic here
        return f"Found 3 flights for: {query}"
```

### 3. Server (HTTP Endpoint)

```python
import uvicorn
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore

# Create request handler
request_handler = DefaultRequestHandler(
    agent_executor=FlightAgentExecutor(),
    task_store=InMemoryTaskStore(),
)

# Create and run server
server = A2AStarletteApplication(
    agent_card=agent_card,
    http_handler=request_handler,
)

uvicorn.run(server.build(), host='0.0.0.0', port=8080)
```

---

## Calling an A2A Agent (Client)

To communicate with a remote A2A agent:

```python
import httpx
from uuid import uuid4
from a2a.client import A2AClient, A2ACardResolver
from a2a.types import MessageSendParams, SendMessageRequest, SendStreamingMessageRequest

async def call_remote_agent():
    base_url = 'http://localhost:8080'

    async with httpx.AsyncClient() as httpx_client:
        # 1. Discover the agent (fetch its card)
        resolver = A2ACardResolver(httpx_client=httpx_client, base_url=base_url)
        agent_card = await resolver.get_agent_card()

        print(f"Connected to: {agent_card.name}")
        print(f"Skills: {[s.name for s in agent_card.skills]}")

        # 2. Create client
        client = A2AClient(httpx_client=httpx_client, agent_card=agent_card)

        # 3. Send a message (non-streaming)
        payload = {
            'message': {
                'role': 'user',
                'parts': [{'kind': 'text', 'text': 'Book a flight to Paris on June 15'}],
                'messageId': uuid4().hex,
            },
        }
        request = SendMessageRequest(
            id=str(uuid4()),
            params=MessageSendParams(**payload)
        )
        response = await client.send_message(request)
        print(response.model_dump(mode='json', exclude_none=True))

        # 4. Or send streaming message
        streaming_request = SendStreamingMessageRequest(
            id=str(uuid4()),
            params=MessageSendParams(**payload)
        )
        async for chunk in client.send_message_streaming(streaming_request):
            print(chunk.model_dump(mode='json', exclude_none=True))
```

---

## Exposing MCP Tools

Create an MCP server that exposes tools and resources:

```python
from mcp.server.fastmcp import FastMCP

# Create MCP server
mcp = FastMCP('travel-tools', host='localhost', port=10100)

# Define a tool using decorator
@mcp.tool(
    name='search_flights',
    description='Search for available flights between cities',
)
def search_flights(origin: str, destination: str, date: str) -> dict:
    """Search flights in the database."""
    # Your search logic here
    return {
        'flights': [
            {'id': 'FL001', 'price': 299, 'airline': 'Delta'},
            {'id': 'FL002', 'price': 349, 'airline': 'United'},
        ]
    }

@mcp.tool()
def book_flight(flight_id: str, passenger_name: str) -> dict:
    """Book a specific flight."""
    return {'confirmation': f'CONF-{flight_id}-12345'}

# Define a resource (data endpoint)
@mcp.resource('resource://flights/available', mime_type='application/json')
def get_available_flights() -> dict:
    """Get all available flights."""
    return {'flights': [...]}

# Run the server
mcp.run(transport='sse')  # or 'stdio'
```

---

## Binding MCP Tools to an Agent

An agent can use MCP tools by connecting to an MCP server:

```python
from mcp import ClientSession
from mcp.client.sse import sse_client

async def use_mcp_tools():
    # Connect to MCP server via SSE
    url = 'http://localhost:10100/sse'

    async with sse_client(url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            # Initialize the session
            await session.initialize()

            # List available tools
            tools = await session.list_tools()
            print(f"Available tools: {[t.name for t in tools.tools]}")

            # Call a tool
            result = await session.call_tool(
                'search_flights',
                arguments={
                    'origin': 'NYC',
                    'destination': 'Paris',
                    'date': '2024-06-15'
                }
            )
            print(f"Result: {result.content[0].text}")

            # Read a resource
            resource = await session.read_resource('resource://flights/available')
            print(f"Resource: {resource.contents[0].text}")
```

---

## Combined A2A + MCP Architecture

The most powerful pattern combines A2A for agent-to-agent communication with MCP for tool/resource access:

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Orchestrator Agent                           │
│                                                                      │
│   1. Receive user request                                           │
│   2. Query MCP Server to find appropriate agent                     │
│   3. Get Agent Card from MCP resource                               │
│   4. Call agent via A2A protocol                                    │
│   5. Agent uses MCP tools to complete task                          │
│   6. Return results to user                                         │
└─────────────────────────────────────────────────────────────────────┘
          │                                            │
          │ A2A Protocol                               │ MCP Protocol
          ▼                                            ▼
┌──────────────────────┐                    ┌──────────────────────┐
│   Task Agents        │                    │    MCP Server        │
│                      │                    │                      │
│  • Flight Agent      │◄───────────────────│  Tools:              │
│  • Hotel Agent       │    uses tools      │  • search_flights    │
│  • Car Rental Agent  │                    │  • search_hotels     │
│                      │                    │  • query_database    │
└──────────────────────┘                    │                      │
                                            │  Resources:          │
                                            │  • agent_cards/list  │
                                            │  • agent_cards/{id}  │
                                            └──────────────────────┘
```

### Example: Travel Planner with MCP Registry

```python
# 1. MCP Server stores agent cards and provides discovery
@mcp.tool(name='find_agent')
def find_agent(query: str) -> dict:
    """Find the best agent for a task using embeddings."""
    # Use embeddings to match query to agent capabilities
    best_match = find_best_matching_agent(query)
    return best_match.agent_card

@mcp.resource('resource://agent_cards/{name}')
def get_agent_card(name: str) -> dict:
    """Get a specific agent's card."""
    return load_agent_card(name)

# 2. Orchestrator uses MCP to find agents, then A2A to call them
async def orchestrate_travel_request(user_query: str):
    # Find appropriate agent via MCP
    async with mcp_session() as session:
        result = await session.call_tool('find_agent', {'query': user_query})
        agent_card = AgentCard(**json.loads(result.content[0].text))

    # Call agent via A2A
    async with httpx.AsyncClient() as client:
        a2a_client = A2AClient(client, agent_card)
        response = await a2a_client.send_message(create_request(user_query))
        return response
```

---

## OpenMaris Integration

OpenMaris adds **formal verification** on top of A2A and MCP:

### Using External MCP Tools with Verification

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.mcp import MCPToolBinder

# Define agent with tool permissions
spec = AgentSpec(
    agent_id="travel_coordinator",
    allowed_actions={
        "search_flights": {
            "type": "tool",
            "args": {"origin": str, "destination": str, "date": str}
        },
        "search_hotels": {
            "type": "tool",
            "args": {"city": str, "checkin": str, "checkout": str}
        },
    }
)
agent = FormalAgent(spec=spec, llm_config={...})

# Bind MCP server tools
binder = MCPToolBinder(agent)
await binder.bind_stdio_server("python", ["mcp_travel_server.py"])

# Call tools - VALIDATED through reference monitor BEFORE MCP call
success, result = await binder.call("search_flights", {
    "origin": "NYC",
    "destination": "Paris",
    "date": "2024-06-15"
})
```

### Communicating with Remote A2A Agents with Verification

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AAgentBinder

# Define what this agent can communicate
spec = AgentSpec(
    agent_id="coordinator",
    allowed_actions={
        "send_info": {
            "to_agents": ["flight_agent", "hotel_agent"],
            "allowed_fields": ["destination", "dates", "budget"],
        },
    }
)
agent = FormalAgent(spec=spec, llm_config={...})

# Bind remote A2A agents
binder = A2AAgentBinder(agent)
flight_agent = await binder.bind_agent("http://flight-service:8080", alias="flight_agent")
hotel_agent = await binder.bind_agent("http://hotel-service:8080", alias="hotel_agent")

# Send task - VALIDATED through local reference monitor BEFORE A2A call
success, result = await flight_agent.send_task(
    "Book flight to Paris",
    input_data={"destination": "Paris", "dates": "June 15-20"}
)
# Reference monitor ensures:
# - flight_agent is in allowed to_agents
# - Only allowed_fields are sent
# - All communication is logged for audit
```

### Key Benefit: Pre-execution Validation

```
Without OpenMaris:
  Agent calls MCP tool → Tool executes → Log result → Too late if wrong!

With OpenMaris:
  Agent proposes tool call → Reference Monitor validates → Block or Allow → Safe execution
```

---

## Summary

| Protocol | Purpose | OpenMaris Role |
|----------|---------|----------------|
| **A2A** | Agent-to-agent communication | Validates who can talk to whom, what data can be sent |
| **MCP** | Tool/resource access | Validates tool arguments, enforces permissions |
| **OpenMaris** | Formal verification layer | Pre-execution validation for both protocols |

## References

- [A2A Protocol](https://a2a-protocol.org) - Official specification
- [A2A Python SDK](https://github.com/a2aproject/a2a-python) - Python implementation
- [A2A Samples](https://github.com/a2aproject/a2a-samples) - Example implementations
- [MCP](https://modelcontextprotocol.io/) - Model Context Protocol
