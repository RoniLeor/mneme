"""Keep the notes and progress of each source on disk."""

from .file import write_atomic
from .lesson import Lesson, learn, load_lessons, repeated_lessons, save_lessons
from .lock import try_lock
from .memory import Memory, recent_headlines, search_notes
from .progress import Progress, ProgressLog

__all__: list[str] = [
    "Lesson",
    "Memory",
    "Progress",
    "ProgressLog",
    "learn",
    "load_lessons",
    "recent_headlines",
    "repeated_lessons",
    "save_lessons",
    "search_notes",
    "try_lock",
    "write_atomic",
]
