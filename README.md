# OpenMaris

**Framework-agnostic formal verification for multi-agent systems**

OpenMaris provides a verification layer that validates all agent actions BEFORE execution using MFOTL (Metric First-Order Temporal Logic) policies. It supports A2A and MCP protocols for seamless interoperability across different agent frameworks.

## Features

- **Pre-execution validation** - Actions are checked against policies before they run
- **MFOTL policy enforcement** - Express temporal constraints like "X must happen before Y"
- **Framework agnostic** - Works standalone or with AG2, LangGraph, CrewAI, etc.
- **A2A protocol support** - Expose agents as discoverable services
- **MCP protocol support** - Expose verified tools to MCP clients (Claude Desktop, etc.)

## Installation

```bash
# Using uv (recommended)
uv add openmaris

# Using pip
pip install openmaris

# With A2A support
uv add "openmaris[a2a]"

# With MCP support
uv add "openmaris[mcp]"

# Everything
uv add "openmaris[all]"
```

## Quick Start

```python
from openmaris import FormalAgent, AgentSpec

# Define agent capabilities
spec = AgentSpec(
    agent_id="analyst",
    description="Data analyst agent",
    allowed_actions={
        "query_data": {"type": "tool", "args": {"table": str}},
        "send_info": {"to_agents": ["supervisor"]}
    }
)

# Create agent with LLM
agent = FormalAgent(
    spec=spec,
    llm_config={"model": "gpt-4o-mini"}
)

# Register tools
agent.register_tool("query_data", my_query_function)

# All actions go through the reference monitor
# - Validates action is allowed
# - Checks MFOTL policy
# - Logs to event buffer
# - Executes only if permitted
result = agent.execute_tool("query_data", {"table": "patients"})
```

## Architecture

```
Agent Action → Reference Monitor → MFOTL Policy Check → Execute or Block
                    ↓                      ↓
              Validate Fields         MonPoly Check
              Check Types            (temporal logic)
                    ↓                      ↓
              Log to Buffer          Allow or Block
```

## Policy Example

```
# Policy: Cannot send patient data without prior query
ALWAYS (
  send_info(agent, recipient, "patient_data", data)
  IMPLIES
  ONCE[0,300] query_patients(agent, condition)
)
```

This policy ensures an agent must query patient data within the last 5 minutes before sending it.

## Protocol Support

### A2A (Agent-to-Agent)

Expose your agents as A2A-compatible services:

```python
from openmaris.protocols.a2a import A2AServer

server = A2AServer(agent)
server.run(port=8080)

# Other A2A clients can now discover and call your agent
```

### MCP (Model Context Protocol)

Expose verified tools via MCP:

```python
from openmaris.protocols.mcp import MCPServer

server = MCPServer(agent)
server.run()

# Tools are now available to Claude Desktop, etc.
# All calls go through the reference monitor
```

## Documentation

- [Getting Started](docs/getting_started.md)
- [Formal Verification Guide](docs/formal_verification.md)
- [A2A Integration](docs/a2a_integration.md)
- [MCP Integration](docs/mcp_integration.md)

## Development

```bash
# Clone the repo
git clone git@github.com:jiancui-research/open_maris_beta.git
cd open_maris_beta

# Install dependencies
uv sync

# Run tests
uv run pytest tests/

# Run with coverage
uv run pytest tests/ --cov=openmaris
```

## Related Projects

- [MonPoly](https://github.com/rc2sql/monpoly) - MFOTL runtime monitor
- [A2A Protocol](https://github.com/google/A2A) - Google's agent interoperability protocol
- [MCP](https://modelcontextprotocol.io/) - Anthropic's Model Context Protocol

## License

MIT
