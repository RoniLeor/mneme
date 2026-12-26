"""Color text on terminals that support it."""

import os

from mneme.selection import Agent, Source

COLORS: dict[Agent, int] = {Agent.CLAUDE: 208, Agent.CODEX: 44}
GREEN: int = 78
YELLOW: int = 221
GRAY: int = 245


def is_plain() -> bool:
    """Return whether the terminal must not show colors."""
    return "NO_COLOR" in os.environ or os.environ.get("TERM", "dumb") == "dumb"


def paint(text: str, color: int) -> str:
    """Return the text in a color, or unchanged on a plain terminal."""
    return text if is_plain() else f"\033[38;5;{color}m{text}\033[0m"


def heading(text: str) -> str:
    """Return a bold title with space around it."""
    return f"\n  {text}\n" if is_plain() else f"\n  \033[1m{text}\033[0m\n"


def label(source: Source) -> str:
    """Return the source title with a pixel in the color of its agent."""
    return f"{paint('■', COLORS[source.agent])} {source.title}"
