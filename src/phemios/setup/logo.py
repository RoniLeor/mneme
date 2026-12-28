"""Draw the lyre in the moon, and the name that rises from the water."""

from math import exp, hypot, pi, sin

from .shape import LETTERS, LYRE, LYRE_COLORS, STRING_COLOR, STRINGS, WORD
from .sky import HEIGHT, HORIZON, MOON, RADIUS, WHITE, WIDTH, Pixels, Place, between
from .style import Color, blend

WORD_LEFT: int = 18
WORD_TOP: int = HORIZON - len(WORD)
LYRE_LEFT: int = MOON[0] - 6
LYRE_TOP: int = MOON[1] - 7
CREAM: tuple[Color, Color] = ((255, 251, 239), (255, 214, 120))
GOLDEN: tuple[Color, Color] = ((255, 200, 84), (240, 138, 36))
MOONLIGHT: tuple[Color, Color] = ((255, 243, 212), (226, 178, 110))
GOLDEN_LETTER: int = 2


def add_moon(canvas: Pixels, time: float) -> None:
    """Let the moon rise with the lyre in it, and put its light on the water."""
    low: int = round((1 - between(time, 0, 0.3)) * (HORIZON - MOON[1] + RADIUS))
    for x in range(round(MOON[0] + RADIUS) + 1):
        for y in range(HORIZON):
            across, down = x - MOON[0], y - MOON[1] - low
            if hypot(across, down) <= RADIUS:
                canvas[x, y] = blend(*MOONLIGHT, max(0, (across + down) / 30))
    _add_lyre(canvas, time=time, low=low)

    for x in range(WIDTH):
        for y in range(HORIZON, HEIGHT):
            depth: int = y - HORIZON
            wave: float = 1.6 * sin(y * 2.1 + time * 16)
            if abs(x - MOON[0] - wave) < RADIUS - depth * 0.7 and (y + x // 5) % 3:
                canvas[x, y] = blend(canvas[x, y], MOONLIGHT[0], 0.5 - 0.06 * depth)


def _add_lyre(canvas: Pixels, time: float, low: int) -> None:
    """Draw the lyre. Its strings move after the lights reach them."""
    swing: float = 1 - between(time, 0.42, 0.7) if time > 0.42 else 0
    for y, line in enumerate(LYRE):
        for x, mark in enumerate(line):
            place: Place = (LYRE_LEFT + x, LYRE_TOP + y + low)
            if mark == "." or place[1] >= HORIZON:
                continue
            if (x, y) in STRINGS:
                bend: int = round(1.4 * swing * sin((y - 5) / 7 * pi) * sin(time * 130 + x))
                canvas[place[0] + bend, place[1]] = STRING_COLOR
            else:
                canvas[place] = LYRE_COLORS[mark]


def add_word(canvas: Pixels, time: float) -> None:
    """Raise one letter after the other from the water, with a reflection."""
    for number, (left, right) in enumerate(LETTERS):
        start: float = 0.45 + number * 0.035
        low: int = round((1 - between(time, start, start + 0.2)) * len(WORD))
        colors: tuple[Color, Color] = GOLDEN if number == GOLDEN_LETTER else CREAM
        for y in range(len(WORD) - low):
            color: Color = blend(*colors, y / len(WORD))
            for x in range(left, right):
                if WORD[y][x] == ".":
                    continue
                shine: float = exp(-(((WORD_LEFT + x + y / 2 - (time - 0.84) * 700) / 4) ** 2))
                canvas[WORD_LEFT + x, WORD_TOP + y + low] = blend(color, WHITE, shine)
                _reflect(
                    canvas, x=WORD_LEFT + x, depth=(len(WORD) - 1 - y - low) // 2, color=color, time=time
                )


def _reflect(canvas: Pixels, x: int, depth: int, color: Color, time: float) -> None:
    """Put the color of a letter on the moving water."""
    place: Place = (x + round(0.8 * sin(depth * 1.7 + time * 18)), HORIZON + depth)
    if place in canvas:
        canvas[place] = blend(canvas[place], color, 0.3 - 0.04 * depth)
