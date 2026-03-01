# OpenMaris Repository Audit

**Date:** 2026-02-27
**Scope:** Full production-readiness audit of `open_maris_beta` repository
**Branch:** `chore/thorough-repo-audit-claude`
**Commit range audited:** up to `96db322` (HEAD of `main`)

---

## Executive Summary

OpenMaris is an alpha-stage (v0.1.0) framework for formally-verified multi-agent systems with A2A and MCP protocol support. The architecture is sound: a reference monitor intercepts all agent actions, validates them against per-agent specs, and optionally checks temporal (MFOTL) policies before allowing execution. The codebase is well-structured with clear module boundaries.

**However, the project has several issues that must be addressed before production use:**

1. A **critical runtime bug** in the MCP client's sync/async wrapper causes tool calls to silently return coroutine objects instead of results.
2. **Type checking is effectively disabled** for 80%+ of core modules via mypy `ignore_errors` overrides, creating a false sense of type safety.
3. The **MonPoly enforcer** hard-codes a developer-local filesystem path as the default binary location.
4. **Test coverage is good for happy paths (~116 passing tests)** but lacks error-path, concurrency, and integration testing. No coverage metrics are enforced.
5. Several **examples are broken** or use private APIs, and the travel agent demo has a documented-but-unfixed tool registration mismatch.
6. **Dependency version constraints** are too loose for library consumers (no upper bounds on major versions).

The core reference monitor logic (action validation, field-level permissions, argument type checking, MFOTL policy integration) is **correctly implemented** and the pre-execution guarantee is intact for all standard code paths. The policy-safety architecture is the project's strongest asset.

**Recommended single next step:** Fix the MCP client sync/async wrapper bug and add a test for it, since it's the only defect that silently produces wrong results at runtime.

---

## Findings by Severity

### Critical

#### C1. MCP Client Sync/Async Wrapper Returns Coroutine Object

**File:** `openmaris/protocols/mcp/client.py:246-253`
**Evidence:**

```python
def _make_sync_wrapper(self, tool_name: str) -> Callable:
    """Create sync wrapper for agent tool registration."""
    call_fn = self._make_call_fn()

    async def wrapper(**kwargs):          # <-- async function
        return await call_fn(tool_name, kwargs)

    return wrapper
```

This wrapper is registered at line 222:
```python
self.agent._tools[tool.name] = self._make_sync_wrapper(tool.name)
```

But the agent's `execute_tool` (agent.py:296) calls tools synchronously:
```python
result = self._tools[tool_name](**args)   # no await
```

Calling an `async def` without `await` returns a coroutine object, not the result. Tool calls via MCP appear to "succeed" but return `<coroutine object wrapper at 0x...>` instead of actual data.

**Impact:** All MCP tool invocations through the agent produce wrong results silently.
**Acceptance criteria:** `_make_sync_wrapper` must either (a) use `asyncio.run()` internally to execute the coroutine, or (b) the agent's `execute_tool` must detect and await async callables. Add a test that verifies MCP-bound tools return actual results.

---

#### C2. MonPoly Enforcer Hard-Codes Developer-Local Path

**File:** `openmaris/policy/enforcer.py:142`
**Evidence:**

```python
DEFAULT_MONPOLY_PATH = "/home/exouser/.opam/4.11.1/bin/monpoly"
```

While the constructor checks `monpoly_path` parameter and `MONPOLY_PATH` env var first, the fallback is a path that exists only on the developer's machine. Any user who doesn't set the env var will get `RuntimeError: MonPoly not found`.

**Impact:** `MonPolyEnforcer` is unusable on any machine other than the developer's without explicit configuration.
**Acceptance criteria:** Replace hard-coded default with `shutil.which("monpoly")` for PATH-based discovery. Fall back to a clear error message instructing the user to install MonPoly or set `MONPOLY_PATH`.

---

#### C3. Type Checking Disabled for Core Modules

**File:** `pyproject.toml:88-100`
**Evidence:**

```toml
[tool.mypy]
disallow_untyped_defs = true   # <-- strict setting

[[tool.mypy.overrides]]
module = [
    "openmaris.action",
    "openmaris.agent",
    "openmaris.llm.openai",
    "openmaris.monitor",
    "openmaris.policy.mfotl",
    "openmaris.protocols.a2a",
    "openmaris.protocols.a2a.*",
    "openmaris.protocols.mcp",
    "openmaris.protocols.mcp.*",
]
ignore_errors = true
```

The `disallow_untyped_defs = true` setting suggests strict type checking, but `ignore_errors = true` on nearly every module means mypy's output is meaningless. The modules excluded include the entire reference monitor, agent core, all protocol implementations, and MFOTL policy engine -- essentially all business logic.

