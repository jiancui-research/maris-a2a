# MFOTL Policy Quickstart

This guide walks you through defining an agent, generating an MFOTL signature, writing temporal policies, and seeing allow/block enforcement in action.

**MFOTL** (Metric First-Order Temporal Logic) lets you express constraints like "an agent may only export data if it queried that data within the last 5 minutes" as formal, machine-checkable policies.

---

## Step 1: Define Your Agent

Use `AgentSpec` to declare what the agent is allowed to do — tools, communication targets, and field-level controls:

```python
from openmaris import FormalAgent, AgentSpec

spec = AgentSpec(
    agent_id="data_analyst",
    description="Queries and exports patient data",
    allowed_actions={
        "query_patients": {
            "type": "tool",
            "args": {
                "condition": str,
                "limit": {"type": int, "range": [1, 100]},
            },
        },
        "export_records": {
            "type": "tool",
            "args": {
                "format": str,
                "limit": {"type": int, "range": [1, 500]},
            },
        },
        "send_info": {
            "to_agents": ["supervisor"],
            "allowed_fields": ["summary", "patient_count"],
            "blocked_fields": ["raw_data", "patient_names"],
        },
        "task_complete": {},
    },
)
```

The Reference Monitor enforces these declarations at runtime — before any action executes.

---

## Step 2: Bind MCP Tools (Optional)

If your agent uses external tools via MCP, bind them with `MCPToolBinder`:

```python
from openmaris.protocols.mcp import MCPToolBinder

binder = MCPToolBinder(agent)
await binder.bind_stdio_server("python", ["my_mcp_server.py"])

# Tool calls go through the Reference Monitor before reaching MCP
success, result = await binder.call("query_patients", condition="diabetes", limit=10)
```

All MCP tool calls are validated against `allowed_actions` before the MCP call is made.

---

## Step 3: Generate MFOTL Signature

A **signature file** (`.sig`) declares the typed predicates that your policies reference. Generate one directly from your `AgentSpec`:

```python
from openmaris.policy import generate_signature_from_spec
from openmaris.policy.mfotl import generate_signature

predicates = generate_signature_from_spec(spec)
signature_text = generate_signature(predicates)
print(signature_text)
```

Output:

```
query_patients(string,string,int)
export_records(string,string,int)
send_info(string,string,string,string)
task_complete(string,string,int)
```

