# OpenMaris

**Formal verification layer for A2A agents**

[![CI](https://github.com/jiancui-research/open_maris_beta/actions/workflows/ci.yml/badge.svg)](https://github.com/jiancui-research/open_maris_beta/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

OpenMaris extends the [Google A2A SDK](https://github.com/google/A2A) with a Reference Monitor that validates all actions **before** execution.

## Install

```bash
uv add "openmaris[all]"
```

---

## Build an A2A Server

Extend the SDK's `AgentExecutor` with formal verification using `FormalA2AServer`.

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import FormalA2AServer

# Step 1: Define what your agent is allowed to do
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
        # Who this agent can message
        "send_info": {
            "to_agents": ["coordinator"],
            "allowed_fields": ["result", "status", "error"],
        },
    }
)

# Step 2: Create FormalAgent (has Reference Monitor built-in)
agent = FormalAgent(spec=spec, llm_config={"model": "gpt-4o"})

# Step 3: Register your tools
@agent.tool
def query_database(sql: str, limit: int = 100):
    return {"rows": [...], "count": limit}

# Step 4: Expose as A2A server
server = FormalA2AServer(agent, host="0.0.0.0", port=8001)
server.run()
```

**What OpenMaris adds to the SDK:**

```
A2A Request
     │
     ▼
┌─────────────────────────────────────────────────────────────────┐
│  A2A SDK: A2AStarletteApplication + DefaultRequestHandler       │
│                           │                                     │
│                           ▼                                     │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  OpenMaris: FormalAgentExecutor (extends AgentExecutor)    │ │
│  │                                                            │ │
│  │  1. Extract message from request                           │ │
│  │  2. Validate through Reference Monitor                     │ │
│  │     - Is this request allowed by policy?                   │ │
│  │  3. If blocked → return TaskState.failed                   │ │
│  │  4. If allowed → agent.run()                               │ │
│  │     - Tool calls validated before execution                │ │
│  │     - Outgoing messages validated before send              │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## Build an A2A Client

Call remote A2A agents with policy enforcement using `FormalA2AClient`.

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AAgentBinder

# Step 1: Define what your client is allowed to do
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

# Step 2: Create FormalAgent
agent = FormalAgent(spec=spec, llm_config={"model": "gpt-4o"})

# Step 3: Connect to remote A2A agents (returns FormalA2AClient instances)
binder = A2AAgentBinder(agent)
analyst = await binder.bind_agent("http://localhost:8001", alias="analyst")

# Step 4: Call remote agent
success, result = await analyst.send_task(
    "Analyze Q4 sales data",
    input_data={"quarter": "Q4", "year": 2024}
)
```

**What OpenMaris adds to the SDK:**

```
analyst.send_task("Analyze data", input_data={...})
     │
     ▼
┌─────────────────────────────────────────────────────────────────┐
│  OpenMaris: FormalA2AClient (wraps SDK's A2AClient)             │
│                                                                 │
│  1. Build message payload                                       │
│  2. Validate through Reference Monitor                          │
│     - Is "analyst" in to_agents?                                │
│     - Are fields in allowed_fields?                             │
│  3. If blocked → return (False, error) - NO HTTP call made      │
│  4. If allowed → SDK's A2AClient makes HTTP call                │
└─────────────────────────────────────────────────────────────────┘
```

---

## Use MCP Tools

Your agent can also use external tools via MCP protocol, with policy enforcement.

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.mcp import MCPToolBinder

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

# Call MCP tools (validated through Reference Monitor first)
success, result = await binder.call("read_file", path="/data/report.txt")
```

---

## What OpenMaris Adds

| A2A SDK (Original) | OpenMaris (Extension) |
|--------------------|-----------------------|
| `AgentExecutor` - you implement | `FormalAgentExecutor` - validates incoming requests |
| `A2AClient` - calls remote agents | `FormalA2AClient` - validates before calling |
| No policy checking | `AgentSpec` defines allowed actions |
| Any request processed | Requests validated against policy |
| Any tool runs | Tools validated (types, ranges) before execution |
| Any message sent | Messages validated (recipients, fields) before send |

---

## Policy Enforcement

The Reference Monitor validates **before** execution:

| Check | Example |
|-------|---------|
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

# HospitalGPT (formal_maris_beta port)
# 1) regenerate formal-compatible YAML/SIG artifacts
uv run python examples/hospitalgpt.py --generate-artifacts
# 2) run workflow with policy-enforcement demos (includes blocked actions)
uv run python examples/hospitalgpt.py

# Basic agent
uv run python examples/basic_agent.py
```

HospitalGPT quickstart: [docs/hospitalgpt_quickstart.md](docs/hospitalgpt_quickstart.md)

## Development

```bash
git clone https://github.com/jiancui-research/open_maris_beta.git
cd open_maris_beta
uv sync --all-extras
uv run pytest tests/  # 100 tests
```

## License

MIT License - see [LICENSE](LICENSE) for details.
