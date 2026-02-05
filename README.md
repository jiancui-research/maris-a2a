# OpenMaris

**Formal verification layer for A2A-compatible agents**

[![CI](https://github.com/jiancui-research/open_maris_beta/actions/workflows/ci.yml/badge.svg)](https://github.com/jiancui-research/open_maris_beta/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

OpenMaris wraps the [Google A2A SDK](https://github.com/google/A2A) with a reference monitor that validates all actions **before** execution. Build A2A-compatible agents that can use MCP tools and communicate with other agents - all with policy enforcement.

## Architecture

```
┌────────────────────────────────────────────────────────────────────┐
│                   A2A-Compatible FormalAgent                       │
│                                                                    │
│   A2A Request ──► FormalAgentExecutor ──► Reference Monitor        │
│                                               │                    │
│                                               ▼                    │
│                                          agent.run()               │
│                                               │                    │
│                  ┌────────────────────────────┼───────────────┐    │
│                  ▼                            ▼               ▼    │
│           Local Tools                   MCP Tools       A2A Agents │
│           (@agent.tool)              (MCPToolBinder) (A2AAgentBinder)│
│                  │                            │               │    │
│                  └────────────────────────────┴───────────────┘    │
│                                               │                    │
│                                               ▼                    │
│                                      Reference Monitor             │
│                              (validates ALL before execution)      │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

## Quick Start

```bash
uv add "openmaris[all]"
```

### 1. Create an A2A-Compatible Agent

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AServer

# Define what the agent can do
spec = AgentSpec(
    agent_id="analyst",
    allowed_actions={
        "query_database": {
            "type": "tool",
            "args": {"sql": {"type": str}, "limit": {"type": int, "range": [1, 1000]}},
        },
        "send_info": {
            "to_agents": ["coordinator"],
            "allowed_fields": ["result", "status"],
        },
    }
)

agent = FormalAgent(spec=spec, llm_config={"model": "gpt-4o"})

# Register local tools
@agent.tool
def query_database(sql: str, limit: int = 100):
    return {"rows": [...], "count": limit}

# Expose as A2A server
server = A2AServer(agent, host="0.0.0.0", port=8001)
server.run()
```

### 2. Use MCP Tools

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.mcp import MCPToolBinder

# Agent with permission to use external MCP tools
spec = AgentSpec(
    agent_id="analyst",
    allowed_actions={
        "read_file": {"type": "tool", "args": {"path": str}},
        "search_web": {"type": "tool", "args": {"query": str}},
    }
)

agent = FormalAgent(spec=spec, llm_config={...})

# Bind MCP server tools
binder = MCPToolBinder(agent)
await binder.bind_stdio_server("python", ["mcp_server.py"])

# Call MCP tools (goes through reference monitor first)
success, result = await binder.call("read_file", path="/data/report.txt")
# If "read_file" not in allowed_actions or path validation fails → blocked
```

### 3. Call Other A2A Agents

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AAgentBinder

# Local agent with permission to message remote agents
spec = AgentSpec(
    agent_id="coordinator",
    allowed_actions={
        "send_info": {
            "to_agents": ["analyst", "reporter"],
            "allowed_fields": ["task", "input", "priority"],
        },
    }
)

local_agent = FormalAgent(spec=spec, llm_config={...})

# Bind remote A2A agents
binder = A2AAgentBinder(local_agent)
analyst = await binder.bind_agent("http://localhost:8001", alias="analyst")

# Send task (validated through local reference monitor first)
success, result = await analyst.send_task(
    "Analyze Q4 sales data",
    input_data={"quarter": "Q4", "year": 2024}
)
# If "analyst" not in to_agents or fields not allowed → blocked before HTTP call
```

## How It Works

### FormalAgentExecutor (Server Side)

Validates incoming A2A requests before the agent processes them:

```
Remote client sends A2A message
        │
        ▼
┌─────────────────────────────────────────────────────────┐
│              FormalAgentExecutor                        │
│                                                         │
│  1. Extract message from A2A request                    │
│  2. Create ReceiveInfoAction                            │
│  3. Pass through agent.monitor.capture_and_log()        │
│  4. If blocked → return TaskState.failed                │
│  5. If allowed → agent.run(message) → return result     │
└─────────────────────────────────────────────────────────┘
```

### FormalA2AClient (Client Side)

Validates outgoing A2A requests before making HTTP calls:

```
User calls remote.send_task("Analyze data", input={...})
        │
        ▼
┌─────────────────────────────────────────────────────────┐
│              FormalA2AClient                            │
│                                                         │
│  1. Build payload from description + input              │
│  2. Call local_agent.send_info(alias, payload)          │
│     └─► Goes through LOCAL reference monitor            │
│  3. If blocked → return (False, "blocked by policy")    │
│  4. If allowed → make actual HTTP A2A call              │
└─────────────────────────────────────────────────────────┘
```

### MCPToolBinder

Validates MCP tool calls before execution:

```
User calls binder.call("read_file", path="/etc/passwd")
        │
        ▼
┌─────────────────────────────────────────────────────────┐
│              MCPToolBinder                              │
│                                                         │
│  1. Call agent.execute_tool("read_file", {path: ...})   │
│     └─► Goes through reference monitor                  │
│  2. If blocked → return (False, "blocked by policy")    │
│  3. If allowed → call actual MCP server                 │
└─────────────────────────────────────────────────────────┘
```

## Policy Enforcement

The reference monitor validates:

| Check | Example |
|-------|---------|
| **Action allowed** | Is `query_database` in `allowed_actions`? |
| **Argument types** | Is `limit` an integer? |
| **Argument ranges** | Is `limit` between 1 and 1000? |
| **Recipients** | Is `analyst` in `to_agents`? |
| **Message fields** | Is `task` in `allowed_fields`? |
| **Blocked fields** | Is `ssn` in `blocked_fields`? |

All checks happen **before** execution. If blocked, the action never runs.

## Installation

```bash
# Core only
uv add openmaris

# With A2A server/client
uv add "openmaris[a2a]"

# With MCP tools
uv add "openmaris[mcp]"

# Everything
uv add "openmaris[all]"
```

## Examples

```bash
# Multi-agent workflow with policy enforcement
uv run python examples/hospitalgpt.py

# A2A server
uv run python examples/a2a_server.py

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
