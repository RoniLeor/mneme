"""Ask questions with arrow-key menus. Ctrl-C raises KeyboardInterrupt."""

import os
from collections.abc import Sequence
from enum import Enum, auto
from typing import Any

import questionary
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.layout import FormattedTextControl, HSplit, Layout, Window
from questionary import Choice, Question, Style

from phemios.selection import Account

# Some terminals do not report the cursor position, and the library then prints a warning.
os.environ.setdefault("PROMPT_TOOLKIT_NO_CPR", "1")

STYLE: Style = Style(
    [
        ("qmark", "fg:default"),
        ("question", "bold"),
        ("answer", "fg:#e0912f nobold"),
        ("pointer", "fg:#e0912f bold"),
        ("highlighted", "bold"),
        ("selected", "noreverse"),
        ("instruction", "fg:ansibrightblack"),
        ("detail", "fg:ansibrightblack nobold"),
        ("warning", "fg:ansiyellow nobold"),
        ("claude", "fg:#d97757"),
        ("codex", "fg:#6f8cff"),
        ("antigravity", "fg:#5fd787"),
    ]
)
# An answered question disappears. The next one shows the answers above it.
MENU: dict[str, Any] = {"pointer": "›", "qmark": " ", "style": STYLE, "erase_when_done": True}


class Action(Enum):
    """Menu entries that are not an answer."""

    SAVE = auto()
    BACK = auto()
    CANCEL = auto()


def pick_many(message: str, choices: Sequence[Choice], above: str = "") -> list[Account]:
    """Return the checked accounts. At least one is required."""
    question: Question = questionary.checkbox(
        message,
        choices=choices,
        instruction="(space selects, enter continues)",
        validate=lambda items: bool(items) or "Select at least one agent.",
        **MENU,
    )
    return _ask(question, above=above)


def pick_one[T](message: str, choices: Sequence[Choice], default: T, above: str = "") -> T | Action:
    """Return the selected value."""
    question: Question = questionary.select(
        message,
        choices=choices,
        default=next(choice for choice in choices if choice.value == default),
        instruction="(arrows move, enter selects)",
        **MENU,
    )
    return _ask(question, above=above)


def _ask(question: Question, above: str) -> Any:
    """Show the colored text above the menu, and return the answer."""
    menu: Layout = question.application.layout
    if above:
        text: Window = Window(FormattedTextControl(ANSI(above.removesuffix("\n"))), wrap_lines=True)
        question.application.layout = Layout(
            HSplit([text, menu.container]), focused_element=menu.current_window
        )
    return question.unsafe_ask()
