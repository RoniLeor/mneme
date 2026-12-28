"""Data models and text cleanup shared by all transcript formats."""

import re
from dataclasses import dataclass
from pathlib import Path

from phemios.selection import Agent

MESSAGE_LIMIT: int = 2_000
INJECTED: tuple[str, ...] = (
    "<agent-message",
    "<bash-",
    "<command-",
    "<environment_context",
    "<local-command",
    "<system-reminder",
    "<task-notification",
    "<turn_aborted",
    "<user_instructions",
    "# AGENTS.md instructions",
    "Another Claude session sent a message",
)
SECRET: re.Pattern[str] = re.compile(
    r"-----BEGIN [A-Z ]{0,30}PRIVATE KEY-----.*?(?:-----END [A-Z ]{0,30}PRIVATE KEY-----|\Z)"
    r"|\b(?:[sr]k[-_][\w-]{16,}|gh[opsur]_\w{20,}|github_pat_\w{20,}|glpat-[\w-]{16,}|AKIA[0-9A-Z]{16}"
    r"|xox[abprs]-[\w-]{10,}|AIza[\w-]{30,}|eyJ[\w.-]{20,}|Bearer\s{1,3}[\w.~+/=-]{8,})"
    r"|(?<=://)[^\s/:@]{0,64}:[^\s/@]{1,256}(?=@)"
    r"|(?:password|passwd|secret|token|api[_-]?key)[\w-]{0,32}[\"']?\s{0,3}[=:]\s{0,3}[\"']?[^\s\"',]{6,}",
    re.DOTALL | re.IGNORECASE,
)


@dataclass(frozen=True)
class Session:
    """One interactive session on disk."""

    path: Path
    agent: Agent
    cwd: Path

    @property
    def id(self) -> str:
        """Return the unique name of the session. Antigravity has it in the folder, not in the file name."""
        return self.path.parents[2].name if self.agent is Agent.ANTIGRAVITY else self.path.stem


@dataclass(frozen=True)
class Batch:
    """New conversation text and the file offset after it."""

    text: str
    end: int


def clean(text: str) -> str:
    """Remove injected context and credentials, then limit the length."""
    if text.lstrip().startswith(INJECTED):
        return ""

    valid: str = text.encode(errors="replace").decode()
    safe: str = SECRET.sub("[REDACTED]", valid).strip()
    return safe if len(safe) <= MESSAGE_LIMIT else f"{safe[:MESSAGE_LIMIT]} [cut]"
