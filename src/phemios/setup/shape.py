"""Pixel shapes of the lyre and the word PHEMIOS. The E has three bars, like the strings."""

WORD: tuple[str, ...] = (
    "ppppp....hh....hh..eeeeee..mm....mm..ii....oooo......sssss",
    "pppppp...hh....hh..eeeeee..mmm..mmm..ii...oooooo....ssssss",
    "pp..ppp..hh....hh..........mmmmmmmm..ii..ooo..ooo..sss....",
    "pp...pp..hh....hh..........mm.mm.mm..ii..oo....oo..ss.....",
    "pp...pp..hh....hh..........mm.mm.mm..ii..oo....oo..sss....",
    "pp..ppp..hh....hh..........mm....mm..ii..oo....oo...ssss..",
    "pp.ppp...hh.hh.hh..eeee....mm....mm..ii..oo....oo....ssss.",
    "pp.pp....hh.hh.hh..eeee....mm....mm..ii..oo....oo.....ssss",
    "pp.......hh....hh..........mm....mm..ii..oo....oo.......ss",
    "pp.......hh....hh..........mm....mm..ii..oo....oo.......ss",
    "pp.......hh....hh..........mm....mm..ii..oo....oo.......ss",
    "pp.......hh....hh..........mm....mm..ii..ooo..ooo......sss",
    "pp.......hh....hh..eeeeee..mm....mm..ii...oooooo...ssssss.",
    "pp.......hh....hh..eeeeee..mm....mm..ii....oooo....sssss..",
)
WORD_COLORS: dict[str, int] = {"p": 202, "h": 208, "e": 220, "m": 148, "i": 78, "o": 43, "s": 38}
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
TOP: int = 3
type Pixels = dict[tuple[int, int], int]


def _place(rows: tuple[str, ...], colors: dict[str, int], left: int, top: int) -> Pixels:
    """Return one colored pixel for each mark."""
    return {
        (left + x, top + y): colors[mark]
        for y, row in enumerate(rows)
        for x, mark in enumerate(row)
        if mark != "."
    }


LOGO: Pixels = _place(LYRE, LYRE_COLORS, left=LYRE_LEFT, top=TOP) | _place(
    WORD, WORD_COLORS, left=WORD_LEFT, top=TOP + 1
)
STRINGS: frozenset[tuple[int, int]] = frozenset(
    (LYRE_LEFT + x, TOP + y) for x in (4, 6, 8) for y in range(6, 12)
)
