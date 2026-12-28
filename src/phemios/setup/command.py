"""Run the setup steps and save the result."""

import shutil
import sys
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from phemios.selection import Account, Agent, Config, format_config, load_config
from phemios.store import write_atomic
from phemios.utils.install import plan_hooks, save_hooks

from .animation import play
from .flow import ask_accounts
from .login import STATUS, Login, check_logins, login_command
from .review import memory_lines, review_text
from .style import GOLD, GRAY, GREEN, paint
from .wizard import find_accounts, merge_accounts


def run_setup(path: Path, data: Path) -> None:
    """Ask the questions. Write nothing before the last confirmation."""
    executable: str | None = shutil.which("phemios")
    if executable is None or not is_interactive():
        raise SystemExit("Install the `phemios` command, then run `phemios setup` in a terminal.")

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
        config: Config = Config(
            since=since, accounts=ask_accounts(accounts=accounts, known=known, logins=logins, review=review)
        )
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("\n  Nothing changed.") from None

    save_hooks(plan_hooks(config.accounts, executable=Path(executable)))
    write_atomic(path=path, text=format_config(config))
    print("".join(f"  {line}\n" for line in memory_lines(config)))
    print(f"  {paint('✓', GREEN)} Phemios is ready.\n")
    _show_next_steps(config=config, logins=logins)


def is_interactive() -> bool:
    """Return whether a person can see and answer the questions."""
    return sys.stdin.isatty() and sys.stdout.isatty()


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


def _show_next_steps(config: Config, logins: dict[Path, Login]) -> None:
    """Print the steps that a person must do, and then how to start."""
    for account in config.accounts:
        match logins[account.home]:
            case Login.SIGNED_OUT:
                print(f"  {paint('!', GOLD)} Sign in to {account.title}:\n      {login_command(account)}\n")
            case Login.MISSING:
                name: str = STATUS[account.agent][0]
                print(
                    f"  {paint('!', GOLD)} Install the `{name}` command. It writes the {account.title} notes.\n"
                )
            case _:
                continue
    codex: list[str] = [account.title for account in config.accounts if account.agent is Agent.CODEX]
    if codex:
        print(f"  In {' and '.join(codex)}, type /hooks once and trust the two Phemios hooks.\n")
    agents: str = " or ".join(dict.fromkeys(account.agent.capitalize() for account in config.accounts))
    print(f"  Open {agents} and work as usual.\n  Your next session will remember this one.\n")