**Impact:** Type errors in the most critical code paths go undetected. Contributors assume mypy catches issues when it doesn't.
**Acceptance criteria:** Remove `ignore_errors = true` overrides and fix all resulting mypy errors in core modules. Alternatively, if incremental adoption is needed, track each module's status and remove overrides one module at a time with corresponding PRs.

---

### High

#### H1. No Test Coverage Enforcement

**File:** `.github/workflows/ci.yml:31`
**Evidence:** Tests run with `uv run pytest tests/ -v` but `pytest-cov` (listed in dev dependencies) is never used. No coverage threshold is set.

**Impact:** Coverage can silently regress. No visibility into which code paths are untested.
**Acceptance criteria:** Add `--cov=openmaris --cov-report=term-missing --cov-fail-under=70` to pytest invocation in CI. The 70% threshold reflects current estimated coverage; raise it as tests are added.

---

#### H2. Dependency Version Constraints Too Loose

**File:** `pyproject.toml:33-38`
**Evidence:**

```toml
dependencies = [
    "openai>=1.0.0",
    "pydantic>=2.0.0",
    "httpx>=0.25.0",
    "pyyaml>=6.0",
]
```

All constraints are open-ended with no upper bounds. A consumer installing OpenMaris in the future could get `openai==3.0.0` or `pydantic==4.0.0` which may have breaking API changes.

**Impact:** Unpredictable breakage for library consumers when upstream dependencies release new major versions.
**Acceptance criteria:** Add compatible-release upper bounds:

```toml
"openai>=1.0.0,<3.0.0",
"pydantic>=2.0.0,<3.0.0",
"httpx>=0.25.0,<1.0.0",
"pyyaml>=6.0,<7.0.0",
```

---

#### H3. Race Condition in `FormalAgent.run()`

**File:** `openmaris/agent.py:483-489`
**Evidence:**

```python
self._messages = [
    Message.system(system_prompt),
    Message.user(task),
]
self._actions_taken = []
self._actions_blocked = []
```

The `run()` method reinitializes instance-level state at the start of each invocation. If two `run()` calls execute concurrently (e.g., via `asyncio.gather()`), they overwrite each other's message history and action lists.

**Impact:** Concurrent agent invocations produce corrupted results.
**Acceptance criteria:** Use local variables for `messages`, `actions_taken`, and `actions_blocked` within `run()`, passing them to helper methods. Or document that `FormalAgent` is not safe for concurrent use and add a guard.

---

#### H4. Travel Agent Demo Tool Registration Mismatch (Known)

**File:** `examples/travel_agent/demo.py:102-104`
**Evidence:**

```python
@coordinator.tool
def get_customer_tool(customer_id: str) -> dict:   # function name: "get_customer_tool"
    return get_customer(customer_id)
```

The `@agent.tool` decorator (agent.py:262) registers by `func.__name__`, so this registers `"get_customer_tool"`. But the spec declares `"get_customer"` (line 39). The `register_tool` method raises `ValueError` because the name isn't in `allowed_actions`.

This is acknowledged in `examples/travel_agent/README.md:69`:
> "demo.py currently raises a tool-registration mismatch"

**Impact:** Example crashes on startup, leaving users unable to see the travel agent workflow.
**Acceptance criteria:** Rename the functions to match the spec names (e.g., `def get_customer(...)` instead of `def get_customer_tool(...)`). Remove the known-issue note from README.

---

#### H5. CI Does Not Lint or Type-Check Tests

**File:** `.github/workflows/ci.yml:50,69`
**Evidence:**

```yaml
- name: Run ruff
  run: uv run ruff check openmaris/
- name: Run mypy
  run: uv run mypy openmaris/
```

Only `openmaris/` is checked. The `tests/` directory is excluded from both linting and type checking.

**Impact:** Test code quality degrades silently. Import errors in tests (like the `a2a` import in `test_a2a_jsonrpc.py`) aren't caught by linting.
**Acceptance criteria:** Extend ruff and mypy to cover `tests/` as well. May require a separate mypy config section for tests with relaxed settings.

---

### Medium

#### M1. Unbounded Growth of Event Buffers

**Files:**
- `openmaris/monitor.py` - `blocked_events` list grows without limit
- `openmaris/policy/enforcer.py` - `InMemoryEnforcer.event_history` pruned only hourly, `MonPolyEnforcer.event_history` never pruned

**Impact:** Long-running agents consume unbounded memory.
**Acceptance criteria:** Use `collections.deque(maxlen=N)` for event buffers, or add explicit pruning with a configurable maximum size.

