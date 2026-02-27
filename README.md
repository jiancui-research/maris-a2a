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

## Quick Start

Use `AgentBuilder` to define an agent in a single fluent chain — permissions, tools,
LLM config, and policy all in one place:

```python
from openmaris import AgentBuilder

agent = (
    AgentBuilder("analyst")
    .description("Analyzes patient data")
    .llm("gpt-4o")
    .tool("query_database",
          description="Run SQL queries",
          args={"sql": str, "limit": {"type": int, "range": [1, 1000]}},
          handler=my_query_fn)
    .send_to(["coordinator"], allowed_fields=["result", "status"])
    .complete_task()
    .build()
)

# Tools can also be registered after build with the decorator
@agent.tool
def summarize(text: str) -> str:
    return text[:200]
```

See [`examples/builder_agent.py`](examples/builder_agent.py) for a full runnable example.

---

## Build an A2A Server

Extend the SDK's `AgentExecutor` with formal verification using `FormalA2AServer`.

```python
from openmaris import AgentBuilder
from openmaris.protocols.a2a import FormalA2AServer

agent = (
    AgentBuilder("analyst")
    .llm("gpt-4o")
    .tool("query_database",
          description="Run SQL queries",
          args={
              "sql": {"type": str, "required": True},
              "limit": {"type": int, "range": [1, 1000]},
          })
    .send_to(["coordinator"], allowed_fields=["result", "status", "error"])
    .build()
)

@agent.tool
def query_database(sql: str, limit: int = 100):
    return {"rows": [...], "count": limit}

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
from openmaris import AgentBuilder
from openmaris.protocols.a2a import A2AAgentBinder

agent = (
    AgentBuilder("coordinator")
    .llm("gpt-4o")
    .send_to(["analyst", "reporter"], allowed_fields=["task", "input", "priority"])
    .build()
)

binder = A2AAgentBinder(agent)
analyst = await binder.bind_agent("http://localhost:8001", alias="analyst")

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
from openmaris import AgentBuilder
from openmaris.protocols.mcp import MCPToolBinder

agent = (
    AgentBuilder("analyst")
    .tool("read_file", args={"path": str})
    .tool("search_web", args={"query": str})
    .build()
)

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

### Temporal Policies with MFOTL

Beyond per-action checks, OpenMaris supports **MFOTL (Metric First-Order Temporal Logic)** policies for constraints that span time — e.g., "data exports require a recent query" or "max 10 API calls per minute."

```python
from openmaris.policy import InMemoryEnforcer, MFOTLPolicy, generate_signature_from_spec

# Generate MFOTL signature from your agent's spec
predicates = generate_signature_from_spec(spec)

# Define temporal rules
enforcer = InMemoryEnforcer(rules=[
    {"type": "requires_predecessor", "event": "export_records",
     "predecessor": "query_patients", "window": 300},
    {"type": "rate_limit", "event": "export_records",
     "max_count": 10, "window": 60},
])

# Attach to agent — violations are blocked before execution
agent = FormalAgent(spec=spec, llm_config={...}, policy_enforcer=enforcer)
```

See the [MFOTL Quickstart Guide](docs/mfotl_quickstart.md) for the full walkthrough, or run the demo:

```bash
uv run python examples/mfotl_policy_demo.py
```

---

## Examples

```bash
# Builder API (recommended starting point)
uv run python examples/builder_agent.py

# MFOTL policy demo (allow/block behavior)
uv run python examples/mfotl_policy_demo.py

# A2A server example
uv run python examples/a2a_server.py

# HospitalGPT (formal_maris_beta port)
# 1) regenerate formal-compatible YAML/SIG artifacts
uv run python examples/hospitalgpt.py --generate-artifacts
# 2) run workflow with policy-enforcement demos (includes blocked actions)
uv run python examples/hospitalgpt.py

# Basic agent (manual AgentSpec construction)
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
