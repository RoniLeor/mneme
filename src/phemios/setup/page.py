"""Describe what a page of the full screen can show and answer."""

from dataclasses import dataclass
from enum import StrEnum
from math import ceil
from typing import Protocol

from prompt_toolkit.data_structures import Size

type Line = list[tuple[str, str]]


class Key(StrEnum):
    """The keys that a page can use."""

    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"
    ENTER = "enter"
    ESCAPE = "escape"


@dataclass(frozen=True)
class Done[T]:
    """The answer that closes the screen."""

    value: T


@dataclass(frozen=True)
class Drawing:
    """The text of a page. The body can scroll, and the footer is always visible."""

    body: list[Line]
    footer: list[Line]
    focus: int = 0


def count_rows(lines: list[Line], columns: int) -> int:
    """Return the height of lines in a terminal. A long line needs several rows."""
    lengths: list[int] = [sum(len(text) for _, text in line) for line in lines]
    return sum(max(ceil(length / columns), 1) for length in lengths)


class Page[T](Protocol):
    """One page of the screen."""

    def draw(self, size: Size, seconds: float) -> Drawing:
        """Return the text for the size of the terminal."""
        ...

    def press(self, key: Key) -> "Page[T] | Done[T]":
        """Handle a key. Return the next page, or the answer."""
        ...
