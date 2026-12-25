"""Explicit, policy-checked unified patch application with verification rollback."""

from __future__ import annotations

import fnmatch
import stat
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any

from .core import run_verification
from .history import record
from .policy import load_policy

MAX_PATCH_BYTES = 2_000_000


def _patch_targets(content: str) -> list[str]:
    targets: list[str] = []
    in_hunk = False
    old_path: str | None = None
    for line in content.splitlines():
        if line.startswith("diff --git "):
            in_hunk = False
            old_path = None
        elif line.startswith("@@"):
            in_hunk = True
        elif not in_hunk and line.startswith("--- "):
            old_path = line[4:].split("\t", 1)[0]
        elif not in_hunk and line.startswith("+++ "):
            new_path = line[4:].split("\t", 1)[0]
            raw = old_path if new_path == "/dev/null" else new_path
            if raw and raw != "/dev/null":
                if raw.startswith(("a/", "b/")):
                    raw = raw[2:]
                if (
                    raw.startswith(("/", "\\"))
                    or "\\" in raw
                    or ":" in raw
                    or any(part in {"", ".", ".."} for part in PurePosixPath(raw).parts)
                ):
                    raise ValueError(f"Unsafe patch path: {raw}")
                targets.append(raw)
            old_path = None
    if not targets:
        raise ValueError("Patch has no supported unified file headers.")
    return sorted(set(targets))


def _git_apply(root: Path, patch: Path, check: bool) -> None:
    args = ["git", "-C", str(root), "apply"]
    if check:
        args.append("--check")
    args.extend(["--", str(patch)])
    result = subprocess.run(args, capture_output=True, text=True, timeout=30, check=False)
    if result.returncode:
        raise ValueError(result.stderr.strip() or "git apply rejected the patch.")


def apply_patch(
    root: str | Path,
    patch_file: str | Path,
    approved: bool = False,
    security_override: bool = False,
) -> dict[str, Any]:
    project = Path(root).resolve()
    if not project.is_dir():
        raise ValueError(f"Project directory does not exist: {project}")
    patch = Path(patch_file).resolve()
    if not patch.is_file() or patch.stat().st_size > MAX_PATCH_BYTES:
        raise ValueError(f"Patch file must exist and be no larger than {MAX_PATCH_BYTES} bytes.")
    content = patch.read_text(encoding="utf-8", errors="strict")
    policy = load_policy(project)
    if policy["require_approval"] and not approved:
        return {
            "status": "approval_required",
            "applied": False,
            "policy_file": policy["path"],
            "message": "Policy requires the explicit --approve flag before applying changes.",
        }
    if security_override and not policy["allow_security_override"]:
        return {
            "status": "security_override_denied",
            "applied": False,
            "policy_file": policy["path"],
            "message": "Security override is disabled by policy. Set allow_security_override = true, then explicitly pass --security-override.",
        }
    targets = _patch_targets(content)
    protected = (
        []
        if security_override
        else [
            path
            for path in targets
            if any(fnmatch.fnmatchcase(path, pattern) for pattern in policy["protected_paths"])
        ]
    )
    if protected:
        record(project, "apply", "blocked_protected_path", {"file_count": len(protected)})
        return {
            "status": "blocked_protected_path",
            "applied": False,
            "protected_paths": protected,
            "message": "Patch touches a path protected by policy.",
        }
    resolved: dict[str, Path] = {}
    snapshots: dict[str, tuple[bytes | None, int | None]] = {}
    for relative in targets:
        lexical = project / Path(*PurePosixPath(relative).parts)
        if any(
            (project / Path(*PurePosixPath(relative).parts[:index])).is_symlink()
            for index in range(1, len(PurePosixPath(relative).parts) + 1)
        ):
            raise ValueError(f"Refusing to patch through symlink: {relative}")
        target = lexical.resolve()
        if not target.is_relative_to(project):
            raise ValueError(f"Patch path escapes project root: {relative}")
        resolved[relative] = target
        if target.is_file():
            snapshots[relative] = (target.read_bytes(), stat.S_IMODE(target.stat().st_mode))
        else:
            snapshots[relative] = (None, None)
    _git_apply(project, patch, check=True)
    _git_apply(project, patch, check=False)
    verification = run_verification(project)
    failed = verification["status"] not in {"passed", "not_configured"}
    if failed:
        rollback_errors = []
        for relative, (data, mode) in snapshots.items():
            target = resolved[relative]
            try:
                if data is None:
                    target.unlink(missing_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                    if mode is not None:
                        target.chmod(mode)
            except OSError as exc:
                rollback_errors.append(f"{relative}: {exc}")
        status = "rollback_failed" if rollback_errors else "rolled_back"
        record(project, "apply", status, {"file_count": len(targets), "failed": 1})
        return {
            "status": status,
            "applied": False,
            "files": targets,
            "verification": verification,
            "rollback_errors": rollback_errors,
        }
    record(project, "apply", "applied", {"file_count": len(targets), "passed": 1})
    return {"status": "applied", "applied": True, "files": targets, "verification": verification}
