"""Remove Phemios from this computer, and let the person keep the notes."""

import shutil
import subprocess
from contextlib import ExitStack
from enum import Enum, auto
from pathlib import Path
from typing import Any

from questionary import Choice

from phemios.install import SETTINGS, save_hooks
from phemios.remove import plan_removal
from phemios.selection import Agent, Source, load_config
from phemios.store import try_lock

from .command import is_interactive
from .prompt import Action, pick_one
from .style import GREEN, YELLOW, paint
from .wizard import find_sources, merge_sources, short_path

UNINSTALL: tuple[str, ...] = ("uv", "tool", "uninstall", "phemios")


class Notes(Enum):
    """What happens to the notes."""

    KEEP = auto()
    DELETE = auto()


def run_uninstall(path: Path, data: Path) -> None:
    """Ask once, then remove the hooks, the configuration, the selected notes, and the program."""
    if not is_interactive():
        raise SystemExit("Run `phemios uninstall` in a terminal.")

    sources: list[Source] = _find_all(path)
    try:
        updates: dict[Path, dict[str, Any]] = plan_removal(sources)
    except ValueError as error:
        raise SystemExit(f"{error}. Correct the file, then try again.") from error
    try:
        answer: Notes | Action = _ask(files=list(updates), data=data)
    except (EOFError, KeyboardInterrupt):
        answer = Action.CANCEL
    if isinstance(answer, Action):
        raise SystemExit("\n  Nothing changed.")

    try:
        _remove(updates=updates, path=path, data=data, notes=answer)
    except OSError as error:
        raise SystemExit(
            f"Cannot finish: {error}. Correct this, then run `phemios uninstall` again."
        ) from error

    if any(
        source.agent is Agent.CODEX and (source.home / SETTINGS[source.agent]).resolve() in updates
        for source in sources
    ):
        print("  If Codex asks you to trust another hook again, type /hooks there.")
    if answer is Notes.KEEP and data.exists():
        print(f"  Your notes stay in {short_path(data)}.")
    if _uninstall_program():
        print(f"\n  {paint('✓', GREEN)} Phemios is removed.\n")
    else:
        print(f"\n  {paint('!', YELLOW)} To remove the program too, run:\n      {' '.join(UNINSTALL)}\n")


def _find_all(path: Path) -> list[Source]:
    """Return the configured and the found agents, because a deselected agent can still have hooks."""
    known: tuple[Source, ...] = ()
    try:
        known = load_config(path).sources if path.exists() else ()
    except (OSError, ValueError, KeyError, TypeError):
        print(f"\n  Cannot read {short_path(path)}, so only the usual agent folders are checked.")
    return merge_sources(found=find_sources(Path.home()), current=known)


def _ask(files: list[Path], data: Path) -> Notes | Action:
    """Show what changes and ask about the notes."""
    lines: list[str] = []
    if files:
        lines += ["Phemios removes its hooks and its search permission from these files:"]
        lines += [f"  {short_path(file)}" for file in files]
        lines += ["The older .phemios.bak copies stay.", ""]
    choices: list[Choice] = [Choice(title="Remove Phemios, keep my notes", value=Notes.KEEP)]
    if data.exists():
        title: str = "Remove Phemios and delete all notes and lessons. This cannot be undone"
        choices.append(Choice(title=title, value=Notes.DELETE))
    choices.append(Choice(title="Cancel", value=Action.CANCEL))
    text: str = "".join(f"  {line}\n" for line in ["", *lines])
    return pick_one("Remove Phemios?", choices=choices, default=Notes.KEEP, above=text)


def _remove(updates: dict[Path, dict[str, Any]], path: Path, data: Path, notes: Notes) -> None:
    """Change the files while no summary runs. Without the configuration, no new one can start."""
    with ExitStack() as locks:
        if not all(locks.enter_context(try_lock(lock)) for lock in data.glob("*/.lock")):
            raise SystemExit("  Phemios writes notes now, so nothing changed. Try again in some minutes.")
        save_hooks(updates)
        path.unlink(missing_ok=True)
        if notes is Notes.DELETE:
            shutil.rmtree(data)


def _uninstall_program() -> bool:
    """Remove the installed command. Return whether it worked."""
    try:
        return subprocess.run(UNINSTALL, capture_output=True).returncode == 0
    except OSError:
        return False
