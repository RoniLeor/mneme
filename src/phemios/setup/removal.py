"""Remove Phemios from this computer, and let the person keep the notes."""

import shutil
import subprocess
from contextlib import ExitStack
from enum import Enum, auto
from pathlib import Path
from typing import Any

from phemios.selection import Account, Agent, load_config
from phemios.store import try_lock
from phemios.utils.install import SETTINGS, save_hooks
from phemios.utils.remove import plan_removal

from .command import is_interactive
from .dialog import Dialog
from .page import Done, Page
from .screen import Screen
from .style import GOLD, GREEN, paint
from .wizard import find_accounts, merge_accounts, short_path

UNINSTALL: tuple[str, ...] = ("uv", "tool", "uninstall", "phemios")


class Notes(Enum):
    """What happens to the notes."""

    KEEP = auto()
    DELETE = auto()


def run_uninstall(path: Path, data: Path) -> None:
    """Ask once, then remove the hooks, the configuration, the selected notes, and the program."""
    if not is_interactive():
        raise SystemExit("Run `phemios uninstall` in a terminal with cursor control.")

    accounts: list[Account] = _find_all(path)
    try:
        updates: dict[Path, dict[str, Any]] = plan_removal(accounts)
    except ValueError as error:
        raise SystemExit(f"{error}. Correct the file, then try again.") from error
    try:
        answer: Notes | None = _ask(files=list(updates), data=data)
    except (EOFError, KeyboardInterrupt):
        answer = None
    if answer is None:
        raise SystemExit("\n  Nothing changed.")

    try:
        _remove(updates=updates, path=path, data=data, notes=answer)
    except OSError as error:
        raise SystemExit(
            f"Cannot finish: {error}. Correct this, then run `phemios uninstall` again."
        ) from error

    if any(
        account.agent is Agent.CODEX and (account.home / SETTINGS[account.agent]).resolve() in updates
        for account in accounts
    ):
        print("  If Codex asks you to trust another hook again, type /hooks there.")
    if answer is Notes.KEEP and data.exists():
        print(f"  Your notes stay in {short_path(data)}.")
    if _uninstall_program():
        print(f"\n  {paint('✓', GREEN)} Phemios is removed.\n")
    else:
        print(f"\n  {paint('!', GOLD)} To remove the program too, run:\n      {' '.join(UNINSTALL)}\n")


def _find_all(path: Path) -> list[Account]:
    """Return the configured and the found agents, because a deselected agent can still have hooks."""
    known: tuple[Account, ...] = ()
    try:
        known = load_config(path).accounts if path.exists() else ()
    except (OSError, ValueError, KeyError, TypeError):
        print(f"\n  Cannot read {short_path(path)}, so only the usual agent folders are checked.")
    return merge_accounts(found=find_accounts(Path.home()), current=known)


def _ask(files: list[Path], data: Path) -> Notes | None:
    """Show what changes and ask about the notes."""
    lines: list[str] = []
    if files:
        lines += ["Phemios removes its hooks and its search permission from these files:"]
        lines += [f"  {short_path(file)}" for file in files]
        lines += ["The older .phemios.bak copies stay.", ""]
    buttons: dict[str, Page[Notes | None] | Done[Notes | None]] = {
        "Remove Phemios, keep my notes": Done(Notes.KEEP)
    }
    if data.exists():
        buttons["Remove Phemios and delete all notes and lessons. This cannot be undone"] = Done(Notes.DELETE)
    buttons["Cancel"] = Done(None)
    text: str = "".join(f"  {line}\n" for line in lines)
    return Screen(Dialog(title="Remove Phemios?", text=text, buttons=buttons)).run()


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
