"""Check the selection page: its rules, its text, and the full screen around it."""

from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from prompt_toolkit.application import create_app_session
from prompt_toolkit.data_structures import Size
from prompt_toolkit.input import PipeInput, create_pipe_input
from prompt_toolkit.output import DummyOutput

from phemios.selection import Account, Agent
from phemios.setup import command
from phemios.setup.board import OFF, Board
from phemios.setup.chooser import Chooser
from phemios.setup.dialog import Dialog
from phemios.setup.login import Login
from phemios.setup.page import Done, Drawing, Key, Line, Page
from phemios.setup.screen import Screen

CLAUDE: Account = Account(agent=Agent.CLAUDE, home=Path("/h/.claude"), group="claude")
CODEX: Account = Account(agent=Agent.CODEX, home=Path("/h/.codex"), group="codex")
STANDARD: Size = Size(rows=24, columns=80)


def chooser(*accounts: Account) -> Chooser:
    """Build the page with the saved groups."""
    board: Board = Board(accounts=list(accounts), groups=[account.group for account in accounts])
    return Chooser(board=board, remarks=[""] * len(accounts), review=lambda _: "review")


def lines(content: list[Line]) -> list[str]:
    """Return the text without styles."""
    return ["".join(text for _, text in line) for line in content]


@pytest.fixture
def keys() -> Iterator[PipeInput]:
    """Replace the terminal."""
    with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
        yield pipe


def test_sharing_is_never_the_first_step() -> None:
    """A new agent goes from Off to its own memory. The list has two ends."""
    board: Board = Board(accounts=[CLAUDE], groups=[OFF])
    seen: list[str] = []
    for _ in range(4):
        board.move_option(1)
        seen.append(board.groups[0])
    board.move_option(-9)

    assert seen == ["claude", "work", "personal", "personal"]
    assert board.groups == [OFF]


def test_old_shared_group_is_one_more_option() -> None:
    """Only an agent that uses the group can select it."""
    board: Board = Board(accounts=[replace(CLAUDE, group="team"), CODEX], groups=["team", "codex"])

    assert board.options(0) == [OFF, "claude", "work", "personal", "team"]
    assert board.options(1) == [OFF, "codex", "work", "personal"]
    assert board.memories() == {
        "Own": [CODEX],
        "team": [replace(CLAUDE, group="team")],
    }


@pytest.mark.parametrize(
    ("groups", "expected"),
    [
        ([OFF, "codex"], "Claude gets no memory."),
        (["claude", "codex"], "Claude keeps its own notes. No other agent reads them."),
        (["work", "codex"], "No other agent uses this memory yet."),
        (["work", "work"], "Claude shares notes with Codex."),
    ],
)
def test_effect_explains_the_choice(groups: list[str], expected: str) -> None:
    """The person sees who reads the notes."""
    assert Board(accounts=[CLAUDE, CODEX], groups=groups).effect() == expected


def test_boxes_follow_the_choice() -> None:
    """The boxes show the new memory at once, and all their lines have the same length."""
    page: Chooser = chooser(CLAUDE, CODEX)
    page.press(Key.RIGHT)
    boxes: list[str] = lines(page.draw(STANDARD, seconds=0).body)[-4:]

    assert "Own, not shared" in boxes[0]
    assert "✻  Claude" in boxes[1][:26] and ">_ Codex" in boxes[1][52:]
    assert {len(line) for line in boxes} == {79}


@pytest.mark.parametrize("columns", [30, 50, 60, 78, 200])
def test_rows_fit_every_width(monkeypatch: pytest.MonkeyPatch, columns: int) -> None:
    """The chosen memory is always visible, also with a long folder name and an old group."""
    monkeypatch.setenv("NO_COLOR", "1")
    long: Account = Account(agent=Agent.CLAUDE, home=Path(f"/h/{'x' * 90}/.claude-a"), group="team")
    row: str = lines(chooser(long).draw(Size(rows=24, columns=columns), seconds=0).body)[3]

    assert len(row) <= columns
    assert "[As now]" in row or "‹ As now ›" in row
    assert "!" not in row


def test_options_stand_in_columns() -> None:
    """Also when only one agent has an old shared group with a long name."""
    page: Chooser = chooser(replace(CLAUDE, group="personal-laptop-shared"), CODEX)
    drawing: list[str] = lines(page.draw(STANDARD, seconds=0).body)

    assert drawing[3].index("Personal") == drawing[4].index("Personal")
    assert "As now" in drawing[3] and "☾ personal-laptop-s… ─" in "".join(drawing)


