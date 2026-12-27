"""Find the installed agents and ask which of them share memory."""

from dataclasses import replace
from pathlib import Path

from questionary import Choice

from mneme.selection import Agent, Source

from .login import Login
from .prompt import pick_many, pick_one
from .style import ICONS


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
    if any(home.glob(".gemini/antigravity*/brain")):
        folders[(home / ".gemini").resolve()] = Agent.ANTIGRAVITY
    sources: list[Source] = [Source(agent=agent, home=path, group="") for path, agent in folders.items()]
    return [replace(source, group=source.name) for source in sources]


def merge_sources(found: list[Source], current: tuple[Source, ...]) -> list[Source]:
    """Add new folders to the configured ones, in the order of the agent list."""
    known: set[Path] = {source.home for source in current}
    merged: list[Source] = [*current, *(source for source in found if source.home not in known)]
    return sorted(merged, key=lambda source: (list(Agent).index(source.agent), source.name))


def choose_agents(
    sources: list[Source], current: tuple[Source, ...], logins: dict[Path, Login]
) -> list[Source]:
    """Ask which agents get a memory. A second setup starts with the saved selection."""
    width: int = max(len(source.title) for source in sources)
    choices: list[Choice] = [
        Choice(
            title=[
                (f"class:{source.agent}", f"{ICONS[source.agent]:<3}"),
                ("class:text", f"{source.title:<{width}}  "),
                ("class:detail", short_path(source.home)),
                (
                    "class:warning",
                    "" if logins[source.home] is Login.SIGNED_IN else f"  {logins[source.home]}",
                ),
            ],
            value=source,
            checked=not current or source in current,
        )
        for source in sources
    ]
    return pick_many("Which agents should have a memory?", choices=choices)


def choose_groups(sources: list[Source]) -> tuple[Source, ...]:
    """Ask for each source whether it shares memory with an agent that comes before it."""
    chosen: list[Source] = []
    for source in sources:
        partners: list[Source] = [option for option in chosen if option.agent is not source.agent]
        is_first: bool = source.agent is Agent.CLAUDE
        group: str = source.group if is_first else _choose_group(source=source, partners=partners)
        chosen.append(replace(source, group=group))
    return tuple(chosen)


def short_path(path: Path) -> str:
    """Return the path with ~ for the user's home."""
    home: Path = Path.home().resolve()
    return f"~/{path.relative_to(home)}" if path.is_relative_to(home) else str(path)


def _choose_group(source: Source, partners: list[Source]) -> str:
    """Return the group of the selected partners, or the source's own name."""
    groups: dict[str, str] = {}
    for option in partners:
        groups[option.group] = " + ".join(filter(None, (groups.get(option.group), option.title)))
    if source.name in groups:
        raise ValueError(
            f"The group of {groups[source.name]} is named {source.name}, the same as {short_path(source.home)}"
        )
    if not groups:
        return source.name

    choices: list[Choice] = [Choice(title="Keep separate", value=source.name)]
    choices += [Choice(title=f"Share with {titles}", value=group) for group, titles in groups.items()]
    current: str = source.group if source.group in groups else source.name
    return pick_one(f"Should {source.title} share memory?", choices=choices, default=current)
