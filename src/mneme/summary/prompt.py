"""Build the model input and check the model reply."""

import re
from dataclasses import dataclass

SESSION_LIMIT: int = 700
PROJECT_LIMIT: int = 2_400
REPLY: re.Pattern[str] = re.compile(r"=== SESSION ===\s*\n(.+?)\n\s*=== PROJECT ===\s*\n(.+)", re.DOTALL)


class ReplyError(ValueError):
    """The model reply does not have the required sections."""


@dataclass(frozen=True)
class Notes:
    """The session summary and the project memo."""

    session: str = ""
    project: str = ""


def build_prompt(notes: Notes, text: str) -> str:
    """Combine the current notes with new transcript text."""
    return (
        f"<project_memo>\n{notes.project or 'None'}\n</project_memo>\n"
        f"<session_summary>\n{notes.session or 'None'}\n</session_summary>\n"
        f"<transcript>\n{text}\n</transcript>\n"
        "Return the === SESSION === and === PROJECT === sections."
    )


def parse_reply(reply: str) -> Notes:
    """Return size-limited notes, or raise ReplyError."""
    match: re.Match[str] | None = REPLY.search(reply)
    if match is None or not match[1].strip() or not match[2].strip():
        raise ReplyError("The reply does not have both sections")
    return Notes(
        session=_fit(text=match[1].strip(), limit=SESSION_LIMIT),
        project=_fit(text=match[2].strip(), limit=PROJECT_LIMIT),
    )


def _fit(text: str, limit: int) -> str:
    """Cut long text after its last complete line, or at the limit."""
    if len(text) <= limit:
        return text
    return text[: limit + 1].rpartition("\n")[0] or text[:limit]
