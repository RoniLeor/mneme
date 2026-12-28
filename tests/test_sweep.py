"""Check which sessions are summarized and how failures behave."""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import time

from conftest import append, claude_record

from phemios.selection import Account, Agent, select_project
from phemios.store import Memory, load_lessons, repeated_lessons, try_lock
from phemios.summary import RunnerError
from phemios.sweep import MAX_CALLS, sweep

LONG_AGO: datetime = datetime(2020, 1, 1, tzinfo=UTC)


class FakeModel:
    """Return prepared replies and record each prompt."""

    def __init__(self, *replies: str | Exception) -> None:
        """Use the last reply again when the others are used."""
        self.replies: list[str | Exception] = list(replies)
        self.prompts: list[str] = []

    def __call__(self, agent: Agent, home: Path, prompt: str) -> str:
        """Return or raise the next reply."""
        self.prompts.append(prompt)
        reply: str | Exception = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply


def reply(session: str, project: str = "- memo") -> str:
    """Build a valid model reply."""
    return f"=== SESSION ===\n{session}\n=== PROJECT ===\n{project}"


def memo(root: Path, folder: Path) -> str:
    """Read the memo of a project folder."""
    return Memory(root).memo(select_project(folder))


def test_ended_session_is_summarized_once(claude: Account, claude_session: Path, tmp_path: Path) -> None:
    """The second sweep has no new text and makes no call."""
    model: FakeModel = FakeModel(reply("done"))

    counts: list[int] = [
        sweep(claude, since=LONG_AGO, root=tmp_path / "data", ended=claude_session, runner=model)
        for _ in range(2)
    ]

    assert counts == [1, 0]
    assert memo(tmp_path / "data", tmp_path) == "- memo"


def test_resumed_session_merges_old_summary(claude: Account, claude_session: Path, tmp_path: Path) -> None:
    """New text is sent with the old summary, but without the old text."""
    model: FakeModel = FakeModel(reply("first part"))
    sweep(claude, since=LONG_AGO, root=tmp_path / "data", ended=claude_session, runner=model)
    append(claude_session, claude_record("b" * 1_600))
    sweep(claude, since=LONG_AGO, root=tmp_path / "data", ended=claude_session, runner=model)

    assert "first part" in model.prompts[1] and "bbb" in model.prompts[1]
    assert "aaa" not in model.prompts[1]


def test_active_session_waits_until_idle(claude: Account, claude_session: Path, tmp_path: Path) -> None:
    """A recent session waits. An idle session does not need an end event."""
    model: FakeModel = FakeModel(reply("done"))
    assert sweep(claude, since=LONG_AGO, root=tmp_path / "data", runner=model) == 0

    old: float = time() - 3_600
    os.utime(claude_session, (old, old))
    assert sweep(claude, since=LONG_AGO, root=tmp_path / "data", runner=model) == 1


def test_session_before_since_is_skipped(claude: Account, claude_session: Path, tmp_path: Path) -> None:
    """The old backlog does not use the subscription."""
    tomorrow: datetime = datetime.now(UTC) + timedelta(days=1)
    model: FakeModel = FakeModel(reply("done"))

    assert sweep(claude, since=tomorrow, root=tmp_path / "data", ended=claude_session, runner=model) == 0


def test_short_text_accumulates(claude: Account, tmp_path: Path) -> None:
    """Short text makes no call, but it is kept for later."""
    path: Path = claude.home / "projects/app/short.jsonl"
    append(path, claude_record("early", cwd=str(tmp_path)))
    model: FakeModel = FakeModel(reply("done"))
    assert sweep(claude, since=LONG_AGO, root=tmp_path / "data", ended=path, runner=model) == 0

    append(path, claude_record("c" * 1_600))
    sweep(claude, since=LONG_AGO, root=tmp_path / "data", ended=path, runner=model)
    assert "early" in model.prompts[0]


def test_command_failure_is_always_retried(claude: Account, claude_session: Path, tmp_path: Path) -> None:
    """An expired login does not lose a session."""
    model: FakeModel = FakeModel(*[RunnerError("expired")] * 3, reply("done"))

    for _ in range(4):
        sweep(claude, since=LONG_AGO, root=tmp_path / "data", ended=claude_session, runner=model)

    assert memo(tmp_path / "data", tmp_path) == "- memo"