---

#### M2. MFOTL Formula Validation Is Minimal

**File:** `openmaris/policy/mfotl.py:152-163`
**Evidence:** The `validate()` method only checks for non-empty formula and balanced parentheses. It does not validate MFOTL syntax, operator usage, or that referenced predicates exist in the signature.

**Impact:** Malformed formulas pass validation but fail at MonPoly execution time. Users get unhelpful MonPoly error messages instead of clear validation errors.
**Acceptance criteria:** Add validation for: (a) known MFOTL operators (SINCE, UNTIL, ALWAYS, etc.) are used correctly, (b) predicates referenced in formula exist in the signature, (c) argument counts match. Can be progressive -- even checking predicate existence would help.

---

#### M3. Example Uses Private API (`_get_tool_schemas`)

**File:** `examples/mcp_server.py:61`
**Evidence:**

```python
for schema in server._get_tool_schemas():
```

Accessing a private method (`_get_tool_schemas`) in an official example teaches users to depend on internal APIs.

**Impact:** Example breaks if internal method is renamed or removed.
**Acceptance criteria:** Either make `get_tool_schemas()` a public method (remove the underscore prefix) or provide a public alternative for schema inspection.

---

#### M4. Ruff Configuration Contradiction

**File:** `pyproject.toml:75,80`
**Evidence:**

```toml
[tool.ruff]
line-length = 100

[tool.ruff.lint]
ignore = ["E501"]   # Line too long -- ignored
```

Setting `line-length = 100` while ignoring E501 means the line-length setting has no effect on linting. This is contradictory.

**Impact:** Misleading configuration; contributors expect 100-char enforcement but it's not enforced.
**Acceptance criteria:** Either remove E501 from the ignore list (to enforce 100-char lines) or remove the `line-length` setting (to acknowledge no enforcement). Add `ruff format --check` to CI if formatting enforcement is desired.

---

#### M5. `receive_info` Bypasses Reference Monitor

**File:** `openmaris/agent.py:361-364`
**Evidence:**

```python
# Receive actions are always logged (they're passive)
self.monitor.event_buffer.append(
    (action.timestamp, action.to_mfotl()[0])
)
```

Unlike `send_info`, `execute_tool`, and `complete_task` which all go through `monitor.capture_and_log()`, `receive_info` writes directly to the event buffer without policy checking. The A2A server (`a2a/server.py:68`) does check `receive_info` through the monitor, but the agent method itself does not.

**Impact:** If an agent calls `receive_info()` directly (not through A2A), the action bypasses policy enforcement. This could allow logging events that should be blocked by temporal policies.
**Acceptance criteria:** Either route `receive_info` through `capture_and_log()` like other actions, or clearly document that `receive_info` is an unvalidated logging-only operation and explain why.

---

#### M6. CI Missing Format Check

**File:** `.github/workflows/ci.yml`
**Evidence:** CI runs `ruff check` (linting) but not `ruff format --check` (formatting). No consistent code formatting is enforced.

**Impact:** PRs with inconsistent formatting pass CI.
**Acceptance criteria:** Add `uv run ruff format --check openmaris/ tests/` to CI.

---

#### M7. `a2a` and `mcp` Optional Dependency Versions Uncontrolled

**File:** `pyproject.toml:48-53`
**Evidence:**

```toml
a2a = ["a2a-sdk[http-server]>=0.3.0"]
mcp = ["mcp>=0.1.0"]
```

These are young, rapidly-evolving SDKs. `mcp>=0.1.0` is extremely permissive -- the package has undergone significant API changes.

**Impact:** Users installing `openmaris[mcp]` or `openmaris[a2a]` may get incompatible SDK versions.
**Acceptance criteria:** Pin to tested version ranges (e.g., `a2a-sdk>=0.3.0,<1.0.0`, `mcp>=1.0.0,<2.0.0` or whichever range has been tested).

---

### Low

#### L1. Dead Code in `agent_card.py`

**File:** `openmaris/protocols/a2a/agent_card.py:47-72`
**Evidence:** The function builds an `input_schema` dict with properties but it's never used in the returned `AgentSkill`. The built dict is constructed, populated, and then discarded.

**Acceptance criteria:** Either use the schema in the AgentSkill (if A2A SDK supports it) or remove the dead code.

---

#### L2. Deprecated Method Without Decorator

**File:** `openmaris/policy/artifacts.py:141-142`
**Evidence:** `extract_agent_info_from_specs()` is marked as deprecated in a docstring but uses no `@deprecated` decorator or `warnings.warn()` call.

