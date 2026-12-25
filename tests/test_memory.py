from pathlib import Path

import pytest

from agentforge.memory import add_memory, delete_memory, list_memories, search_memories
from agentforge.tasks import prepare_task


def test_memory_is_saved_searched_and_requires_approval_to_delete(tmp_path: Path) -> None:
    saved = add_memory(
        tmp_path,
        "Use pytest for regressions",
        "Test the failure first, then keep a regression case.",
        ["Testing", "workflow"],
    )

    assert saved["tags"] == ["testing", "workflow"]
    assert search_memories(tmp_path, "regression pytest")[0]["id"] == saved["id"]
    assert list_memories(tmp_path)[0]["title"] == saved["title"]
    assert delete_memory(tmp_path, saved["id"])["status"] == "approval_required"
    assert delete_memory(tmp_path, saved["id"], approved=True)["deleted"] is True
    assert search_memories(tmp_path, "regression pytest") == []


def test_memory_rejects_empty_values_and_outside_state_symlink(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="cannot be empty"):
        add_memory(tmp_path, "", "lesson")
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    try:
        (tmp_path / ".agentforge").symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Symlink creation is unavailable: {exc}")
    with pytest.raises(ValueError, match="must not be a symlink"):
        list_memories(tmp_path)


def test_prepare_task_includes_relevant_project_memory(tmp_path: Path) -> None:
    add_memory(
        tmp_path,
        "Normalize request input",
        "Call normalize_input before parsing external request data.",
        ["api"],
    )

    packet = prepare_task("normalize request input", tmp_path)

    assert packet["relevant_project_memory"][0]["title"] == "Normalize request input"
