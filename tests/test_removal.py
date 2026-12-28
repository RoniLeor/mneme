"""Check that uninstall removes only what Phemios added."""

import json
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from prompt_toolkit.application import create_app_session
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from phemios.selection import Account, Agent
from phemios.setup import removal
from phemios.setup.removal import run_uninstall
from phemios.store import try_lock
from phemios.utils.install import plan_hooks, save_hooks
from phemios.utils.remove import plan_removal

EXECUTABLE: Path = Path("/it's here/phemios")
DOWN: str = "\x1b[B"
# The first choice keeps the notes, the second deletes them, and the third cancels.
KEEP: str = "\r"
DELETE: str = f"{DOWN}\r"
CANCEL: str = f"{DOWN}{DOWN}\r"
CTRL_C: str = "\x03"
type Uninstall = Callable[[str], None]


def install(*accounts: Account) -> None:
    """Add the real hooks."""
    save_hooks(plan_hooks(accounts=accounts, executable=EXECUTABLE))


@pytest.mark.parametrize(
    "original",
    [
        {},
        {"model": "opus", "hooks": {"SessionStart": [{"hooks": []}]}},
        {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "ls"}]}]}},
        {"permissions": {"allow": ["Bash(phemios search:*)"], "deny": ["Read(x)"]}},
    ],
)
def test_removal_restores_the_settings(claude: Account, original: dict[str, Any]) -> None:
    """Settings after setup and removal equal the settings before them."""
    settings: Path = claude.home / "settings.json"
    settings.write_text(json.dumps(original))
    install(claude)

    assert plan_removal([claude]) == {settings: original}


@pytest.mark.parametrize(
    "hook",
    [
        {"type": "command", "command": "my-script; /x/bin/phemios hook claude"},
        {"type": "command", "command": "echo 'open quote"},
        {"type": "command", "command": "/x/bin/phemios hook other"},
        {"type": "prompt", "prompt": "phemios hook claude"},
    ],
)
def test_hooks_of_the_user_stay(claude: Account, hook: dict[str, str]) -> None:
    """Only a hook that runs nothing but Phemios is removed, also from a shared group."""
    ours: dict[str, str] = {"type": "command", "command": "/x/bin/phemios hook claude"}
    settings: Path = claude.home / "settings.json"
    settings.write_text(json.dumps({"hooks": {"SessionEnd": [{"hooks": [hook, ours]}]}}))

    assert plan_removal([claude]) == {settings: {"hooks": {"SessionEnd": [{"hooks": [hook]}]}}}


def test_antigravity_keeps_other_hooks(antigravity: Account) -> None:
    """Only the Phemios name is removed."""
    settings: Path = antigravity.home / "config/hooks.json"
    settings.parent.mkdir()
    settings.write_text('{"lint": {"Stop": []}}')
    install(antigravity)

    assert plan_removal([antigravity]) == {settings: {"lint": {"Stop": []}}}


def test_linked_file_is_planned_once(codex: Account, tmp_path: Path) -> None:
    """The link stays, and the real file changes."""
    other: Account = Account(agent=Agent.CODEX, home=tmp_path / "codex2", group="other")
    other.home.mkdir()
    (codex.home / "hooks.json").write_text("{}")
    (other.home / "hooks.json").symlink_to(codex.home / "hooks.json")
    install(codex, other)

    assert plan_removal([other, codex]) == {codex.home / "hooks.json": {}}


@pytest.mark.parametrize("text", ["{broken", "[]", '{"hooks": []}', '{"hooks": {"Stop": ["x"]}}'])
def test_unexpected_file_is_named(claude: Account, text: str) -> None:
    """The person learns which file to correct."""
    (claude.home / "settings.json").write_text(text)

    with pytest.raises(ValueError, match=r"settings\.json"):
        plan_removal([claude])


def test_missing_file_needs_no_change(claude: Account) -> None:
    """An agent without settings is skipped."""
    assert plan_removal([claude]) == {}


@pytest.fixture
def uninstall(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, claude: Account) -> Iterator[Uninstall]:
    """Uninstall with typed keys inside a temporary home, with a uv that removes nothing."""
    (claude.home / "settings.json").write_text('{"model": "opus"}')
    install(claude)
    (tmp_path / "data/claude").mkdir(parents=True)
    (tmp_path / "data/claude/.lock").touch()
    (tmp_path / "data/claude/lessons.txt").write_text("a lesson")
    (tmp_path / "sources.toml").write_text(
        f'since = 2026-01-01T00:00:00Z\n[[sources]]\nagent = "claude"\nhome = "{claude.home}"\ngroup = "x"\n'
    )
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(removal, "is_interactive", lambda: True)
    monkeypatch.setattr(removal, "UNINSTALL", ("true",))

    with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):

        def run(keys: str) -> None:
            pipe.send_text(keys)
            run_uninstall(path=tmp_path / "sources.toml", data=tmp_path / "data")

        yield run


