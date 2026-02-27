# OpenMaris

Formal verification layer for multi-agent systems with pre-execution policy enforcement.

[![CI](https://github.com/jiancui-research/open_maris_beta/actions/workflows/ci.yml/badge.svg)](https://github.com/jiancui-research/open_maris_beta/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

OpenMaris extends agent workflows with a built-in Reference Monitor that validates actions before they execute. It supports:

- local tool calls (`tool_name(...)`)
- agent-to-agent messaging (`send_info`)
- A2A protocol integration (Google A2A SDK wrappers)
- MCP tool integration (Model Context Protocol binders/servers)
- MFOTL event logging and policy enforcement

## Installation

### Use as a library

```bash
uv add "openmaris[all]"
```

### Develop from source

```bash
git clone https://github.com/jiancui-research/open_maris_beta.git
cd open_maris_beta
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

server = A2AServer(agent, host="0.0.0.0", port=8080)
server.run()
```

Runnable reference example:

```bash
uv run python examples/a2a_server.py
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
