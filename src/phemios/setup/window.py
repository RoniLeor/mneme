"""Build a part of the full screen from lines of text."""

from collections.abc import Callable

from prompt_toolkit.application import get_app
from prompt_toolkit.data_structures import Point
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.layout import FormattedTextControl, Window

from .page import Line, count_rows


def build_window(
    lines: Callable[[], list[Line]], focus: Callable[[], int] = lambda: 0, fixed: bool = False
) -> Window:
    """Return a part of the screen. A fixed part keeps its height, and the other part scrolls."""

    def text() -> FormattedText:
        return FormattedText([part for line in lines() for part in (*line, ("", "\n"))][:-1])

    control: FormattedTextControl = FormattedTextControl(
        text, get_cursor_position=lambda: Point(x=0, y=focus()), show_cursor=False
    )
    return Window(
        control,
        wrap_lines=True,
        dont_extend_height=True,
        height=(lambda: count_rows(lines(), columns=get_app().output.get_size().columns)) if fixed else None,
    )
