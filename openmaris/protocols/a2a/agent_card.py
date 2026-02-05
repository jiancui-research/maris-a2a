"""
Agent Card generation for A2A protocol.

Uses the official a2a-sdk types. OpenMaris-specific logic converts
AgentSpec.allowed_actions into SDK AgentSkill objects.

Agent Cards are served at /.well-known/agent.json for discovery.
"""

from typing import TYPE_CHECKING, Optional

from a2a.types import AgentCapabilities, AgentCard, AgentSkill

if TYPE_CHECKING:
    from ...agent import AgentSpec


def generate_agent_card(
    spec: "AgentSpec",
    url: str = "",
    version: str = "1.0.0",
    capabilities: Optional[AgentCapabilities] = None,
    security_schemes: Optional[dict] = None,
) -> AgentCard:
    """
    Generate Agent Card from AgentSpec.

    Converts AgentSpec.allowed_actions into A2A-compliant skills.

    Args:
        spec: AgentSpec defining agent capabilities
        url: Base URL where agent is accessible
        version: Version string
        capabilities: Agent capabilities (defaults to basic)
        security_schemes: Security schemes dict

    Returns:
        AgentCard instance with skills derived from allowed_actions
    """
    skills = []

    for action_name, action_spec in spec.allowed_actions.items():
        if action_name in ("send_info", "task_complete", "receive_info"):
            # Skip built-in actions for external exposure
            continue

        # Generate input schema from action spec (for future use)
        if "args" in action_spec:
            properties = {}
            required = []

            for arg_name, arg_spec in action_spec["args"].items():
                if isinstance(arg_spec, dict):
                    arg_type = arg_spec.get("type", str)
                    if arg_spec.get("required"):
                        required.append(arg_name)
                else:
                    arg_type = arg_spec

                type_map = {
                    str: "string",
                    int: "integer",
                    float: "number",
                    bool: "boolean",
                    list: "array",
                    dict: "object",
                }
                json_type = type_map.get(arg_type, "string")
                properties[arg_name] = {"type": json_type}

            # input_schema built for future use with skill input schemas
            # Currently A2A SDK AgentSkill doesn't accept inputSchema directly

        skills.append(
            AgentSkill(
                id=action_name,
                name=action_name,
                description=action_spec.get("description", ""),
                tags=[],
            )
        )

    return AgentCard(
        name=spec.agent_id,
        description=spec.description,
        version=version,
        url=url,
        capabilities=capabilities or AgentCapabilities(streaming=False),
        skills=skills,
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
    )
