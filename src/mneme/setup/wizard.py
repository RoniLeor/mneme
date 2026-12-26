"""Find the installed agents and ask which of them share memory."""

from dataclasses import replace
from pathlib import Path

from questionary import Choice

from mneme.selection import Agent, Source

from .login import Login
from .prompt import pick_many, pick_one


def find_sources(home: Path) -> list[Source]:
    """Return every agent home folder, each in its own group."""
    markers: dict[Agent, tuple[str, str]] = {
        Agent.CLAUDE: ("projects", "settings.json"),
        Agent.CODEX: ("sessions", "config.toml"),
    }
    folders: dict[Path, Agent] = {
        path.resolve(): agent
        for agent, required in markers.items()
        for path in sorted(home.glob(f".{agent}*"))
        if all((path / name).exists() for name in required)
    }
    sources: list[Source] = [Source(agent=agent, home=path, group="") for path, agent in folders.items()]
    return [replace(source, group=source.name) for source in sources]


def merge_sources(found: list[Source], current: tuple[Source, ...]) -> list[Source]:
    """Add new folders to the configured ones, with Claude first."""
    known: set[Path] = {source.home for source in current}
    merged: list[Source] = [*current, *(source for source in found if source.home not in known)]
    return sorted(merged, key=lambda source: (source.agent, source.name))


def choose_agents(
    sources: list[Source], current: tuple[Source, ...], logins: dict[Path, Login]
) -> list[Source]:
    """Ask which agents get a memory. A second setup starts with the saved selection."""
    width: int = max(len(source.title) for source in sources)
    choices: list[Choice] = [
        Choice(
            title=[
                ("class:text", f"{source.title:<{width}}  "),
                ("class:detail", f"{short_path(source.home)}  "),
                (
                    "class:detail" if logins[source.home] is Login.SIGNED_IN else "class:warning",
                    logins[source.home],
                ),
            ],
            value=source,
            checked=not current or source in current,
        )
        for source in sources
    ]
    return pick_many("Which agents should have a memory?", choices=choices)


def choose_groups(sources: list[Source]) -> tuple[Source, ...]:
    """Ask for each Codex source whether it shares memory with a Claude source."""
    claude: list[Source] = [source for source in sources if source.agent is Agent.CLAUDE]
    chosen: list[Source] = list(claude)
    for source in sources:
        if source.agent is Agent.CODEX:
            chosen.append(replace(source, group=_choose_group(source=source, claude=claude)))
    return tuple(chosen)


def short_path(path: Path) -> str:
    """Return the path with ~ for the user's home."""
    home: Path = Path.home().resolve()
    return f"~/{path.relative_to(home)}" if path.is_relative_to(home) else str(path)


def _choose_group(source: Source, claude: list[Source]) -> str:
    """Return the group of the Claude partner, or the source's own name."""
    groups: list[str] = [option.group for option in claude]
    if source.name in groups:
        raise ValueError(f"A Claude group is named {source.name}, the same as {short_path(source.home)}")
    if not claude:
        return source.name

    choices: list[Choice] = [Choice(title="Keep separate", value=source.name)]
    choices += [Choice(title=f"Share with {option.title}", value=option.group) for option in claude]
    current: str = source.group if source.group in groups else source.name
    return pick_one(f"Should {source.title} share memory?", choices=choices, default=current)
