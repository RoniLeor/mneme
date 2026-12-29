"""Check the command line."""

import json
import shutil
import subprocess
import sys
from io import StringIO
from pathlib import Path

import pytest

from phemios import cli
from phemios.selection import Project
from phemios.store import Memory
from phemios.summary import Notes

SOURCES: str = """since = 2026-01-01T00:00:00Z
[[sources]]
agent = "claude"
home = "/x/.claude"
group = "work"
[[sources]]
agent = "codex"
home = "/x/.codex"
group = "private"
"""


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


@pytest.mark.parametrize("option", ["--group", "--outside"])
@pytest.mark.parametrize("second", [["{}", "b"], ["{}=b"], ["{:.5}", "b"]])
def test_search_refuses_a_second_group(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, option: str, second: list[str]
) -> None:
    """A command allowed for one group cannot read another group."""
    (tmp_path / "sources.toml").write_text(SOURCES)

    with pytest.raises(SystemExit, match="one group"):
        run(monkeypatch, "search", option, "a", "word", *(part.format(option) for part in second))


@pytest.mark.parametrize(
    "arguments",
    [
        ["--group", "work", "--outside", "work", "word"],
        ["--group", "work", "word", "--outside=work"],
        ["--group", "work", "word", "--out", "work"],
        ["--outside", "work", "--group", "work", "word"],
    ],
)
def test_allowed_search_cannot_look_outside(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    arguments: list[str],
) -> None:
    """The permission rule for one group never covers the other accounts."""
    (tmp_path / "sources.toml").write_text(SOURCES)

    with pytest.raises(SystemExit):
        run(monkeypatch, "search", *arguments)
    assert "not allowed with argument" in capsys.readouterr().err


def test_outside_search_returns_three_notes_of_others(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Better and newer matches from the own group do not hide the other account."""
    (tmp_path / "sources.toml").write_text(SOURCES)
    project: Project = Project(tmp_path)
    monkeypatch.chdir(tmp_path)
    for number in range(4):
        for name, text in (("codex", "# Theirs\n- lock"), ("claude", "# Own lock\n- lock")):
            memory: Memory = Memory(tmp_path / "data" / name)
            memory.save(project=project, session=str(number), notes=Notes(session=text, project="p"))

    run(monkeypatch, "search", "--outside", "work", "lock")

    output: str = capsys.readouterr().out
    assert (output.count("# Theirs"), output.count("# Own")) == (3, 0)


def test_outside_search_hides_other_projects(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """A private note of another project stays hidden, also when it has the same folder name."""
    (tmp_path / "sources.toml").write_text(SOURCES)
    folder: Path = tmp_path / "app"
    folder.mkdir()
    monkeypatch.chdir(folder)
    memory: Memory = Memory(tmp_path / "data/codex")
    memory.save(Project(Path("/x/app")), session="a", notes=Notes(session="# Secret codex app", project="p"))

    run(monkeypatch, "search", "--outside", "work", "codex", "app")
    assert "No match" in capsys.readouterr().out

    memory.save(Project(folder), session="b", notes=Notes(session="# Here", project="p"))
    run(monkeypatch, "search", "--outside", "work", "codex", "app")
    output: str = capsys.readouterr().out
    assert "# Here" in output and "Secret" not in output


@pytest.mark.parametrize("option", ["--group", "--outside"])
def test_unknown_group_names_no_other_group(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, option: str
) -> None:
    """An agent cannot learn the name of another account's memory."""
    (tmp_path / "sources.toml").write_text(SOURCES)

    with pytest.raises(SystemExit, match="Start a new session") as error:
        run(monkeypatch, "search", option, "old", "word")
    assert "private" not in str(error.value)


def test_hooks_do_not_load_the_menu_library() -> None:
    """Every session start runs the command, so it must load quickly."""
    code: str = "import sys, phemios.cli; print('prompt_toolkit' in sys.modules)"
    result: subprocess.CompletedProcess[str] = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )

    assert result.stdout.strip() == "False"
