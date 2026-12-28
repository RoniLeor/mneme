"""Run the setup steps and save the result."""

import shutil
import sys
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from phemios.install import plan_hooks, save_hooks
from phemios.selection import Agent, Config, Source, format_config, load_config
from phemios.store import write_atomic

from .animation import play
from .flow import ask_sources
from .login import STATUS, Login, check_logins, login_command
from .style import GRAY, GREEN, ICONS, YELLOW, label, paint
from .wizard import find_sources, merge_sources, short_path


def run_setup(path: Path, data: Path) -> None:
    """Ask the questions. Write nothing before the last confirmation."""
    executable: str | None = shutil.which("phemios")
    if executable is None or not is_interactive():
        raise SystemExit("Install the `phemios` command, then run `phemios setup` in a terminal.")

    current: Config | None = _load_current(path)
    known: tuple[Source, ...] = current.sources if current else ()
    sources: list[Source] = merge_sources(found=find_sources(Path.home()), current=known)
    if not sources:
        raise SystemExit(
            "No Claude Code, Codex, or Antigravity folder found. Start one of them once, then try again."
        )

    since: datetime = current.since if current else datetime.now(UTC).replace(microsecond=0)

    def review(selected: tuple[Source, ...]) -> str:
        """Check the selection and describe what changes."""
        config: Config = Config(since=since, sources=selected)
        files: list[Path] = list(plan_hooks(config.sources, executable=Path(executable)))
        moved: list[Source] = [
            source
            for source in selected
            if source not in sources and any((data / source.name).glob("*/sessions/*.md"))
        ]
        return _review_text(config=config, moved=moved, files=files)

    try:
        logins: dict[Path, Login] = _welcome(sources)
        config: Config = Config(
            since=since, sources=ask_sources(sources=sources, known=known, logins=logins, review=review)
        )
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("\n  Nothing changed.") from None

    save_hooks(plan_hooks(config.sources, executable=Path(executable)))
    write_atomic(path=path, text=format_config(config))
    for group in dict.fromkeys(source.group for source in config.sources):
        print(f"  {paint('  +  ', GRAY).join(label(source) for source in config.group(group))}")
    print(f"\n  {paint('✓', GREEN)} Phemios is ready.\n")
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


def _review_text(config: Config, moved: list[Source], files: list[Path]) -> str:
    """Return the memory groups, the agent files that change, and the effects to know."""
    lines: list[str] = []
    for group in dict.fromkeys(source.group for source in config.sources):
        members: list[Source] = config.group(group)
        names: str = "  +  ".join(f"{ICONS[source.agent]} {source.title}" for source in members)
        lines.append(f"{names}  ({'shared memory' if len(members) > 1 else 'own memory'})")
    if files:
        lines += ["", "Phemios updates these files and keeps a .phemios.bak copy:"]
        lines += [f"  {short_path(file)}" for file in files]
    lines.append("")
    if any(source.agent is Agent.CLAUDE for source in config.sources):
        lines.append("Claude can then search its own and shared memory without asking.")
    if moved:
        lines.append(f"The earlier notes move too: {', '.join(source.title for source in moved)}.")
    return "".join(f"  {line}\n" for line in [*lines, ""])


def _show_next_steps(config: Config, logins: dict[Path, Login]) -> None:
    """Print the steps that a person must do, and then how to start."""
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
        print(f"  In {' and '.join(codex)}, type /hooks once and trust the two Phemios hooks.\n")
    agents: str = " or ".join(dict.fromkeys(source.agent.capitalize() for source in config.sources))
    print(f"  Open {agents} and work as usual.\n  Your next session will remember this one.\n")
