"""Run the setup steps and save the result."""

import os
import shutil
import sys
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from phemios.selection import Account, Config, format_config, load_config
from phemios.store import write_atomic
from phemios.utils.install import plan_hooks, save_hooks

from .animation import play
from .board import OFF, Board
from .chooser import Chooser, Selection
from .login import Login, check_logins
from .review import memory_lines, review_text, show_next_steps
from .screen import Screen
from .style import GRAY, GREEN, paint
from .wizard import find_accounts, merge_accounts

CANCELLED: str = "\n  Nothing changed."


def run_setup(path: Path, data: Path) -> None:
    """Ask the questions. Write nothing before the last confirmation."""
    executable: str | None = shutil.which("phemios")
    if executable is None or not is_interactive():
        raise SystemExit(
            "Install the `phemios` command, then run `phemios setup` in a terminal with cursor control."
        )

    current: Config | None = _load_current(path)
    known: tuple[Account, ...] = current.accounts if current else ()
    accounts: list[Account] = merge_accounts(found=find_accounts(Path.home()), current=known)
    if not accounts:
        raise SystemExit(
            "No Claude Code, Codex, or Antigravity folder found. Start one of them once, then try again."
        )

    since: datetime = current.since if current else datetime.now(UTC).replace(microsecond=0)

    def review(selected: tuple[Account, ...]) -> str:
        """Check the selection and describe what changes."""
        config: Config = Config(since=since, accounts=selected)
        files: list[Path] = list(plan_hooks(config.accounts, executable=Path(executable)))
        moved: list[Account] = [
            account
            for account in selected
            if account not in accounts and any((data / account.name).glob("*/sessions/*.md"))
        ]
        return review_text(config=config, moved=moved, files=files)

    try:
        logins: dict[Path, Login] = _welcome(accounts)
        selected: Selection = Screen(_first_page(accounts, known, logins, review)).run()
    except (EOFError, KeyboardInterrupt):
        raise SystemExit(CANCELLED) from None
    if selected is None:
        raise SystemExit(CANCELLED)

    config: Config = Config(since=since, accounts=selected)
    save_hooks(plan_hooks(config.accounts, executable=Path(executable)))
    write_atomic(path=path, text=format_config(config))
    print("".join(f"  {line}\n" for line in memory_lines(config)))
    print(f"  {paint('✓', GREEN)} Phemios is ready.\n")
    show_next_steps(config=config, logins=logins)


def is_interactive() -> bool:
    """Return whether a person can see and answer the questions."""
    return sys.stdin.isatty() and sys.stdout.isatty() and os.environ.get("TERM", "dumb") != "dumb"


def _first_page(
    accounts: list[Account],
    known: tuple[Account, ...],
    logins: dict[Path, Login],
    review: Callable[[tuple[Account, ...]], str],
) -> Chooser:
    """Return the page with the saved choices. An agent that is new after the first setup is off."""
    homes: set[Path] = {account.home for account in known or accounts}
    remarks: list[str] = [
        " · ".join(
            remark
            for remark, applies in (
                ("new", account.home not in homes),
                (logins[account.home], logins[account.home] is not Login.SIGNED_IN),
            )
            if applies
        )
        for account in accounts
    ]
    groups: list[str] = [account.group if account.home in homes else OFF for account in accounts]
    return Chooser(board=Board(accounts=accounts, groups=groups), remarks=remarks, review=review)


def _welcome(accounts: list[Account]) -> dict[Path, Login]:
    """Check the logins while the animation plays, so the first question comes at once."""
    with ThreadPoolExecutor() as pool:
        logins: Future[dict[Path, Login]] = pool.submit(check_logins, accounts)
        play(sys.stdout)
    print(paint("\n  Short, automatic memory for your coding agents.\n", GRAY))
    return logins.result()


def _load_current(path: Path) -> Config | None:
    """Return the saved configuration, or stop with the name of the broken file."""
    try:
        return load_config(path) if path.exists() else None
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"Cannot read {path}: {error}. Correct or delete it, then try again.") from error
