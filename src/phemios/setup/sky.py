"""Draw the night sky, the sea, and the lights of the three agents."""

from functools import cache
from math import exp, hypot, pi, sin
from random import Random

from .style import Color, blend

type Place = tuple[int, int]
type Pixels = dict[Place, Color]

WIDTH: int = 78
HEIGHT: int = 24
HORIZON: int = 18
MOON: Place = (8, 9)
RADIUS: float = 8.6
WHITE: Color = (255, 255, 255)
GLOW: Color = (143, 188, 235)
SKY: tuple[Color, ...] = ((6, 10, 32), (18, 44, 84), (44, 95, 134), (44, 95, 134))
SEA: tuple[Color, Color] = ((26, 68, 104), (7, 20, 44))
# A terminal with 256 colors has too few blues for a soft change.
FLAT_SKY: Color = (0, 0, 95)
FLAT_SEA: Color = (0, 95, 135)
# Claude, Codex, and Antigravity: the color, the start, and the place of the new star.
LIGHTS: tuple[tuple[Color, Place, Place], ...] = (
    ((229, 138, 107), (77, 1), (31, 1)),
    ((127, 166, 255), (70, 16), (49, 2)),
    ((90, 208, 127), (40, -6), (66, 1)),
)
FLIGHT: tuple[float, float] = (0.18, 0.4)


def between(time: float, start: float, end: float) -> float:
    """Return the completed part of a step, from zero to one, with a soft end."""
    part: float = min(max((time - start) / (end - start), 0), 1)
    return 1 - (1 - part) ** 3


@cache
def background(full_color: bool) -> Pixels:
    """Return the sky and the sea without other objects. Do not change the result."""
    places: list[Place] = [(x, y) for y in range(HEIGHT) for x in range(WIDTH)]
    if not full_color:
        return {(x, y): FLAT_SKY if y < HORIZON else FLAT_SEA for x, y in places}
    return {(x, y): _sky(x, y) if y < HORIZON else _sea(y) for x, y in places}


def _sky(x: int, y: int) -> Color:
    """Return the color of the sky, which is brighter near the moon."""
    height: float = y / (HORIZON - 1) * 2
    color: Color = blend(SKY[int(height)], SKY[int(height) + 1], height % 1)
    return blend(color, GLOW, 0.45 * exp(-((hypot(x - MOON[0], y - MOON[1]) / 15) ** 2)))


def _sea(y: int) -> Color:
    """Return the color of the sea, which is darker near the viewer."""
    return blend(*SEA, (y - HORIZON) / (HEIGHT - HORIZON - 1))


def add_stars(canvas: Pixels, time: float) -> None:
    """Add stars that change their brightness."""
    random: Random = Random(5)
    for _ in range(46):
        place: Place = (random.randrange(WIDTH), int(random.random() ** 1.4 * (HORIZON - 3)))
        shine: float = 0.45 + 0.35 * sin(time * 14 + random.uniform(0, 2 * pi))
        canvas[place] = blend(canvas[place], WHITE, shine)


def add_lights(canvas: Pixels, time: float) -> None:
    """Fly one light for each agent into the lyre. Each one leaves as a new star."""
    for number, (color, start, star) in enumerate(LIGHTS):
        for echo in range(9, -1, -1):
            place: Place | None = _flight(time - number * 0.03 - echo * 0.006, start)
            if place in canvas:
                canvas[place] = blend(color, canvas[place], echo / 10)

        born: float = between(time, 0.72 + number * 0.03, 0.88 + number * 0.03)
        for x, y in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            place = (star[0] + x, star[1] + y)
            canvas[place] = blend(canvas[place], color if x or y else WHITE, born)


def _flight(time: float, start: Place) -> Place | None:
    """Return the place of a light on its curved way to the lyre, or None before and after."""
    part: float = (time - FLIGHT[0]) / (FLIGHT[1] - FLIGHT[0])
    if not 0 < part < 1:
        return None
    x: float = start[0] + (MOON[0] - start[0]) * part**1.5
    y: float = start[1] + (MOON[1] - start[1]) * part**1.5 - 4 * sin(part * pi)
    return round(x), round(y)
