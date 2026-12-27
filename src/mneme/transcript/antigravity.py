"""Interpret Antigravity transcript records."""

import re
from typing import Any

REQUEST: re.Pattern[str] = re.compile(r"<USER_REQUEST>(.*?)</USER_REQUEST>", re.DOTALL)


def message(record: dict[str, Any]) -> tuple[str, list[str]] | None:
    """Return the role and text blocks of a conversation message."""
    match record["source"], record["type"]:
        case "USER_EXPLICIT", "USER_INPUT":
            return "user", REQUEST.findall(record["content"])
        case "MODEL", "PLANNER_RESPONSE":
            return "assistant", [record.get("content", "")]
        case _:
            return None
