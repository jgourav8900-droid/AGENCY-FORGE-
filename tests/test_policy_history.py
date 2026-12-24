from pathlib import Path

from agentforge.core import run_verification
from agentforge.policy import check_commands, load_policy


def test_policy_blocks_unlisted_and_missing_required_verification(tmp_path: Path) -> None:
    config = tmp_path / ".agentforge"
    config.mkdir()
    (config / "policy.toml").write_text(
        '[policy]\nallowed_commands = ["python -m pytest"]\nrequired_checks = ["Run Python tests"]\n',
        encoding="utf-8",
    )
    plan = [{"label": "Run Python tests", "command": ["python", "-m", "pytest"]}]
    assert check_commands(tmp_path, plan)["allowed"]
    assert not check_commands(tmp_path, plan + [{"label": "Extra", "command": ["rm", "-rf", "."]}])["allowed"]


def test_malformed_policy_fails_closed(tmp_path: Path) -> None:
    config = tmp_path / ".agentforge"
    config.mkdir()
    (config / "policy.toml").write_text("[policy]\nunknown = true\n", encoding="utf-8")
    try:
        load_policy(tmp_path)
    except ValueError as exc:
        assert "Unsupported policy keys" in str(exc)
    else:
        raise AssertionError("unknown policy key should fail closed")
