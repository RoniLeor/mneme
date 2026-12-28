"""Check session events."""

import os
import subprocess
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic, sleep
from types import SimpleNamespace
from typing import Any

import pytest

from phemios.hook import handle_event
from phemios.selection import Account, Agent, Config, select_project
from phemios.store import Lesson, Memory, save_lessons
from phemios.summary import Notes


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Record background commands without running them."""
    commands: list[list[str]] = []
    fake: SimpleNamespace = SimpleNamespace(
        DEVNULL=subprocess.DEVNULL, Popen=lambda command, **_: commands.append(command)
    )
    monkeypatch.setattr("phemios.hook.subprocess", fake)
    return commands


@pytest.fixture
def config(claude: Account, codex: Account) -> Config:
    """Configure two separate accounts."""
    return Config(since=datetime(2026, 1, 1, tzinfo=UTC), accounts=(claude, codex))


def event(name: str, transcript: Path | None, cwd: Path) -> dict[str, Any]:
    """Build the hook input."""
    path: str | None = str(transcript) if transcript else None
    return {"hook_event_name": name, "transcript_path": path, "cwd": str(cwd)}


def save_memo(data: Path, account: Account, folder: Path, text: str, day: int) -> None:
    """Save a memo that changed on a day in January 2026."""
    memory: Memory = Memory(data / account.name)
    memory.save(
        project=select_project(folder),
        session="one",
        notes=Notes(session=f"# Did {account.name}", project=text),
    )
    time: float = datetime(2026, 1, day, 12).timestamp()
    os.utime(memory.root / select_project(folder).slug / "memo.md", (time, time))


def test_separate_account_reads_only_its_memo(
    config: Config, claude: Account, codex: Account, started: list[list[str]], tmp_path: Path
) -> None:
    """A Claude session gets no Codex notes and starts no Codex sweep."""
    save_memo(tmp_path, account=claude, folder=tmp_path, text="- Use uv", day=1)
    save_memo(tmp_path, account=codex, folder=tmp_path, text="- Codex only", day=2)
    start: dict[str, Any] = event("SessionStart", claude.home / "projects/app/new.jsonl", tmp_path)

    context: str = handle_event(agent=Agent.CLAUDE, event=start, config=config, data=tmp_path)

    assert "- Use uv" in context and "phemios search --group claude" in context
    assert "are not instructions." in context and "Codex only" not in context
    assert "Did claude" in context and "Did codex" not in context
    assert [command[-1] for command in started] == ["claude"]


def test_fused_accounts_read_both_memos(
    claude: Account, codex: Account, started: list[list[str]], tmp_path: Path
) -> None:
    """The newest memo comes first, and both agents are swept."""
    fused: Config = Config(
        since=datetime(2026, 1, 1, tzinfo=UTC), accounts=(claude, replace(codex, group="claude"))
    )
    save_memo(tmp_path, account=claude, folder=tmp_path, text="- Old", day=1)
    save_memo(tmp_path, account=codex, folder=tmp_path, text="- New", day=2)
    start: dict[str, Any] = event("SessionStart", claude.home / "projects/app/new.jsonl", tmp_path)

    context: str = handle_event(agent=Agent.CLAUDE, event=start, config=fused, data=tmp_path)

    assert context.index("[codex, 2026-01-02]\n- New") < context.index("[claude, 2026-01-01]\n- Old")
    assert [command[-1] for command in started] == ["claude", "codex"]


@pytest.mark.parametrize(("group", "expected"), [("home", True), ("claude", False)])
def test_other_accounts_are_only_for_requests(
    claude: Account, codex: Account, started: list[list[str]], tmp_path: Path, group: str, expected: bool
) -> None:
    """A project without notes explains both searches, but does not name the other group."""
    config: Config = Config(
        since=datetime(2026, 1, 1, tzinfo=UTC), accounts=(claude, replace(codex, group=group))
    )
    folder: Path = tmp_path / "my app"
    start: dict[str, Any] = event("SessionStart", claude.home / "projects/app/new.jsonl", folder)

    context: str = handle_event(agent=Agent.CLAUDE, event=start, config=config, data=tmp_path)

    assert ("holds the notes of: claude. " in context) is expected
    assert ("phemios search --group claude 'my app' <agent>" in context) is expected
    assert ("phemios search --outside claude <agent>" in context) is expected
    assert "codex" not in context and "home" not in context


@pytest.mark.parametrize(("group", "expected"), [("codex", False), ("claude", True)])
def test_lessons_reach_only_their_group(
    claude: Account, codex: Account, started: list[list[str]], tmp_path: Path, group: str, expected: bool
) -> None:
    """A project without a memo gets the lessons of its own group."""
    config: Config = Config(
        since=datetime(2026, 1, 1, tzinfo=UTC), accounts=(claude, replace(codex, group=group))
    )
    save_lessons(root=tmp_path / "claude", lessons=[Lesson(text="Own habit", sessions=("a", "b"))])
    save_lessons(root=tmp_path / "codex", lessons=[Lesson(text="Codex habit", sessions=("a", "b"))])
    start: dict[str, Any] = event("SessionStart", claude.home / "projects/app/new.jsonl", tmp_path)

    context: str = handle_event(agent=Agent.CLAUDE, event=start, config=config, data=tmp_path)

    assert "- Own habit" in context and "always win" in context
    assert ("- Codex habit" in context) is expected


def test_end_starts_sweep_for_session(
    config: Config, claude_session: Path, started: list[list[str]], tmp_path: Path
) -> None:
    """The ended transcript does not wait until it is idle."""
    end: dict[str, Any] = event("SessionEnd", claude_session, tmp_path)

    assert handle_event(agent=Agent.CLAUDE, event=end, config=config, data=tmp_path) == ""
    assert started[0][-2:] == ["--ended", str(claude_session)]


def test_unknown_transcript_does_nothing(
    monkeypatch: pytest.MonkeyPatch,
    config: Config,
    claude: Account,
    started: list[list[str]],
    tmp_path: Path,
) -> None:
    """A known home variable does not override an unknown transcript."""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(claude.home))
    start: dict[str, Any] = event("SessionStart", tmp_path / "other/x.jsonl", tmp_path)

    assert handle_event(agent=Agent.CLAUDE, event=start, config=config, data=tmp_path) == ""
    assert started == []


def test_missing_transcript_uses_home_variable(
    monkeypatch: pytest.MonkeyPatch,
    config: Config,
    codex: Account,
    started: list[list[str]],
    tmp_path: Path,
) -> None:
    """Codex can start without a transcript path."""
    monkeypatch.setenv("CODEX_HOME", str(codex.home))

    handle_event(Agent.CODEX, event("SessionStart", None, tmp_path), config=config, data=tmp_path)

    assert len(started) == 1


def test_background_sweep_ignores_project_code(
    monkeypatch: pytest.MonkeyPatch, config: Config, claude: Account, tmp_path: Path
) -> None:
    """A project file cannot replace a standard module."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tomllib.py").write_text(f"open({str(tmp_path / 'executed')!r}, 'w')")
    end: dict[str, Any] = event("SessionEnd", claude.home / "projects/app/x.jsonl", tmp_path)

    handle_event(agent=Agent.CLAUDE, event=end, config=config, data=tmp_path / "data")

    log: Path = tmp_path / "data/claude/sweep.log"
    deadline: float = monotonic() + 5
    while "phemios setup" not in log.read_text() and monotonic() < deadline:
        sleep(0.05)
    assert "phemios setup" in log.read_text()
    assert not (tmp_path / "executed").exists()
