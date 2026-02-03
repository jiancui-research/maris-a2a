# OpenMaris TODO

## Phase 1: Core (In Progress)

- [ ] **Port FormalAgent from maris_formal**
  - [ ] `agent.py` - Main FormalAgent class
  - [x] `action.py` - Action types (SendInfo, ToolCall, TaskComplete)
  - [x] `monitor.py` - BuiltInReferenceMonitor, FormatChecker
  - [ ] `llm/client.py` - Abstract LLM client interface
  - [ ] `llm/openai.py` - OpenAI implementation

- [ ] **Basic tests**
  - [ ] `tests/test_agent.py`
  - [ ] `tests/test_action.py`
  - [ ] `tests/test_monitor.py`

- [ ] **Examples**
  - [ ] `examples/basic_agent.py` - Simple single agent
  - [ ] `examples/multi_agent.py` - Two agents communicating

## Phase 2: Policy Enforcement

- [ ] **Policy module**
  - [ ] `policy/enforcer.py` - MonPoly integration
  - [ ] `policy/mfotl.py` - MFOTL utilities
  - [ ] Policy file loading (.mfotl, .sig)

- [ ] **Tests**
  - [ ] `tests/test_policy.py`

## Phase 3: A2A Protocol Support

Reference: https://github.com/google/A2A

- [ ] **A2A implementation**
  - [ ] `protocols/a2a/agent_card.py` - Agent Card generation
  - [ ] `protocols/a2a/server.py` - A2A server (FastAPI)
  - [ ] `protocols/a2a/client.py` - A2A client for calling other agents
  - [ ] Task and artifact handling

- [ ] **Tests**
  - [ ] `tests/test_protocols/test_a2a.py`

- [ ] **Examples**
  - [ ] `examples/a2a_server.py`

## Phase 4: MCP Protocol Support

Reference: https://modelcontextprotocol.io/

- [ ] **MCP implementation**
  - [ ] `protocols/mcp/server.py` - MCP server
  - [ ] `protocols/mcp/resources.py` - Resource providers
  - [ ] Tool schema generation from FormalAgent

- [ ] **Tests**
  - [ ] `tests/test_protocols/test_mcp.py`

- [ ] **Examples**
  - [ ] `examples/mcp_server.py`

## Phase 5: Documentation

- [ ] `docs/getting_started.md`
- [ ] `docs/formal_verification.md`
- [ ] `docs/a2a_integration.md`
- [ ] `docs/mcp_integration.md`

## Phase 6: Framework Adapters (Separate Repos)

Future work - create wrapper packages:
- [ ] `openmaris-ag2` - AG2/AutoGen adapter
- [ ] `openmaris-langgraph` - LangGraph adapter
- [ ] `openmaris-crewai` - CrewAI adapter

## Notes

- All code uses `uv` for package management
- MonPoly binary path: `/home/exouser/.opam/4.11.1/bin/monpoly`
- Reference implementation: `/media/volume/jet_gpu_small/formal_maris_beta/src/formal_agent.py`