@pytest.mark.parametrize(("keys", "kept"), [(KEEP, True), (DELETE, False)])
def test_notes_follow_the_answer(
    uninstall: Uninstall,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    keys: str,
    kept: bool,
) -> None:
    """The hooks and the configuration always go, and the notes only on request."""
    uninstall(keys)

    output: str = capsys.readouterr().out
    assert json.loads((tmp_path / ".claude/settings.json").read_text()) == {"model": "opus"}
    assert not (tmp_path / "sources.toml").exists()
    assert (tmp_path / "data/claude/lessons.txt").exists() is kept
    assert ("Your notes stay in ~/data" in output) is kept
    assert "Phemios is removed" in output


@pytest.mark.parametrize("keys", [CANCEL, CTRL_C])
def test_cancel_changes_nothing(uninstall: Uninstall, tmp_path: Path, keys: str) -> None:
    """The hooks stay after a cancel."""
    before: str = (tmp_path / ".claude/settings.json").read_text()

    with pytest.raises(SystemExit, match="Nothing changed"):
        uninstall(keys)

    assert (tmp_path / ".claude/settings.json").read_text() == before
    assert (tmp_path / "sources.toml").exists()


def test_running_summary_stops_the_removal(uninstall: Uninstall, tmp_path: Path) -> None:
    """A summary cannot write a note into a deleted folder."""
    with try_lock(tmp_path / "data/claude/.lock"), pytest.raises(SystemExit, match="nothing changed"):
        uninstall(DELETE)

    assert (tmp_path / "sources.toml").exists()
    assert (tmp_path / "data/claude/lessons.txt").exists()


def test_locks_are_held_during_the_deletion(
    uninstall: Uninstall, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No summary can start before the folder is gone."""
    free: list[bool] = []

    def delete(data: Path) -> None:
        """Record whether another process can take the lock."""
        with try_lock(data / "claude/.lock") as locked:
            free.append(locked)

    monkeypatch.setattr(removal.shutil, "rmtree", delete)

    uninstall(DELETE)

    assert free == [False]


@pytest.mark.parametrize("text", [None, "broken"])
def test_unreadable_configuration_does_not_stop_the_removal(
    uninstall: Uninstall, tmp_path: Path, text: str | None
) -> None:
    """The agents in the usual folders are found without the configuration."""
    (tmp_path / "sources.toml").unlink()
    if text:
        (tmp_path / "sources.toml").write_text(text)

    uninstall(KEEP)

    assert json.loads((tmp_path / ".claude/settings.json").read_text()) == {"model": "opus"}
    assert not (tmp_path / "sources.toml").exists()


@pytest.mark.parametrize("command", [("false", "phemios"), ("/nowhere/uv", "phemios")])
def test_failed_uv_shows_the_command(
    uninstall: Uninstall,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: tuple[str, ...],
) -> None:
    """The person can finish the last step without help."""
    monkeypatch.setattr(removal, "UNINSTALL", command)

    uninstall(KEEP)

    output: str = capsys.readouterr().out
    assert " ".join(command) in output
    assert "Phemios is removed" not in output


def test_uninstall_needs_a_terminal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A script cannot remove Phemios by accident."""
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: pytest.fail("uv must not run"))
    monkeypatch.setattr(removal, "is_interactive", lambda: False)

    with pytest.raises(SystemExit, match="in a terminal"):
        run_uninstall(path=tmp_path / "sources.toml", data=tmp_path / "data")


def test_nothing_to_delete_offers_no_deletion(uninstall: Uninstall, tmp_path: Path) -> None:
    """Without a notes folder, the second choice is Cancel."""
    (tmp_path / "data").rename(tmp_path / "moved")

    with pytest.raises(SystemExit, match="Nothing changed"):
        uninstall(DELETE)


def test_failed_deletion_says_what_to_do(uninstall: Uninstall, monkeypatch: pytest.MonkeyPatch) -> None:
    """A second run can finish the removal."""

    def fail(_: Path) -> None:
        raise PermissionError("no access")

    monkeypatch.setattr(removal.shutil, "rmtree", fail)

    with pytest.raises(SystemExit, match=r"no access.*again"):
        uninstall(DELETE)


@pytest.mark.parametrize("has_codex_hooks", [True, False])
def test_codex_note_needs_a_changed_codex_file(
    uninstall: Uninstall, codex: Account, capsys: pytest.CaptureFixture[str], has_codex_hooks: bool
) -> None:
    """Codex can ask for trust again only when its file changes."""
    (codex.home / "config.toml").touch()
    if has_codex_hooks:
        install(codex)

    uninstall(KEEP)

    assert ("type /hooks" in capsys.readouterr().out) is has_codex_hooks
