"""Find the installed agents and ask which memory each one uses."""

from dataclasses import replace
from pathlib import Path

from questionary import Choice

from phemios.selection import Account, Agent

from .login import Login
from .prompt import Action, pick_many, pick_one
from .style import ICONS

PURPOSES: tuple[str, ...] = ("work", "personal")
HINTS: dict[str, str] = {
    "work": "shares notes with every agent set to Work",
    "personal": "shares notes with every agent set to Personal",
}


def find_accounts(home: Path) -> list[Account]:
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
    accounts: list[Account] = [Account(agent=agent, home=path, group="") for path, agent in folders.items()]
    return [replace(account, group=account.name) for account in accounts]


def merge_accounts(found: list[Account], current: tuple[Account, ...]) -> list[Account]:
    """Add new folders to the configured ones, in the order of the agent list."""
    known: set[Path] = {account.home for account in current}
    new: list[Account] = [account for account in found if account.home not in known]
    names: set[str] = {account.name for account in [*current, *new]}
    safe: list[Account] = [
        replace(account, group=_safe_group(account, current, names)) for account in current
    ]
    return sorted([*safe, *new], key=lambda account: (list(Agent).index(account.agent), account.name))


def choose_agents(
    accounts: list[Account], checked: list[Account], new: list[Account], logins: dict[Path, Login], above: str
) -> list[Account]:
    """Ask which agents get a memory, and show how each one is set now."""
    width: int = max(len(account.title) for account in accounts)
    path_width: int = max(len(short_path(account.home)) for account in accounts)
    choices: list[Choice] = [
        Choice(
            title=[
                (f"class:{account.agent}", f"{ICONS[account.agent]:<3}"),
                ("class:text", f"{account.title:<{width}}  "),
                ("class:detail", f"{short_path(account.home):<{path_width}}  "),
                ("class:warning", "new  ")
                if account in new
                else ("class:detail", f"{group_title(account.group, account=account, accounts=accounts)}  "),
                ("class:warning", "" if logins[account.home] is Login.SIGNED_IN else logins[account.home]),
            ],
            value=account,
            checked=account in checked,
        )
        for account in accounts
    ]
    return pick_many("Which agents should have a memory?", choices=choices, above=above)


def choose_group(account: Account, accounts: list[Account], default: str, above: str) -> str | Action:
    """Ask which memory an agent uses. Agents with the same answer share it."""
    titles: dict[str, str] = {
        group: group_title(group, account=account, accounts=accounts)
        for group in (*PURPOSES, account.group, account.name)
    }
    hints: dict[str, str] = {**HINTS, account.name: "shares notes with no other agent"}
    width: int = max(len(title) for title in titles.values())
    choices: list[Choice] = [
        Choice([("class:text", f"{title:<{width}}   "), ("class:detail", hints.get(group, ""))], value=group)
        for group, title in titles.items()
    ]
    return pick_one(
        f"Memory for {account.title} ({short_path(account.home)})?",
        choices=[*choices, Choice(title="← Back", value=Action.BACK)],
        default=default,
        above=above,
    )


def group_title(group: str, account: Account, accounts: list[Account]) -> str:
    """Return a readable name for the memory of an agent."""
    if group in PURPOSES:
        return group.capitalize()
    if group == account.name:
        return "Its own"
    partners: list[str] = [other.title for other in accounts if other.group == group and other != account]
    return f"As now, with {' + '.join(partners)}" if partners else f"As now, {group}"


def short_path(path: Path) -> str:
    """Return the path with ~ for the user's home."""
    home: Path = Path.home().resolve()
    return f"~/{path.relative_to(home)}" if path.is_relative_to(home) else str(path)


def _safe_group(account: Account, current: tuple[Account, ...], names: set[str]) -> str:
    """Rename a shared group with the name of an agent, so that "Its own" can never join it."""
    group: str = account.group
    used: list[str] = [other.group for other in current]
    is_own: bool = group == account.name and used.count(group) == 1
    if is_own or group not in names:
        return group
    while group in names or group in used:
        group += "-shared"
    return group
