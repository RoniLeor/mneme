"""Interpret Claude Code transcript records."""

from typing import Any


def working_folder(record: dict[str, Any]) -> str | None:
    """Return the folder when the record has one."""
    return record.get("cwd")


def is_automated(record: dict[str, Any]) -> bool:
    """Return whether a program, not a person, started the session."""
    return record.get("entrypoint") == "sdk-cli"


def message(record: dict[str, Any]) -> tuple[str, list[str]] | None:
    """Return the role and text blocks of a conversation message."""
    role: str = record.get("type", "")
    if (
        role not in ("user", "assistant")
        or record.get("isMeta")
        or record.get("isSidechain")
        or record.get("isCompactSummary")
    ):
        return None

    content: str | list[dict[str, Any]] = record["message"]["content"]
    if isinstance(content, str):
        return role, [content]
    return role, [block["text"] for block in content if block.get("type") == "text"]
