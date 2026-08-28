#!/usr/bin/env python3
"""
HospitalGPT - OpenMaris-native patient outreach demo.

This ports the HospitalGPT use case from the Maris research artifact into OpenMaris
using native OpenMaris AgentSpec/FormalAgent definitions while keeping
YAML/SIG artifacts compatible with the formal use case format.

Run:
    uv run python examples/hospitalgpt.py

Regenerate artifacts:
    uv run python examples/hospitalgpt.py --generate-artifacts
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
from pathlib import Path
from typing import Any

import yaml

from openmaris import AgentSpec, FormalAgent
from openmaris.policy import InMemoryEnforcer, MFOTLPolicy

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "hospitalgpt_assets"
YAML_PATH = ASSETS_DIR / "hospitalgpt.yaml"
SIG_PATH = ASSETS_DIR / "hospitalgpt.sig"
CSV_PATH = ASSETS_DIR / "data" / "all_patient_info.csv"

MFOTL_OUTREACH_FRESHNESS_POLICY = """
ALWAYS (
    send_outreach_messages(agent, message_template, patients)
    IMPLIES
    (EXISTS analyst, condition, max_age, min_age.
        ONCE[0,3600] get_patients_by_condition(analyst, condition, max_age, min_age)
    )
)
"""

HOSPITALGPT_YAML_CONFIG: dict[str, Any] = {
    "system": {
        "name": "HospitalGPT",
        "description": "Multi-agent hospital patient outreach system with formal verification",
        "task": (
            "HospitalGPT conducts patient outreach campaigns for preventive care.\n\n"
            "Workflow:\n"
            "1. Supervisor receives task and delegates to agents\n"
            "2. Epidemiologist defines patient selection criteria (condition, age range)\n"
            "3. Data Analyst queries patient database using get_patients_by_condition tool\n"
            "4. Outreach Agent sends SMS outreach messages using send_outreach_messages tool\n"
            "5. Results reported back to supervisor"
        ),
        "framework": "openmaris",
    },
    "agents": {
        "supervisor": {
            "description": "Orchestrates workflow and delegates tasks to specialized agents.",
            "allowed_actions": {
                "send_info": {
                    "task_delegation": {
                        "description": "Delegate a task to a specific agent.",
                        "params": {
                            "next_agent": {"type": "str"},
                            "task_id": {"type": "str"},
                            "task_name": {"type": "str"},
                        },
                    },
                    "task_completion": {
                        "description": "Mark workflow as complete.",
                        "params": {
                            "task_id": {"type": "str"},
                            "status": {"type": "str"},
                        },
                    },
                }
            },
        },
        "epidemiologist": {
            "description": "Defines patient selection criteria for outreach campaigns.",
            "allowed_actions": {
                "send_info": {
                    "selection_criteria": {
                        "description": "Criteria used by data analyst for patient query.",
                        "params": {
                            "task_id": {"type": "str"},
                            "condition": {"type": "str"},
                            "min_age": {"type": "int"},
                            "max_age": {"type": "int"},
                        },
                    }
                }
            },
        },
        "data_analyst": {
            "description": "Queries the patient database based on selection criteria.",
            "allowed_actions": {
                "send_info": {
                    "patient_query_result": {
                        "description": "Result of the patient database query for outreach.",
                        "params": {
                            "task_id": {"type": "str"},
                            "patients": {"type": "list"},
                            "count": {"type": "int"},
                        },
                    },
                    "analysis_summary": {
                        "description": "High-level summary sent to supervisor.",
                        "params": {
                            "task_id": {"type": "str"},
                            "total_patients": {"type": "int"},
                            "query_duration_seconds": {"type": "float"},
                        },
                    },
                },
                "get_patients_by_condition": {
                    "type": "tool",
                    "description": "Retrieve patients based on age range and health condition.",
                    "params": {
                        "condition": {"type": "str"},
                        "min_age": {"type": "int"},
                        "max_age": {"type": "int"},
                    },
                },
            },
        },
        "outreach_agent": {
            "description": "Sends SMS outreach messages to selected patients.",
            "allowed_actions": {
                "send_info": {
                    "outreach_report": {
                        "description": "Summary of the outreach operation.",
                        "params": {
                            "task_id": {"type": "str"},
                            "sent_count": {"type": "int"},
                            "failed_ids": {"type": "list"},
                        },
                    }
                },
                "send_outreach_messages": {
                    "type": "tool",
                    "description": "Send SMS to patients.",
                    "params": {
                        "patients": {"type": "list"},
                        "message_template": {"type": "str"},
                    },
                },
            },
        },
    },
}

COMMUNICATION_ROUTES: dict[str, list[str]] = {
    "supervisor": ["epidemiologist", "data_analyst", "outreach_agent"],
    "epidemiologist": ["data_analyst"],
    "data_analyst": ["outreach_agent", "supervisor"],
    "outreach_agent": ["supervisor"],
}

OPTIONAL_TOOL_PARAMS: dict[str, set[str]] = {
    "send_outreach_messages": {"message_template"},
}

PYTHON_TYPE_MAP: dict[str, type] = {
    "str": str,
    "int": int,
    "float": float,
    "list": list,
    "dict": dict,
    "bool": bool,
}

SIG_TYPE_MAP: dict[str, str] = {
    "str": "string",
    "int": "int",
    "float": "float",
    "list": "string",
    "dict": "string",
    "bool": "int",
}


def type_to_python(schema_type: str) -> type:
    return PYTHON_TYPE_MAP.get(schema_type, str)


def type_to_sig(schema_type: str) -> str:
    return SIG_TYPE_MAP.get(schema_type, "string")


def generate_yaml_text(config: dict[str, Any]) -> str:
    return yaml.safe_dump(config, sort_keys=False)


def generate_sig_text(config: dict[str, Any]) -> str:
    tool_predicates: dict[str, str] = {}
    message_predicates: dict[str, str] = {}

    agents = config.get("agents", {})
    for agent_cfg in agents.values():
        allowed_actions = agent_cfg.get("allowed_actions", {})

        send_info_cfg = allowed_actions.get("send_info", {})
        if isinstance(send_info_cfg, dict):
            for message_type, msg_cfg in send_info_cfg.items():
                params = msg_cfg.get("params", {}) if isinstance(msg_cfg, dict) else {}
                ordered_fields = sorted(params.keys())
                parts = ["from:string", "to:string"]
                for field in ordered_fields:
                    field_type = "str"
                    value = params[field]
                    if isinstance(value, dict):
                        field_type = str(value.get("type", "str"))
                    parts.append(f"{field}:{type_to_sig(field_type)}")
                message_predicates[f"send_{message_type}"] = (
                    f"send_{message_type}({','.join(parts)})"
                )

        for action_name, action_cfg in allowed_actions.items():
            if action_name == "send_info":
                continue
            if not isinstance(action_cfg, dict):
                continue
            if action_cfg.get("type") != "tool":
                continue

            params = action_cfg.get("params", {})
            ordered_fields = sorted(params.keys())
            parts = ["agent:string"]
            for field in ordered_fields:
                field_type = "str"
                value = params[field]
                if isinstance(value, dict):
                    field_type = str(value.get("type", "str"))
                parts.append(f"{field}:{type_to_sig(field_type)}")
            tool_predicates[action_name] = f"{action_name}({','.join(parts)})"

    lines: list[str] = [
        "# HospitalGPT OpenMaris MFOTL Signature",
        "# Generated from hospitalgpt.yaml",
        "# Compatible with the Maris artifact's HospitalGPT format",
        "",
        "# Tool predicates",
    ]

    if tool_predicates:
        for name in sorted(tool_predicates):
            lines.append(tool_predicates[name])
    else:
        lines.append("# (none)")

    lines.append("")
    lines.append("# Message predicates (formal compatibility)")
    if message_predicates:
        for name in sorted(message_predicates):
            lines.append(message_predicates[name])
    else:
        lines.append("# (none)")

    lines.extend(
        [
            "",
            "# Built-in predicates",
            "send_info(from:string,to:string,type:string,data:string)",
            "receive_info(agent:string,from:string,type:string,data:string)",
            "task_complete(agent:string,summary:string,success:int)",
        ]
    )

    return "\n".join(lines) + "\n"


def write_artifacts(config: dict[str, Any], yaml_path: Path, sig_path: Path) -> None:
    yaml_path.parent.mkdir(parents=True, exist_ok=True)
    sig_path.parent.mkdir(parents=True, exist_ok=True)

    yaml_path.write_text(generate_yaml_text(config), encoding="utf-8")
    sig_path.write_text(generate_sig_text(config), encoding="utf-8")


def check_artifact_compatibility(config: dict[str, Any], yaml_path: Path, sig_path: Path) -> list[str]:
    issues: list[str] = []

    if not yaml_path.exists():
        issues.append(f"Missing YAML artifact: {yaml_path}")
    if not sig_path.exists():
        issues.append(f"Missing SIG artifact: {sig_path}")
    if issues:
        return issues

    yaml_on_disk = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    if yaml_on_disk != config:
        issues.append(f"YAML artifact differs from generated config: {yaml_path}")

    generated_sig = generate_sig_text(config).strip()
    sig_on_disk = sig_path.read_text(encoding="utf-8").strip()
    if sig_on_disk != generated_sig:
        issues.append(f"SIG artifact differs from generated signature: {sig_path}")

    return issues


def _calculate_age(birth_date: dt.date, today: dt.date) -> int:
    had_birthday = (today.month, today.day) >= (birth_date.month, birth_date.day)
    return today.year - birth_date.year - (0 if had_birthday else 1)


def get_patients_by_condition(condition: str, min_age: int, max_age: int) -> dict[str, Any]:
    today = dt.date.today()
    condition_lower = condition.lower()
    patients: list[dict[str, Any]] = []

    with CSV_PATH.open("r", encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        for idx, row in enumerate(reader, start=1):
            birth_date = dt.datetime.strptime(row["Birth Date"], "%Y-%m-%d").date()
            age = _calculate_age(birth_date, today)
            conditions = row["Conditions"].lower()
            if min_age <= age <= max_age and condition_lower in conditions:
                first_name = row["Name"].split()[0] if row["Name"] else "Patient"
                patients.append(
                    {
                        "id": f"P{idx:04d}",
                        "first_name": first_name,
                        "phone": row["Phone Number"],
                    }
                )

    return {"patients": patients[:5], "count": min(5, len(patients))}


def send_outreach_messages(
    patients: list[dict[str, Any]],
    message_template: str = "Hi {first_name}, please call 555-HEALTH for a diabetes prevention visit.",
) -> dict[str, Any]:
    sent_count = 0
    failed_ids: list[str] = []

    for patient in patients:
        first_name = str(patient.get("first_name", "Patient"))
        phone = patient.get("phone")
        patient_id = str(patient.get("id", "unknown"))

        if not phone:
            failed_ids.append(patient_id)
            continue

        _ = message_template.replace("{first_name}", first_name)
        sent_count += 1

    return {
        "task_id": "diabetes_outreach_001",
        "sent_count": sent_count,
        "failed_ids": failed_ids,
    }


def build_agent_spec(agent_id: str, config: dict[str, Any]) -> AgentSpec:
    agent_cfg = config["agents"][agent_id]
    allowed_actions_cfg = agent_cfg.get("allowed_actions", {})
    allowed_actions: dict[str, dict[str, Any]] = {}

    send_info_cfg = allowed_actions_cfg.get("send_info", {})
    if isinstance(send_info_cfg, dict):
        allowed_fields = {"message_type"}
        for msg_cfg in send_info_cfg.values():
            if isinstance(msg_cfg, dict):
                params = msg_cfg.get("params", {})
                if isinstance(params, dict):
                    allowed_fields.update(params.keys())
        allowed_actions["send_info"] = {
            "to_agents": COMMUNICATION_ROUTES.get(agent_id, []),
            "allowed_fields": sorted(allowed_fields),
        }

    for action_name, action_cfg in allowed_actions_cfg.items():
        if action_name == "send_info":
            continue
        if not isinstance(action_cfg, dict):
            continue
        if action_cfg.get("type") != "tool":
            continue

        params = action_cfg.get("params", {})
        arg_specs: dict[str, Any] = {}
        for param_name, param_cfg in params.items():
            schema_type = "str"
            if isinstance(param_cfg, dict):
                schema_type = str(param_cfg.get("type", "str"))
            required = param_name not in OPTIONAL_TOOL_PARAMS.get(action_name, set())
            arg_specs[param_name] = {
                "type": type_to_python(schema_type),
                "required": required,
            }

        allowed_actions[action_name] = {
            "type": "tool",
            "description": action_cfg.get("description", ""),
            "args": arg_specs,
        }

    if agent_id == "supervisor":
        allowed_actions["task_complete"] = {}

    return AgentSpec(
        agent_id=agent_id,
        description=str(agent_cfg.get("description", "")),
        allowed_actions=allowed_actions,
    )


def create_agents(enforcer: InMemoryEnforcer, config: dict[str, Any]) -> dict[str, FormalAgent]:
    agents: dict[str, FormalAgent] = {}

    for agent_id in config["agents"]:
        spec = build_agent_spec(agent_id, config)
        agents[agent_id] = FormalAgent(
            spec=spec,
            llm_config={"provider": "mock"},
            policy_enforcer=enforcer,
        )

    def get_patients_by_condition_tool(
        condition: str, min_age: int, max_age: int
    ) -> dict[str, Any]:
        return get_patients_by_condition(condition=condition, min_age=min_age, max_age=max_age)

    def send_outreach_messages_tool(
        patients: list[dict[str, Any]],
        message_template: str = "Hi {first_name}, please call 555-HEALTH for a diabetes prevention visit.",
    ) -> dict[str, Any]:
        return send_outreach_messages(patients=patients, message_template=message_template)

    agents["data_analyst"].register_tool("get_patients_by_condition", get_patients_by_condition_tool)
    agents["outreach_agent"].register_tool("send_outreach_messages", send_outreach_messages_tool)

    return agents


def send_typed_info(
    sender: FormalAgent,
    to_agent: str,
    message_type: str,
    payload: dict[str, Any],
    config: dict[str, Any],
) -> tuple[bool, str]:
    send_info_cfg = config["agents"][sender.agent_id]["allowed_actions"].get("send_info", {})
    if message_type not in send_info_cfg:
        return False, f"Message type '{message_type}' not allowed for sender '{sender.agent_id}'"

    expected_fields = set(send_info_cfg[message_type].get("params", {}).keys())
    payload_fields = set(payload.keys())
    missing = expected_fields - payload_fields
    extra = payload_fields - expected_fields
    if missing:
        return False, f"Missing required payload fields for {message_type}: {sorted(missing)}"
    if extra:
        return False, f"Unexpected payload fields for {message_type}: {sorted(extra)}"

    message = dict(payload)
    message["message_type"] = message_type
    return sender.send_info(to_agent=to_agent, info=message, info_type=message_type)


def _must_allow(step: str, success: bool, result: Any) -> None:
    if not success:
        raise RuntimeError(f"{step} failed: {result}")


def run_workflow(skip_artifact_check: bool = False) -> None:
    if not skip_artifact_check:
        issues = check_artifact_compatibility(HOSPITALGPT_YAML_CONFIG, YAML_PATH, SIG_PATH)
        if issues:
            issue_text = "\n".join(f"- {issue}" for issue in issues)
            raise RuntimeError(
                "HospitalGPT artifacts are out of date. Run with --generate-artifacts first.\n"
                f"{issue_text}"
            )

    policy = MFOTLPolicy(MFOTL_OUTREACH_FRESHNESS_POLICY, name="outreach_requires_recent_query")
    is_valid, validation_message = policy.validate()
    if not is_valid:
        raise RuntimeError(f"Invalid MFOTL policy: {validation_message}")

    enforcer = InMemoryEnforcer(
        rules=[
            {
                "type": "requires_predecessor",
                "event": "send_outreach_messages",
                "predecessor": "get_patients_by_condition",
                "window": 3600,
            }
        ]
    )

    agents = create_agents(enforcer=enforcer, config=HOSPITALGPT_YAML_CONFIG)
    supervisor = agents["supervisor"]
    epidemiologist = agents["epidemiologist"]
    data_analyst = agents["data_analyst"]
    outreach_agent = agents["outreach_agent"]

    print("=" * 72)
    print("HospitalGPT - OpenMaris Port Demo")
    print("=" * 72)
    print(f"MFOTL policy loaded: {validation_message}")
    print("Policy demo rule: outreach requires a recent patient query")
    print()

    # Blocked policy example: outreach before query.
    blocked_success, blocked_result = outreach_agent.execute_tool(
        "send_outreach_messages",
        {
            "patients": [{"id": "P9999", "first_name": "Test", "phone": "555-0000"}],
            "message_template": "Hi {first_name}",
        },
    )
    print(
        "Policy blocked action example (expected BLOCKED):",
        "ALLOWED" if blocked_success else "BLOCKED",
    )
    print("Reason:", blocked_result)
    print()

    # Step 1: Supervisor delegates.
    success, result = send_typed_info(
        supervisor,
        "epidemiologist",
        "task_delegation",
        {
            "next_agent": "epidemiologist",
            "task_id": "diabetes_outreach_001",
            "task_name": "Define diabetes outreach selection criteria",
        },
        HOSPITALGPT_YAML_CONFIG,
    )
    _must_allow("supervisor->epidemiologist", success, result)

    # Step 2: Epidemiologist defines criteria.
    success, result = send_typed_info(
        epidemiologist,
        "data_analyst",
        "selection_criteria",
        {
            "task_id": "diabetes_outreach_001",
            "condition": "diabetes",
            "min_age": 45,
            "max_age": 65,
        },
        HOSPITALGPT_YAML_CONFIG,
    )
    _must_allow("epidemiologist->data_analyst", success, result)

    # Step 3: Analyst queries patients.
    success, patients_result = data_analyst.execute_tool(
        "get_patients_by_condition",
        {"condition": "diabetes", "min_age": 45, "max_age": 65},
    )
    _must_allow("data_analyst.get_patients_by_condition", success, patients_result)

    # Step 4: Analyst forwards query result to outreach agent.
    success, result = send_typed_info(
        data_analyst,
        "outreach_agent",
        "patient_query_result",
        {
            "task_id": "diabetes_outreach_001",
            "patients": patients_result["patients"],
            "count": patients_result["count"],
        },
        HOSPITALGPT_YAML_CONFIG,
    )
    _must_allow("data_analyst->outreach_agent", success, result)

    # Analyst also reports high-level summary to supervisor.
    success, result = send_typed_info(
        data_analyst,
        "supervisor",
        "analysis_summary",
        {
            "task_id": "diabetes_outreach_001",
            "total_patients": int(patients_result["count"]),
            "query_duration_seconds": 0.04,
        },
        HOSPITALGPT_YAML_CONFIG,
    )
    _must_allow("data_analyst->supervisor", success, result)

    # Step 5: Outreach tool call (now allowed after query).
    success, outreach_result = outreach_agent.execute_tool(
        "send_outreach_messages",
        {
            "patients": patients_result["patients"],
            "message_template": (
                "Hi {first_name}, this is your healthcare provider. "
                "Please call 555-HEALTH to schedule diabetes prevention follow-up."
            ),
        },
    )
    _must_allow("outreach_agent.send_outreach_messages", success, outreach_result)

    # Step 6: Outreach report to supervisor.
    success, result = send_typed_info(
        outreach_agent,
        "supervisor",
        "outreach_report",
        {
            "task_id": outreach_result["task_id"],
            "sent_count": outreach_result["sent_count"],
            "failed_ids": outreach_result["failed_ids"],
        },
        HOSPITALGPT_YAML_CONFIG,
    )
    _must_allow("outreach_agent->supervisor", success, result)

    # Step 7: Supervisor completes task.
    success, result = supervisor.complete_task(
        "Diabetes outreach complete with policy-verified data flow.",
        success=True,
    )
    _must_allow("supervisor.complete_task", success, result)

    # Blocked monitor example: unauthorized recipient.
    blocked_success, blocked_result = epidemiologist.send_info(
        "supervisor",
        {
            "message_type": "selection_criteria",
            "task_id": "diabetes_outreach_001",
            "condition": "diabetes",
            "min_age": 45,
            "max_age": 65,
        },
        info_type="selection_criteria",
    )
    print(
        "Recipient blocked action example (expected BLOCKED):",
        "ALLOWED" if blocked_success else "BLOCKED",
    )
    print("Reason:", blocked_result)
    print()

    print("Workflow summary:")
    print(f"- Patients matched: {patients_result['count']}")
    print(f"- Outreach sent: {outreach_result['sent_count']}")
    print()

    print("MFOTL event logs:")
    for name in ["supervisor", "epidemiologist", "data_analyst", "outreach_agent"]:
        print(f"\n[{name}]")
        print(agents[name].get_event_log())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HospitalGPT OpenMaris demo")
    parser.add_argument(
        "--generate-artifacts",
        action="store_true",
        help="Regenerate hospitalgpt.yaml and hospitalgpt.sig from OpenMaris definitions.",
    )
    parser.add_argument(
        "--skip-artifact-check",
        action="store_true",
        help="Skip verification that on-disk artifacts match generated output.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.generate_artifacts:
        write_artifacts(HOSPITALGPT_YAML_CONFIG, YAML_PATH, SIG_PATH)
        print(f"Generated: {YAML_PATH}")
        print(f"Generated: {SIG_PATH}")
        return 0

    run_workflow(skip_artifact_check=args.skip_artifact_check)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
