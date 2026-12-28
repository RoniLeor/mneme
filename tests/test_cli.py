"""Check the command line."""

import json
import shutil
import subprocess
import sys
from io import StringIO
from pathlib import Path

import pytest

from phemios import cli


@pytest.fixture(autouse=True)
def paths(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Keep each command inside a temporary home."""
    monkeypatch.delenv("PHEMIOS_ACTIVE", raising=False)
    monkeypatch.setattr(cli, "CONFIG", tmp_path / "sources.toml")
    monkeypatch.setattr(cli, "DATA", tmp_path / "data")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(shutil, "which", lambda _: "/bin/phemios")


def run(monkeypatch: pytest.MonkeyPatch, *arguments: str, stdin: StringIO | None = None) -> None:
    """Run the command with arguments and input."""
    monkeypatch.setattr(sys, "argv", ["phemios", *arguments])
    monkeypatch.setattr(sys, "stdin", stdin or StringIO())
    cli.main()


def test_hook_is_silent_before_setup(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Installed hooks do not fail when there is no configuration."""
    run(monkeypatch, "hook", "claude")

    assert capsys.readouterr().out == ""


def test_own_model_call_does_not_start_hooks(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The guard returns before it reads the configuration."""
    (tmp_path / "sources.toml").write_text("invalid")
    monkeypatch.setenv("PHEMIOS_ACTIVE", "1")

    run(monkeypatch, "hook", "codex")


def test_hook_ignores_unknown_transcript(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """The hook command reads JSON and prints no context for an unknown home."""
    (tmp_path / "sources.toml").write_text("since = 2026-01-01T00:00:00Z\nsources = []\n")
    event: dict[str, str] = {"hook_event_name": "SessionStart", "transcript_path": "/x", "cwd": "/"}

    run(monkeypatch, "hook", "claude", stdin=StringIO(json.dumps(event)))

    assert capsys.readouterr().out.strip() == ""


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["setup"], "in a terminal"),
        (["uninstall"], "in a terminal"),
        (["search", "--group", "x", "y"], "phemios setup"),
    ],
)
def test_command_explains_what_is_missing(
    monkeypatch: pytest.MonkeyPatch, arguments: list[str], message: str
) -> None:
    """A script cannot answer questions, and search needs a configuration."""
    with pytest.raises(SystemExit, match=message):
        run(monkeypatch, *arguments)


@pytest.mark.parametrize("second", [["--group", "b"], ["--group=b"], ["--gro", "b"]])
def test_search_refuses_a_second_group(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, second: list[str]
) -> None:
    """A command allowed for one group cannot read another group."""
    (tmp_path / "sources.toml").write_text("since = 2026-01-01T00:00:00Z\nsources = []\n")

    with pytest.raises(SystemExit, match="one group"):
        run(monkeypatch, "search", "--group", "a", "word", *second)


def test_unknown_group_names_no_other_group(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """An agent cannot learn the name of another account's memory."""
    source: str = '[[sources]]\nagent = "claude"\nhome = "/x/.claude"\ngroup = "private"\n'
    (tmp_path / "sources.toml").write_text(f"since = 2026-01-01T00:00:00Z\n{source}")

    with pytest.raises(SystemExit, match="Start a new session") as error:
        run(monkeypatch, "search", "--group", "old", "word")
    assert "private" not in str(error.value)


def test_hooks_do_not_load_the_menu_library() -> None:
    """Every session start runs the command, so it must load quickly."""
    code: str = "import sys, phemios.cli; print('questionary' in sys.modules)"
    result: subprocess.CompletedProcess[str] = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )

    assert result.stdout.strip() == "False"
