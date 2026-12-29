"""Draw the parts that the pages share: titles, buttons, memory boxes, and key names."""

from phemios.selection import Account

from .page import Line
from .style import COLORS, ICONS, Color, blend, is_plain

GOLD: Color = (255, 190, 90)
WHITE: Color = (235, 240, 248)
SOFT: Color = (150, 170, 205)
GRAY: Color = (125, 136, 155)
DIM: Color = (88, 102, 132)
DARK: Color = (13, 17, 23)
ROW: str = "bg:#1a2744"
SPARKS: str = "·✢✳✶✻✽✻✶✳✢"
CARD_WIDTH: int = 25
# The characters around the text of an option.
PILL_SPACE: int = 3
CARDS_IN_ROW: int = 3


def color(value: Color, extra: str = "") -> str:
    """Return the style of a text color, together with other styles."""
    return "fg:#{:02x}{:02x}{:02x} ".format(*value) + extra


def draw_title(text: str, seconds: float) -> Line:
    """Return a title with a turning star and a light that moves over the letters."""
    spark: str = SPARKS[int(seconds * 5) % len(SPARKS)] if not is_plain() else "☾"
    place: float = seconds * 14 % (len(text) + 24) - 6
    letters: Line = [
        (color(blend(GOLD, WHITE, min(abs(number - place) / 4, 1)), "bold"), letter)
        for number, letter in enumerate(text)
    ]
    return [("", "  "), (color(GOLD), f"{spark} "), *letters]


def draw_pill(text: str, chosen: bool, active: bool) -> Line:
    """Return one option. A plain terminal shows the chosen one in brackets."""
    if chosen and is_plain():
        return [("bold", f"[{text}]"), ("", " ")]
    if chosen:
        red, green, blue = GOLD if active else SOFT
        return [(color(DARK, f"bold bg:#{red:02x}{green:02x}{blue:02x}"), f" {text} "), ("", " ")]
    return [(color(GRAY if active else DIM), f" {text}  ")]


def draw_icon(account: Account, width: int = 3) -> tuple[str, str]:
    """Return the icon of an agent in its color."""
    return color(COLORS[account.agent]), f"{ICONS[account.agent]:<{width}}"


def highlight(line: Line, width: int) -> Line:
    """Give a line the background of the current row."""
    space: int = max(width - sum(len(text) for _, text in line), 0)
    return [(f"{ROW} {style}", text) for style, text in [*line, ("", " " * space)]]


def draw_cards(memories: dict[str, list[Account]], current: str, height: int) -> list[Line]:
    """Return one box for each memory, with the agents that use it."""
    cards: list[list[Line]] = [
        _draw_card(title, accounts=accounts, active=title == current, height=height)
        for title, accounts in memories.items()
    ]
    return [
        [
            ("", " "),
            *(part for card in cards[start : start + CARDS_IN_ROW] for part in (*card[row], ("", " "))),
        ]
        for start in range(0, len(cards), CARDS_IN_ROW)
        for row in range(height + 2)
    ]


def _draw_card(title: str, accounts: list[Account], active: bool, height: int) -> list[Line]:
    """Return the lines of one box."""
    edge: str = color(GOLD if active else SOFT if accounts else DIM)
    inside: int = CARD_WIDTH - 4
    name: str = "Own, not shared" if title == "Own" else title
    if len(name) > inside - 3:
        name = f"{name[: inside - 4]}…"
    head: str = f"╭ ☾ {name} "
    body: list[Line] = [
        [draw_icon(account), (color(WHITE), f"{account.title[: inside - 3]:<{inside - 3}}")]
        for account in accounts
    ] or [[(color(DIM), f"{'empty':<{inside}}")]]
    body += [[("", " " * inside)]] * (height - len(body))
    return [
        [(edge, f"{head}{'─' * (CARD_WIDTH - 1 - len(head))}╮")],
        *([(edge, "│ "), *line, (edge, " │")] for line in body),
        [(edge, f"╰{'─' * (CARD_WIDTH - 2)}╯")],
    ]


def draw_keys(keys: dict[str, str]) -> Line:
    """Return the names of the keys and what they do."""
    return [
        part for key, use in keys.items() for part in ((color(GOLD), f"  {key} "), (color(GRAY), f"{use} "))
    ]
