"""Conservative project policy loading and command checks."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any


def load_policy(root: str | Path) -> dict[str, Any]:
    path = Path(root).resolve() / ".agentforge" / "policy.toml"
    protected_defaults = [".env", ".env.*", ".git/**", ".agentforge/**", "secrets/**"]
    default = {
        "allowed_commands": [],
        "protected_paths": protected_defaults.copy(),
        "required_checks": [],
        "require_approval": True,
        "allow_database_writes": False,
        "allow_security_override": False,
    }
    if not path.exists():
        return {"path": str(path), "configured": False, **default}
    if not path.resolve().is_relative_to(Path(root).resolve()):
        raise ValueError("Policy file must remain inside the project root.")
    try:
        if sys.version_info >= (3, 11):
            import tomllib as parser
        else:
            import tomli as parser
        data = parser.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"Cannot read policy file {path}: {exc}") from exc
    if set(data) - {"policy"}:
        raise ValueError("Policy file supports only a [policy] table.")
    policy = data.get("policy", {})
    if not isinstance(policy, dict):
        raise ValueError("[policy] must be a TOML table.")
    if set(policy) - set(default):
        raise ValueError(
            f"Unsupported policy keys: {', '.join(sorted(set(policy) - set(default)))}"
        )
    for key in ("allowed_commands", "protected_paths", "required_checks"):
        if key in policy and (
            not isinstance(policy[key], list) or not all(isinstance(v, str) for v in policy[key])
        ):
            raise ValueError(f"policy.{key} must be a list of strings.")
    if "require_approval" in policy and not isinstance(policy["require_approval"], bool):
        raise ValueError("policy.require_approval must be true or false.")
    if "allow_database_writes" in policy and not isinstance(policy["allow_database_writes"], bool):
        raise ValueError("policy.allow_database_writes must be true or false.")
    if "allow_security_override" in policy and not isinstance(
        policy["allow_security_override"], bool
    ):
        raise ValueError("policy.allow_security_override must be true or false.")
    configured_paths = policy.get("protected_paths", [])
    effective_paths = list(dict.fromkeys(protected_defaults + configured_paths))
    policy = {**policy, "protected_paths": effective_paths}
    return {"path": str(path), "configured": True, **default, **policy}


def check_commands(root: str | Path, commands: list[dict[str, Any]]) -> dict[str, Any]:
    policy = load_policy(root)
    labels = {item["label"] for item in commands}
    required_missing = sorted(set(policy["required_checks"]) - labels)
    disallowed = []
    if policy["allowed_commands"]:
        allowed = {tuple(command.split()) for command in policy["allowed_commands"]}
        for item in commands:
            if tuple(item["command"]) not in allowed:
                disallowed.append(item["label"])
    return {
        "policy": policy,
        "required_checks_missing": required_missing,
        "disallowed_commands": disallowed,
        "allowed": not (required_missing or disallowed),
    }
