"""Show a text and a list of buttons."""

from dataclasses import dataclass

from prompt_toolkit.data_structures import Size
from prompt_toolkit.formatted_text import ANSI, split_lines, to_formatted_text

from .page import Done, Drawing, Key, Line, Page, count_rows
from .sky import WIDTH
from .view import GOLD, GRAY, WHITE, color, draw_keys, draw_title, highlight


@dataclass
class Dialog[T]:
    """A question. Each button opens a page or gives the answer, and Esc goes back."""

    title: str
    text: str
    buttons: dict[str, Page[T] | Done[T]]
    back: Page[T] | None = None
    row: int = 0

    def draw(self, size: Size, seconds: float) -> Drawing:
        """Return the text, with the buttons always visible below it."""
        text: list[Line] = [
            [(part[0], part[1]) for part in line]
            for line in split_lines(to_formatted_text(ANSI(self.text.removesuffix("\n"))))
        ]
        buttons: list[Line] = [
            highlight([(color(GOLD), " ▌ "), (color(WHITE, "bold"), name)], width=min(size.columns, WIDTH))
            if row == self.row
            else [(color(GRAY), f"   {name}")]
            for row, name in enumerate(self.buttons)
        ]
        keys: dict[str, str] = {"↑↓": "move", "enter": "select"} | ({"esc": "back"} if self.back else {})
        body: list[Line] = [[], draw_title(self.title, seconds=seconds), [], *text]
        footer: list[Line] = [*buttons, [], draw_keys({**keys, "ctrl-c": "cancel"})]
        if count_rows(body + footer, columns=size.columns) > size.rows:
            footer[-2] = [(color(GOLD), "  Make the window larger to see all the text.")]
        return Drawing(body=body, footer=footer)

    def press(self, key: Key) -> Page[T] | Done[T]:
        """Move between the buttons, or use one."""
        match key:
            case Key.UP | Key.LEFT:
                self.row = max(self.row - 1, 0)
            case Key.DOWN | Key.RIGHT:
                self.row = min(self.row + 1, len(self.buttons) - 1)
            case Key.ENTER:
                return list(self.buttons.values())[self.row]
            case Key.ESCAPE:
                return self.back or self
        return self
