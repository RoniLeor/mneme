"""Color text on terminals that support it."""

import os

from phemios.selection import Agent, Source

ICONS: dict[Agent, str] = {Agent.CLAUDE: "✻", Agent.CODEX: ">_", Agent.ANTIGRAVITY: "▲"}
COLORS: dict[Agent, int] = {Agent.CLAUDE: 173, Agent.CODEX: 69, Agent.ANTIGRAVITY: 78}
GREEN: int = 78
YELLOW: int = 221
GRAY: int = 245


def is_plain() -> bool:
    """Return whether the terminal must not show colors."""
    return "NO_COLOR" in os.environ or os.environ.get("TERM", "dumb") == "dumb"


def paint(text: str, color: int) -> str:
    """Return the text in a color, or unchanged on a plain terminal."""
    return text if is_plain() else f"\033[38;5;{color}m{text}\033[0m"


def label(source: Source) -> str:
    """Return the source title after the icon of its agent."""
    return f"{paint(ICONS[source.agent], COLORS[source.agent])} {source.title}"
