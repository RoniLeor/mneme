"""Check transcript reading and cleanup."""

from pathlib import Path
from time import perf_counter
from typing import Any

import pytest
from conftest import append, claude_record

from phemios.selection import Account, Agent
from phemios.transcript import Batch, Session, find_sessions, open_session, read_batch
from phemios.transcript.message import MESSAGE_LIMIT, clean


def read(path: Path, agent: Agent = Agent.CLAUDE, offset: int = 0, limit: int = 1_000) -> Batch:
    """Read one batch from a session."""
    return read_batch(session=Session(path=path, agent=agent, cwd=path.parent), offset=offset, limit=limit)


@pytest.mark.parametrize("flag", ["isMeta", "isSidechain", "isCompactSummary"])
def test_generated_claude_text_is_skipped(tmp_path: Path, flag: str) -> None:
    """Only the real conversation is read."""
    path: Path = tmp_path / "s.jsonl"
    append(path, claude_record("generated", **{flag: True}), claude_record("real"))

    assert read(path).text == "USER: real"


def test_tool_blocks_are_skipped(tmp_path: Path) -> None:
    """Tool results and thinking do not reach the model."""
    path: Path = tmp_path / "s.jsonl"
    blocks: list[dict[str, str]] = [{"type": "thinking", "thinking": "x"}, {"type": "text", "text": "done"}]
    append(path, {"type": "assistant", "message": {"content": blocks}})

    assert read(path).text == "ASSISTANT: done"


def test_codex_reads_only_messages(tmp_path: Path) -> None:
    """Codex tool records and injected context are skipped."""
    path: Path = tmp_path / "s.jsonl"
    content: list[dict[str, str]] = [{"type": "input_text", "text": "hello"}]
    injected: list[dict[str, str]] = [{"type": "input_text", "text": "<environment_context>x"}]
    append(
        path,
        {"type": "response_item", "payload": {"type": "function_call", "name": "x"}},
        {"type": "response_item", "payload": {"type": "message", "role": "user", "content": injected}},
        {"type": "response_item", "payload": {"type": "message", "role": "user", "content": content}},
    )

    assert read(path, agent=Agent.CODEX).text == "USER: hello"


def test_batches_cover_all_text_once(tmp_path: Path) -> None:
    """The next batch starts after the last message that was read."""
    path: Path = tmp_path / "s.jsonl"
    append(path, claude_record("a" * 60), claude_record("b" * 60))

    first: Batch = read(path, limit=100)
    second: Batch = read(path, offset=first.end, limit=100)

    assert (first.text, second.text) == (f"USER: {'a' * 60}", f"USER: {'b' * 60}")
    assert second.end == path.stat().st_size


def test_incomplete_last_line_waits(tmp_path: Path) -> None:
    """A record that is still being written is read later."""
    path: Path = tmp_path / "s.jsonl"
    append(path, claude_record("ready"))
    size: int = path.stat().st_size
    with path.open("a") as stream:
        stream.write('{"type": "user"')

    assert read(path) == Batch(text="USER: ready", end=size)


@pytest.mark.parametrize(
    ("agent", "header"),
    [
        (Agent.CLAUDE, {"type": "user", "cwd": "/x", "entrypoint": "sdk-cli"}),
        (Agent.CODEX, {"type": "session_meta", "payload": {"cwd": "/x", "source": "exec"}}),
        (Agent.CODEX, {"type": "session_meta", "payload": {"cwd": "/x", "thread_source": "subagent"}}),
        (Agent.CLAUDE, {"type": "user"}),
    ],
)
def test_automated_or_unplaced_session_is_ignored(
    tmp_path: Path, agent: Agent, header: dict[str, Any]
) -> None:
    """Scripted runs, subagents, and sessions without a folder have no notes."""
    path: Path = tmp_path / "s.jsonl"
    append(path, header)

    assert open_session(path=path, agent=agent) is None


