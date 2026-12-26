"""Interpret Codex transcript records."""

from typing import Any


def working_folder(record: dict[str, Any]) -> str | None:
    """Return the folder from the session header."""
    return record["payload"].get("cwd") if record.get("type") == "session_meta" else None


def is_automated(record: dict[str, Any]) -> bool:
    """Return whether the header describes a subagent or a scripted run."""
    header: dict[str, Any] = record["payload"]
    return header.get("thread_source") == "subagent" or header.get("source") == "exec"


def message(record: dict[str, Any]) -> tuple[str, list[str]] | None:
    """Return the role and text blocks of a conversation message."""
    if record.get("type") != "response_item":
        return None

    item: dict[str, Any] = record["payload"]
    role: str = item.get("role", "")
    if item.get("type") != "message" or role not in ("user", "assistant"):
        return None
    return role, [block["text"] for block in item["content"] if "text" in block]
