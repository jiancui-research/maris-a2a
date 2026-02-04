# OpenMaris

**Framework-agnostic formal verification for multi-agent systems**

OpenMaris provides a verification layer that validates all agent actions BEFORE execution using MFOTL (Metric First-Order Temporal Logic) policies. **MCP and A2A protocols are native** - all tool operations follow MCP format and all agent communication follows A2A format by default.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Why OpenMaris?

Multi-agent systems are powerful but risky. Agents can:
- Send sensitive data to unauthorized recipients
- Execute tools in the wrong order
- Violate business rules that require specific sequences

**OpenMaris catches these violations BEFORE they happen**, not after. Every action goes through a reference monitor that checks policies before execution.

```
Traditional: Agent acts → Log violation → Too late!
OpenMaris:   Agent proposes → Check policy → Block or Allow → Safe execution
```

## Quick Start

```bash
# Install with uv (recommended)
uv add openmaris

# Or with pip
pip install openmaris

# Run the example
uv run python examples/hospitalgpt.py
```

## HospitalGPT Example

A complete multi-agent patient outreach system demonstrating formal verification:

```python
from openmaris import FormalAgent, AgentSpec

# Define analyst with tool permissions and communication rules
analyst_spec = AgentSpec(
    agent_id="analyst",
    description="Data analyst querying patient database",
    allowed_actions={
        # Tool with validated arguments
        "get_patients_by_condition": {
            "type": "tool",
            "args": {
                "condition": {"type": str, "required": True},
                "min_age": {"type": int, "range": [0, 120]},
                "max_age": {"type": int, "range": [0, 120]},
            },
        },
        # Communication limited to supervisor only
        "send_info": {
            "to_agents": ["supervisor"],
            "allowed_fields": ["task_id", "status", "result", "patients"],
        },
        "task_complete": {},
    }
)

analyst = FormalAgent(spec=analyst_spec, llm_config={"provider": "mock"})

# Register tool
@analyst.tool
def get_patients_by_condition(condition: str, min_age: int = 0, max_age: int = 100):
    # Query patient database...
    return {"patients": [...], "count": 5}

# Tool call - validated before execution
success, result = analyst.execute_tool("get_patients_by_condition", {
    "condition": "diabetes",
    "min_age": 45,
    "max_age": 65,
})
# ✓ ALLOWED - arguments valid, within range

# Send results to supervisor
success, msg = analyst.send_info("supervisor", {
    "task_id": "001",
    "status": "completed",
    "patients": result["patients"],
})
# ✓ ALLOWED - supervisor in to_agents, fields allowed

# Try to send to unauthorized agent
success, msg = analyst.send_info("outreach_agent", {"data": "..."})
# ✗ BLOCKED - outreach_agent not in to_agents

# Try to send sensitive field
success, msg = analyst.send_info("supervisor", {"secret_data": "SSN: 123-45-6789"})
# ✗ BLOCKED - secret_data not in allowed_fields
```

Run the full example:
```bash
uv run python examples/hospitalgpt.py
```

Output shows the complete workflow with policy enforcement:
```
======================================================================
HospitalGPT - Multi-Agent Patient Outreach System
======================================================================

STEP 1: Supervisor → Analyst (Task Delegation)
   Reference Monitor: ✓ ALLOWED

STEP 2: Analyst executes tool (get_patients_by_condition)
   Reference Monitor: ✓ ALLOWED
   Result: Found 5 patients

DEMO: Policy Enforcement (Blocked Actions)
❌ Analyst tries to message outreach_agent (not allowed):
   Reference Monitor: ✗ BLOCKED
   Reason: Cannot send to 'outreach_agent' (allowed: ['supervisor'])

MFOTL Event Logs (For Policy Verification)
@1770220336
get_patients_by_condition("analyst","diabetes",45,65)
send_info("analyst","supervisor","message","{...}")
```

## Key Features

| Feature | Description |
|---------|-------------|
| **Pre-execution validation** | Actions are checked against policies before execution |
| **MFOTL policies** | Express temporal constraints like "X must happen before Y" |
| **Native MCP support** | Tool binding and execution follows MCP protocol |
| **Native A2A support** | Agent communication follows A2A format |
| **Framework agnostic** | Works standalone or with AG2, LangGraph, CrewAI |
| **Type-safe actions** | All agent behaviors are typed and validated |

## Using External MCP Tools

Bind external MCP tools while maintaining formal verification:

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.mcp import MCPToolBinder

# Create agent with permission for MCP tools
spec = AgentSpec(
    agent_id="my_agent",
    allowed_actions={
        "query_database": {"type": "tool", "args": {"sql": str}},
        "read_file": {"type": "tool", "args": {"path": str}},
    }
)
agent = FormalAgent(spec=spec, llm_config={...})

# Bind MCP server tools
binder = MCPToolBinder(agent)
await binder.bind_stdio_server("python", ["my_mcp_server.py"])

