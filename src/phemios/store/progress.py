"""Record how much of each transcript is summarized."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from .file import write_atomic


@dataclass(frozen=True)
class Progress:
    """The summarized offset and the number of bad replies at that offset."""

    offset: int = 0
    failures: int = 0


class ProgressLog:
    """Progress of every transcript in one account."""

    def __init__(self, path: Path) -> None:
        """Load the saved progress."""
        self._path: Path = path
        saved: dict[str, dict[str, int]] = json.loads(path.read_text()) if path.exists() else {}
        self._items: dict[str, Progress] = {name: Progress(**item) for name, item in saved.items()}

    def get(self, transcript: Path) -> Progress:
        """Return the progress. Start again if the transcript became shorter."""
        progress: Progress = self._items.get(str(transcript), Progress())
        return progress if progress.offset <= transcript.stat().st_size else Progress()

    def set(self, transcript: Path, progress: Progress) -> None:
        """Save the progress of one transcript."""
        self._items[str(transcript)] = progress
        items: dict[str, dict[str, int]] = {name: asdict(item) for name, item in self._items.items()}
        write_atomic(path=self._path, text=json.dumps(items, indent=1))
