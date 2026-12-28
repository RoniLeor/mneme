"""Pixel shapes of the lyre and the word PHEMIOS. The E has three bars, like the strings."""

from .style import Color

WORD: tuple[str, ...] = (
    "ppppp....hh....hh..eeeeee..mm....mm..ii....oooo......sssss",
    "pppppp...hh....hh..eeeeee..mmm..mmm..ii...oooooo....ssssss",
    "pp..ppp..hh....hh..........mmmmmmmm..ii..ooo..ooo..sss....",
    "pp...pp..hh....hh..........mm.mm.mm..ii..oo....oo..ss.....",
    "pp...pp..hh....hh..........mm.mm.mm..ii..oo....oo..sss....",
    "pp..ppp..hh....hh..........mm....mm..ii..oo....oo...ssss..",
    "pp.ppp...hhhhhhhh..eeee....mm....mm..ii..oo....oo....ssss.",
    "pp.pp....hhhhhhhh..eeee....mm....mm..ii..oo....oo.....ssss",
    "pp.......hh....hh..........mm....mm..ii..oo....oo.......ss",
    "pp.......hh....hh..........mm....mm..ii..oo....oo.......ss",
    "pp.......hh....hh..........mm....mm..ii..oo....oo.......ss",
    "pp.......hh....hh..........mm....mm..ii..ooo..ooo......sss",
    "pp.......hh....hh..eeeeee..mm....mm..ii...oooooo...ssssss.",
    "pp.......hh....hh..eeeeee..mm....mm..ii....oooo....sssss..",
)
# The first column of each letter, and the column after its last one.
LETTERS: tuple[tuple[int, int], ...] = ((0, 8), (9, 17), (19, 25), (27, 35), (37, 39), (41, 49), (50, 58))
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
LYRE_COLORS: dict[str, Color] = {
    "d": (122, 36, 6),
    "o": (200, 67, 11),
    "g": (138, 74, 18),
    "t": (15, 111, 134),
    "e": (10, 79, 99),
}
STRING_COLOR: Color = (224, 122, 18)
STRINGS: frozenset[tuple[int, int]] = frozenset((x, y) for x in (4, 6, 8) for y in range(6, 12))
