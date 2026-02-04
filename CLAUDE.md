# CLAUDE.md - OpenMaris Development Guidelines

## Project Overview

**OpenMaris** is a framework-agnostic formal verification layer for multi-agent systems. It provides:

- **Pre-execution validation**: All agent actions are checked against policies BEFORE execution
- **MFOTL policy enforcement**: Temporal logic policies via MonPoly
- **Protocol interoperability**: Native support for A2A (Agent-to-Agent) and MCP (Model Context Protocol)
- **No framework lock-in**: Works standalone or integrates with AG2, LangGraph, CrewAI, etc.

## Quick Start

```bash
# Install dependencies
uv sync

# Run tests
uv run pytest tests/

# Run example
uv run python examples/basic_agent.py
```

## Package Management: Always Use uv

This project uses `uv` for Python package management. **Always use `uv run` for all Python commands.**

```bash
# Install dependencies
uv sync

# Run any Python script
uv run python <script.py>

# Run tests
uv run pytest tests/

# Add a dependency
uv add <package>

# Add a dev dependency
uv add --dev <package>
```

**Important:** Do NOT use bare `python` or `pip`. Always prefix with `uv run`.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      External Protocols                      │
│  ┌─────────────┐                          ┌─────────────┐   │
│  │  A2A Client │                          │  MCP Client │   │
│  └──────┬──────┘                          └──────┬──────┘   │
└─────────┼────────────────────────────────────────┼──────────┘
          │                                        │
          ▼                                        ▼
┌─────────────────────────────────────────────────────────────┐
│                     OpenMaris Core                           │
│  ┌─────────────────────────────────────────────────────┐    │
│  │                   FormalAgent                        │    │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │    │
│  │  │ LLM Client  │  │  Tools      │  │  Messages   │  │    │
│  │  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  │    │
│  │         │                │                │         │    │
│  │         ▼                ▼                ▼         │    │
│  │  ┌─────────────────────────────────────────────┐   │    │
│  │  │         Reference Monitor                    │   │    │
│  │  │  • Capture action                           │   │    │
│  │  │  • Validate fields/types                    │   │    │
│  │  │  • Check MFOTL policy (BEFORE execution)    │   │    │
│  │  │  • Log to event buffer (only if allowed)    │   │    │
│  │  └──────────────────────┬──────────────────────┘   │    │
│  │                         │                          │    │
│  │                         ▼                          │    │
│  │  ┌─────────────────────────────────────────────┐   │    │
│  │  │  Policy Enforcer (MonPoly)                  │   │    │
│  │  │  • MFOTL formula checking                   │   │    │
│  │  │  • Temporal constraint validation           │   │    │
│  │  └─────────────────────────────────────────────┘   │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

## Project Structure

```
open_maris_beta/
├── CLAUDE.md                 # This file - development guidelines
├── README.md                 # User-facing documentation
├── pyproject.toml            # Package configuration (uv)
├── openmaris/                # Main package (at root level)
│   ├── __init__.py           # Package exports
│   ├── agent.py              # FormalAgent - main agent class
│   ├── action.py             # Action types (SendInfo, ToolCall, etc.)
│   ├── monitor.py            # BuiltInReferenceMonitor
│   ├── policy/
│   │   ├── __init__.py
│       │   ├── enforcer.py   # MFOTL policy enforcement via MonPoly
│       │   └── mfotl.py      # MFOTL utilities and helpers
│       ├── protocols/
│       │   ├── __init__.py
│       │   ├── a2a/          # A2A protocol support
│       │   │   ├── __init__.py
│       │   │   ├── agent_card.py   # Agent Card generation
│       │   │   ├── server.py       # A2A server implementation
│       │   │   └── client.py       # A2A client for calling other agents
│       │   └── mcp/          # MCP protocol support
│       │       ├── __init__.py
│       │       ├── server.py       # MCP server (expose tools)
│       │       └── resources.py    # MCP resource providers
│       └── llm/
│           ├── __init__.py
│           ├── client.py     # Abstract LLM client interface
│           └── openai.py     # OpenAI implementation
├── tests/
│   ├── __init__.py
│   ├── test_agent.py
│   ├── test_monitor.py
│   ├── test_policy.py
│   └── test_protocols/
│       ├── test_a2a.py
│       └── test_mcp.py
├── examples/
│   ├── basic_agent.py        # Simple agent example
│   ├── multi_agent.py        # Multi-agent with policies
│   ├── a2a_server.py         # Expose agent via A2A
│   └── mcp_server.py         # Expose tools via MCP
└── docs/
    ├── getting_started.md
    ├── formal_verification.md
    ├── a2a_integration.md
    └── mcp_integration.md
```

