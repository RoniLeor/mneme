"""Let a person give each agent a memory on one page."""

from collections.abc import Callable
from dataclasses import dataclass

from prompt_toolkit.data_structures import Size

from phemios.selection import Account

from .board import Board, group_title
from .dialog import Dialog
from .page import Done, Drawing, Key, Line, Page
from .row import draw_row
from .sky import WIDTH
from .view import GOLD, GRAY, color, draw_cards, draw_keys, draw_title

type Selection = tuple[Account, ...] | None

KEYS: dict[str, str] = {"↑↓": "agent", "←→": "memory", "enter": "continue", "ctrl-c": "cancel"}


@dataclass
class Chooser:
    """The page with one row for each agent. The remarks are "new" or a login problem."""

    board: Board
    remarks: list[str]
    review: Callable[[tuple[Account, ...]], str]
    problem: str = ""

    def draw(self, size: Size, seconds: float) -> Drawing:
        """Return the rows and, with enough space, the memory boxes."""
        board: Board = self.board
        width: int = min(size.columns, WIDTH)
        title: Line = draw_title("Choose a memory for each agent", seconds=seconds)
        body: list[Line] = [
            [],
            title,
            [],
            *(
                draw_row(board, row=row, remark=remark, width=width)
                for row, remark in enumerate(self.remarks)
            ),
        ]
        remark: str = self.remarks[board.row]
        note: Line = [(color(GRAY), f"  {board.effect()}"), (color(GOLD), f"  ! {remark}" if remark else "")]
        if self.problem:
            note = [(color(GOLD), f"  {self.problem}")]
        footer: list[Line] = [[], note, [], draw_keys(KEYS)]
        cards: list[Line] = draw_cards(
            board.memories(),
            current=group_title(board.groups[board.row], account=board.accounts[board.row]),
            height=len(board.accounts),
        )
        if width == WIDTH and size.rows > len(body) + len(cards) + len(footer):
            body += [[], *cards]
        return Drawing(body=body, footer=footer, focus=3 + board.row)

    def press(self, key: Key) -> "Page[Selection] | Done[Selection]":
        """Change the board, or open the review."""
        self.problem = ""
        match key:
            case Key.UP:
                self.board.move_row(-1)
            case Key.DOWN:
                self.board.move_row(1)
            case Key.LEFT:
                self.board.move_option(-1)
            case Key.RIGHT:
                self.board.move_option(1)
            case Key.ENTER:
                return self._continue()
        return self

    def _continue(self) -> "Page[Selection]":
        """Return the review, or stay here with the reason."""
        selected: tuple[Account, ...] = self.board.selected()
        if not selected:
            self.problem = "Give at least one agent a memory."
            return self
        try:
            text: str = self.review(selected)
        except ValueError as error:
            self.problem = f"{error}."
            return self
        buttons: dict[str, Page[Selection] | Done[Selection]] = {
            "Save": Done(selected),
            "← Back": self,
            "Cancel": Done(None),
        }
        return Dialog(title="Save this setup?", text=text, buttons=buttons, back=self)
