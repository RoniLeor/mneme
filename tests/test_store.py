"""Check notes, search, progress, and the lock."""

import os
from pathlib import Path

import pytest

from phemios.selection import Project
from phemios.store import Memory, Progress, ProgressLog, recent_headlines, search_notes, try_lock
from phemios.summary import Notes

APP: Project = Project(Path("/x/app"))


def test_missing_notes_are_empty(tmp_path: Path) -> None:
    """A new project starts without notes."""
    assert Memory(tmp_path).load(project=APP, session="one") == Notes()


def test_saved_notes_are_loaded(tmp_path: Path) -> None:
    """Sessions share the memo but keep their own summary."""
    memory: Memory = Memory(tmp_path)
    memory.save(project=APP, session="one", notes=Notes(session="s", project="p"))

    assert memory.load(project=APP, session="one") == Notes(session="s", project="p")
    assert memory.load(project=APP, session="two") == Notes(session="", project="p")


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        (["lock"], ["# Fix LOCK", "# Update docs"]),
        (["docs", "lock"], ["# Update docs", "# Fix LOCK"]),
        (["absent"], []),
    ],
)
def test_search_prefers_headlines(tmp_path: Path, words: list[str], expected: list[str]) -> None:
    """Headline matches come first, and unrelated sessions are left out."""
    memory: Memory = Memory(tmp_path)
    for name, text in {"a": "# Fix LOCK\n- cause", "b": "# Update docs\n- lock file", "c": "# Other"}.items():
        memory.save(project=APP, session=name, notes=Notes(session=text, project="p"))

    results: list[str] = search_notes(roots=[tmp_path], words=words)

    assert [result.splitlines()[0] for result in results] == expected


def test_search_result_shows_details_and_account(tmp_path: Path) -> None:
    """A result has the headline, the project, the session, and the details."""
    memory: Memory = Memory(tmp_path)
    memory.save(project=APP, session="one", notes=Notes(session="# Fix lock\n- cause", project="p"))

    headline, account, details = search_notes(roots=[tmp_path], words=["lock"])[0].splitlines()

    assert (headline, details) == ("# Fix lock", "- cause")
    assert account.endswith(f"/{APP.slug} | one")


def test_search_finds_a_project_with_special_characters(tmp_path: Path) -> None:
    """A folder name with a pattern character matches only itself."""
    project: Project = Project(Path("/x/app[x]"))
    Memory(tmp_path).save(project=project, session="one", notes=Notes(session="# Fix lock", project="p"))

    assert len(search_notes(roots=[tmp_path], words=["lock"], project=project)) == 1


def test_recent_headlines_are_newest_first(tmp_path: Path) -> None:
    """Only the newest headlines of this project are returned."""
    memory: Memory = Memory(tmp_path)
    for day in range(3):
        memory.save(project=APP, session=str(day), notes=Notes(session=f"# Day {day}\n- detail", project="p"))
        os.utime(tmp_path / APP.slug / f"sessions/{day}.md", (day, day))
    memory.save(project=Project(Path("/x/other")), session="x", notes=Notes(session="# Other", project="p"))
    memory.save(project=APP, session="long", notes=Notes(session=f"# {'x' * 700}", project="p"))

    assert recent_headlines(roots=[tmp_path], project=APP, limit=3) == ["x" * 140, "Day 2", "Day 1"]


def test_progress_survives_restart(tmp_path: Path) -> None:
    """A new process continues at the saved offset."""
    transcript: Path = tmp_path / "s.jsonl"
    transcript.write_text("12345")
    ProgressLog(tmp_path / "p.json").set(transcript, Progress(offset=5, failures=1))

    assert ProgressLog(tmp_path / "p.json").get(transcript) == Progress(offset=5, failures=1)


def test_shorter_transcript_starts_again(tmp_path: Path) -> None:
    """An offset after the end of the file is not valid."""
    transcript: Path = tmp_path / "s.jsonl"
    transcript.write_text("1")
    log: ProgressLog = ProgressLog(tmp_path / "p.json")
    log.set(transcript, Progress(offset=5))

    assert log.get(transcript) == Progress()


def test_lock_allows_one_owner(tmp_path: Path) -> None:
    """A second owner is refused until the first one finishes."""
    with try_lock(tmp_path / ".lock") as first, try_lock(tmp_path / ".lock") as second:
        assert (first, second) == (True, False)
    with try_lock(tmp_path / ".lock") as later:
        assert later
