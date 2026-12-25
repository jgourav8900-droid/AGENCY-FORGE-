from pathlib import Path

import pytest

from agentforge.core import (
    check_project,
    draft_plan,
    inspect_project,
    project_files,
    review_project,
    run_verification,
    verification_plan,
)


def test_inspect_detects_technology_and_ignores_build_dirs(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "hidden.py").write_text("", encoding="utf-8")
    (tmp_path / "app.py").write_text("", encoding="utf-8")

    result = inspect_project(tmp_path)

    assert result["technologies"] == ["Python"]
    assert result["file_count"] == 2
    assert result["truncated"] is False


def test_inspect_rejects_missing_directory(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="does not exist"):
        inspect_project(tmp_path / "missing")


def test_project_files_skips_symlink_to_outside_workspace(tmp_path: Path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside.py"
    outside.write_text("def external_secret(): pass\n", encoding="utf-8")
    link = tmp_path / "linked.py"
    try:
        link.symlink_to(outside)
    except OSError as exc:
        pytest.skip(f"Symlink creation is unavailable: {exc}")

    assert link not in project_files(tmp_path)


def test_check_reports_missing_basics(tmp_path: Path) -> None:
    result = check_project(tmp_path)
    codes = {finding["code"] for finding in result["findings"]}

    assert result["status"] == "review"
    assert {
        "not_git_repo",
        "missing_readme",
        "missing_license",
        "missing_ignore_file",
        "no_test_directory",
    } <= codes


def test_check_returns_ok_for_complete_project(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    (tmp_path / ".gitignore").write_text(".venv/\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("Demo", encoding="utf-8")
    (tmp_path / "LICENSE").write_text("MIT", encoding="utf-8")
    (tmp_path / "tests").mkdir()

    result = check_project(tmp_path)

    assert result["status"] == "ok"
    assert result["findings"] == []


def test_review_combines_project_and_findings(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text("{}", encoding="utf-8")

    result = review_project(tmp_path)

    assert result["project"]["technologies"] == ["Node.js"]
    assert result["checks"]["findings"]
    assert "verification" in result
    assert result["agent_next_steps"]


def test_draft_plan_includes_goal_and_context(tmp_path: Path) -> None:
    (tmp_path / "go.mod").write_text("module example\n", encoding="utf-8")

    plan = draft_plan("Add a health endpoint", tmp_path)

    assert "# Draft plan: Add a health endpoint" in plan
    assert "Go" in plan
    assert "approval" in plan


def test_draft_plan_rejects_blank_goal(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="cannot be empty"):
        draft_plan("  ", tmp_path)


def test_verification_plan_suggests_commands_without_running(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()

    result = verification_plan(tmp_path)

    assert result["executed"] is False
    assert [item["command"] for item in result["commands"]] == [
        [
            "python",
            "-m",
            "compileall",
            "-q",
            "-x",
            r"(?:^|[\\/])(?:\.git|\.venv|venv|node_modules|__pycache__|\.mypy_cache|\.pytest_cache|dist|build)(?:[\\/]|$)",
            ".",
        ],
        ["python", "-m", "pytest"],
    ]


def test_inspect_and_verification_cover_additional_ecosystems(tmp_path: Path) -> None:
    for filename in (
        "pom.xml",
        "build.gradle",
        "Demo.csproj",
        "Gemfile",
        "Rakefile",
        "Dockerfile",
        "compose.yaml",
        "main.tf",
    ):
        (tmp_path / filename).write_text("", encoding="utf-8")

    overview = inspect_project(tmp_path)
    plan = verification_plan(tmp_path)
    labels = {item["label"] for item in plan["commands"]}

    assert {"Java", ".NET", "Ruby", "Docker", "Terraform"} <= set(overview["technologies"])
    assert {
        "Run Maven tests",
        "Run Gradle tests",
        "Run .NET tests",
        "Run Ruby tests",
        "Validate Docker Compose configuration",
        "Check Dockerfile build configuration",
        "Check Terraform formatting",
        "Validate Terraform configuration",
    } <= labels
    assert plan["executed"] is False


def test_run_verification_executes_only_explicit_plan(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "go.mod").write_text("module example\n", encoding="utf-8")
    calls = []

    class Completed:
        returncode = 0
        stdout = "ok"
        stderr = ""

    def fake_run(command, **kwargs):
        calls.append(command)
        return Completed()

    monkeypatch.setattr("agentforge.core.subprocess.run", fake_run)
    result = run_verification(tmp_path)

    assert len(calls) == 2
    assert result["status"] == "passed"
    assert result["executed"] is True


def test_run_verification_does_not_claim_success_without_checks(tmp_path: Path) -> None:
    assert run_verification(tmp_path)["status"] == "not_configured"