## Core Concepts

### 1. FormalAgent

The main agent class. Framework-agnostic, with built-in reference monitor.

```python
from openmaris import FormalAgent, AgentSpec

spec = AgentSpec(
    agent_id="analyst",
    description="Data analyst agent",
    allowed_actions={
        "query_data": {"type": "tool", "args": {"table": str}},
        "send_info": {"to_agents": ["supervisor"]}
    }
)

agent = FormalAgent(spec=spec, llm_config={"model": "gpt-4"})
agent.register_tool("query_data", query_function)
```

### 2. Actions

All agent behaviors are expressed as typed Actions:

- `SendInfoAction` - Agent-to-agent communication
- `ToolCallAction` - Tool/function execution
- `TaskCompleteAction` - Task completion signal

### 3. Reference Monitor

Built into every agent. Intercepts ALL actions:

1. **Captures** the action
2. **Validates** fields and types
3. **Checks policy** (MFOTL temporal logic)
4. **Logs** to event buffer (only if allowed)
5. **Executes** or **blocks**

### 4. Policy Enforcement

Uses MonPoly for MFOTL formula checking:

```
# Example policy: data must be queried before sending
EVENTUALLY send_info(from, to, data) IMPLIES
  ONCE query_data(from, table)
```

### 5. Protocol Support

**A2A (Agent-to-Agent Protocol)**
- Expose agents as discoverable services
- Agent Cards describe capabilities
- Task delegation across frameworks

**MCP (Model Context Protocol)**
- Expose tools via MCP server
- Verified tool execution
- Works with Claude Desktop, etc.

## Implementation Roadmap

### Phase 1: Core (Current)
- [ ] Port FormalAgent from maris_formal
- [ ] Port Action classes
- [ ] Port BuiltInReferenceMonitor
- [ ] Basic tests

### Phase 2: Policy
- [ ] Port OnlineEnforcer (MonPoly integration)
- [ ] MFOTL utilities
- [ ] Policy file loading (.mfotl, .sig)

### Phase 3: A2A Protocol
- [ ] Agent Card generation
- [ ] A2A server (expose agents)
- [ ] A2A client (call other agents)
- [ ] Task/artifact handling

### Phase 4: MCP Protocol
- [ ] MCP server implementation
- [ ] Tool schema generation
- [ ] Resource providers
- [ ] Integration tests with Claude Desktop

### Phase 5: Framework Adapters (separate repos)
- [ ] openmaris-ag2
- [ ] openmaris-langgraph
- [ ] openmaris-crewai

## Code Style Guidelines

### Type Hints Required
```python
def execute_action(self, action: Action) -> bool:
    ...
```

### Docstrings for Public Methods
```python
def capture_and_log(self, action: Action) -> bool:
    """
    Capture action, check policy, log if allowed.

    Args:
        action: Action to process

    Returns:
        True if allowed, False if blocked
    """
```

### MFOTL Events Use to_mfotl() Pattern
```python
class ToolCallAction(Action):
    def to_mfotl(self) -> list[str]:
        return [f'{self.tool_name}("{self.agent_id}",{self._format_args()})']
```

## Testing

```bash
# Run all tests
uv run pytest tests/

# Run specific test file
uv run pytest tests/test_agent.py

# Run with coverage
uv run pytest tests/ --cov=openmaris

# Run with verbose output
uv run pytest tests/ -v
```

## MonPoly Setup

MonPoly is required for MFOTL policy enforcement.

### Binary Location (if installed)
```bash
/home/exouser/.opam/4.11.1/bin/monpoly
```

### Installation
See MonPoly documentation: https://github.com/rc2sql/monpoly

## Key Design Decisions

### Why Framework-Agnostic?
- Formal verification shouldn't lock you into a framework
- A2A/MCP enable interop regardless of implementation
- Core verification logic is reusable

### Why Pre-Execution Checking?
- Violations are caught BEFORE damage is done
- More secure than post-hoc logging
- Enables real-time policy enforcement

### Why MFOTL?
- Expresses temporal constraints naturally
- "X must happen before Y within T seconds"
- Well-studied formal semantics
- MonPoly provides efficient runtime monitoring

### Why A2A + MCP?
- A2A: Agent discovery and task delegation
- MCP: Tool exposure and resource access
- Together: Full interoperability stack

## Contributing

1. Check existing issues/TODOs
2. Create feature branch
3. Write tests first
4. Implement feature
5. Ensure all tests pass
6. Submit PR

## Related Projects

- **maris_formal**: Original AG2-based implementation
- **MonPoly**: MFOTL runtime monitor
- **A2A Protocol**: https://github.com/google/A2A
- **MCP**: https://modelcontextprotocol.io/
