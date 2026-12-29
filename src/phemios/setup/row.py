"""Draw one agent with its folder and its options."""

from phemios.selection import Account

from .board import OFF, Board, option_title
from .page import Line
from .view import GOLD, GRAY, PILL_SPACE, WHITE, color, draw_icon, draw_pill, highlight
from .wizard import short_path

SHORTEST_DETAIL: int = 8


def draw_row(board: Board, row: int, remark: str, width: int) -> Line:
    """Return one line. A narrow terminal shows only the chosen option, and no folder."""
    account: Account = board.accounts[row]
    active: bool = row == board.row
    options: Line = [
        part
        for group in board.options(row)
        for part in draw_pill(
            option_title(group, account=account), chosen=group == board.groups[row], active=active
        )
    ]
    name: int = max(len(other.title) for other in board.accounts) + 3
    widths: list[int] = [_options_width(board, row=other) for other in range(len(board.accounts))]
    options.append(("", " " * (max(widths) - widths[row])))
    space: int = width - 6 - name - max(widths)
    if space < 0:
        options = [(color(GOLD), f"‹ {option_title(board.groups[row], account=account)} ›")]
    # A part of a remark could say the opposite, so a sign replaces a remark that does not fit.
    fits: bool = not remark or len(remark) <= space - 2
    title: str = account.title if fits else f"{account.title} !"
    line: Line = [
        (color(GOLD), " ▌ " if active else "   "),
        draw_icon(account),
        (color(WHITE if board.groups[row] != OFF else GRAY, "bold" if active else ""), f"{title:<{name}}"),
        (color(GOLD), f"{remark:<{space}}")
        if remark and fits
        else (color(GRAY), _draw_path(short_path(account.home), space=space)),
        *options,
    ]
    return highlight(line, width=width) if active else line


def _options_width(board: Board, row: int) -> int:
    """Return the width of all options of an agent."""
    account: Account = board.accounts[row]
    return sum(len(option_title(group, account=account)) + PILL_SPACE for group in board.options(row))


def _draw_path(path: str, space: int) -> str:
    """Return the path in the free space. The end of a long one shows which account it is."""
    if space < SHORTEST_DETAIL:
        return " " * space
    text: str = path if len(path) <= space - 2 else f"…{path[3 - space :]}"
    return f"{text:<{space}}"