# Call tools - validated through reference monitor first
success, result = await binder.call("query_database", sql="SELECT * FROM users")
# Reference monitor validates BEFORE the MCP call
```

## Communicating with Remote A2A Agents

Connect to remote A2A agents while maintaining policy enforcement:

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AAgentBinder

# Create local agent with permission to message remote agents
spec = AgentSpec(
    agent_id="coordinator",
    allowed_actions={
        "send_info": {
            "to_agents": ["remote_analyst"],
            "allowed_fields": ["task", "input", "priority"],
        },
    }
)
local_agent = FormalAgent(spec=spec, llm_config={...})

# Bind remote A2A agent
binder = A2AAgentBinder(local_agent)
remote = await binder.bind_agent("http://analyst:8080", alias="remote_analyst")

# Send task - validated through local reference monitor first
success, result = await remote.send_task(
    "Analyze Q4 data",
    input_data={"quarter": "Q4"}
)
# Reference monitor validates BEFORE the A2A HTTP call
```

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                          FormalAgent                                  │
│                                                                       │
│   ┌─────────────────────────────────────────────────────────────┐    │
│   │                    Reference Monitor                         │    │
│   │                                                              │    │
│   │   Every action is intercepted and validated:                │    │
│   │                                                              │    │
│   │   1. Check action is in allowed_actions                     │    │
│   │   2. Validate argument types and ranges                     │    │
│   │   3. Check message recipients and fields                    │    │
│   │   4. Evaluate MFOTL temporal policies                       │    │
│   │   5. Log to event buffer (only if allowed)                  │    │
│   │   6. Execute or block                                       │    │
│   │                                                              │    │
│   └──────────────────────────────────────────────────────────────┘    │
│                                │                                      │
│                    ┌───────────┴───────────┐                         │
│                    ▼                       ▼                         │
│              ┌──────────┐           ┌──────────┐                     │
│              │  ALLOW   │           │  BLOCK   │                     │
│              │  Execute │           │  Return  │                     │
│              │  + Log   │           │  Error   │                     │
│              └──────────┘           └──────────┘                     │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
         │                                              │
         ▼                                              ▼
┌─────────────────────┐                    ┌─────────────────────┐
│  MCP Integration    │                    │  A2A Integration    │
│                     │                    │                     │
│  • MCPServer        │                    │  • A2AServer        │
│    (expose tools)   │                    │    (expose agent)   │
│  • MCPToolBinder    │                    │  • A2AAgentBinder   │
│    (use ext tools)  │                    │    (call agents)    │
└─────────────────────┘                    └─────────────────────┘
```

## Core Concepts

### AgentSpec

Defines what an agent is allowed to do:

```python
spec = AgentSpec(
    agent_id="analyst",
    description="Data analyst agent",
    allowed_actions={
        # Tool with argument validation
        "query_data": {
            "type": "tool",
            "args": {
                "table": {"type": str, "required": True},
                "limit": {"type": int, "range": [1, 1000]},
            }
        },
        # Communication rules
        "send_info": {
            "to_agents": ["supervisor"],         # Can only message supervisor
            "allowed_fields": ["result", "status"],  # Can only send these fields
            "blocked_fields": ["pii", "credentials"], # Never send these
        },
        "task_complete": {}
    }
)
```

### Reference Monitor

Validates every action before execution:

```python
# Tool call validation
success, result = agent.execute_tool("query_data", {
    "table": "users",
    "limit": 5000,  # Exceeds range [1, 1000]
})
# Returns: (False, "Action blocked: Argument 'limit' value 5000 out of range [1, 1000]")

# Message validation
success, msg = agent.send_info("hacker", {"data": "..."})
# Returns: (False, "Action blocked: Cannot send to 'hacker' (allowed: ['supervisor'])")
```

### MFOTL Event Logging

All valid actions are logged for temporal policy verification:

```python
print(agent.get_event_log())
# @1770220336
# query_data("analyst","users",100)
# send_info("analyst","supervisor","message","{\"result\": \"...\"}")
```

## Installation Options

```bash
# Core package
uv add openmaris

# With A2A server support (adds FastAPI)
uv add "openmaris[a2a]"

# With MCP SDK
uv add "openmaris[mcp]"

# Everything (dev + a2a + mcp)
uv add "openmaris[all]"
```

## Development

```bash
# Clone
git clone https://github.com/jiancui-research/open_maris_beta.git
cd open_maris_beta

# Install dependencies
uv sync --all-extras

# Run tests (76 tests)
uv run pytest tests/

# Run examples
uv run python examples/hospitalgpt.py
uv run python examples/basic_agent.py
uv run python examples/protocol_native.py

# Run distributed A2A example (3 terminals)
uv run python examples/distributed_travel_agent.py --server flight --port 8001
uv run python examples/distributed_travel_agent.py --server hotel --port 8002
uv run python examples/distributed_travel_agent.py --coordinator
```

## Examples

| Example | Description |
|---------|-------------|
| `hospitalgpt.py` | Multi-agent patient outreach with policy enforcement |
| `basic_agent.py` | Simple agent with tools and messaging |
| `protocol_native.py` | MCP tool flow and A2A message flow demo |
| `distributed_travel_agent.py` | **Distributed A2A**: Remote agents communicate via HTTP |

## Distributed A2A Example

The `distributed_travel_agent.py` demonstrates true agent-to-agent communication where agents run on separate servers:

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AServer, A2AAgentBinder

# 1. Create agent and run as A2A server
flight_agent = FormalAgent(spec=flight_spec, llm_config={...})
server = A2AServer(flight_agent, host="0.0.0.0", port=8001)
await server.run()  # Exposes /.well-known/agent.json

# 2. From another process, bind and call remote agent
coordinator = FormalAgent(spec=coordinator_spec, llm_config={...})
binder = A2AAgentBinder(coordinator)
flight = await binder.bind_agent("http://localhost:8001", alias="flight_agent")

# 3. Send task (validated locally, then sent via HTTP)
success, result = await flight.send_task(
    "Search flights",
    input_data={"origin": "NYC", "destination": "Paris"}
)
# Reference monitor validates BEFORE the HTTP call is made
```

## Related Projects

- [MCP](https://modelcontextprotocol.io/) - Anthropic's Model Context Protocol
- [A2A Protocol](https://github.com/google/A2A) - Google's Agent-to-Agent protocol
- [MonPoly](https://github.com/rc2sql/monpoly) - MFOTL runtime monitor

## License

MIT License - see [LICENSE](LICENSE) for details.
