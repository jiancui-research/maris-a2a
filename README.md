# OpenMaris

**Formal verification layer for A2A agents**

[![CI](https://github.com/jiancui-research/open_maris_beta/actions/workflows/ci.yml/badge.svg)](https://github.com/jiancui-research/open_maris_beta/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

OpenMaris wraps the [Google A2A SDK](https://github.com/google/A2A) with a reference monitor that validates all actions **before** execution.

## Install

```bash
uv add "openmaris[all]"
```

---

## Build an A2A Server

You want to build an agent that other agents can call via A2A protocol.

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AServer

# Step 1: Define what your agent can do
spec = AgentSpec(
    agent_id="analyst",
    allowed_actions={
        # Tools this agent can use
        "query_database": {
            "type": "tool",
            "args": {
                "sql": {"type": str, "required": True},
                "limit": {"type": int, "range": [1, 1000]},
            },
        },
        # Who this agent can send messages to
        "send_info": {
            "to_agents": ["coordinator"],
            "allowed_fields": ["result", "status", "error"],
        },
    }
)

# Step 2: Create agent
agent = FormalAgent(spec=spec, llm_config={"model": "gpt-4o"})

# Step 3: Register your tools
@agent.tool
def query_database(sql: str, limit: int = 100):
    # Your implementation here
    return {"rows": [...], "count": limit}

# Step 4: Expose as A2A server
server = A2AServer(agent, host="0.0.0.0", port=8001)
server.run()  # Now accepting A2A requests at http://localhost:8001
```

**What happens when a request comes in:**

```
A2A Request arrives
       │
       ▼
┌──────────────────────────────────────────────┐
│  FormalAgentExecutor                         │
│                                              │
│  1. Extract message from request             │
│  2. Validate through Reference Monitor       │
│     - Is this request allowed?               │
│     - Does it match receive_info policy?     │
│  3. If blocked → return error                │
│  4. If allowed → agent processes request     │
│     - Tool calls validated before execution  │
│     - Outgoing messages validated before send│
│  5. Return result                            │
└──────────────────────────────────────────────┘
```

---

## Build an A2A Client

You want to build an agent that calls other A2A agents.

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AAgentBinder

# Step 1: Define what your client can do
spec = AgentSpec(
    agent_id="coordinator",
    allowed_actions={
        # Which remote agents this client can call
        "send_info": {
            "to_agents": ["analyst", "reporter"],
            "allowed_fields": ["task", "input", "priority"],
        },
    }
)

# Step 2: Create agent
agent = FormalAgent(spec=spec, llm_config={"model": "gpt-4o"})

# Step 3: Connect to remote A2A agents
binder = A2AAgentBinder(agent)
analyst = await binder.bind_agent("http://localhost:8001", alias="analyst")
reporter = await binder.bind_agent("http://localhost:8002", alias="reporter")

# Step 4: Call remote agents
success, result = await analyst.send_task(
    "Analyze Q4 sales data",
    input_data={"quarter": "Q4", "year": 2024}
)

if success:
    print(f"Result: {result.result}")
else:
    print(f"Blocked: {result.error}")
```

**What happens when you call a remote agent:**

```
analyst.send_task("Analyze data", input_data={...})
       │
       ▼
┌──────────────────────────────────────────────┐
│  FormalA2AClient                             │
│                                              │
│  1. Build message payload                    │
│  2. Validate through Reference Monitor       │
│     - Is "analyst" in to_agents?             │
│     - Are fields in allowed_fields?          │
│  3. If blocked → return (False, error)       │
│  4. If allowed → make HTTP call to remote    │
│  5. Return result                            │
└──────────────────────────────────────────────┘
```

---

## Use MCP Tools

Your agent can also use external tools via MCP protocol.

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.mcp import MCPToolBinder

# Define which MCP tools your agent can use
spec = AgentSpec(
    agent_id="analyst",
    allowed_actions={
        "read_file": {"type": "tool", "args": {"path": str}},
        "search_web": {"type": "tool", "args": {"query": str}},
    }
)

agent = FormalAgent(spec=spec, llm_config={...})

# Connect to MCP server
binder = MCPToolBinder(agent)
await binder.bind_stdio_server("python", ["my_mcp_server.py"])

# Call MCP tools (validated before execution)
success, result = await binder.call("read_file", path="/data/report.txt")
```

---

## Policy Enforcement

The Reference Monitor validates **before** execution:

| Check | What it does |
|-------|--------------|
| **Action allowed** | Is `query_database` in `allowed_actions`? |
| **Argument types** | Is `limit` an integer? |
| **Argument ranges** | Is `limit` between 1 and 1000? |
| **Recipients** | Is `analyst` in `to_agents`? |
| **Allowed fields** | Is `task` in `allowed_fields`? |
| **Blocked fields** | Is `password` in `blocked_fields`? |

If any check fails, the action is **blocked before it runs**.

---

## Examples

```bash
# A2A server example
uv run python examples/a2a_server.py

# Multi-agent workflow
uv run python examples/hospitalgpt.py

# Basic agent
uv run python examples/basic_agent.py
```

## Development

```bash
git clone https://github.com/jiancui-research/open_maris_beta.git
cd open_maris_beta
uv sync --all-extras
uv run pytest tests/  # 100 tests
```

## License

MIT License - see [LICENSE](LICENSE) for details.
