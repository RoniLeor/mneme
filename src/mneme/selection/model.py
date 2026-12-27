"""Select the cheapest model of an agent."""

import re
from pathlib import Path

from .source import Agent

LUNA: re.Pattern[str] = re.compile(r'"gpt-(\d+(?:\.\d+)*)-luna"')
DEFAULT_LUNA: str = "6"
# A company can map the name "haiku" to a model that the account refuses.
FALLBACK_HAIKU: str = "claude-haiku-5-5"


def select_model(agent: Agent, home: Path) -> str:
    """Return Haiku, Gemini Helium, or the newest Luna that this Codex account lists."""
    if agent is Agent.CLAUDE:
        return "haiku"
    if agent is Agent.ANTIGRAVITY:
        return "gemini-helium-low"

    cache: Path = home / "models_cache.json"
    versions: list[str] = LUNA.findall(cache.read_text()) if cache.exists() else []
    newest: str = max(versions, key=_version, default=DEFAULT_LUNA)
    return f"gpt-{newest}-luna"


def _version(text: str) -> tuple[int, ...]:
    """Return a version that sorts by number."""
    return tuple(int(part) for part in text.split("."))
