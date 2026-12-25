import subprocess
from pathlib import Path

from agentforge.git_tools import changed_files, diff_impact, pr_summary


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def test_git_diff_impact_and_pr_summary_cover_worktree_and_untracked(tmp_path: Path) -> None:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.name", "Test User")
    _git(tmp_path, "config", "user.email", "test@example.invalid")
    (tmp_path / "lib.py").write_text("def normalize(value):\n    return value\n", encoding="utf-8")
    (tmp_path / "app.py").write_text(
        "from lib import normalize\ndef run(x):\n    return normalize(x)\n", encoding="utf-8"
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "initial")
    (tmp_path / "lib.py").write_text(
        "def normalize(value):\n    return value.strip()\n", encoding="utf-8"
    )
    (tmp_path / "new.py").write_text("def added():\n    return True\n", encoding="utf-8")

    changed = changed_files(tmp_path)
    impact = diff_impact(tmp_path)
    summary = pr_summary(tmp_path)
    assert changed["files"] == ["lib.py", "new.py"]
    assert impact["files"] == changed["files"]
    assert "app.py" in impact["affected_files"]
    assert summary["files_changed"] == 2
