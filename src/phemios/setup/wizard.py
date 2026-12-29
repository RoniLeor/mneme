"""Find the installed agents."""

from dataclasses import replace
from pathlib import Path

from phemios.selection import Account, Agent

PURPOSES: tuple[str, ...] = ("work", "personal")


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
