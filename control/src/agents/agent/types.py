"""The orchestration types the run routes read (``agent/types.rs``, ``client/llm.rs`` ``ModelConfig``).

Configs stay dicts with the serde field names and defaults filled in, so they go to the LLM
client and back out in events unchanged. ``ConfigError`` is a body that serde would refuse.
"""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_MIN_CLUSTERS = 2
DEFAULT_COOLDOWN_MINUTES = 60
USIZE_MAX = 2**64 - 1
U64_MAX = 2**64 - 1
ENDPOINT_STATES = ("connected", "disconnected")
_MODEL_FILES = ("prompt_file", "rule_file", "workflow_file", "skill_file")


class ConfigError(ValueError):
    """A config serde could not read; ``str()`` names the field."""


def _string(data: dict, key: str, where: str) -> str:
    value = data.get(key)
    if not isinstance(value, str):
        raise ConfigError(f"{where}{key} must be a string")
    return value


def _opt_string(data: dict, key: str, where: str) -> str | None:
    value = data.get(key)
    if value is not None and not isinstance(value, str):
        raise ConfigError(f"{where}{key} must be a string or null")
    return value


def _uint(data: dict, key: str, default: int, high: int, where: str) -> int:
    if key not in data:
        return default
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= high:
        raise ConfigError(f"{where}{key} must be an integer from 0 to {high}")
    return value


def parse_model_config(value: object, where: str = "config.") -> dict:
    """``ModelConfig``: ``provider`` and ``model`` are required; the rest default as serde does."""
    if not isinstance(value, dict):
        raise ConfigError(f"{where.rstrip('.')} must be an object")
    out = dict(value)  # unknown keys are kept for the LLM client; serde ignores them
    out["provider"] = _string(value, "provider", where)
    out["model"] = _string(value, "model", where)
    out["endpoint"] = _opt_string(value, "endpoint", where)
    state = value.get("endpoint_state", "connected")
    if state not in ENDPOINT_STATES:
        raise ConfigError(f"{where}endpoint_state must be one of connected, disconnected")
    out["endpoint_state"] = state
    for key in _MODEL_FILES:
        out[key] = _opt_string(value, key, where)
    return out


@dataclass(frozen=True)
class RoleConfig:
    name: str
    config: dict


@dataclass(frozen=True)
class AgentConfig:
    roles: list[RoleConfig]
    work_dir: str
    mcp_config: str
    auto_consolidate_memories: bool = False
    auto_consolidation_min_clusters: int = DEFAULT_MIN_CLUSTERS
    auto_consolidation_cooldown_minutes: int = DEFAULT_COOLDOWN_MINUTES


def parse_agent_config(value: object) -> AgentConfig:
    """``AgentConfig`` from its serde JSON shape."""
    if not isinstance(value, dict):
        raise ConfigError("config must be an object")
    roles = value.get("roles")
    if not isinstance(roles, list):
        raise ConfigError("config.roles must be an array")
    parsed: list[RoleConfig] = []
    for index, role in enumerate(roles):
        where = f"config.roles[{index}]."
        if not isinstance(role, dict):
            raise ConfigError(f"config.roles[{index}] must be an object")
        parsed.append(RoleConfig(_string(role, "name", where), parse_model_config(role.get("config"), f"{where}config.")))
    auto = value.get("auto_consolidate_memories", False)
    if not isinstance(auto, bool):
        raise ConfigError("config.auto_consolidate_memories must be a boolean")
    return AgentConfig(
        roles=parsed,
        work_dir=_string(value, "work_dir", "config."),
        mcp_config=_string(value, "mcp_config", "config."),
        auto_consolidate_memories=auto,
        auto_consolidation_min_clusters=_uint(value, "auto_consolidation_min_clusters", DEFAULT_MIN_CLUSTERS,
                                              USIZE_MAX, "config."),
        auto_consolidation_cooldown_minutes=_uint(value, "auto_consolidation_cooldown_minutes",
                                                  DEFAULT_COOLDOWN_MINUTES, U64_MAX, "config."),
    )


def agent_event(source: str, event_type: str, content: str) -> dict:
    """``AgentEvent`` as serde writes it."""
    return {"source": source, "event_type": event_type, "content": content}