def test_interactive_session_is_opened(claude_session: Path) -> None:
    """A person's session keeps its identifier."""
    session: Session | None = open_session(path=claude_session, agent=Agent.CLAUDE)

    assert session and session.id == "one"


@pytest.mark.parametrize(
    "secret",
    [
        "sk-ant-" + "a1" * 12,
        "ghp_" + "a1" * 12,
        "glpat-" + "a1" * 10,
        "DB_PASSWORD=hunter2hunter2",
        '"api_key": "abcdef123456"',
        "AWS_SECRET_ACCESS_KEY=abcdef123456",
        "SECRET_KEY=abcdef123456",
        "Authorization: Bearer abcdef123456",
        "sk_live_" + "a1" * 12,
        "eyJ" + "a1" * 12 + "." + "b2" * 12,
        "-----BEGIN RSA PRIVATE KEY-----\nabc\n-----END RSA PRIVATE KEY-----",
    ],
)
def test_credentials_are_removed(secret: str) -> None:
    """Known credential formats do not reach a model."""
    result: str = clean(f"before {secret} after")

    assert "[REDACTED]" in result and result.startswith("before ") and result.endswith(" after")
    assert not any(value in result for value in ("a1a1", "b2b2", "hunter2", "abc"))


@pytest.mark.parametrize("login", ["me:pw123", ":pw123"])
def test_url_password_is_removed(login: str) -> None:
    """The login in a connection string is removed."""
    assert clean(f"redis://{login}@host/db") == "redis://[REDACTED]@host/db"


@pytest.mark.parametrize("part", ["a-", "eyJa-", "secret", "token-", "://a:", "-----BEGIN A "])
def test_cleanup_time_is_limited(part: str) -> None:
    """Hostile text cannot keep the sweep busy."""
    start: float = perf_counter()
    clean(part * (100_000 // len(part)))

    assert perf_counter() - start < 1


@pytest.mark.parametrize(
    "content", [None, 5, [None], ["text"], [{"type": "text"}], [{"type": "text", "text": 5}]]
)
def test_malformed_message_is_skipped(tmp_path: Path, content: object) -> None:
    """One bad record does not hide the next message."""
    path: Path = tmp_path / "s.jsonl"
    append(path, {"type": "user", "message": {"content": content}}, {"type": "user"}, claude_record("real"))

    assert read(path).text == "USER: real"


def test_malformed_codex_header_is_skipped(tmp_path: Path) -> None:
    """A header without a payload is not a session."""
    path: Path = tmp_path / "s.jsonl"
    append(path, {"type": "session_meta", "payload": None})

    assert open_session(path=path, agent=Agent.CODEX) is None


def test_invalid_unicode_is_replaced() -> None:
    """The result can always be sent to a process."""
    assert clean("a\ud800b") == "a?b"


def test_injected_block_does_not_hide_user_text(tmp_path: Path) -> None:
    """Each block is checked separately."""
    path: Path = tmp_path / "s.jsonl"
    texts: list[str] = ["<system-reminder>x</system-reminder>", "real"]
    append(path, {"type": "user", "message": {"content": [{"type": "text", "text": text} for text in texts]}})

    assert read(path).text == "USER: real"


def test_long_message_is_marked() -> None:
    """A cut message shows that text is missing."""
    assert clean("a" * (MESSAGE_LIMIT + 1)) == f"{'a' * MESSAGE_LIMIT} [cut]"


def test_linked_sessions_of_another_home_are_skipped(
    claude_session: Path, claude: Account, tmp_path: Path
) -> None:
    """A link cannot copy notes from one account to another."""
    other: Path = tmp_path / ".claude-b"
    other.mkdir()
    (other / "projects").symlink_to(claude.home / "projects")

    assert [path for _, path in find_sessions(home=claude.home, agent=Agent.CLAUDE)] == [claude_session]
    assert find_sessions(home=other, agent=Agent.CLAUDE) == []