You can also write `.sig` files by hand (see [Reference: Signature File Format](#signature-file-format) below).

---

## Step 4: Write MFOTL Policies

Express temporal constraints as MFOTL formulas:

```python
from openmaris.policy import MFOTLPolicy

policy = MFOTLPolicy("""
    # Data Accuracy: exporting requires a recent query
    ALWAYS (
        export_records(agent, format, limit)
        IMPLIES
        ONCE[0,300] query_patients(agent, condition, limit)
    )
""")

valid, msg = policy.validate()
# valid=True, msg="Valid"
```

This formula reads: "It is **always** the case that if `export_records` occurs, then `query_patients` must have occurred **once** within the last 300 seconds."

### Common Patterns

| Pattern | Formula | Meaning |
|---------|---------|---------|
| Prerequisite | `A IMPLIES ONCE[0,T] B` | B must happen within T seconds before A |
| Always required | `ALWAYS (A IMPLIES B)` | Whenever A happens, B must hold |
| Never | `ALWAYS NOT A` | A must never happen |
| Sequence | `A IMPLIES EVENTUALLY B` | A must eventually be followed by B |

---

## Step 5: Enforce Policies

### InMemoryEnforcer (Lightweight)

For development and simple rules — no external dependencies:

```python
from openmaris.policy import InMemoryEnforcer

rules = [
    # Must query before exporting (5-minute window)
    {
        "type": "requires_predecessor",
        "event": "export_records",
        "predecessor": "query_patients",
        "window": 300,
    },
    # Max 10 exports per minute
    {
        "type": "rate_limit",
        "event": "export_records",
        "max_count": 10,
        "window": 60,
    },
]

enforcer = InMemoryEnforcer(rules=rules)
```

### MonPolyEnforcer (Full MFOTL)

For production — uses [MonPoly](https://github.com/runtime-monitoring/monpoly) for full MFOTL policy checking:

```python
from openmaris.policy import MonPolyEnforcer, MFOTLPolicy

policy = MFOTLPolicy("""
    ALWAYS (
        export_records(agent, format, limit)
        IMPLIES
        ONCE[0,300] query_patients(agent, condition, limit)
    )
""")

enforcer = MonPolyEnforcer(policy)
```

Requires MonPoly installed. Set `MONPOLY_PATH` environment variable or pass `monpoly_path=` to the constructor.

### Connect Enforcer to Agent

```python
agent = FormalAgent(
    spec=spec,
    llm_config={"provider": "mock"},  # or {"model": "gpt-4o"}
    policy_enforcer=enforcer,
)
```

---

## Step 6: See Allow/Block Behavior

Register tools and test:

```python
@agent.tool
def query_patients(condition: str, limit: int = 10) -> list:
    return [{"id": 1, "name": "Alice", "condition": condition}]

@agent.tool
def export_records(format: str, limit: int = 100) -> dict:
    return {"exported": limit, "format": format}

# BLOCK — export without querying first
success, result = agent.execute_tool("export_records", {"format": "csv", "limit": 50})
# success=False, result="Action blocked: ..."

# ALLOW — query first, then export
agent.execute_tool("query_patients", {"condition": "diabetes", "limit": 10})
success, result = agent.execute_tool("export_records", {"format": "csv", "limit": 50})
# success=True, result={"exported": 50, "format": "csv"}

# BLOCK — send blocked field
success, msg = agent.send_info("supervisor", {"raw_data": "[PII]"})
# success=False — "raw_data" is in blocked_fields

# BLOCK — unauthorized recipient
success, msg = agent.send_info("external_api", {"summary": "data"})
# success=False — "external_api" not in to_agents
```

### Inspect the Event Log

```python
print(agent.get_event_log())
# @1740700000
# query_patients("data_analyst","diabetes",10)
# export_records("data_analyst","csv",50)

for ts, event_type, reason in agent.get_blocked_events():
    print(f"  [{ts}] {event_type}: {reason}")
```

### Run the Full Demo

```bash
uv run python examples/mfotl_policy_demo.py
```

---

## Reference: Signature File Format

Signature files (`.sig`) define typed predicates. Each line declares one predicate:

```
# Comments start with #
predicate_name(type1,type2,type3)
```

Supported types: `string`, `int`, `float`.

Example (`examples/signatures/healthcare.sig`):

```
# Tool predicates
query_patients(string,string,int)
export_records(string,string,int)

# Communication predicates
send_info(string,string,string,string)
receive_info(string,string,string,string)

# Lifecycle predicates
task_complete(string,string,int)
```

Parse with `parse_signature()`:

```python
from openmaris.policy import parse_signature

predicates = parse_signature(open("healthcare.sig").read())
```

---

## Reference: Temporal Operators

| Operator | Syntax | Meaning |
|----------|--------|---------|
| `ALWAYS` | `ALWAYS φ` | φ holds at every future time point |
| `EVENTUALLY` | `EVENTUALLY φ` | φ holds at some future time point |
| `ONCE` | `ONCE φ` | φ held at some past time point |
| `ONCE[a,b]` | `ONCE[0,300] φ` | φ held within [a,b] seconds in the past |
| `HISTORICALLY` | `HISTORICALLY φ` | φ held at every past time point |
| `SINCE` | `φ SINCE ψ` | φ has held since ψ last held |
| `UNTIL` | `φ UNTIL ψ` | φ holds until ψ holds |
| `NEXT` | `NEXT φ` | φ holds at the next time point |
| `PREVIOUS` | `PREVIOUS φ` | φ held at the previous time point |

Logical connectives: `AND`, `OR`, `NOT`, `IMPLIES`, `IFF`, `EXISTS`, `FORALL`.

---

## Next Steps

- See `examples/policies/healthcare_rules.yaml` for policy rule templates
- See `examples/mfotl_policy_demo.py` for the full runnable demo
- See `docs/a2a_mcp_guide.md` for A2A + MCP integration details
