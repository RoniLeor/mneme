"""Shared accounts and transcript builders."""

import json
from pathlib import Path
from typing import Any

import pytest

from phemios.selection import Account, Agent
from phemios.transcript import Session


@pytest.fixture
def claude(tmp_path: Path) -> Account:
    """Create a Claude home without sessions."""
    (tmp_path / ".claude/projects/app").mkdir(parents=True)
    return Account(agent=Agent.CLAUDE, home=tmp_path.resolve() / ".claude", group="claude")


@pytest.fixture
def codex(tmp_path: Path) -> Account:
    """Create a Codex home without sessions."""
    (tmp_path / ".codex/sessions/2026").mkdir(parents=True)
    return Account(agent=Agent.CODEX, home=tmp_path.resolve() / ".codex", group="codex")


@pytest.fixture
def claude_session(claude: Account, tmp_path: Path) -> Path:
    """Create a Claude session with one long user message."""
    path: Path = claude.home / "projects/app/one.jsonl"
    append(path, claude_record("a" * 1_600, cwd=str(tmp_path)))
    return path


@pytest.fixture
def codex_session(codex: Account, tmp_path: Path) -> Path:
    """Create a Codex session with four long user messages."""
    path: Path = codex.home / "sessions/2026/two.jsonl"
    text: list[dict[str, str]] = [{"text": "d" * 1_900}]
    message: dict[str, object] = {"type": "message", "role": "user", "content": text}
    append(path, {"type": "session_meta", "payload": {"cwd": str(tmp_path), "source": "cli"}})
    append(path, *[{"type": "response_item", "payload": message}] * 4)
    return path


@pytest.fixture
def antigravity(tmp_path: Path) -> Account:
    """Create an Antigravity home without sessions."""
    (tmp_path / ".gemini/antigravity/brain").mkdir(parents=True)
    return Account(agent=Agent.ANTIGRAVITY, home=tmp_path.resolve() / ".gemini", group="antigravity")


@pytest.fixture
def antigravity_session(antigravity: Account, tmp_path: Path) -> Session:
    """Create an Antigravity session with four long user messages."""
    logs: Path = antigravity.home / "antigravity/brain/three/.system_generated/logs"
    logs.mkdir(parents=True)
    append(logs / "transcript_full.jsonl", *[antigravity_record("e" * 1_900)] * 4)
    return Session(path=logs / "transcript_full.jsonl", agent=Agent.ANTIGRAVITY, cwd=tmp_path)


def append(path: Path, *records: dict[str, Any]) -> None:
    """Add complete records to a transcript."""
    with path.open("a") as stream:
        stream.writelines(f"{json.dumps(record)}\n" for record in records)


def claude_record(text: str, **fields: Any) -> dict[str, Any]:
    """Build a Claude user record."""
    return {"type": "user", "entrypoint": "cli", "message": {"content": text}, **fields}


def antigravity_record(text: str) -> dict[str, Any]:
    """Build an Antigravity user record."""
    content: str = (
        f"<USER_REQUEST>\n{text}\n</USER_REQUEST>\n<ADDITIONAL_METADATA>\nx\n</ADDITIONAL_METADATA>"
    )
    return {"source": "USER_EXPLICIT", "type": "USER_INPUT", "content": content}
