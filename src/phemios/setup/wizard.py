"""Find the installed agents and ask which memory each one uses."""

from dataclasses import replace
from pathlib import Path

from questionary import Choice

from phemios.selection import Agent, Source

from .login import Login
from .prompt import Action, pick_many, pick_one
from .style import ICONS

PURPOSES: tuple[str, ...] = ("work", "personal")
HINTS: dict[str, str] = {
    "work": "shares notes with every agent set to Work",
    "personal": "shares notes with every agent set to Personal",
}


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
    new: list[Source] = [source for source in found if source.home not in known]
    names: set[str] = {source.name for source in [*current, *new]}
    safe: list[Source] = [replace(source, group=_safe_group(source, current, names)) for source in current]
    return sorted([*safe, *new], key=lambda source: (list(Agent).index(source.agent), source.name))


def choose_agents(
    sources: list[Source], checked: list[Source], new: list[Source], logins: dict[Path, Login], above: str
) -> list[Source]:
    """Ask which agents get a memory, and show how each one is set now."""
    width: int = max(len(source.title) for source in sources)
    path_width: int = max(len(short_path(source.home)) for source in sources)
    choices: list[Choice] = [
        Choice(
            title=[
                (f"class:{source.agent}", f"{ICONS[source.agent]:<3}"),
                ("class:text", f"{source.title:<{width}}  "),
                ("class:detail", f"{short_path(source.home):<{path_width}}  "),
                ("class:warning", "new  ")
                if source in new
                else ("class:detail", f"{group_title(source.group, source=source, sources=sources)}  "),
                ("class:warning", "" if logins[source.home] is Login.SIGNED_IN else logins[source.home]),
            ],
            value=source,
            checked=source in checked,
        )
        for source in sources
    ]
    return pick_many("Which agents should have a memory?", choices=choices, above=above)


def choose_group(source: Source, sources: list[Source], default: str, above: str) -> str | Action:
    """Ask which memory an agent uses. Agents with the same answer share it."""
    groups: list[str] = list(dict.fromkeys([*PURPOSES, source.group, source.name]))
    hints: dict[str, str] = {**HINTS, source.name: "shares notes with no other agent"}
    titles: list[str] = [group_title(group, source=source, sources=sources) for group in groups]
    width: int = max(len(title) for title in titles)
    choices: list[Choice] = [
        Choice(
            title=[("class:text", f"{title:<{width}}   "), ("class:detail", hints.get(group, ""))],
            value=group,
        )
        for group, title in zip(groups, titles, strict=True)
    ]
    return pick_one(
        f"Memory for {source.title} ({short_path(source.home)})?",
        choices=[*choices, Choice(title="← Back", value=Action.BACK)],
        default=default,
        above=above,
    )


def group_title(group: str, source: Source, sources: list[Source]) -> str:
    """Return a readable name for the memory of an agent."""
    if group in PURPOSES:
        return group.capitalize()
    if group == source.name:
        return "Its own"
    partners: list[str] = [other.title for other in sources if other.group == group and other != source]
    return f"As now, with {' + '.join(partners)}" if partners else f"As now, {group}"


def short_path(path: Path) -> str:
    """Return the path with ~ for the user's home."""
    home: Path = Path.home().resolve()
    return f"~/{path.relative_to(home)}" if path.is_relative_to(home) else str(path)


def _safe_group(source: Source, current: tuple[Source, ...], names: set[str]) -> str:
    """Rename a shared group with the name of an agent, so that "Its own" can never join it."""
    group: str = source.group
    used: list[str] = [other.group for other in current]
    is_own: bool = group == source.name and used.count(group) == 1
    if is_own or group not in names:
        return group
    while group in names or group in used:
        group += "-shared"
    return group
