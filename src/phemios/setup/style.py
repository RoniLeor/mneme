"""Color text and pixels on terminals that support it."""

import os

from prompt_toolkit.output import ColorDepth

from phemios.selection import Account, Agent

type Color = tuple[int, int, int]

ICONS: dict[Agent, str] = {Agent.CLAUDE: "✻", Agent.CODEX: ">_", Agent.ANTIGRAVITY: "▲"}
COLORS: dict[Agent, Color] = {
    Agent.CLAUDE: (217, 119, 87),
    Agent.CODEX: (111, 140, 255),
    Agent.ANTIGRAVITY: (90, 200, 125),
}
GREEN: Color = (90, 200, 125)
GOLD: Color = (224, 145, 47)
GRAY: Color = (138, 138, 138)
# The brightness levels of the color cube in the 256-color table.
LEVELS: tuple[int, ...] = (0, 95, 135, 175, 215, 255)


def is_plain() -> bool:
    """Return whether the terminal must not show colors."""
    return "NO_COLOR" in os.environ or os.environ.get("TERM", "dumb") == "dumb"


def has_full_color() -> bool:
    """Return whether the terminal shows every color, and not only 256."""
    return os.environ.get("COLORTERM") in ("truecolor", "24bit")


def color_depth() -> ColorDepth:
    """Return the colors for the full screen. Its library does not look for full color."""
    if is_plain():
        return ColorDepth.DEPTH_1_BIT
    return ColorDepth.DEPTH_24_BIT if has_full_color() else ColorDepth.DEPTH_8_BIT


def color_code(color: Color) -> str:
    """Return the terminal code of a color, without the part that selects text or background."""
    return "2;{};{};{}".format(*color) if has_full_color() else f"5;{nearest(color)}"


def nearest(color: Color) -> int:
    """Return the closest color of the 256-color table. Only neutral colors use its grays."""
    if max(color) - min(color) < 12:
        return 232 + min(max(round((sum(color) / 3 - 8) / 10), 0), 23)
    red, green, blue = (min(range(6), key=lambda step: abs(LEVELS[step] - part)) for part in color)
    return 16 + 36 * red + 6 * green + blue


def blend(start: Color, end: Color, part: float) -> Color:
    """Return the color between two colors. Zero is the start, and one is the end."""
    red, green, blue = (round(a + (b - a) * part) for a, b in zip(start, end, strict=True))
    return red, green, blue


def paint(text: str, color: Color) -> str:
    """Return the text in a color, or unchanged on a plain terminal."""
    return text if is_plain() else f"\033[38;{color_code(color)}m{text}\033[0m"


def label(account: Account) -> str:
    """Return the account title after the icon of its agent."""
    return f"{paint(ICONS[account.agent], COLORS[account.agent])} {account.title}"
