"""Learn how to approach the requests that return in several sessions."""

from dataclasses import dataclass
from pathlib import Path

from phemios.summary import Request

from .file import write_atomic

REPEATED_LIMIT: int = 15
SINGLE_LIMIT: int = 30


@dataclass(frozen=True)
class Lesson:
    """An approach to one kind of request, and the sessions that asked for it."""

    text: str
    sessions: tuple[str, ...]

    @property
    def is_repeated(self) -> bool:
        """Return whether different sessions made this request."""
        return len(self.sessions) > 1


def load_lessons(root: Path) -> list[Lesson]:
    """Return the lessons of an account, oldest first. Ignore damaged lines."""
    path: Path = _path(root)
    lines: list[str] = path.read_text(errors="replace").splitlines() if path.exists() else []
    parts: list[tuple[str, str, str]] = [line.partition(" | ") for line in lines]
    return [Lesson(text=text, sessions=tuple(ids.split(","))) for ids, _, text in parts if ids and text]


def save_lessons(root: Path, lessons: list[Lesson]) -> None:
    """Replace the lessons of an account with one plain text line for each."""
    lines: list[str] = [f"{','.join(lesson.sessions)} | {lesson.text}\n" for lesson in lessons]
    write_atomic(path=_path(root), text="".join(lines))


def learn(lessons: list[Lesson], requests: list[Request], session: str) -> list[Lesson]:
    """Add the requests of one session. A session counts once for each lesson."""
    current: dict[int, Lesson] = dict(enumerate(lessons, start=1))
    for request in requests:
        same: list[int] = [
            number for number, item in current.items() if item.text.lower() == request.text.lower()
        ]
        number: int = same[0] if same else len(current) + 1
        if request.number is not None:
            number = request.number
            if not 1 <= number <= len(lessons):
                continue

        # Removing the old lesson first moves the new one to the end, so the order shows the last use.
        old: Lesson | None = current.pop(number, None)
        sessions: tuple[str, ...] = old.sessions if old else ()
        current[number] = Lesson(text=request.text, sessions=tuple(dict.fromkeys((*sessions, session))))

    # Separate limits keep room for new requests when many lessons are repeated.
    single: list[Lesson] = [lesson for lesson in current.values() if not lesson.is_repeated]
    repeated: list[Lesson] = [lesson for lesson in current.values() if lesson.is_repeated]
    return single[-SINGLE_LIMIT:] + repeated[-REPEATED_LIMIT:]


def repeated_lessons(roots: list[Path], limit: int = 5) -> list[str]:
    """Return the lessons that most sessions asked for. The last used one wins a tie."""
    lessons: list[Lesson] = [lesson for root in roots for lesson in load_lessons(root) if lesson.is_repeated]
    ranked: list[Lesson] = sorted(reversed(lessons), key=lambda lesson: -len(lesson.sessions))
    return [lesson.text for lesson in ranked[:limit]]


def _path(root: Path) -> Path:
    """Return the lesson file of an account."""
    return root / "lessons.txt"
