#!/usr/bin/env python3
"""
Protocol-Native Example

Demonstrates how OpenMaris natively follows MCP and A2A protocols:
- Tool operations follow MCP format
- Agent communication follows A2A format
- All operations go through the reference monitor

Run with:
    uv run python examples/protocol_native.py
"""

import json
from openmaris import FormalAgent, AgentSpec


def main():
    """Demonstrate protocol-native behavior."""

    print("=" * 70)
    print("OpenMaris Protocol-Native Example")
    print("=" * 70)

    # =========================================================================
    # PART 1: MCP-Compatible Tool Operations
    # =========================================================================

    print("\n" + "=" * 70)
    print("PART 1: MCP (Model Context Protocol) - Tool Operations")
    print("=" * 70)

    # Define agent with MCP-compatible tool specifications
    analyst_spec = AgentSpec(
        agent_id="data_analyst",
        description="Analyzes data using MCP-compatible tools",
        allowed_actions={
            # MCP Tool Definition: name, description, inputSchema
            "query_database": {
                "type": "tool",
                "description": "Execute SQL query against database",
                "args": {
                    "sql": {"type": str, "required": True},
                    "timeout": {"type": int, "range": [1, 60]},
                }
            },
            "compute_stats": {
                "type": "tool",
                "description": "Compute statistics on data",
                "args": {
                    "data": {"type": list, "required": True},
                    "metrics": list,
                }
            },
            "send_info": {
                "to_agents": ["supervisor"],
                "allowed_fields": ["result", "status", "summary", "task_id"],
            },
            "task_complete": {}
        }
    )

    analyst = FormalAgent(spec=analyst_spec, llm_config={"provider": "mock"})

    # Register tools (MCP-compliant implementations)
    @analyst.tool
    def query_database(sql: str, timeout: int = 30) -> list[dict]:
        """Execute SQL query - returns MCP tool_result format."""
        # Simulated database query
        return [
            {"id": 1, "name": "Alice", "revenue": 50000},
            {"id": 2, "name": "Bob", "revenue": 75000},
            {"id": 3, "name": "Carol", "revenue": 60000},
        ]

    @analyst.tool
    def compute_stats(data: list, metrics: list = None) -> dict:
        """Compute statistics - returns MCP tool_result format."""
        if metrics is None:
            metrics = ["sum", "avg"]
        revenues = [d.get("revenue", 0) for d in data if isinstance(d, dict)]
        return {
            "sum": sum(revenues),
            "avg": sum(revenues) / len(revenues) if revenues else 0,
            "count": len(revenues),
        }

    # Show MCP tool schemas
    print("\n📋 MCP Tool Schemas (inputSchema format):")
    print("-" * 50)
    schemas = analyst.get_tool_schemas()
    for schema in schemas:
        func = schema.get("function", {})
        print(f"\nTool: {func.get('name', 'unknown')}")
        if "parameters" in func:
            print(f"  inputSchema: {json.dumps(func['parameters'], indent=4)}")

    # MCP Tool Call Flow
    print("\n\n🔧 MCP Tool Call Flow:")
    print("-" * 50)

    print("\n1. Tool Call (MCP tool_use format):")
    print('   {"name": "query_database", "arguments": {"sql": "SELECT *", "timeout": 10}}')

    print("\n2. Reference Monitor Validation:")
    success, result = analyst.execute_tool("query_database", {
        "sql": "SELECT * FROM sales",
        "timeout": 10
    })
    print(f"   ✓ Tool 'query_database' allowed: {success}")

    print("\n3. Tool Result (MCP tool_result format):")
    print(f"   {json.dumps(result, indent=4)}")

    # Blocked tool call
    print("\n4. Blocked Tool Call (validation failure):")
    success, result = analyst.execute_tool("query_database", {
        "sql": "SELECT * FROM sales",
        "timeout": 120  # Exceeds range [1, 60]
    })
    print(f"   ✗ Blocked: {result}")

    # =========================================================================
    # PART 2: A2A-Compatible Agent Communication
    # =========================================================================

    print("\n\n" + "=" * 70)
    print("PART 2: A2A (Agent-to-Agent Protocol) - Communication")
    print("=" * 70)

    # Define supervisor with A2A-compatible message specifications
    supervisor_spec = AgentSpec(
        agent_id="supervisor",
        description="Orchestrates workflows using A2A protocol",
        allowed_actions={
            "send_info": {
                "to_agents": ["data_analyst", "reporter"],
                "allowed_fields": ["task", "task_id", "input", "priority", "deadline"],
            },
            "task_complete": {}
        }
    )

    supervisor = FormalAgent(spec=supervisor_spec, llm_config={"provider": "mock"})

    # A2A Message Format
    print("\n📨 A2A Message Format:")
    print("-" * 50)

    print("\n1. A2A Task Message (supervisor → analyst):")
    task_message = {
        "task_id": "analysis_001",
        "task": "analyze_quarterly_data",
        "input": {
            "quarter": "Q4",
            "year": 2024,
            "metrics": ["revenue", "growth"]
        },
        "priority": "high"
    }
    print(f"   Payload: {json.dumps(task_message, indent=4)}")

    success, msg = supervisor.send_info("data_analyst", task_message)
    print(f"\n   Reference Monitor: {'✓ Allowed' if success else '✗ Blocked'}")

    print("\n   Internal A2A format:")
    print("""   {
     "from": "supervisor",
     "to": "data_analyst",
     "type": "task",
     "timestamp": 1234567890,
     "payload": {...}
   }""")

    # A2A Response
    print("\n2. A2A Response Message (analyst → supervisor):")
    response_message = {
        "task_id": "analysis_001",
        "status": "completed",
        "result": {
            "summary": "Q4 revenue up 15%",
            "metrics": {"revenue": 185000, "growth": "15%"}
        }
    }
    print(f"   Payload: {json.dumps(response_message, indent=4)}")

    success, msg = analyst.send_info("supervisor", response_message)
    print(f"\n   Reference Monitor: {'✓ Allowed' if success else '✗ Blocked'}")

    # Blocked A2A message
    print("\n3. Blocked A2A Message (wrong recipient):")
    success, msg = supervisor.send_info("unauthorized_agent", {
        "task": "do something"
    })
    print(f"   ✗ Blocked: {msg}")

    # =========================================================================
    # PART 3: Cross-Protocol Workflow
    # =========================================================================

    print("\n\n" + "=" * 70)
    print("PART 3: Cross-Protocol Workflow (MCP Tools + A2A Messages)")
    print("=" * 70)

    print("\n📊 Complete Workflow:")
    print("-" * 50)

    # Reset for clean workflow
    analyst.monitor.clear()
    supervisor.monitor.clear()

    print("\nStep 1: Supervisor sends A2A task →")
    supervisor.send_info("data_analyst", {
        "task_id": "workflow_001",
        "task": "full_analysis",
        "input": {"source": "sales_db"}
    })
    print("         A2A: supervisor → data_analyst [task]")

    print("\nStep 2: Analyst executes MCP tool (query) →")
    success, data = analyst.execute_tool("query_database", {
        "sql": "SELECT * FROM sales WHERE quarter='Q4'",
        "timeout": 30
    })
    print(f"         MCP: query_database → {len(data)} rows")

    print("\nStep 3: Analyst executes MCP tool (compute) →")
    success, stats = analyst.execute_tool("compute_stats", {
        "data": data,
        "metrics": ["sum", "avg"]
    })
    print(f"         MCP: compute_stats → {stats}")

    print("\nStep 4: Analyst sends A2A response →")
    analyst.send_info("supervisor", {
        "task_id": "workflow_001",
        "status": "completed",
        "result": {"summary": f"Total revenue: ${stats['sum']:,}"}
    })
    print("         A2A: data_analyst → supervisor [result]")

    print("\nStep 5: Supervisor sends A2A completion →")
    supervisor.complete_task("Workflow completed successfully")
    print("         A2A: task_complete [success]")

    # =========================================================================
    # PART 4: MFOTL Event Log (Cross-Protocol)
    # =========================================================================

    print("\n\n" + "=" * 70)
    print("PART 4: MFOTL Event Log (Unified Protocol Events)")
    print("=" * 70)

    print("\n📜 Analyst Event Log (MCP + A2A events):")
    print("-" * 50)
    print(analyst.get_event_log())

    print("\n📜 Supervisor Event Log (A2A events):")
    print("-" * 50)
    print(supervisor.get_event_log())

    print("\n\n" + "=" * 70)
    print("Example Complete!")
    print("=" * 70)
    print("""
Key Takeaways:
  • Tool operations follow MCP format (inputSchema, tool_use, tool_result)
  • Agent communication follows A2A format (task, response, completion)
  • Reference monitor validates ALL operations before execution
  • MFOTL event log captures both protocols for policy enforcement
""")


if __name__ == "__main__":
    main()
