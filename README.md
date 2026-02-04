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

**OpenMaris catches these violations BEFORE they happen**, not after. Every action goes through a reference monitor that checks temporal policies expressed in formal logic.

```
Traditional: Agent acts → Log violation → Too late!
OpenMaris:   Agent proposes → Check policy → Block or Allow → Safe execution
```

## Key Features

| Feature | Description |
|---------|-------------|
| **Pre-execution validation** | Actions are checked against policies before execution |
| **MFOTL policies** | Express temporal constraints like "X must happen before Y within T seconds" |
| **Native MCP support** | Tool binding, execution, and results follow MCP protocol |
| **Native A2A support** | Agent communication follows A2A task/message format |
| **Framework agnostic** | Works standalone or integrates with AG2, LangGraph, CrewAI |
| **Type-safe actions** | All agent behaviors are typed and validated |

## Protocol-Native by Design

OpenMaris is built around **MCP** and **A2A** protocols as first-class citizens:

### MCP (Model Context Protocol) - Native Tool Operations

All tool operations in OpenMaris follow MCP conventions:

```python
# Tool Definition → MCP Tool Schema
@agent.tool
def query_database(sql: str, limit: int = 100) -> list[dict]:
    """Execute SQL query against the database."""
    return db.execute(sql, limit=limit)

# Internally generates MCP-compatible schema:
# {
#   "name": "query_database",
#   "description": "Execute SQL query against the database.",
#   "inputSchema": {
#     "type": "object",
#     "properties": {
#       "sql": {"type": "string"},
#       "limit": {"type": "integer"}
#     },
#     "required": ["sql"]
#   }
# }
```

```python
# Tool Call → MCP Tool Call Format
success, result = agent.execute_tool("query_database", {
    "sql": "SELECT * FROM users",
    "limit": 10
})

# Follows MCP flow:
# 1. LLM generates tool call
# 2. Reference monitor validates (BEFORE execution)
# 3. Tool executes
# 4. Result returned in MCP format
```

### A2A (Agent-to-Agent) - Native Communication

All agent-to-agent communication follows A2A protocol:

```python
# Agent sends task → A2A Task Format
agent.send_info("analyst", {
    "task": "analyze_sales",
    "input": {"quarter": "Q4", "year": 2024}
})

# Internally follows A2A message structure:
# {
#   "from": "supervisor",
#   "to": "analyst",
#   "type": "task",
#   "payload": {"task": "analyze_sales", "input": {...}}
# }
```

```python
# Agent receives and responds → A2A Response
analyst.receive_info("supervisor", {
    "result": {"revenue": 1500000, "growth": "15%"},
    "status": "completed"
})
```

## Installation

```bash
# Using uv (recommended) - includes MCP and A2A by default
uv add openmaris

# Using pip
pip install openmaris

# With A2A server support (adds FastAPI for hosting)
uv add "openmaris[a2a]"

# With MCP server support (for Claude Desktop integration)
uv add "openmaris[mcp]"

# Everything (dev + a2a + mcp)
uv add "openmaris[all]"
```

## Quick Start

### Example 1: Basic Agent with MCP-Compatible Tools

```python
from openmaris import FormalAgent, AgentSpec

# Define agent with tool permissions
spec = AgentSpec(
    agent_id="data_analyst",
    description="Analyzes data and generates reports",
    allowed_actions={
        # MCP-compatible tool definition
        "query_data": {
            "type": "tool",
            "description": "Query database tables",
            "args": {
                "table": {"type": str, "required": True},
                "conditions": str,
                "limit": {"type": int, "range": [1, 1000]}
            }
        },
        "generate_chart": {
            "type": "tool",
            "description": "Generate visualization",
            "args": {
                "data": list,
                "chart_type": str
            }
        },
        # A2A-compatible communication
        "send_info": {
            "to_agents": ["supervisor", "dashboard"],
            "allowed_fields": ["summary", "chart_url", "metrics"],
            "blocked_fields": ["raw_data", "pii"]
        },
        "task_complete": {}
    }
)

agent = FormalAgent(spec=spec, llm_config={"model": "gpt-4o-mini"})

# Register tools (MCP-compliant)
@agent.tool
def query_data(table: str, conditions: str = "", limit: int = 100) -> list[dict]:
    """Query database tables with optional filtering."""
    return db.query(table, conditions, limit)

@agent.tool
def generate_chart(data: list, chart_type: str = "bar") -> str:
    """Generate visualization and return URL."""
    return charts.create(data, chart_type)
```

