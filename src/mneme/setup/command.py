"""Run the setup steps and save the result."""

import shutil
import sys
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from mneme.install import plan_hooks, save_hooks
from mneme.selection import Agent, Config, Source, format_config, load_config
from mneme.store import write_atomic

from .animation import play
from .login import STATUS, Login, check_logins, login_command
from .prompt import confirm
from .style import GRAY, GREEN, YELLOW, label, paint
from .wizard import choose_agents, choose_groups, find_sources, merge_sources, short_path


def run_setup(path: Path) -> None:
    """Ask the questions. Write nothing before the last confirmation."""
    executable: str | None = shutil.which("mneme")
    if executable is None or not is_interactive():
        raise SystemExit("Install the `mneme` command, then run `mneme setup` in a terminal.")

    current: Config | None = _load_current(path)
    known: tuple[Source, ...] = current.sources if current else ()
    sources: list[Source] = merge_sources(found=find_sources(Path.home()), current=known)
    if not sources:
        raise SystemExit(
            "No Claude Code, Codex, or Antigravity folder found. Start one of them once, then try again."
        )

    try:
        logins: dict[Path, Login] = _welcome(sources)
        selected: list[Source] = choose_agents(sources=sources, current=known, logins=logins)
        if len({source.agent for source in selected}) > 1:
            print()
        since: datetime = current.since if current else datetime.now(UTC).replace(microsecond=0)
        config: Config = Config(since=since, sources=choose_groups(selected))
        updates: dict[Path, dict[str, object]] = plan_hooks(config.sources, executable=Path(executable))
        _show_review(config=config, files=list(updates))
        if not confirm("Save this setup?"):
            raise SystemExit("  Nothing changed.")
    except ValueError as error:
        raise SystemExit(f"  {error}. Nothing changed.") from error
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("\n  Nothing changed.") from None

    save_hooks(updates)
    write_atomic(path=path, text=format_config(config))
    print(f"\n  {paint('✓', GREEN)} Mneme is ready. Work as usual, it runs in the background.\n")
    _show_next_steps(config=config, logins=logins)


def is_interactive() -> bool:
    """Return whether a person can see and answer the questions."""
    return sys.stdin.isatty() and sys.stdout.isatty()


def _welcome(sources: list[Source]) -> dict[Path, Login]:
    """Check the logins while the animation plays, so the first question comes at once."""
    with ThreadPoolExecutor() as pool:
        logins: Future[dict[Path, Login]] = pool.submit(check_logins, sources)
        play(sys.stdout)
    print(paint("\n  Short, automatic memory for your coding agents.\n", GRAY))
    return logins.result()


def _load_current(path: Path) -> Config | None:
    """Return the saved configuration, or stop with the name of the broken file."""
    try:
        return load_config(path) if path.exists() else None
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"Cannot read {path}: {error}. Correct or delete it, then try again.") from error


def _show_review(config: Config, files: list[Path]) -> None:
    """Print the memory groups and the agent files that change."""
    print()
    for group in dict.fromkeys(source.group for source in config.sources):
        members: list[Source] = config.group(group)
        names: str = paint("  +  ", GRAY).join(label(source) for source in members)
        print(f"  {names}  {paint('shared memory' if len(members) > 1 else 'own memory', GRAY)}")
    if files:
        print("\n  Mneme updates these files and keeps a .mneme.bak copy:")
        print("\n".join(paint(f"    {short_path(file)}", GRAY) for file in files))
    if any(source.agent is Agent.CLAUDE for source in config.sources):
        print("\n  Claude can then search its own and shared memory without asking.")
    print()


def _show_next_steps(config: Config, logins: dict[Path, Login]) -> None:
    """Print only the steps that a person must do."""
    for source in config.sources:
        match logins[source.home]:
            case Login.SIGNED_OUT:
                print(f"  {paint('!', YELLOW)} Sign in to {source.title}:\n      {login_command(source)}\n")
            case Login.MISSING:
                name: str = STATUS[source.agent][0]
                print(
                    f"  {paint('!', YELLOW)} Install the `{name}` command. It writes the {source.title} notes.\n"
                )
            case _:
                continue
    codex: list[str] = [source.title for source in config.sources if source.agent is Agent.CODEX]
    if codex:
        print(f"  In {' and '.join(codex)}, type /hooks once and trust the two Mneme hooks.\n")
