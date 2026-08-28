# HospitalGPT Quickstart

This example ports the Maris research artifact's HospitalGPT use case into OpenMaris-native agents.

## What It Demonstrates

- OpenMaris-native `AgentSpec` + `FormalAgent` definitions for 4 agents:
  - `supervisor`
  - `epidemiologist`
  - `data_analyst`
  - `outreach_agent`
- Formal-compatible YAML/SIG artifacts:
  - `examples/hospitalgpt_assets/hospitalgpt.yaml`
  - `examples/hospitalgpt_assets/hospitalgpt.sig`
- MFOTL-style policy enforcement demo with blocked action examples.

## Run

```bash
uv sync --all-extras
uv run python examples/hospitalgpt.py --generate-artifacts
uv run python examples/hospitalgpt.py
```

Expected output includes both blocked actions:

- `Policy blocked action example (expected BLOCKED): BLOCKED`
- `Recipient blocked action example (expected BLOCKED): BLOCKED`

## Notes

- The freshness policy in this demo is defined as MFOTL and enforced at runtime with an in-memory enforcer rule equivalent:
  - outreach is blocked unless a recent `get_patients_by_condition` occurred.
- Artifacts are checked at runtime for generation compatibility. If they drift, regenerate with `--generate-artifacts`.
