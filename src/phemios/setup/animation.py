"""Play the night sea in a color terminal."""

import shutil
from os import terminal_size
from time import sleep
from typing import TextIO

from .logo import add_moon, add_word
from .sky import HEIGHT, WIDTH, Pixels, add_lights, add_stars, background
from .style import color_code, has_full_color, is_plain

FRAMES: int = 68
FRAME_SECONDS: float = 1 / 24
HIDE_CURSOR: str = "\033[?25l"
SHOW_CURSOR: str = "\033[?25h"
# A terminal that knows these codes shows a frame only when it is complete. Others ignore them.
HOLD: str = "\033[?2026h"
RELEASE: str = "\033[?2026l"


def pixels(time: float) -> Pixels:
    """Return the picture at a time from zero to one. The last one is calm."""
    canvas: Pixels = dict(background(has_full_color()))
    add_stars(canvas, time)
    add_moon(canvas, time)
    add_word(canvas, time)
    add_lights(canvas, time)
    return canvas


def frame(time: float) -> str:
    """Draw two pixels in each character cell, and write a color only when it changes."""
    canvas: Pixels = pixels(time)
    lines: list[str] = []
    for y in range(0, HEIGHT, 2):
        line: str = ""
        last: str = ""
        for x in range(WIDTH):
            colors: str = f"\033[38;{color_code(canvas[x, y])};48;{color_code(canvas[x, y + 1])}m"
            line += "▀" if colors == last else f"{colors}▀"
            last = colors
        lines.append(f"{line}\033[0m")
    return "\n".join(lines)


def picture(time: float) -> list[list[tuple[str, str]]]:
    """Return the same drawing as frame, as styled text for the full screen."""
    canvas: Pixels = pixels(time)
    return [
        [
            ("fg:#{:02x}{:02x}{:02x} bg:#{:02x}{:02x}{:02x}".format(*canvas[x, y], *canvas[x, y + 1]), "▀")
            for x in range(WIDTH)
        ]
        for y in range(0, HEIGHT, 2)
    ]


def play(stream: TextIO) -> None:
    """Play once on a color terminal. Ctrl-C goes to the last frame."""
    size: terminal_size = shutil.get_terminal_size()
    if is_plain() or not stream.isatty() or size.columns < WIDTH or size.lines <= HEIGHT // 2:
        return

    back: str = f"\033[{HEIGHT // 2 - 1}A\r"
    stream.write(HIDE_CURSOR)
    try:
        for number in range(FRAMES):
            stream.write(f"{HOLD}{frame(number / FRAMES)}{back}{RELEASE}")
            stream.flush()
            sleep(FRAME_SECONDS)
    except KeyboardInterrupt:
        pass
    finally:
        stream.write(f"{RELEASE}{frame(1)}\n{SHOW_CURSOR}")
        stream.flush()