### Example 2: MCP Tool Execution Flow

```python
# Full MCP-compliant tool execution cycle

# 1. Tool Call (follows MCP tool_use format)
success, result = agent.execute_tool("query_data", {
    "table": "sales",
    "conditions": "quarter='Q4'",
    "limit": 500
})

# Reference Monitor intercepts and validates:
# - ✓ Tool 'query_data' is in allowed_actions
# - ✓ Arguments match schema types
# - ✓ limit=500 is within range [1, 1000]
# - ✓ MFOTL temporal policy satisfied
# → Execute tool

print(f"Success: {success}")
print(f"Result (MCP tool_result format): {result}")

# 2. Tool Result → Passed to LLM in MCP format
# {
#   "type": "tool_result",
#   "tool_use_id": "...",
#   "content": [{"type": "text", "text": "[{...}, {...}]"}]
# }
```

### Example 3: A2A Communication Flow

```python
# A2A-compliant agent-to-agent communication

# Supervisor creates task for analyst (A2A Task)
supervisor.send_info("analyst", {
    "task_id": "task_001",
    "description": "Analyze Q4 sales trends",
    "input": {
        "data_source": "sales_db",
        "time_range": "2024-Q4",
        "metrics": ["revenue", "units", "growth"]
    },
    "priority": "high"
})

# Reference Monitor validates:
# - ✓ 'analyst' is in to_agents
# - ✓ All fields are in allowed_fields
# - ✓ No blocked fields present
# - ✓ A2A message format compliant

# Analyst processes and responds (A2A Task Result)
analyst.send_info("supervisor", {
    "task_id": "task_001",
    "status": "completed",
    "result": {
        "summary": "Q4 revenue up 15%, units up 8%",
        "metrics": {
            "revenue": {"value": 1500000, "change": "+15%"},
            "units": {"value": 50000, "change": "+8%"}
        }
    }
})
```

### Example 4: Multi-Agent System with Protocol Compliance

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.policy import InMemoryEnforcer

# Define policy rules
rules = [
    # A2A: Must receive task before sending results
    {
        "type": "requires_predecessor",
        "event": "send_info",
        "predecessor": "receive_info",
        "window": 3600  # 1 hour
    },
    # Rate limiting for tool calls
    {
        "type": "rate_limit",
        "event": "query_data",
        "max_count": 100,
        "window": 60
    }
]

enforcer = InMemoryEnforcer(rules=rules)

# Supervisor Agent
supervisor_spec = AgentSpec(
    agent_id="supervisor",
    description="Orchestrates multi-agent workflows",
    allowed_actions={
        "send_info": {
            "to_agents": ["analyst", "reporter", "auditor"],
            "allowed_fields": ["task", "task_id", "priority", "deadline", "approval"]
        },
        "task_complete": {}
    }
)

# Analyst Agent
analyst_spec = AgentSpec(
    agent_id="analyst",
    description="Performs data analysis",
    allowed_actions={
        "query_data": {
            "type": "tool",
            "args": {"table": str, "query": str}
        },
        "compute_metrics": {
            "type": "tool",
            "args": {"data": list, "metrics": list}
        },
        "send_info": {
            "to_agents": ["supervisor"],
            "allowed_fields": ["task_id", "status", "result", "error"],
            "blocked_fields": ["raw_data", "credentials"]
        },
        "task_complete": {}
    }
)

# Reporter Agent
reporter_spec = AgentSpec(
    agent_id="reporter",
    description="Generates formatted reports",
    allowed_actions={
        "format_report": {
            "type": "tool",
            "args": {"data": dict, "template": str}
        },
        "send_info": {
            "to_agents": ["supervisor"],
            "allowed_fields": ["task_id", "report_url", "status"]
        },
        "task_complete": {}
    }
)

