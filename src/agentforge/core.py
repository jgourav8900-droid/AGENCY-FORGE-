"""Read-only project discovery, checks, and plan drafting."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from .history import record
from .policy import check_commands
from .skills import list_agent_profiles, list_skills

IGNORED_DIRS = {
    ".git",
    ".agentforge",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    "dist",
    "build",
}
MAX_FILES = 5000
COMPILE_EXCLUDES = r"(?:^|[\\/])(?:\.git|\.venv|venv|node_modules|__pycache__|\.mypy_cache|\.pytest_cache|dist|build)(?:[\\/]|$)"


def project_files(root: Path) -> list[Path]:
    root = root.resolve()
    found: list[Path] = []
    for current, directories, filenames in os.walk(root, followlinks=False):
        directories[:] = sorted(name for name in directories if name not in IGNORED_DIRS)
        for filename in sorted(filenames):
            path = Path(current) / filename
            if not path.is_symlink() and path.resolve().is_relative_to(root) and path.is_file():
                found.append(path)
                if len(found) > MAX_FILES:
                    return found
    return found


def inspect_project(root: str | Path, *, _files: list[Path] | None = None) -> dict[str, Any]:
    path = Path(root).resolve()
    if not path.is_dir():
        raise ValueError(f"Project directory does not exist: {path}")
    files = project_files(path) if _files is None else _files
    names = {p.name for p in files}
    lowercase_names = {name.lower() for name in names}
    suffixes = {p.suffix.lower() for p in files}
    markers = {
        "Python": bool(names & {"pyproject.toml", "requirements.txt", "setup.py"}),
        "Node.js": bool(names & {"package.json"}),
        "Rust": bool(names & {"Cargo.toml"}),
        "Go": bool(names & {"go.mod"}),
        "Java": bool(
            lowercase_names
            & {
                "pom.xml",
                "build.gradle",
                "build.gradle.kts",
                "settings.gradle",
                "settings.gradle.kts",
            }
        ),
        ".NET": any(
            name.endswith((".sln", ".slnx", ".csproj", ".fsproj", ".vbproj"))
            for name in lowercase_names
        ),
        "Ruby": bool(lowercase_names & {"gemfile", "rakefile"}) or ".gemspec" in suffixes,
        "Docker": bool(
            lowercase_names
            & {
                "dockerfile",
                "compose.yaml",
                "compose.yml",
                "docker-compose.yaml",
                "docker-compose.yml",
            }
        ),
        "Terraform": ".tf" in suffixes,
        "Git": (path / ".git").exists(),
    }
    languages = [name for name, present in markers.items() if present and name != "Git"]
    return {
        "root": str(path),
        "file_count": min(len(files), MAX_FILES),
        "technologies": languages or ["Unknown"],
        "markers": markers,
        "top_level": sorted(p.name for p in path.iterdir() if p.name not in IGNORED_DIRS)[:40],
        "truncated": len(files) > MAX_FILES,
    }


def check_project(
    root: str | Path, *, _files: list[Path] | None = None, _overview: dict[str, Any] | None = None
) -> dict[str, Any]:
    path = Path(root).resolve()
    files = project_files(path) if _files is None else _files
    overview = inspect_project(path, _files=files) if _overview is None else _overview
    names = {p.name.lower() for p in files}
    findings: list[dict[str, str]] = []

    def add(severity: str, code: str, message: str, next_step: str) -> None:
        findings.append(
            {"severity": severity, "code": code, "message": message, "next_step": next_step}
        )

    if not (path / ".git").exists():
        add(
            "warning",
            "not_git_repo",
            "No .git directory found.",
            "Initialize Git if this project should be version controlled.",
        )
    if not names.intersection({"readme.md", "readme.rst", "readme.txt"}):
        add(
            "warning",
            "missing_readme",
            "No README file found.",
            "Add a README with setup and usage instructions.",
        )
    if not names.intersection({"license", "license.md", "license.txt", "license.rst"}):
        add(
            "info",
            "missing_license",
            "No license file found.",
            "Choose a license before inviting public reuse.",
        )
    if not any(p.name in {".gitignore", ".ignore"} for p in files):
        add(
            "info",
            "missing_ignore_file",
            "No ignore file found.",
            "Add ignore rules for secrets, build output, and local environments.",
        )
    if not any(p.name.lower() in {"test", "tests", "spec", "specs"} for p in path.iterdir()):
        add(
            "info",
            "no_test_directory",
            "No top-level test directory found.",
            "Add tests for important behavior as the project grows.",
        )
    result: dict[str, Any] = {
        "root": str(path),
        "status": "needs_attention"
        if any(f["severity"] == "error" for f in findings)
        else ("review" if findings else "ok"),
        "summary": f"Checked {overview['file_count']} files; found {len(findings)} suggestions.",
        "findings": findings,
    }
    record(
        path,
        "check",
        result["status"],
        {"finding_count": len(findings), "file_count": overview["file_count"]},
    )
    return result


def review_project(root: str | Path) -> dict[str, Any]:
    """Return one compact context packet for an AI project review."""
    overview = inspect_project(root)
    checks = check_project(root)
    skills = list_skills(root)
    profiles = list_agent_profiles(root)
    result = {
        "project": overview,
        "checks": checks,
        "verification": verification_plan(root),
        "skills": {
            "visible_count": len(skills),
            "items": skills[:20],
            "truncated": len(skills) >= 500,
        },
        "agent_profiles": {
            "visible_count": len(profiles),
            "items": profiles[:20],
            "truncated": len(profiles) >= 200,
        },
        "agent_next_steps": [
            "Read the project instructions and relevant files before proposing edits.",
            "Use the findings as prompts for review, not as proof that the project is broken.",
            "Ask before running commands that change files, install packages, or contact external services.",
        ],
    }
    record(
        root,
        "review",
        checks["status"],
        {"finding_count": len(checks["findings"]), "file_count": overview["file_count"]},
    )
    return result


def verification_plan(
    root: str | Path, *, _files: list[Path] | None = None, _overview: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Suggest conventional verification commands without executing project code."""
    path = Path(root).resolve()
    files = project_files(path) if _files is None else _files
    overview = inspect_project(path, _files=files) if _overview is None else _overview
    commands: list[dict[str, Any]] = []
    tech = set(overview["technologies"])
    lowercase_names = {item.name.lower() for item in files}

    def local_wrapper(name: str) -> bool:
        candidate = path / name
        return (
            candidate.is_file()
            and not candidate.is_symlink()
            and candidate.resolve().is_relative_to(path)
        )

    if "Python" in tech:
        commands.append(
            {
                "label": "Compile Python sources",
                "command": ["python", "-m", "compileall", "-q", "-x", COMPILE_EXCLUDES, "."],
            }
        )
        if any(p.name.lower() in {"test", "tests", "spec", "specs"} for p in path.iterdir()):
            commands.append({"label": "Run Python tests", "command": ["python", "-m", "pytest"]})
    if "Node.js" in tech:
        package_file = path / "package.json"
        try:
            package = json.loads(package_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            package = {}
        scripts = package.get("scripts", {}) if isinstance(package, dict) else {}
        lockfiles = {p.name for p in path.iterdir() if p.is_file()}
        if "pnpm-lock.yaml" in lockfiles:
            runner = "pnpm"
        elif "yarn.lock" in lockfiles:
            runner = "yarn"
        else:
            runner = "npm"
        for script in ("test", "lint", "typecheck", "build"):
            if script in scripts:
                command = [runner, "run", script] if runner == "npm" else [runner, script]
                commands.append({"label": f"Run Node {script} script", "command": command})
    if "Rust" in tech:
        commands.extend(
            [
                {"label": "Run Rust tests", "command": ["cargo", "test"]},
                {
                    "label": "Lint Rust code",
                    "command": ["cargo", "clippy", "--all-targets", "--", "-D", "warnings"],
                },
            ]
        )
    if "Go" in tech:
        commands.extend(
            [
                {"label": "Run Go tests", "command": ["go", "test", "./..."]},
                {"label": "Vet Go code", "command": ["go", "vet", "./..."]},
            ]
        )
    if "Java" in tech:
        if "pom.xml" in lowercase_names:
            if local_wrapper("mvnw.cmd") and os.name == "nt":
                maven = ["cmd", "/c", "mvnw.cmd"]
            elif local_wrapper("mvnw"):
                maven = ["./mvnw"]
            else:
                maven = ["mvn"]
            commands.append({"label": "Run Maven tests", "command": [*maven, "test"]})
        if lowercase_names & {"build.gradle", "build.gradle.kts"}:
            if local_wrapper("gradlew.bat") and os.name == "nt":
                gradle = ["cmd", "/c", "gradlew.bat"]
            elif local_wrapper("gradlew"):
                gradle = ["./gradlew"]
            else:
                gradle = ["gradle"]
            commands.append({"label": "Run Gradle tests", "command": [*gradle, "test"]})
    if ".NET" in tech:
        commands.append({"label": "Run .NET tests", "command": ["dotnet", "test"]})
    if "Ruby" in tech:
        if "rakefile" in lowercase_names:
            ruby_runner = (
                ["bundle", "exec", "rake", "test"]
                if "gemfile" in lowercase_names
                else ["rake", "test"]
            )
            commands.append({"label": "Run Ruby tests", "command": ruby_runner})
        elif "gemfile" in lowercase_names and any(
            p.name.lower() == ".rspec" for p in path.iterdir()
        ):
            commands.append(
                {"label": "Run Ruby RSpec tests", "command": ["bundle", "exec", "rspec"]}
            )
    compose_file = next(
        (
            name
            for name in ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml")
            if name in lowercase_names
        ),
        None,
    )
    if "Docker" in tech and compose_file:
        commands.append(
            {
                "label": "Validate Docker Compose configuration",
                "command": ["docker", "compose", "-f", compose_file, "config", "--quiet"],
            }
        )
    if "Docker" in tech and "dockerfile" in lowercase_names:
        commands.append(
            {
                "label": "Check Dockerfile build configuration",
                "command": ["docker", "build", "--check", "."],
                "prerequisite": "Requires a Docker version with BuildKit build checks enabled.",
            }
        )
    if "Terraform" in tech:
        commands.extend(
            [
                {
                    "label": "Check Terraform formatting",
                    "command": ["terraform", "fmt", "-check", "-recursive"],
                },
                {
                    "label": "Validate Terraform configuration",
                    "command": ["terraform", "validate", "-no-color"],
                    "prerequisite": "Run terraform init first if providers or modules have not been initialized.",
                },
            ]
        )
    policy_result = check_commands(path, commands)
    return {
        "root": str(path),
        "executed": False,
        "commands": commands,
        "policy": {
            "allowed": policy_result["allowed"],
            "required_checks_missing": policy_result["required_checks_missing"],
            "disallowed_commands": policy_result["disallowed_commands"],
        },
        "note": "These commands may execute project code. Run only after reviewing them and explicitly opting in.",
    }


def run_verification(root: str | Path, timeout: int = 120) -> dict[str, Any]:
    """Run conventional project checks after explicit invocation by the user."""
    path = Path(root).resolve()
    plan = verification_plan(path)
    policy_result = check_commands(path, plan["commands"])
    if not policy_result["allowed"]:
        blocked_result: dict[str, Any] = {
            "root": str(path),
            "executed": False,
            "status": "blocked_by_policy",
            "results": [],
            "policy": policy_result,
            "note": "Verification did not run because policy requirements or allowed command rules were not satisfied.",
        }
        record(
            path,
            "verify",
            blocked_result["status"],
            {"command_count": len(plan["commands"]), "failed": 1},
        )
        return blocked_result
    results: list[dict[str, Any]] = []
    for item in plan["commands"]:
        command = list(item["command"])
        if command[:3] == ["python", "-m", "compileall"]:
            command[0] = sys.executable
        elif command[:2] == ["python", "-m"]:
            command[0] = sys.executable
        try:
            completed = subprocess.run(
                command, cwd=path, capture_output=True, text=True, timeout=timeout, check=False
            )
            results.append(
                {
                    **item,
                    "status": "passed" if completed.returncode == 0 else "failed",
                    "return_code": completed.returncode,
                    "stdout": completed.stdout[-10000:],
                    "stderr": completed.stderr[-10000:],
                }
            )
        except FileNotFoundError as exc:
            results.append({**item, "status": "unavailable", "error": str(exc)})
        except subprocess.TimeoutExpired:
            results.append({**item, "status": "timed_out", "timeout_seconds": timeout})
    result: dict[str, Any] = {
        "root": str(path),
        "executed": True,
        "status": "not_configured"
        if not results
        else ("passed" if all(item["status"] == "passed" for item in results) else "failed"),
        "results": results,
        "note": "Project-defined scripts may execute arbitrary code. Review this report as you would any local test run.",
    }
    record(
        path,
        "verify",
        result["status"],
        {
            "command_count": len(results),
            "passed": sum(r["status"] == "passed" for r in results),
            "failed": sum(r["status"] != "passed" for r in results),
        },
    )
    return result


def draft_plan(goal: str, root: str | Path, *, _overview: dict[str, Any] | None = None) -> str:
    if not goal.strip():
        raise ValueError("Goal cannot be empty.")
    overview = inspect_project(root) if _overview is None else _overview
    tech = ", ".join(overview["technologies"])
    return f"""# Draft plan: {goal.strip()}

## Project context
- Root: `{overview["root"]}`
- Detected technology: {tech}
- Files discovered: {overview["file_count"]}

## Proposed steps
1. Clarify acceptance criteria and identify affected modules.
2. Inspect existing conventions and tests before changing code.
3. Implement the smallest coherent change that meets the goal.
4. Add or update focused tests and documentation.
5. Run the project's relevant checks and review the diff.

## Review before implementation
- Confirm assumptions and edge cases with the project owner.
- Identify any commands or file writes that need explicit approval.
- Record unresolved questions before making changes.

> This is a starting template. An AI assistant should refine it using repository context before acting.
"""


def to_json(data: Any) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False)
