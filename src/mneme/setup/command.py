"""Run the setup steps and save the result."""

import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

from mneme.install import plan_hooks, save_hooks
from mneme.selection import Agent, Config, Source, format_config, load_config
from mneme.store import write_atomic

from .animation import play
from .login import Login, check_logins, login_command
from .prompt import confirm
from .style import GRAY, GREEN, YELLOW, heading, label, paint
from .wizard import choose_agents, choose_groups, find_sources, merge_sources, short_path


def run_setup(path: Path) -> None:
    """Ask the questions. Write nothing before the last confirmation."""
    executable: str | None = shutil.which("mneme")
    if executable is None or not is_interactive():
        raise SystemExit("Install the `mneme` command, then run `mneme setup` in a terminal.")

    current: Config | None = _load_current(path)
    play(sys.stdout)
    known: tuple[Source, ...] = current.sources if current else ()
    sources: list[Source] = merge_sources(found=find_sources(Path.home()), current=known)
    if not sources:
        raise SystemExit("No Claude Code or Codex folder found. Start one of them once, then try again.")

    print(paint("  Short, automatic memory for your coding agents.", GRAY))
    try:
        print(heading("1/3  Agents"))
        logins: dict[Path, Login] = check_logins(sources)
        selected: list[Source] = choose_agents(sources=sources, current=known, logins=logins)
        if len({source.agent for source in selected}) > 1:
            print(heading("2/3  Shared memory"))
        since: datetime = current.since if current else datetime.now(UTC).replace(microsecond=0)
        config: Config = Config(since=since, sources=choose_groups(selected))
        updates: dict[Path, dict[str, object]] = plan_hooks(config.sources, executable=Path(executable))
        print(heading("3/3  Review"))
        _show_review(config=config, files=[path, *updates])
        if not confirm("Save this setup?"):
            raise SystemExit("  Nothing changed.")
    except ValueError as error:
        raise SystemExit(f"  {error}. Nothing changed.") from error
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("\n  Nothing changed.") from None

    save_hooks(updates)
    write_atomic(path=path, text=format_config(config))
    print(heading(f"{paint('✓', GREEN)} Mneme is ready"))
    _show_next_steps(config=config, logins=logins)


def is_interactive() -> bool:
    """Return whether a person can see and answer the questions."""
    return sys.stdin.isatty() and sys.stdout.isatty()


def _load_current(path: Path) -> Config | None:
    """Return the saved configuration, or stop with the name of the broken file."""
    try:
        return load_config(path) if path.exists() else None
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"Cannot read {path}: {error}. Correct or delete it, then try again.") from error


def _show_review(config: Config, files: list[Path]) -> None:
    """Print the memory groups and the files that change."""
    for group in dict.fromkeys(source.group for source in config.sources):
        members: str = paint("  +  ", GRAY).join(label(source) for source in config.group(group))
        print(f"  {members}")
        print(
            paint(
                f"    {'shared' if len(config.group(group)) > 1 else 'separate'}, search group: {group}\n",
                GRAY,
            )
        )
    print("  Files to update (Mneme keeps a backup of agent settings):")
    print("\n".join(paint(f"    {short_path(file)}", GRAY) for file in files))
    if any(source.agent is Agent.CLAUDE for source in config.sources):
        print("\n  Each Claude may search its own group without asking you.")
    print("\n  If you separate agents later, sharing stops, but facts already repeated stay.\n")


def _show_next_steps(config: Config, logins: dict[Path, Login]) -> None:
    """Print only the steps that a person must do."""
    for source in config.sources:
        if logins[source.home] is Login.SIGNED_OUT:
            print(f"  {paint('!', YELLOW)} Sign in to {source.title}:\n      {login_command(source)}")
    codex: list[str] = [source.title for source in config.sources if source.agent is Agent.CODEX]
    if codex:
        print(f"  • In {' and '.join(codex)}, run /hooks and trust the two Mneme hooks, if you have not yet.")
    print(f"  • Search your memory:\n      mneme search --group {config.sources[0].group} <words>\n")