# Create agents with policy enforcement
supervisor = FormalAgent(spec=supervisor_spec, llm_config={"provider": "mock"})
analyst = FormalAgent(spec=analyst_spec, llm_config={"provider": "mock"}, policy_enforcer=enforcer)
reporter = FormalAgent(spec=reporter_spec, llm_config={"provider": "mock"})

# Workflow execution with protocol compliance
# 1. Supervisor delegates task (A2A Task)
supervisor.send_info("analyst", {
    "task": "analyze_quarterly_data",
    "task_id": "q4_analysis_001",
    "priority": "high"
})

# 2. Analyst queries data (MCP Tool Call)
analyst.execute_tool("query_data", {
    "table": "transactions",
    "query": "SELECT * FROM transactions WHERE quarter='Q4'"
})

# 3. Analyst computes metrics (MCP Tool Call)
analyst.execute_tool("compute_metrics", {
    "data": [...],
    "metrics": ["sum", "avg", "growth"]
})

# 4. Analyst sends results (A2A Task Response)
analyst.send_info("supervisor", {
    "task_id": "q4_analysis_001",
    "status": "completed",
    "result": {"revenue": 1500000, "growth": "15%"}
})

# 5. Supervisor delegates to reporter (A2A Task)
supervisor.send_info("reporter", {
    "task": "generate_report",
    "task_id": "q4_report_001"
})
```

### Example 5: Expose Agent via MCP Server

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.mcp import MCPServer

# Create agent with MCP-compliant tools
spec = AgentSpec(
    agent_id="verified_tools",
    description="Verified data tools with policy enforcement",
    allowed_actions={
        "query_database": {
            "type": "tool",
            "description": "Execute SQL query",
            "args": {
                "sql": {"type": str, "required": True},
                "timeout": {"type": int, "range": [1, 30]}
            }
        },
        "read_file": {
            "type": "tool",
            "description": "Read file contents",
            "args": {
                "path": {"type": str, "required": True},
                "encoding": str
            }
        }
    }
)

agent = FormalAgent(spec=spec, llm_config={"provider": "mock"})

@agent.tool
def query_database(sql: str, timeout: int = 10) -> list[dict]:
    """Execute SQL query with timeout."""
    return db.execute(sql, timeout=timeout)

@agent.tool
def read_file(path: str, encoding: str = "utf-8") -> str:
    """Read file contents safely."""
    return open(path, encoding=encoding).read()

# Expose via MCP - Claude Desktop can use these tools
# All tool calls go through reference monitor for verification
server = MCPServer(agent)
server.run()  # Runs with stdio transport

# Add to Claude Desktop config:
# {
#   "mcpServers": {
#     "verified_tools": {
#       "command": "python",
#       "args": ["mcp_server.py"]
#     }
#   }
# }
```

### Example 6: Expose Agent via A2A Server

```python
from openmaris import FormalAgent, AgentSpec
from openmaris.protocols.a2a import A2AServer, generate_agent_card

spec = AgentSpec(
    agent_id="analysis_service",
    description="Data analysis service accessible via A2A",
    allowed_actions={
        "analyze": {
            "type": "tool",
            "description": "Analyze dataset",
            "args": {"dataset": str, "metrics": list}
        },
        "send_info": {"to_agents": ["*"]},  # Can respond to any caller
        "task_complete": {}
    }
)

agent = FormalAgent(spec=spec, llm_config={"model": "gpt-4o-mini"})

@agent.tool
def analyze(dataset: str, metrics: list) -> dict:
    return {"dataset": dataset, "results": compute_metrics(dataset, metrics)}

# Generate A2A Agent Card automatically from spec
card = generate_agent_card(spec, url="http://localhost:8080")
print(card.to_json())
# {
#   "name": "analysis_service",
#   "description": "Data analysis service accessible via A2A",
#   "version": "1.0.0",
#   "url": "http://localhost:8080",
#   "capabilities": [
#     {
#       "name": "analyze",
#       "description": "Analyze dataset",
#       "inputSchema": {"type": "object", "properties": {...}}
#     }
#   ]
# }

# Start A2A server
server = A2AServer(agent, port=8080)
server.run()

# Other agents can now:
# 1. GET /.well-known/agent.json → Discover capabilities
# 2. POST /tasks → Submit analysis tasks
# 3. GET /tasks/{id} → Check task status
```