**Acceptance criteria:** Add `warnings.warn("...", DeprecationWarning, stacklevel=2)` or remove the method.

---

#### L3. `_escape_mfotl_string` Does Not Escape All Special Characters

**File:** `openmaris/action.py:52-55`
**Evidence:** Only escapes `"` and `\n`. Characters like `\t`, `\r`, and `\\` are not escaped.

**Impact:** MFOTL event strings containing these characters could cause parsing issues in MonPoly.
**Acceptance criteria:** Escape `\\`, `\t`, `\r` in addition to `"` and `\n`.

---

#### L4. `_parse_llm_response` Code Block Extraction Is Fragile

**File:** `openmaris/agent.py:422-429`
**Evidence:**

```python
if "```json" in content:
    start = content.find("```json") + 7
    end = content.find("```", start)
    content = content[start:end].strip()
```

Doesn't handle: unclosed code blocks (`end == -1`), nested code blocks, or ```` ``` ```` without language tag when JSON appears earlier in the response.

**Impact:** Edge cases in LLM responses could cause unexpected parsing behavior.
**Acceptance criteria:** Add guard for `end == -1` case. Consider using a regex to extract the first complete code block.

---

#### L5. `test_a2a_jsonrpc.py` Cannot Be Collected Without `a2a` Extra

**File:** `tests/test_a2a_jsonrpc.py:7`
**Evidence:** Top-level `from a2a.types import ...` causes `ModuleNotFoundError` if `a2a-sdk` is not installed. Running `pytest` without `openmaris[a2a]` shows:

```
ERROR collecting tests/test_a2a_jsonrpc.py - ModuleNotFoundError: No module named 'a2a'
```

**Impact:** Running `pytest` in a minimal environment (without optional deps) produces a collection error instead of gracefully skipping.
**Acceptance criteria:** Add `pytest.importorskip("a2a")` at the top of the file, or use a `conftest.py` marker for optional-dep tests.

---

#### L6. No `conftest.py` for Shared Fixtures

**File:** `tests/` directory
**Evidence:** Test files duplicate fixture patterns (AgentSpec creation, mock client setup). No `conftest.py` exists.

**Impact:** Code duplication across test files; harder to maintain consistent test setup.
**Acceptance criteria:** Create `tests/conftest.py` with shared fixtures for `AgentSpec`, `FormalAgent`, and `MockLLMClient` instances.

---

#### L7. Missing `.ruff_cache/` in `.gitignore`

**File:** `.gitignore`
**Evidence:** Ruff creates a `.ruff_cache/` directory for incremental checking. This pattern is not in `.gitignore`.

**Acceptance criteria:** Add `.ruff_cache/` to `.gitignore`.

---

## Policy-Safety and MFOTL Pre-Execution Guarantee Assessment

The core safety architecture is **correctly implemented**:

1. **Pre-execution interception:** All action methods (`execute_tool`, `send_info`, `complete_task`) create an `Action` object and pass it through `monitor.capture_and_log()` *before* executing any side effects. The monitor returns `(allowed, reason)` and the action is only executed if `allowed` is `True`.

2. **Layered validation:** The reference monitor performs checks in correct order:
   - Action type in `allowed_events` (step 2, monitor.py:118)
   - Field-level permissions for `send_info` (step 3, monitor.py:124)
   - Argument type/range validation for tool calls (step 4, monitor.py:132)
   - MFOTL temporal policy check via `PolicyEnforcer` (step 6, monitor.py:143)
   - Event logging only after all checks pass (step 7, monitor.py:155)

3. **A2A pre-execution check:** The `FormalAgentExecutor` (a2a/server.py:61-68) creates a `ReceiveInfoAction` and passes it through the monitor *before* calling `agent.run()`.

4. **Action type correctness:** All `Action` subclasses override `__post_init__` to set explicit `action_type` values (`"send_info"`, `"task_complete"`, `"receive_info"`, tool name). The base class auto-derivation (action.py:30) is never used by any concrete subclass.

**Gaps in the guarantee:**

- `receive_info()` on the agent (not A2A server) bypasses `capture_and_log()` -- see M5
- MCP client sync/async bug (C1) means MCP tool results are wrong, but the monitor check itself still happens correctly before the (broken) execution
- MFOTL formula validation is weak (M2) -- malformed policies may not catch violations

**Overall assessment:** The pre-execution guarantee is intact for all standard code paths. The architecture correctly prevents action execution before policy validation completes.

---

## Test Suite Summary

