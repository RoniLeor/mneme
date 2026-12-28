"""Read, save, and search the notes of agent accounts."""

from dataclasses import dataclass
from datetime import date
from glob import escape
from pathlib import Path

from phemios.selection import Project
from phemios.summary import Notes

from .file import write_atomic

HEADLINE_CHARS: int = 140


@dataclass(frozen=True)
class Memory:
    """Plain text notes below one account folder."""

    root: Path

    def load(self, project: Project, session: str) -> Notes:
        """Return the current notes, with empty text for missing files."""
        return Notes(session=_read(self._session(project, session)), project=self.memo(project))

    def memo(self, project: Project) -> str:
        """Return the project memo."""
        return _read(self.root / project.slug / "memo.md")

    def save(self, project: Project, session: str, notes: Notes) -> None:
        """Replace the session summary and the project memo."""
        write_atomic(path=self._session(project, session), text=notes.session)
        write_atomic(path=self.root / project.slug / "memo.md", text=notes.project)

    def changed(self, project: Project) -> date:
        """Return the day of the last memo change."""
        return date.fromtimestamp((self.root / project.slug / "memo.md").stat().st_mtime)

    def _session(self, project: Project, session: str) -> Path:
        """Return the summary file of a session."""
        return self.root / project.slug / "sessions" / f"{session}.md"


def search_notes(
    roots: list[Path], words: list[str], limit: int = 5, project: Project | None = None
) -> list[str]:
    """Return the best matching summaries of all projects or one. A headline match counts twice."""
    folder: str = escape(project.slug) if project else "*"
    ranked: list[tuple[int, float, str]] = []
    for path in (path for root in roots for path in root.glob(f"{folder}/sessions/*.md")):
        headline, _, details = path.read_text().partition("\n")
        changed: float = path.stat().st_mtime
        place: str = f"{path.parents[2].name}/{path.parents[1].name}"
        score: int = sum(
            2 * (word.lower() in headline.lower()) + (word.lower() in f"{place} {details}".lower())
            for word in words
        )
        if score:
            entry: str = f"{headline}\n{date.fromtimestamp(changed)} | {place} | {path.stem}\n{details}"
            ranked.append((score, changed, entry))
    return [entry for _, _, entry in sorted(ranked, reverse=True)[:limit]]


def recent_headlines(roots: list[Path], project: Project, limit: int = 5) -> list[str]:
    """Return the headlines of the newest sessions of a project."""
    paths: list[Path] = [path for root in roots for path in (root / project.slug / "sessions").glob("*.md")]
    newest: list[Path] = sorted(paths, key=lambda path: path.stat().st_mtime, reverse=True)[:limit]
    return [path.read_text().partition("\n")[0].removeprefix("# ")[:HEADLINE_CHARS] for path in newest]


def _read(path: Path) -> str:
    """Return the file text, or empty text when it is missing."""
    return path.read_text() if path.exists() else ""