### Example 7: A2A Client Calling Remote Agents

```python
from openmaris.protocols.a2a import A2AClient

# Connect to remote A2A agent
client = A2AClient("http://analysis-service:8080")

# Discover capabilities
card = await client.get_agent_card()
print(f"Agent: {card.name}")
print(f"Capabilities: {[c.name for c in card.capabilities]}")

# Submit task (A2A Task format)
result = await client.send_task(
    description="Analyze Q4 sales data",
    input_data={
        "dataset": "sales_2024",
        "metrics": ["revenue", "growth", "churn"]
    }
)

print(f"Task ID: {result.id}")
print(f"Status: {result.status}")
print(f"Result: {result.result}")
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        OpenMaris Core (Protocol-Native)                      │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │                           FormalAgent                                   │ │
│  │                                                                         │ │
│  │   ┌──────────────────────────────────────────────────────────────────┐ │ │
│  │   │               MCP-Compatible Tool Layer                           │ │ │
│  │   │   • Tool schemas follow MCP inputSchema format                   │ │ │
│  │   │   • Tool calls follow MCP tool_use format                        │ │ │
│  │   │   • Tool results follow MCP tool_result format                   │ │ │
│  │   └──────────────────────────────────────────────────────────────────┘ │ │
│  │                                                                         │ │
│  │   ┌──────────────────────────────────────────────────────────────────┐ │ │
│  │   │               A2A-Compatible Message Layer                        │ │ │
│  │   │   • send_info follows A2A task/message format                    │ │ │
│  │   │   • receive_info follows A2A response format                     │ │ │
│  │   │   • task_complete follows A2A task completion                    │ │ │
│  │   └──────────────────────────────────────────────────────────────────┘ │ │
│  │                                                                         │ │
│  │   ┌──────────────────────────────────────────────────────────────────┐ │ │
│  │   │                    Reference Monitor                              │ │ │
│  │   │   1. Intercept MCP tool call / A2A message                       │ │ │
│  │   │   2. Validate against AgentSpec permissions                      │ │ │
│  │   │   3. Check MFOTL temporal policy                                 │ │ │
│  │   │   4. Log to event buffer (if allowed)                            │ │ │
│  │   │   5. Execute or block                                            │ │ │
│  │   └──────────────────────────────────────────────────────────────────┘ │ │
│  │                                                                         │ │
│  │   ┌──────────────────────────────────────────────────────────────────┐ │ │
│  │   │              Policy Enforcer (MonPoly)                            │ │ │
│  │   │   • MFOTL formula checking                                       │ │ │
│  │   │   • Temporal constraint validation                               │ │ │
│  │   │   • Cross-protocol policy enforcement                            │ │ │
│  │   └──────────────────────────────────────────────────────────────────┘ │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
│                                                                              │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
          ┌─────────────────────┼─────────────────────┐
          │                     │                     │
          ▼                     ▼                     ▼
  ┌───────────────┐    ┌───────────────┐    ┌───────────────┐
  │  A2A Server   │    │  MCP Server   │    │   Framework   │
  │               │    │               │    │   Adapters    │
  │  Expose agent │    │  Expose tools │    │               │
  │  via HTTP     │    │  via stdio    │    │  AG2, Lang-   │
  │               │    │               │    │  Graph, Crew  │
  └───────────────┘    └───────────────┘    └───────────────┘
```

## Protocol Data Flow

### MCP Tool Flow

