"""Ask questions with arrow-key menus. Ctrl-C raises KeyboardInterrupt."""

import os
from collections.abc import Sequence
from enum import Enum, auto
from typing import Any

import questionary
from questionary import Choice, Style

from phemios.selection import Source

# Some terminals do not report the cursor position, and the library then prints a warning.
os.environ.setdefault("PROMPT_TOOLKIT_NO_CPR", "1")

STYLE: Style = Style(
    [
        ("qmark", "fg:default"),
        ("question", "bold"),
        ("answer", "fg:ansibrightcyan nobold"),
        ("pointer", "fg:ansibrightcyan bold"),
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
MENU: dict[str, Any] = {"pointer": "›", "style": STYLE, "erase_when_done": True}


class Action(Enum):
    """Menu entries that are not an answer."""

    SAVE = auto()
    BACK = auto()
    CANCEL = auto()


def pick_many(message: str, choices: Sequence[Choice], above: str = "") -> list[Source]:
    """Return the checked sources. At least one is required."""
    return questionary.checkbox(
        message,
        choices=choices,
        instruction="(space selects, enter continues)",
        validate=lambda items: bool(items) or "Select at least one agent.",
        qmark=f"{above} ",
        **MENU,
    ).unsafe_ask()


def pick_one[T](message: str, choices: Sequence[Choice], default: T, above: str = "") -> T | Action:
    """Return the selected value."""
    return questionary.select(
        message,
        choices=choices,
        default=next(choice for choice in choices if choice.value == default),
        instruction="(arrows move, enter selects)",
        qmark=f"{above} ",
        **MENU,
    ).unsafe_ask()
