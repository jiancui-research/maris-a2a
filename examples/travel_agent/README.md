# Travel Agent Example (A2A + MCP)

A distributed multi-agent travel booking system demonstrating OpenMaris with both A2A and MCP protocols.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    MCP Server (:10000)                          │
│  Tools: search_flights, book_flight, search_hotels, book_hotel  │
└─────────────────────────────────────────────────────────────────┘
                    │                              │
                    │ MCP Protocol                 │ MCP Protocol
                    ▼                              ▼
┌─────────────────────────┐        ┌─────────────────────────┐
│  Flight Agent (:8001)   │        │  Hotel Agent (:8002)    │
│  ├─ MCPToolBinder       │        │  ├─ MCPToolBinder       │
│  └─ A2AServer           │        │  └─ A2AServer           │
└─────────────────────────┘        └─────────────────────────┘
                    ▲                              ▲
                    │ A2A Protocol (HTTP)          │
                    └──────────────┬───────────────┘
                                   │
┌─────────────────────────────────────────────────────────────────┐
│                     Coordinator (:8000)                          │
│  └─ A2AAgentBinder + Reference Monitor                          │
└─────────────────────────────────────────────────────────────────┘
```

## Files

| File | Description |
|------|-------------|
| `mcp_server.py` | MCP server providing travel tools |
| `flight_agent.py` | Flight booking agent (A2A server + MCP client) |
| `hotel_agent.py` | Hotel booking agent (A2A server + MCP client) |
| `coordinator.py` | Coordinator that delegates to remote agents |
| `common.py` | Shared database and utilities |
| `demo.py` | Simple in-process demo (no servers needed) |

## Quick Start

### Option 1: Simple Demo (No Servers)

```bash
uv run python examples/travel_agent/demo.py
```

### Option 2: Full Distributed Setup

Run each command in a separate terminal:

```bash
# Terminal 1: MCP Server (provides travel tools)
uv run python examples/travel_agent/mcp_server.py

# Terminal 2: Flight Agent (A2A server)
uv run python examples/travel_agent/flight_agent.py

# Terminal 3: Hotel Agent (A2A server)
uv run python examples/travel_agent/hotel_agent.py

# Terminal 4: Coordinator (sends tasks to agents)
uv run python examples/travel_agent/coordinator.py
```

## How It Works

### 1. MCP Server
Exposes travel tools that agents can call:
- `search_flights(origin, destination, date)`
- `book_flight(flight_id, passenger_name)`
- `search_hotels(city, max_price)`
- `book_hotel(hotel_id, guest_name, nights)`

### 2. Flight/Hotel Agents
Each agent:
- Binds MCP tools via `MCPToolBinder`
- Runs as A2A server via `A2AServer`
- Validates all tool calls through Reference Monitor

### 3. Coordinator
- Discovers remote agents via A2A Agent Cards
- Binds agents via `A2AAgentBinder`
- Validates all outgoing messages before sending
- Delegates tasks to specialized agents

## Key Concepts Demonstrated

| Concept | Where |
|---------|-------|
| MCP tool exposure | `mcp_server.py` |
| MCP tool binding | `flight_agent.py`, `hotel_agent.py` |
| A2A server | `flight_agent.py`, `hotel_agent.py` |
| A2A client | `coordinator.py` |
| Reference Monitor validation | All agents |
| Policy enforcement | `coordinator.py` (blocked actions demo) |

## Communication Flow

```
1. Coordinator: "Search flights NYC → Paris"
       │
       ▼ (Reference Monitor validates)
2. A2AAgentBinder: ALLOWED → HTTP POST to Flight Agent
       │
       ▼
3. Flight Agent receives task
       │
       ▼ (Reference Monitor validates)
4. MCPToolBinder: ALLOWED → calls MCP server
       │
       ▼
5. MCP Server: executes search_flights()
       │
       ▼
6. Result flows back: MCP → Flight Agent → A2A → Coordinator
```