| Test File | Tests | Coverage Quality |
|-----------|-------|-----------------|
| `test_action.py` | 12 | Good happy-path coverage of MFOTL transformation |
| `test_agent.py` | 18 | Good coverage of agent lifecycle; no concurrency tests |
| `test_builder.py` | 20 | Thorough builder API coverage including integration |
| `test_monitor.py` | 15 | Good coverage of reference monitor validation |
| `test_policy.py` | 20 | Good predicate/policy/enforcer coverage |
| `test_policy_artifacts.py` | 4 | Minimal; generated artifact content not validated |
| `test_a2a_jsonrpc.py` | 29 | Requires optional dep; mostly smoke tests |
| `test_hospitalgpt_example.py` | 2 | Integration test; checks process output strings |
| **Total** | **120** | **~60-70% happy-path, <20% error paths** |

**Key test gaps:**
- No concurrency/thread-safety tests
- No error-path tests (malformed inputs, network failures, tool exceptions)
- No MCP client/server integration tests
- No test for MCP sync/async wrapper correctness
- No coverage metrics or threshold enforcement
- `test_a2a_jsonrpc.py` fails to collect without optional `a2a` dependency

---

## Remediation Task List

Ordered by priority (critical first, then effort-to-impact ratio):

| # | Severity | Task | Effort | Files |
|---|----------|------|--------|-------|
| 1 | Critical | Fix MCP client sync/async wrapper (C1) | Small | `protocols/mcp/client.py`, new test |
| 2 | Critical | Replace hard-coded MonPoly path with `shutil.which` (C2) | Small | `policy/enforcer.py` |
| 3 | Critical | Remove mypy `ignore_errors` overrides, fix type errors (C3) | Large | `pyproject.toml`, multiple source files |
| 4 | High | Add coverage enforcement to CI (H1) | Small | `ci.yml` |
| 5 | High | Add upper bounds to dependency versions (H2) | Small | `pyproject.toml` |
| 6 | High | Fix race condition in `agent.run()` (H3) | Small | `agent.py` |
| 7 | High | Fix travel agent demo tool names (H4) | Small | `examples/travel_agent/demo.py` |
| 8 | High | Extend CI to lint and type-check tests (H5) | Small | `ci.yml` |
| 9 | Medium | Add event buffer size limits (M1) | Small | `monitor.py`, `policy/enforcer.py` |
| 10 | Medium | Improve MFOTL formula validation (M2) | Medium | `policy/mfotl.py` |
| 11 | Medium | Make `_get_tool_schemas` public (M3) | Small | `protocols/mcp/server.py`, example |
| 12 | Medium | Fix ruff config contradiction (M4) | Small | `pyproject.toml` |
| 13 | Medium | Route `receive_info` through monitor or document bypass (M5) | Small | `agent.py` |
| 14 | Medium | Add format checking to CI (M6) | Small | `ci.yml` |
| 15 | Medium | Pin optional dependency version ranges (M7) | Small | `pyproject.toml` |
| 16 | Low | Remove dead code in agent_card.py (L1) | Small | `protocols/a2a/agent_card.py` |
| 17 | Low | Add deprecation warning to old method (L2) | Small | `policy/artifacts.py` |
| 18 | Low | Escape additional MFOTL special characters (L3) | Small | `action.py` |
| 19 | Low | Harden LLM response code block parsing (L4) | Small | `agent.py` |
| 20 | Low | Add `pytest.importorskip` for optional-dep tests (L5) | Small | `tests/test_a2a_jsonrpc.py` |
| 21 | Low | Create `tests/conftest.py` with shared fixtures (L6) | Small | `tests/conftest.py` |
| 22 | Low | Add `.ruff_cache/` to `.gitignore` (L7) | Small | `.gitignore` |

---

## Recommended Next Implementation Task

**Fix the MCP client sync/async wrapper (C1)** -- this is the single highest-impact change because:

1. It's the only bug that produces **silently wrong results** (coroutine objects instead of data)
2. The fix is small and contained (one method in one file)
3. It blocks any real use of the MCP integration, which is a headline feature
4. Adding a test for it improves coverage of a currently untested code path

**Specific fix:** In `openmaris/protocols/mcp/client.py`, change `_make_sync_wrapper` to:

```python
def _make_sync_wrapper(self, tool_name: str) -> Callable:
    """Create sync wrapper for agent tool registration."""
    call_fn = self._make_call_fn()

    def wrapper(**kwargs):
        import asyncio
        return asyncio.get_event_loop().run_until_complete(
            call_fn(tool_name, kwargs)
        )

    return wrapper
```

Or, if the agent's `execute_tool` should support async tools, add coroutine detection there. The simpler approach is fixing the wrapper.
