"""Shared sources and transcript builders."""

import json
from pathlib import Path
from typing import Any

import pytest

from mneme.selection import Agent, Source


@pytest.fixture
def claude(tmp_path: Path) -> Source:
    """Create a Claude home without sessions."""
    (tmp_path / ".claude/projects/app").mkdir(parents=True)
    return Source(agent=Agent.CLAUDE, home=tmp_path.resolve() / ".claude", group="claude")


@pytest.fixture
def codex(tmp_path: Path) -> Source:
    """Create a Codex home without sessions."""
    (tmp_path / ".codex/sessions/2026").mkdir(parents=True)
    return Source(agent=Agent.CODEX, home=tmp_path.resolve() / ".codex", group="codex")


@pytest.fixture
def claude_session(claude: Source, tmp_path: Path) -> Path:
    """Create a Claude session with one long user message."""
    path: Path = claude.home / "projects/app/one.jsonl"
    append(path, claude_record("a" * 1_600, cwd=str(tmp_path)))
    return path


@pytest.fixture
def codex_session(codex: Source, tmp_path: Path) -> Path:
    """Create a Codex session with four long user messages."""
    path: Path = codex.home / "sessions/2026/two.jsonl"
    text: list[dict[str, str]] = [{"text": "d" * 1_900}]
    message: dict[str, object] = {"type": "message", "role": "user", "content": text}
    append(path, {"type": "session_meta", "payload": {"cwd": str(tmp_path), "source": "cli"}})
    append(path, *[{"type": "response_item", "payload": message}] * 4)
    return path


def append(path: Path, *records: dict[str, Any]) -> None:
    """Add complete records to a transcript."""
    with path.open("a") as stream:
        stream.writelines(f"{json.dumps(record)}\n" for record in records)


def claude_record(text: str, **fields: Any) -> dict[str, Any]:
    """Build a Claude user record."""
    return {"type": "user", "entrypoint": "cli", "message": {"content": text}, **fields}
