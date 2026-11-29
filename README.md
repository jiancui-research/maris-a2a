# OpenMaris

Formal verification layer for multi-agent systems with pre-execution policy enforcement.

[![CI](https://github.com/jiancui-research/maris-a2a/actions/workflows/ci.yml/badge.svg)](https://github.com/jiancui-research/maris-a2a/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

OpenMaris extends agent workflows with a built-in Reference Monitor that validates actions before they execute. It supports:

- local tool calls (`tool_name(...)`)
- agent-to-agent messaging (`send_info`)
- A2A protocol integration (Google A2A SDK wrappers)
- MCP tool integration (Model Context Protocol binders/servers)
- MFOTL event logging and policy enforcement

For a local A2A run with no model credentials, install the locked dependencies
with `uv sync --locked --extra a2a`, then run
`uv run --locked --extra a2a python examples/a2a_server.py` and
`uv run --locked --extra a2a python examples/a2a_client.py` in separate terminals.
The client reports decisions for a permitted hotel message and a restricted
travel message. The examples use synthetic data and a simple demonstration
policy. For formal policies use `openmaris.policy.MonPolyEnforcer`.

## Installation

### Use as a library

```bash
uv add 'openmaris[a2a] @ git+https://github.com/jiancui-research/maris-a2a.git@81cffd1cdd4eb517c589ee2f6f24151936dbd249'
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

`FormalA2AServer` extends the SDK's `AgentExecutor`, so nothing reaches your
handler without a policy decision first.

```python
from openmaris import AgentSpec
from openmaris.protocols.a2a import FormalA2AServer, MessageMonitor
from openmaris.policy import MonPolyEnforcer

spec = AgentSpec(
    agent_id="hotel_agent",
    description="Books hotels on behalf of the customer",
    allowed_actions={
        "send_info": {
            "hotel_booking_confirmation": {"description": "A confirmed booking"},
        },
    },
)

def handle(payload: dict) -> dict:
    return {"message_type": "hotel_booking_confirmation", "booking_reference": "HTL-42"}

server = FormalA2AServer(
    "hotel_agent", spec, MessageMonitor(MonPolyEnforcer(policy)), handle,
    url="http://127.0.0.1:8000/",
)
server.run(host="127.0.0.1", port=8000)
```

To serve an agent you already built, `FormalA2AServer.from_agent(agent, handle)`
reuses that agent's own enforcer, so a message arriving over A2A is checked
against the same history as one it sends locally.

**Two checks per request.** The peer's message before the handler runs, and the
handler's reply before it goes back:

```
peer message
     │
     ▼  MessageMonitor.check   ──────  blocked → task fails, handler never runs
     │
     ▼  your handler
     │
     ▼  MessageMonitor.check   ──────  blocked → task fails, reply never sent
     │                                 undeclared message_type → task fails
     ▼
   reply
```

The reply is held to the spec as well as to the policy: its `message_type` must
be one the agent advertises. That keeps the advertised surface, which is where
the agent card's skills come from, equal to the admitted one.

---

## Build an A2A Client

`FormalA2AClient` checks a message **before the network call**, so a blocked
payload never reaches an HTTP request.

```python
import httpx
from openmaris.protocols.a2a import FormalA2AClient, MessageMonitor

client = FormalA2AClient("customer", "hotel_agent", MessageMonitor(enforcer))

async with httpx.AsyncClient() as http:
    # Refuses a URL whose agent card names someone other than "hotel_agent":
    # the peer id is the recipient argument of every event this client emits.
    await client.connect("http://127.0.0.1:8000", http)

    result = await client.send({"message_type": "hotel_customer_info", "name": "Ada"})
    print(result.accepted, result.text or result.reason)

    await client.close()
```

The receiver checks the same message again against its own history, because the
callee does not trust the caller's enforcement.

Both ends are covered by `result.accepted`: this agent's own policy blocked it
and nothing was sent, or the peer's policy did and it reports a failed task.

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
| `Client` - calls remote agents | `FormalA2AClient` - validates before the network call |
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

# HospitalGPT (ported from the research artifact)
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
git clone https://github.com/jiancui-research/maris-a2a.git
cd maris-a2a
uv sync --all-extras
```

## Quickstart (Runnable)

From the repository root:

```bash
uv run python examples/basic_agent.py
```

If you are running without `uv`, this fallback works:

```bash
PYTHONPATH=. python3 examples/basic_agent.py
```

Expected output includes both allowed and blocked actions, for example:

```text
OpenMaris Basic Agent Example
Success: True
Action blocked: Type validation failed: Argument 'limit' value 500 out of range [1, 100]
```

## Builder API (Recommended)

The fluent `AgentBuilder` API is the fastest way to define an agent policy, LLM config, and tools in one chain.

```python
from openmaris import AgentBuilder

agent = (
    AgentBuilder("medical_analyst")
    .description("Analyzes patient data")
    .llm("gpt-4o-mini")
    .tool(
        "query_patients",
        args={"condition": str, "limit": {"type": int, "range": [1, 100]}},
    )
    .send_to(["supervisor"], allowed_fields=["summary", "patient_count"])
    .complete_task()
    .build()
)

@agent.tool
def query_patients(condition: str, limit: int = 10) -> list:
    return []
```

Runnable builder example:

```bash
uv run python examples/builder_agent.py
# or: PYTHONPATH=. python3 examples/builder_agent.py
```

## Architecture and Core Concepts

| Concept | What it means in OpenMaris |
|---|---|
| OpenMaris | A verify-before-execute control plane for agent actions |
| MFOTL | Metric First-Order Temporal Logic event model for policy/audit logs |
| A2A | Agent-to-Agent protocol wrappers with validation on inbound/outbound messaging |
| MCP | Model Context Protocol tool binding/server support with validation before tool execution |

Validation flow:

```text
Action request (tool call or message)
  -> Reference Monitor
     -> Allowed action check
     -> Field/type/range checks
     -> Optional policy enforcer (InMemory or MonPoly)
  -> ALLOW: execute + append MFOTL event
  -> BLOCK: return reason, no side effects
```

## A2A Integration

OpenMaris wraps the official `a2a-sdk`:

- `openmaris.protocols.a2a.A2AServer` (alias of `FormalA2AServer`)
- `openmaris.protocols.a2a.A2AAgentBinder` / `FormalA2AClient`

Minimal server pattern:

```python
from openmaris import AgentBuilder
from openmaris.protocols.a2a import A2AServer

agent = (
    AgentBuilder("analyst")
    .tool("query_patients", args={"condition": str})
    .receive_info()
    .complete_task()
    .build()
)

server = FormalA2AServer.from_agent(agent, handle, port=8000)
server.run(port=8000)
```

Runnable reference example, server and client:

```bash
uv run --extra a2a python examples/a2a_server.py    # one terminal
uv run --extra a2a python examples/a2a_client.py    # another
```

## MCP Integration

OpenMaris exposes and consumes MCP tools:

- `openmaris.protocols.mcp.MCPServer`
- `openmaris.protocols.mcp.MCPToolBinder`

Minimal binder pattern:

```python
from openmaris import AgentBuilder
from openmaris.protocols.mcp import MCPToolBinder

agent = AgentBuilder("coordinator").tool("read_file", args={"path": str}).build()
binder = MCPToolBinder(agent)

# Example stdio binding
# await binder.bind_stdio_server("python", ["my_mcp_server.py"])
```

## Examples and Expected Outputs

| Example | Command | What to expect |
|---|---|---|
| Basic agent policy enforcement | `uv run python examples/basic_agent.py` | Allowed and blocked tool/message actions plus MFOTL log |
| Builder API usage | `uv run python examples/builder_agent.py` | Fluent spec construction and policy checks |
| HospitalGPT workflow | `uv run python examples/hospitalgpt.py` | Multi-agent outreach flow and blocked unsafe actions |
| Protocol-native A2A + MCP concepts | `uv run python examples/protocol_native.py` | Combined protocol flow and unified MFOTL event logs |

For an A2A and MCP deep dive, see [docs/a2a_mcp_guide.md](docs/a2a_mcp_guide.md).

## Development and Testing

```bash
# install all dependencies
uv sync --all-extras

# run tests
uv run pytest tests/

# run with coverage
uv run pytest tests/ --cov=openmaris

# lint
uv run ruff check openmaris/

# type check
uv run mypy openmaris/
```

## Contributing

Contribution workflow, coding conventions, and PR checklist are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Policy and Safety Caveats

- OpenMaris enforces only the rules you define in `allowed_actions` and policy enforcers.
- Passing monitor checks does not replace domain compliance review (security, legal, medical, privacy).
- `examples/hospitalgpt.py` is a toy workflow with simulated data, not clinical guidance.
- Keep sensitive fields explicitly blocked (`blocked_fields`) and validate payload schemas for production use.

## License

MIT. See [LICENSE](LICENSE).
