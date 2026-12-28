"""Check how repeated requests become lessons."""

from pathlib import Path

import pytest

from phemios.store import Lesson, learn, load_lessons, repeated_lessons, save_lessons
from phemios.store.lesson import REPEATED_LIMIT, SINGLE_LIMIT
from phemios.summary import Request

OLD: Lesson = Lesson(text="Do x", sessions=("a",))


@pytest.mark.parametrize(
    ("request_", "session", "expected"),
    [
        (Request(number=1, text="Do y"), "b", [Lesson(text="Do y", sessions=("a", "b"))]),
        (Request(number=1, text="Do y"), "a", [Lesson(text="Do y", sessions=("a",))]),
        (Request(number=None, text="do X"), "b", [Lesson(text="do X", sessions=("a", "b"))]),
        (Request(number=None, text="Do z"), "b", [OLD, Lesson(text="Do z", sessions=("b",))]),
        (Request(number=0, text="Do z"), "b", [OLD]),
        (Request(number=2, text="Do z"), "b", [OLD]),
    ],
)
def test_request_updates_lessons(request_: Request, session: str, expected: list[Lesson]) -> None:
    """Different sessions count once each, and unknown numbers are ignored."""
    assert learn(lessons=[OLD], requests=[request_], session=session) == expected


def test_number_never_replaces_a_new_request() -> None:
    """A number is valid only for a request that the model received."""
    requests: list[Request] = [Request(number=None, text="a"), Request(number=1, text="b")]

    assert [lesson.text for lesson in learn(lessons=[], requests=requests, session="s")] == ["a"]


def test_full_lists_keep_the_newest() -> None:
    """Many repeated lessons do not push out a new request."""
    repeated: list[Lesson] = [Lesson(text=f"r{n}", sessions=("a", "b")) for n in range(REPEATED_LIMIT + 1)]
    single: list[Lesson] = [Lesson(text=f"s{n}", sessions=("a",)) for n in range(SINGLE_LIMIT)]

    lessons: list[Lesson] = learn(repeated + single, requests=[Request(number=None, text="new")], session="c")

    texts: list[str] = [lesson.text for lesson in lessons]
    assert len(texts) == REPEATED_LIMIT + SINGLE_LIMIT
    assert "new" in texts and "r0" not in texts and "s0" not in texts


def test_damaged_lines_are_ignored(tmp_path: Path) -> None:
    """A damaged file keeps its good lessons."""
    save_lessons(root=tmp_path, lessons=[OLD])
    with (tmp_path / "lessons.txt").open("ab") as stream:
        stream.write(b"\xff broken\n\n | no session\n")

    assert load_lessons(tmp_path) == [OLD]


def test_last_used_lesson_wins_a_tie(tmp_path: Path) -> None:
    """A new lesson is visible when many lessons have the same count."""
    save_lessons(root=tmp_path, lessons=[Lesson(text=str(n), sessions=("a", "b")) for n in range(6)])

    assert repeated_lessons([tmp_path]) == ["5", "4", "3", "2", "1"]


def test_most_repeated_lessons_come_first(tmp_path: Path) -> None:
    """A request from one session is not a lesson."""
    counts: dict[str, tuple[str, ...]] = {"one": ("a",), "two": ("a", "b"), "three": ("a", "b", "c")}
    save_lessons(root=tmp_path, lessons=[Lesson(text=text, sessions=ids) for text, ids in counts.items()])

    assert repeated_lessons([tmp_path]) == ["three", "two"]
    assert repeated_lessons([tmp_path], limit=1) == ["three"]
