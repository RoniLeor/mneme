"""Build the model input and check the model reply."""

import re
from dataclasses import dataclass
from textwrap import shorten

SESSION_LIMIT: int = 700
PROJECT_LIMIT: int = 2_400
REQUEST_LIMIT: int = 240
MAX_REQUESTS: int = 2
REQUESTS_HEADING: str = r"[=#* ]*(?i:requests?)[=#*: ]*(?:\n|\Z)"
REPLY: re.Pattern[str] = re.compile(
    r"=== SESSION ===\s*\n(.+?)\n\s*=== PROJECT ===\s*\n"
    rf"(?!\s*{REQUESTS_HEADING})(.+?)(?:\n{REQUESTS_HEADING}(.*))?\Z",
    re.DOTALL,
)
REQUEST: re.Pattern[str] = re.compile(r"^[-* ]*(\d+|new): *(?!none\b)(\S.*)$", re.IGNORECASE | re.MULTILINE)


class ReplyError(ValueError):
    """The model reply does not have the required sections."""


@dataclass(frozen=True)
class Notes:
    """The session summary and the project memo."""

    session: str = ""
    project: str = ""


@dataclass(frozen=True)
class Request:
    """A kind of user request and its approach. The number is that of a known request."""

    number: int | None
    text: str


def build_prompt(notes: Notes, known: list[str], text: str) -> str:
    """Combine the current notes and the known requests with new transcript text."""
    requests: str = "\n".join(f"{number}: {item}" for number, item in enumerate(known, start=1))
    return (
        f"<project_memo>\n{notes.project or 'None'}\n</project_memo>\n"
        f"<session_summary>\n{notes.session or 'None'}\n</session_summary>\n"
        f"<known_requests>\n{requests or 'None'}\n</known_requests>\n"
        f"<transcript>\n{text}\n</transcript>\n"
        "Return the === SESSION ===, === PROJECT ===, and === REQUESTS === sections."
    )


def parse_reply(reply: str) -> Notes:
    """Return size-limited notes, or raise ReplyError."""
    match: re.Match[str] | None = REPLY.search(reply)
    if match is None or not match[1].strip() or not match[2].strip():
        raise ReplyError("The reply does not have the session and project sections")
    return Notes(
        session=_fit(text=match[1].strip(), limit=SESSION_LIMIT),
        project=_fit(text=match[2].strip(), limit=PROJECT_LIMIT),
    )


def parse_requests(reply: str) -> list[Request]:
    """Return the valid request lines. A missing section is not an error."""
    match: re.Match[str] | None = REPLY.search(reply)
    lines: list[tuple[str, str]] = REQUEST.findall(match[3] or "") if match else []
    return [
        Request(
            number=int(number) if number.isdigit() else None,
            text=shorten(text, width=REQUEST_LIMIT, placeholder=""),
        )
        for number, text in lines[:MAX_REQUESTS]
    ]


def _fit(text: str, limit: int) -> str:
    """Cut long text after its last complete line, or at the limit."""
    if len(text) <= limit:
        return text
    return text[: limit + 1].rpartition("\n")[0] or text[:limit]
