"""Move three streams of pixels into the logo, then play its strings."""

from dataclasses import dataclass
from math import exp, pi, sin
from random import Random

from .shape import LOGO, STRINGS, WORD_LEFT, Pixels

WIDTH: int = 77
HEIGHT: int = 22
FORMED: float = 0.55
PLAYED: float = 0.7
WHITE: int = 231
STARS: tuple[int, ...] = (236, 240, 247)
# The bright and the dim color of Claude, Codex, and Antigravity.
STREAMS: tuple[tuple[int, int], ...] = ((209, 95), (75, 25), (84, 29))


@dataclass(frozen=True)
class Particle:
    """One pixel that flies from an edge to its place in the logo."""

    x: int
    y: int
    start_x: float
    start_y: float
    delay: float
    color: int
    stream: int

    def position(self, time: float) -> tuple[int, int]:
        """Return the place on a curved path, with a soft landing."""
        moved: float = 1 - (1 - self.progress(time)) ** 3
        wave: float = 5 * sin(moved * pi * 2) * (1 - moved)
        x: float = self.start_x + (self.x - self.start_x) * moved
        y: float = self.start_y + (self.y - self.start_y) * moved + wave
        return round(x), round(y)

    def progress(self, time: float) -> float:
        """Return the part of the flight that is complete, from zero to one."""
        return min(max((time - self.delay) / (1 - self.delay), 0), 1)

    def played(self, time: float) -> tuple[int, int, int]:
        """Return the place and color while the sound of the strings moves to the right."""
        if (self.x, self.y) in STRINGS:
            bend: float = sin((self.y - 8) / 7 * pi)
            return self.x + round(1.3 * bend * sin(time * 50) * (1 - time)), self.y, WHITE
        distance: float = (self.x - WORD_LEFT + 8 - time * 90) / 8
        height: float = exp(-(distance**2)) if self.x >= WORD_LEFT else 0
        return self.x, self.y - round(2 * height), WHITE if height > 0.9 else self.color


def _particles() -> tuple[Particle, ...]:
    """Create one particle for each pixel of the logo. The result is always the same."""
    random: Random = Random(9)
    particles: list[Particle] = []
    for (x, y), color in LOGO.items():
        stream: int = random.randrange(3)
        side: float = random.uniform(2, 30)
        start_x: float = (-side, WIDTH + side, random.uniform(20, WIDTH - 20))[stream]
        start_y: float = random.uniform(0, HEIGHT) if stream < 2 else HEIGHT + side / 2
        delay: float = random.uniform(0, 0.45)
        particles.append(Particle(x, y, start_x, start_y, delay=delay, color=color, stream=stream))
    return tuple(particles)


PARTICLES: tuple[Particle, ...] = _particles()


def pixels(progress: float) -> Pixels:
    """Return the colored pixels at a time from zero to one."""
    canvas: Pixels = _stars(progress)
    time: float = min(progress / FORMED, 1)
    if progress > PLAYED:
        sound: float = (progress - PLAYED) / (1 - PLAYED)
        moved: list[tuple[int, int, int]] = [particle.played(sound) for particle in PARTICLES]
        return canvas | ({(x, y): color for x, y, color in moved} if progress < 1 else LOGO)

    flying: list[Particle] = [particle for particle in PARTICLES if particle.progress(time) < 1]
    for echo in (0.08, 0.04):
        canvas |= {particle.position(time - echo): STREAMS[particle.stream][1] for particle in flying}
    canvas |= {particle.position(time): STREAMS[particle.stream][0] for particle in flying}

    shine: float = (progress - FORMED) / (PLAYED - FORMED) * (WIDTH + HEIGHT)
    for particle in PARTICLES:
        if particle.progress(time) == 1:
            bright: bool = 0 <= shine - particle.x - particle.y / 2 < 6
            canvas[particle.x, particle.y] = WHITE if bright else particle.color
    return canvas


def _stars(progress: float) -> Pixels:
    """Return stars that change their brightness."""
    random: Random = Random(4)
    return {
        (random.randrange(WIDTH), random.randrange(HEIGHT)): STARS[
            round(1 + sin(progress * 12 + random.uniform(0, 2 * pi)))
        ]
        for _ in range(36)
    }
