"""Ask questions with arrow-key menus. Ctrl-C raises KeyboardInterrupt."""

import os
from collections.abc import Sequence

import questionary
from questionary import Choice, Style

from mneme.selection import Source

# Some terminals do not report the cursor position, and the library then prints a warning.
os.environ.setdefault("PROMPT_TOOLKIT_NO_CPR", "1")

STYLE: Style = Style(
    [
        ("qmark", "fg:ansibrightcyan"),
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


def pick_many(message: str, choices: Sequence[Choice]) -> list[Source]:
    """Return the checked sources. At least one is required."""
    return questionary.checkbox(
        message,
        choices=choices,
        instruction="(space selects, enter continues)",
        validate=lambda items: bool(items) or "Select at least one agent.",
        qmark=" ",
        pointer="›",
        style=STYLE,
    ).unsafe_ask()


def pick_one(message: str, choices: Sequence[Choice], default: str) -> str:
    """Return the selected value."""
    return questionary.select(
        message,
        choices=choices,
        default=default,
        instruction="(arrows move, enter selects)",
        qmark=" ",
        pointer="›",
        style=STYLE,
    ).unsafe_ask()


def confirm(message: str) -> bool:
    """Return whether the person agrees. Enter agrees."""
    return questionary.confirm(message, default=True, qmark=" ", style=STYLE).unsafe_ask()
