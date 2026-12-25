from pathlib import Path

from agentforge.cli import main


def test_init_creates_guide_and_refuses_overwrite(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr("sys.argv", ["agentforge", "init", str(tmp_path)])
    main()
    guide = tmp_path / "AGENTFORGE.md"
    assert guide.exists()
    assert "Ask before destructive actions" in guide.read_text(encoding="utf-8")

    monkeypatch.setattr("sys.argv", ["agentforge", "init", str(tmp_path)])
    try:
        main()
    except SystemExit as exc:
        assert exc.code == 2
    assert "Refusing to overwrite" in capsys.readouterr().err


def test_review_json_output(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr("sys.argv", ["agentforge", "review", str(tmp_path), "--json"])
    main()
    output = capsys.readouterr().out
    assert '"project"' in output
    assert '"checks"' in output


def test_verify_only_lists_commands_unless_run_flag_is_present(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    (tmp_path / "go.mod").write_text("module example\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["agentforge", "verify", str(tmp_path)])
    main()
    output = capsys.readouterr().out
    assert "Commands proposed (not run)" in output
    assert "go test ./..." in output
