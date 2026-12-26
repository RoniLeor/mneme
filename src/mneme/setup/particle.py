"""Move two pixel streams until they fuse into the word MNEME."""

from dataclasses import dataclass
from math import pi, sin
from random import Random

type Pixels = dict[tuple[int, int], int]

LETTERS: dict[str, tuple[str, ...]] = {
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
}
WIDTH: int = 74
HEIGHT: int = 22
FORMED: float = 0.7
FUSED: tuple[int, ...] = (208, 214, 220, 228, 193, 158, 122, 86, 44)
STARS: tuple[int, ...] = (236, 240, 247)


@dataclass(frozen=True)
class Particle:
    """One pixel that flies from a side to its place in the word."""

    x: int
    y: int
    start_x: float
    start_y: float
    delay: float
    color: int
    trail: int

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


def _particles() -> tuple[Particle, ...]:
    """Create one particle for each pixel of the word. The result is always the same."""
    random: Random = Random(9)
    particles: list[Particle] = []
    for index, letter in enumerate("MNEME"):
        for row, line in enumerate(LETTERS[letter]):
            for column in (column for column, mark in enumerate(line) if mark == "#"):
                for offset in range(4):
                    left: bool = random.random() < 0.5
                    particles.append(
                        Particle(
                            x=5 + index * 13 + column * 2 + offset % 2,
                            y=4 + row * 2 + offset // 2,
                            start_x=random.uniform(-30, -2)
                            if left
                            else random.uniform(WIDTH + 2, WIDTH + 30),
                            start_y=random.uniform(0, HEIGHT),
                            delay=random.uniform(0, 0.45),
                            color=208 if left else 44,
                            trail=94 if left else 23,
                        )
                    )
    return tuple(particles)


PARTICLES: tuple[Particle, ...] = _particles()


def pixels(progress: float) -> Pixels:
    """Return the colored pixels at a time from zero to one."""
    random: Random = Random(4)
    canvas: Pixels = {}
    for _ in range(36):
        star: tuple[int, int] = (random.randrange(WIDTH), random.randrange(HEIGHT))
        canvas[star] = STARS[round(1 + sin(progress * 12 + random.uniform(0, 2 * pi)))]

    time: float = min(progress / FORMED, 1)
    flying: list[Particle] = [particle for particle in PARTICLES if particle.progress(time) < 1]
    for echo in (0.08, 0.04):
        canvas |= {particle.position(time - echo): particle.trail for particle in flying}
    canvas |= {particle.position(time): particle.color for particle in flying}

    shine: float = (progress - FORMED) / (1 - FORMED) * (WIDTH + HEIGHT)
    for particle in PARTICLES:
        if particle.progress(time) == 1:
            bright: bool = 0 <= shine - particle.x - particle.y / 2 < 6
            canvas[particle.x, particle.y] = 231 if bright else FUSED[particle.x * len(FUSED) // WIDTH]
    return canvas
