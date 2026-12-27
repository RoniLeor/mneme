"""Pixel shapes of the lyre and the word MNEME."""

LETTERS: dict[str, tuple[str, ...]] = {
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
}
WORD_COLORS: tuple[int, ...] = (208, 214, 220, 228, 193, 158, 122, 86, 44)
LYRE: tuple[str, ...] = (
    "......g......",
    ".do.....g.te.",
    "do.........te",
    ".o.........t.",
    ".oo.......tt.",
    ".ggggggggggg.",
    "..o.g.g.g.t..",
    ".oo.g.g.g.tt.",
    "do..g.g.g..te",
    "do..g.g.g..te",
    "do..g.g.g..te",
    "doo.g.g.g.tte",
    ".doogggggtte.",
    "..doogggtte..",
    "...ddgggee...",
)
LYRE_COLORS: dict[str, int] = {"d": 130, "o": 202, "g": 215, "t": 38, "e": 30}
LYRE_LEFT: int = 1
WORD_LEFT: int = 18
WORD_WIDTH: int = 58
TOP: int = 3
type Pixels = dict[tuple[int, int], int]


def _lyre() -> Pixels:
    """Return the lyre with one pixel for each mark."""
    return {
        (LYRE_LEFT + x, TOP + y): LYRE_COLORS[mark]
        for y, line in enumerate(LYRE)
        for x, mark in enumerate(line)
        if mark != "."
    }


def _word() -> Pixels:
    """Return the word with four pixels for each mark, from orange to blue."""
    places: list[tuple[int, int]] = [
        (index * 12 + column * 2 + offset % 2, row * 2 + offset // 2)
        for index, letter in enumerate("MNEME")
        for row, line in enumerate(LETTERS[letter])
        for column, mark in enumerate(line)
        if mark == "#"
        for offset in range(4)
    ]
    return {(WORD_LEFT + x, TOP + 1 + y): WORD_COLORS[x * len(WORD_COLORS) // WORD_WIDTH] for x, y in places}


LOGO: Pixels = _lyre() | _word()
STRINGS: frozenset[tuple[int, int]] = frozenset(
    (LYRE_LEFT + x, TOP + y) for x in (4, 6, 8) for y in range(6, 12)
)
