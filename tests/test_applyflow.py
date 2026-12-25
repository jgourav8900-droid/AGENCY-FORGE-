import subprocess
from pathlib import Path

from agentforge.applyflow import apply_patch
from agentforge.policy import load_policy


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _init(root: Path) -> None:
    _git(root, "init")
    _git(root, "config", "user.name", "Test User")
    _git(root, "config", "user.email", "test@example.invalid")


def test_apply_requires_approval_and_blocks_protected_paths(tmp_path: Path) -> None:
    _init(tmp_path)
    target = tmp_path / "README.md"
    target.write_text("before\n", encoding="utf-8")
    policy = tmp_path / ".agentforge" / "policy.toml"
    policy.parent.mkdir()
    policy.write_text('[policy]\nprotected_paths = ["README.md"]\n', encoding="utf-8")
    patch = tmp_path / "change.diff"
    patch.write_text(
        "--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-before\n+after\n", encoding="utf-8"
    )
    approval = apply_patch(tmp_path, patch)
    blocked = apply_patch(tmp_path, patch, approved=True)
    assert approval["status"] == "approval_required"
    assert blocked["status"] == "blocked_protected_path"
    assert target.read_text(encoding="utf-8") == "before\n"


def test_default_policy_protects_sensitive_paths(tmp_path: Path) -> None:
    policy = load_policy(tmp_path)

    assert {".env", ".env.*", ".git/**", ".agentforge/**", "secrets/**"} <= set(
        policy["protected_paths"]
    )
    assert policy["allow_security_override"] is False


def test_default_protected_paths_need_policy_and_per_patch_security_override(
    tmp_path: Path,
) -> None:
    _init(tmp_path)
    patch = tmp_path / "env.diff"
    patch.write_text("--- /dev/null\n+++ b/.env\n@@ -0,0 +1 @@\n+TOKEN=example\n", encoding="utf-8")

    blocked = apply_patch(tmp_path, patch, approved=True)
    denied = apply_patch(tmp_path, patch, approved=True, security_override=True)
    assert blocked["status"] == "blocked_protected_path"
    assert denied["status"] == "security_override_denied"

    policy_file = tmp_path / ".agentforge" / "policy.toml"
    policy_file.parent.mkdir(exist_ok=True)
    policy_file.write_text(
        "[policy]\nprotected_paths = []\nallow_security_override = true\n", encoding="utf-8"
    )
    assert ".env" in load_policy(tmp_path)["protected_paths"]
    assert apply_patch(tmp_path, patch, approved=True)["status"] == "blocked_protected_path"
    assert (
        apply_patch(tmp_path, patch, approved=True, security_override=True)["status"] == "applied"
    )


def test_apply_runs_verification_and_keeps_passing_patch(tmp_path: Path) -> None:
    _init(tmp_path)
    patch = tmp_path / "change.diff"
    patch.write_text("--- /dev/null\n+++ b/README.md\n@@ -0,0 +1 @@\n+ready\n", encoding="utf-8")
    result = apply_patch(tmp_path, patch, approved=True)
    assert result["status"] == "applied"
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == "ready\n"


def test_apply_rolls_back_when_verification_fails(tmp_path: Path) -> None:
    _init(tmp_path)
    (tmp_path / "pyproject.toml").write_text("[project]\nname='fixture'\n", encoding="utf-8")
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    patch = tmp_path / "broken.diff"
    patch.write_text(
        "--- /dev/null\n+++ b/broken.py\n@@ -0,0 +1 @@\n+def broken(:\n", encoding="utf-8"
    )
    result = apply_patch(tmp_path, patch, approved=True)
    assert result["status"] == "rolled_back"
    assert not (tmp_path / "broken.py").exists()


def test_patch_path_escape_is_rejected(tmp_path: Path) -> None:
    _init(tmp_path)
    patch = tmp_path / "escape.diff"
    patch.write_text("--- /dev/null\n+++ b/../outside.txt\n@@ -0,0 +1 @@\n+x\n", encoding="utf-8")
    try:
        apply_patch(tmp_path, patch, approved=True)
    except ValueError as exc:
        assert "Unsafe patch path" in str(exc)
    else:
        raise AssertionError("path traversal should be rejected")
