# OpenMaris

**Pre-execution verification for multi-agent systems**

[![CI](https://github.com/jiancui-research/open_maris_beta/actions/workflows/ci.yml/badge.svg)](https://github.com/jiancui-research/open_maris_beta/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

OpenMaris validates agent actions **before** execution. Every tool call and message is checked against policies first.

```
Traditional: Agent acts → Log violation → Too late
OpenMaris:   Agent proposes → Check policy → Block or Allow
```

## Quick Start

```bash
uv add openmaris
```

```python
from openmaris import FormalAgent, AgentSpec

# Define what the agent can do
spec = AgentSpec(
    agent_id="analyst",
    allowed_actions={
        "query_data": {
            "type": "tool",
            "args": {"limit": {"type": int, "range": [1, 100]}},
        },
        "send_info": {
            "to_agents": ["supervisor"],
            "allowed_fields": ["summary", "count"],
        },
    }
)

agent = FormalAgent(spec=spec, llm_config={"provider": "mock"})

@agent.tool
def query_data(limit: int = 10):
    return {"results": [...], "count": limit}

# Allowed - limit within range
success, result = agent.execute_tool("query_data", {"limit": 50})

# Blocked - limit exceeds range
success, result = agent.execute_tool("query_data", {"limit": 500})
# Returns: (False, "Action blocked: Argument 'limit' value 500 out of range [1, 100]")

# Blocked - unauthorized recipient
success, msg = agent.send_info("hacker", {"data": "..."})
# Returns: (False, "Action blocked: Cannot send to 'hacker' (allowed: ['supervisor'])")
```

## Features

| Feature | Description |
|---------|-------------|
| **Pre-execution validation** | Actions checked before execution, not after |
| **Tool argument validation** | Type checking and range constraints |
| **Communication control** | Restrict recipients and message fields |
| **MFOTL event logging** | Audit trail for temporal policy verification |
| **A2A protocol support** | Expose agents via Google's A2A protocol |
| **MCP protocol support** | Integrate with Anthropic's MCP tools |

## Policy Enforcement

### Tool Argument Validation

```python
spec = AgentSpec(
    agent_id="analyst",
    allowed_actions={
        "query_patients": {
            "type": "tool",
            "args": {
                "condition": {"type": str, "required": True},
                "min_age": {"type": int, "range": [0, 120]},
                "max_age": {"type": int, "range": [0, 120]},
            },
        },
    }
)
```

### Communication Control

```python
spec = AgentSpec(
    agent_id="analyst",
    allowed_actions={
        "send_info": {
            "to_agents": ["supervisor"],           # Can only message supervisor
            "allowed_fields": ["summary", "count"], # Only these fields allowed
            "blocked_fields": ["pii", "ssn"],       # These fields always blocked
        },
    }
)
```

## A2A Protocol

Expose agents as A2A servers or call remote A2A agents:

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AServer, A2AAgentBinder

# Expose agent as A2A server
agent = FormalAgent(spec=my_spec, llm_config={...})
server = A2AServer(agent, host="0.0.0.0", port=8001)
await server.run()

# Call remote A2A agent (with local policy enforcement)
binder = A2AAgentBinder(local_agent)
remote = await binder.bind_agent("http://localhost:8001", alias="remote_agent")
success, result = await remote.send_task("Analyze data", input_data={...})
```

## MCP Protocol

Expose tools via MCP or consume external MCP tools:

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.mcp import MCPServer, MCPToolBinder

# Expose agent tools via MCP
server = MCPServer(agent)
await server.run_stdio()

# Bind external MCP tools (with policy enforcement)
binder = MCPToolBinder(agent)
await binder.bind_stdio_server("python", ["my_mcp_server.py"])
success, result = await binder.call("external_tool", arg="value")
```

## Installation

```bash
# Core
uv add openmaris

# With A2A support
uv add "openmaris[a2a]"

# With MCP support
uv add "openmaris[mcp]"

# Everything
uv add "openmaris[all]"
```

## Examples

```bash
# Basic agent with tool and communication policies
uv run python examples/basic_agent.py

# Multi-agent workflow with policy enforcement
uv run python examples/hospitalgpt.py

# A2A distributed agents
uv run python examples/a2a_server.py
```

## Development

```bash
git clone https://github.com/jiancui-research/open_maris_beta.git
cd open_maris_beta
uv sync --all-extras
uv run pytest tests/  # 100 tests
```

## Getting Help

- [GitHub Issues](https://github.com/jiancui-research/open_maris_beta/issues) for bugs and features
- [CONTRIBUTING.md](CONTRIBUTING.md) for contributor guidelines

## License

MIT License - see [LICENSE](LICENSE) for details.
