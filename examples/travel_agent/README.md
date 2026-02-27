# Travel Agent Example (A2A + MCP)

Travel booking scenario showing how OpenMaris policies constrain:

- MCP-style tool access (customer and booking data)
- A2A delegation between coordinator and specialist agents
- MFOTL audit logging for allowed/blocked actions

## Quickstart (Runnable)

From the repository root, run a deterministic travel-data smoke test:

```bash
PYTHONPATH=. python3 - <<'PY'
from examples.travel_agent.common import get_customer, search_flights, search_hotels

print(get_customer("C001")["customer"]["name"])
print(search_flights("NYC", "Paris")["count"])
print(search_hotels("Paris", 200)["count"])
PY
```

Expected output:

```text
John Doe
2
2
```

For a runnable end-to-end OpenMaris protocol walkthrough (A2A + MCP concepts), use:

```bash
PYTHONPATH=. python3 examples/protocol_native.py
```

## Architecture and Core Concepts

| Concept | In this example |
|---|---|
| OpenMaris | Reference Monitor validates actions before execution |
| MFOTL | Event logs are produced for allowed actions and policy auditing |
| A2A | Coordinator delegates tasks to remote flight/hotel agents |
| MCP | Coordinator/agents consume tools exposed by MCP servers |

Intended distributed topology:

```text
MCP Server (:10000)
  - get_customer
  - list_customers

Flight Agent A2A Server (:8001) <--- Coordinator (client/orchestrator) ---> Hotel Agent A2A Server (:8002)
```

## Files

| File | Purpose |
|---|---|
| `common.py` | In-memory travel/customer datasets and pure helper functions |
| `mcp_server.py` | MCP server exposing customer tools |
| `flight_agent.py` | A2A flight-service agent |
| `hotel_agent.py` | A2A hotel-service agent |
| `coordinator.py` | MCP + A2A orchestrator |
| `demo.py` | Single-process architecture walkthrough |

## Current Limitations

- `demo.py` currently raises a tool-registration mismatch (`get_customer_tool` vs `get_customer`) before completing.
- The distributed scripts require optional protocol dependencies (`a2a-sdk`, `mcp`) installed via project extras.

## Distributed Run Commands

Run each in a separate terminal from repo root after installing extras (`uv sync --all-extras`):

```bash
uv run python examples/travel_agent/mcp_server.py
uv run python examples/travel_agent/flight_agent.py
uv run python examples/travel_agent/hotel_agent.py
uv run python examples/travel_agent/coordinator.py
```

Expected startup indicators include:

- MCP server: `Customer Database MCP Server`
- Flight agent: `Flight Agent - A2A Server`
- Hotel agent: `Hotel Agent - A2A Server`
- Coordinator: `Coordinator Agent - MCP Client + A2A Client`

## Example Outcomes

When policy checks pass:

- customer lookup returns customer profile by `customer_id`
- flight/hotel search returns filtered options
- booking returns confirmation ids and totals

When policy checks fail, actions are blocked before execution:

- disallowed recipients (for example `hacker_agent`)
- blocked fields (for example `credit_card`, `ssn`)
- out-of-range arguments (for example `max_price > 1000`)

## Development and Testing

From repository root:

```bash
uv sync --all-extras
uv run pytest tests/
uv run ruff check openmaris/
uv run mypy openmaris/
```

## Contributing

Contribution workflow and coding standards: [CONTRIBUTING.md](../../CONTRIBUTING.md)

## Policy and Safety Caveats

- This example uses mock travel and customer data only.
- Passing policy checks in demos does not imply production security/compliance readiness.
- Keep sensitive fields blocked and validate message schemas for real deployments.
