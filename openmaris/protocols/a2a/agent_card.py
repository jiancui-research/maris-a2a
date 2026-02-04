"""
Agent Card generation for A2A protocol.

Agent Cards describe an agent's capabilities and are served
at /.well-known/agent.json for discovery.
"""

from dataclasses import dataclass, field, asdict
from typing import TYPE_CHECKING, Any, Optional
import json

if TYPE_CHECKING:
    from ...agent import AgentSpec


@dataclass
class AgentCapability:
    """
    Agent capability descriptor.

    Describes a single capability (tool, skill) that the agent offers.
    """
    name: str
    description: str = ""
    input_schema: Optional[dict] = None
    output_schema: Optional[dict] = None


@dataclass
class AgentCard:
    """
    A2A Agent Card describing agent capabilities.

    Served at /.well-known/agent.json for agent discovery.
    """
    name: str
    description: str = ""
    version: str = "1.0.0"
    url: str = ""
    capabilities: list[AgentCapability] = field(default_factory=list)
    authentication: Optional[dict] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        d = {
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "url": self.url,
            "capabilities": [
                {
                    "name": cap.name,
                    "description": cap.description,
                    **({"inputSchema": cap.input_schema} if cap.input_schema else {}),
                    **({"outputSchema": cap.output_schema} if cap.output_schema else {}),
                }
                for cap in self.capabilities
            ],
        }

        if self.authentication:
            d["authentication"] = self.authentication

        if self.metadata:
            d["metadata"] = self.metadata

        return d

    def to_json(self, indent: int = 2) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_dict(cls, data: dict) -> "AgentCard":
        """Create AgentCard from dictionary."""
        capabilities = [
            AgentCapability(
                name=cap["name"],
                description=cap.get("description", ""),
                input_schema=cap.get("inputSchema"),
                output_schema=cap.get("outputSchema"),
            )
            for cap in data.get("capabilities", [])
        ]

        return cls(
            name=data["name"],
            description=data.get("description", ""),
            version=data.get("version", "1.0.0"),
            url=data.get("url", ""),
            capabilities=capabilities,
            authentication=data.get("authentication"),
            metadata=data.get("metadata", {}),
        )


def generate_agent_card(
    spec: "AgentSpec",
    url: str = "",
    version: str = "1.0.0",
) -> AgentCard:
    """
    Generate Agent Card from AgentSpec.

    Args:
        spec: AgentSpec defining agent capabilities
        url: Base URL where agent is accessible
        version: Version string

    Returns:
        AgentCard instance
    """
    capabilities = []

    for action_name, action_spec in spec.allowed_actions.items():
        if action_name in ("send_info", "task_complete", "receive_info"):
            # Skip built-in actions for external exposure
            continue

        # Generate input schema from action spec
        input_schema = None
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

            input_schema = {
                "type": "object",
                "properties": properties,
                "required": required,
            }

        capabilities.append(
            AgentCapability(
                name=action_name,
                description=action_spec.get("description", ""),
                input_schema=input_schema,
            )
        )

    return AgentCard(
        name=spec.agent_id,
        description=spec.description,
        version=version,
        url=url,
        capabilities=capabilities,
        metadata={"framework": "openmaris"},
    )
