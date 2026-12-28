"""Play the pixel animation in a color terminal."""

import os
import shutil
from time import sleep
from typing import TextIO

from .particle import HEIGHT, WIDTH, pixels
from .shape import Pixels
from .style import is_plain

FRAMES: int = 96
FRAME_SECONDS: float = 1 / 30


def frame(progress: float) -> str:
    """Draw two pixels in each character cell."""
    canvas: Pixels = pixels(progress)
    return "\n".join(
        "".join(_cell(top=canvas.get((x, y)), bottom=canvas.get((x, y + 1))) for x in range(WIDTH))
        for y in range(0, HEIGHT, 2)
    )


def _cell(top: int | None, bottom: int | None) -> str:
    """Return one character with an upper and a lower color."""
    if top is None and bottom is None:
        return " "
    if top is None:
        return f"\033[38;5;{bottom}m▄\033[0m"
    background: str = "" if bottom is None else f"\033[48;5;{bottom}m"
    return f"\033[38;5;{top}m{background}▀\033[0m"


def play(stream: TextIO) -> None:
    """Play once on a color terminal. Ctrl-C goes to the last frame."""
    size: os.terminal_size = shutil.get_terminal_size()
    if is_plain() or not stream.isatty() or size.columns < WIDTH or size.lines <= HEIGHT // 2:
        return

    back: str = f"\033[{HEIGHT // 2 - 1}A\r"
    stream.write("\033[?25l")
    try:
        for number in range(FRAMES):
            stream.write(f"{frame(number / FRAMES)}{back}")
            stream.flush()
            sleep(FRAME_SECONDS)
    except KeyboardInterrupt:
        pass
    finally:
        stream.write(f"{frame(1)}\n\033[?25h")
        stream.flush()