def test_bad_reply_is_retried_once(claude: Account, claude_session: Path, tmp_path: Path) -> None:
    """A repeated bad reply skips the text and keeps the memo."""
    model: FakeModel = FakeModel(reply("first", project="- good"), "bad")
    root: Path = tmp_path / "data"
    sweep(claude, since=LONG_AGO, root=root, ended=claude_session, runner=model)
    append(claude_session, claude_record("b" * 1_600))

    counts: list[int] = [
        sweep(claude, since=LONG_AGO, root=root, ended=claude_session, runner=model) for _ in range(3)
    ]

    assert counts == [1, 1, 0]
    assert memo(root, tmp_path) == "- good"


def test_one_sweep_has_a_call_limit(claude: Account, tmp_path: Path) -> None:
    """Many waiting sessions cannot use the full subscription at once."""
    old: float = time() - 3_600
    for number in range(MAX_CALLS + 2):
        path: Path = claude.home / f"projects/app/{number}.jsonl"
        append(path, claude_record("a" * 1_600, cwd=str(tmp_path)))
        os.utime(path, (old, old))

    assert sweep(claude, since=LONG_AGO, root=tmp_path / "data", runner=FakeModel(reply("x"))) == MAX_CALLS


def test_second_sweep_does_not_run(claude: Account, claude_session: Path, tmp_path: Path) -> None:
    """Two sweeps cannot overwrite each other's memo."""
    model: FakeModel = FakeModel(reply("done"))
    with try_lock(tmp_path / "data/.lock"):
        assert sweep(claude, since=LONG_AGO, root=tmp_path / "data", ended=claude_session, runner=model) == 0


def test_request_in_two_sessions_becomes_a_lesson(claude: Account, tmp_path: Path) -> None:
    """New text in one session does not repeat a request. A second session does."""
    root: Path = tmp_path / "data"
    model: FakeModel = FakeModel(
        f"{reply('s')}\n=== REQUESTS ===\nnew: Do x", f"{reply('s')}\n=== REQUESTS ===\n1: Do x and y"
    )
    shown: list[list[str]] = []
    for name in ("one", "one", "two"):
        path: Path = claude.home / f"projects/app/{name}.jsonl"
        append(path, claude_record("a" * 1_600, cwd=str(tmp_path)))
        sweep(claude, since=LONG_AGO, root=root, ended=path, runner=model)
        shown.append(repeated_lessons([root]))

    assert shown == [[], [], ["Do x and y"]]
    assert "1: Do x" in model.prompts[1]


def test_failed_save_uses_the_call_limit(claude: Account, claude_session: Path, tmp_path: Path) -> None:
    """A model call counts even if the notes cannot be saved."""
    root: Path = tmp_path / "data"
    (root / "lessons.txt.tmp").mkdir(parents=True)

    assert sweep(claude, LONG_AGO, root=root, ended=claude_session, runner=FakeModel(reply("s"))) == 1
    assert load_lessons(root) == []


def test_codex_session_uses_its_home(codex: Account, codex_session: Path, tmp_path: Path) -> None:
    """The runner receives the agent and home that own the session."""
    used: list[tuple[Agent, Path]] = []

    def runner(agent: Agent, home: Path, prompt: str) -> str:
        used.append((agent, home))
        return reply("done")

    sweep(codex, since=LONG_AGO, root=tmp_path / "data", ended=codex_session, runner=runner)
    assert used == [(Agent.CODEX, codex.home)]


def test_unreadable_session_does_not_block_others(
    claude: Account, claude_session: Path, tmp_path: Path
) -> None:
    """A folder with a transcript name fails alone."""
    broken: Path = claude.home / "projects/app/broken.jsonl"
    broken.mkdir()
    old: float = time() - 3_600
    os.utime(claude_session, (old, old))
    os.utime(broken, (old - 1, old - 1))

    sweep(claude, since=LONG_AGO, root=tmp_path / "data", runner=FakeModel(reply("done")))
    assert memo(tmp_path / "data", tmp_path) == "- memo"


def test_unreadable_sessions_do_not_use_the_call_limit(
    claude: Account, claude_session: Path, tmp_path: Path
) -> None:
    """Many broken transcripts cannot delay a good one."""
    old: float = time() - 3_600
    os.utime(claude_session, (old, old))
    for number in range(MAX_CALLS):
        broken: Path = claude.home / f"projects/app/broken{number}.jsonl"
        broken.mkdir()
        os.utime(broken, (old - 1, old - 1))

    assert sweep(claude, since=LONG_AGO, root=tmp_path / "data", runner=FakeModel(reply("done"))) == 1