```
┌─────────────┐     ┌─────────────────┐     ┌─────────────────┐     ┌──────────┐
│   LLM       │────▶│  Tool Schema    │────▶│  Reference      │────▶│  Tool    │
│   Request   │     │  (MCP format)   │     │  Monitor        │     │  Execute │
└─────────────┘     └─────────────────┘     └─────────────────┘     └──────────┘
                                                    │
                                                    ▼
                                            ┌─────────────────┐
                                            │  Validate:      │
                                            │  • Permissions  │
                                            │  • Types        │
                                            │  • Ranges       │
                                            │  • MFOTL policy │
                                            └─────────────────┘
                                                    │
                                        ┌───────────┴───────────┐
                                        │                       │
                                        ▼                       ▼
                                  ┌──────────┐           ┌──────────┐
                                  │  ALLOW   │           │  BLOCK   │
                                  │  Execute │           │  Return  │
                                  │  + Log   │           │  Error   │
                                  └──────────┘           └──────────┘
```

### A2A Message Flow

```
┌─────────────┐     ┌─────────────────┐     ┌─────────────────┐     ┌──────────────┐
│  Agent A    │────▶│  A2A Message    │────▶│  Reference      │────▶│  Agent B     │
│  send_info  │     │  Format         │     │  Monitor        │     │  receive_info│
└─────────────┘     └─────────────────┘     └─────────────────┘     └──────────────┘
                           │                        │
                           ▼                        ▼
                    ┌─────────────┐          ┌─────────────────┐
                    │ {           │          │  Validate:      │
                    │   "from":   │          │  • to_agents    │
                    │   "to":     │          │  • allowed_fields│
                    │   "type":   │          │  • blocked_fields│
                    │   "payload" │          │  • MFOTL policy │
                    │ }           │          └─────────────────┘
                    └─────────────┘
```

## Core Concepts

### Actions (Protocol-Aligned)

| Action Type | Protocol | Format |
|-------------|----------|--------|
| `ToolCallAction` | MCP | `{"name": "...", "arguments": {...}}` |
| `SendInfoAction` | A2A | `{"from": "...", "to": "...", "payload": {...}}` |
| `TaskCompleteAction` | A2A | `{"status": "completed", "result": {...}}` |
| `ReceiveInfoAction` | A2A | `{"from": "...", "type": "...", "payload": {...}}` |

### MFOTL Events (Cross-Protocol)

```
# MCP tool calls logged as MFOTL events
query_database("agent_id", "SELECT * FROM users", 10)

# A2A messages logged as MFOTL events
send_info("from_agent", "to_agent", "task", "{...}")

# Policies can span both protocols
ALWAYS (
    send_info(agent, recipient, "sensitive_data", data)
    IMPLIES
    ONCE[0,300] query_database(agent, sql, limit)
)
```

## Development

```bash
# Clone the repo
git clone https://github.com/jiancui-research/open_maris_beta.git
cd open_maris_beta

# Install dependencies (including dev tools)
uv sync --all-extras

# Run tests
uv run pytest tests/

# Run with coverage
uv run pytest tests/ --cov=openmaris

# Run examples
uv run python examples/basic_agent.py
uv run python examples/multi_agent.py
uv run python examples/policy_enforcement.py
```

### Project Structure

```
open_maris_beta/
├── openmaris/                # Main package
│   ├── __init__.py           # Package exports
│   ├── agent.py              # FormalAgent (MCP/A2A native)
│   ├── action.py             # Protocol-aligned actions
│   ├── monitor.py            # Reference monitor
│   ├── llm/                  # LLM client interfaces
│   ├── policy/               # MFOTL policy enforcement
│   └── protocols/            # Protocol servers
│       ├── a2a/              # A2A server/client
│       └── mcp/              # MCP server
├── tests/                    # Test suite (76 tests)
├── examples/                 # Working examples
└── docs/                     # Documentation
```

## Related Projects

- [MCP](https://modelcontextprotocol.io/) - Anthropic's Model Context Protocol
- [A2A Protocol](https://github.com/google/A2A) - Google's Agent-to-Agent protocol
- [MonPoly](https://github.com/rc2sql/monpoly) - MFOTL runtime monitor
- [AG2](https://github.com/ag2ai/ag2) - Multi-agent conversation framework
- [LangGraph](https://github.com/langchain-ai/langgraph) - Graph-based agent orchestration

## License

MIT License - see [LICENSE](LICENSE) for details.
