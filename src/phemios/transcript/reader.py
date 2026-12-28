"""Find sessions and read their new text."""

import json
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

from phemios.selection import Agent

from . import antigravity, claude, codex
from .message import Batch, Session, clean

FORMATS: dict[Agent, ModuleType] = {
    Agent.CLAUDE: claude,
    Agent.CODEX: codex,
    Agent.ANTIGRAVITY: antigravity,
}
PATTERNS: dict[Agent, str] = {Agent.CLAUDE: "projects/*/*.jsonl", Agent.CODEX: "sessions/**/*.jsonl"}

MALFORMED: tuple[type[Exception], ...] = (AttributeError, KeyError, TypeError)


def find_sessions(home: Path, agent: Agent) -> list[tuple[float, Path]]:
    """Return the change time and path of each main session file, oldest first. Skip links to other homes."""
    found: list[tuple[float, Path]] = []
    for path in home.glob(PATTERNS[agent]):
        try:
            if path.resolve().is_relative_to(home.resolve()):
                found.append((path.stat().st_mtime, path))
        except FileNotFoundError:
            continue
    return sorted(found)


def open_session(path: Path, agent: Agent) -> Session | None:
    """Return the session, or None when it is automated or has no folder."""
    for record, _ in _records(path=path, offset=0):
        try:
            cwd: str | None = FORMATS[agent].working_folder(record)
            if cwd:
                automated: bool = FORMATS[agent].is_automated(record)
                return None if automated else Session(path=path, agent=agent, cwd=Path(cwd))
        except MALFORMED:
            continue
    return None


def read_batch(session: Session, offset: int, limit: int) -> Batch:
    """Read messages after the offset until the text reaches the limit."""
    parts: list[str] = []
    size: int = 0
    end: int = offset

    for record, position in _records(path=session.path, offset=offset):
        text: str = _message_text(record=record, agent=session.agent)
        if text:
            if size + len(text) > limit and parts:
                break
            parts.append(text)
            size += len(text)
        end = position

    return Batch(text="\n\n".join(parts), end=end)


def _message_text(record: dict[str, Any], agent: Agent) -> str:
    """Return the labelled clean text, or empty text when the record is not a message."""
    try:
        found: tuple[str, list[str]] | None = FORMATS[agent].message(record)
        if found is None:
            return ""
        role, blocks = found
        text: str = "\n".join(filter(None, map(clean, blocks)))
    except MALFORMED:
        return ""
    return f"{role.upper()}: {text}" if text else ""


def _records(path: Path, offset: int) -> Iterator[tuple[dict[str, Any], int]]:
    """Yield each complete record and the offset after it."""
    with path.open("rb") as stream:
        stream.seek(offset)
        for line in stream:
            if not line.endswith(b"\n"):
                return
            offset += len(line)
            try:
                record: Any = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict):
                yield record, offset