def test_long_path_keeps_its_end() -> None:
    """The end of a folder name shows which account it is."""
    long: Account = Account(agent=Agent.CLAUDE, home=Path(f"/h/{'x' * 90}/.claude-a"), group="work")
    row: str = lines(chooser(long).draw(STANDARD, seconds=0).body)[3]

    assert "…xx" in row and "x/.claude-a  " in row and len(row) == 78


@pytest.mark.parametrize(("group", "in_row"), [("enterprise-group", False), ("work", True)])
@pytest.mark.parametrize("remark", ["command not installed", "new · sign-in needed"])
def test_remark_is_never_cut(group: str, in_row: bool, remark: str) -> None:
    """A part of it could say the opposite. A sign points to the full text below the list."""
    long: Account = Account(agent=Agent.CODEX, home=Path("/h/.codex-business"), group=group)
    page: Chooser = chooser(long)
    page.remarks = [remark]
    drawing: Drawing = page.draw(STANDARD, seconds=0)
    row: str = lines(drawing.body)[3]

    assert (remark in row) is in_row
    assert "Codex business !" in row or in_row
    assert "installed" not in row.replace(remark, "") and "needed" not in row.replace(remark, "")
    assert f"! {remark}" in lines(drawing.footer)[1]


def test_low_window_has_no_boxes() -> None:
    """The rows and the keys are more important."""
    drawing: Drawing = chooser(CLAUDE, CODEX).draw(Size(rows=12, columns=80), seconds=0)

    assert not any("╭" in line for line in lines(drawing.body))


def test_hidden_text_is_announced() -> None:
    """A person must know that a low window hides a part of the review."""
    dialog: Dialog[int] = Dialog(title="Save?", text="line\n" * 20, buttons={"Save": Done(1)})
    low, high = (lines(dialog.draw(Size(rows=rows, columns=80), seconds=0).footer) for rows in (20, 30))

    assert "Make the window larger" in low[1] and "Make the window larger" not in high[1]


@pytest.mark.parametrize("login", Login)
def test_first_page_shows_saved_choices_and_remarks(login: Login) -> None:
    """A new agent is off after the first setup, and only a login problem is shown."""
    page: Chooser = command._first_page(
        accounts=[replace(CLAUDE, group="work"), CODEX],
        known=(replace(CLAUDE, group="work"),),
        logins={CLAUDE.home: login, CODEX.home: Login.SIGNED_IN},
        review=lambda _: "",
    )

    assert page.board.groups == ["work", OFF]
    assert page.remarks == ["" if login is Login.SIGNED_IN else login, "new"]


@dataclass
class Broken:
    """A page with an error in its second drawing, or after a key."""

    fails_after: int
    draws: int = 0

    def draw(self, size: Size, seconds: float) -> Drawing:
        """Count the drawings."""
        self.draws += 1
        if self.draws > self.fails_after:
            raise LookupError("draw")
        return Drawing(body=[], footer=[])

    def press(self, key: Key) -> Page[None] | Done[None]:
        """Fail always."""
        raise LookupError("press")


@pytest.mark.parametrize(("fails_after", "typed", "expected"), [(1, "", "draw"), (99, "\r", "press")])
def test_error_closes_the_screen(
    monkeypatch: pytest.MonkeyPatch, keys: PipeInput, fails_after: int, typed: str, expected: str
) -> None:
    """The person gets the terminal back, and the error is not hidden."""
    # A color terminal draws again without a key.
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.delenv("NO_COLOR", raising=False)
    keys.send_text(typed)

    with pytest.raises(LookupError, match=expected):
        Screen(Broken(fails_after=fails_after)).run()


@pytest.mark.parametrize(("columns", "rows", "expected"), [(80, 40, True), (80, 24, False), (70, 40, False)])
def test_picture_needs_enough_space(
    monkeypatch: pytest.MonkeyPatch, keys: PipeInput, columns: int, rows: int, expected: bool
) -> None:
    """The text is more important than the picture."""
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setattr(DummyOutput, "get_size", lambda _: Size(rows=rows, columns=columns))
    screen: Screen[tuple[Account, ...] | None] = Screen(chooser(CLAUDE, CODEX))
    screen._draw()

    assert bool(screen.sea) is expected
