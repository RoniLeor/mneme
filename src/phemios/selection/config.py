"""Read and write the configured accounts."""

import json
import re
import tomllib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .agent import Account, Agent


@dataclass(frozen=True)
class Config:
    """The configured accounts and the earliest session time."""

    since: datetime
    accounts: tuple[Account, ...]

    def __post_init__(self) -> None:
        """Reject names and folders that could mix the notes of two accounts."""
        if not isinstance(self.since, datetime):
            raise ValueError("since must be a date and time")

        names: list[str] = [account.name for account in self.accounts]
        groups: list[str] = [account.group for account in self.accounts]
        if any(not re.fullmatch(r"\w[\w.-]*", name) for name in names + groups):
            raise ValueError("Names use letters, digits, dots, hyphens, and underscores")

        homes: list[Path] = sorted(account.home for account in self.accounts)
        nested: bool = any(
            right.is_relative_to(left) for i, left in enumerate(homes) for right in homes[i + 1 :]
        )
        if nested or len({name.lower() for name in names}) < len(names):
            raise ValueError("Each account needs a separate home folder with a unique name")

    def group(self, name: str) -> list[Account]:
        """Return the accounts that share notes under this group name."""
        return [account for account in self.accounts if account.group == name]


def load_config(path: Path) -> Config:
    """Read the configuration file."""
    data: dict[str, Any] = tomllib.loads(path.read_text())
    return Config(
        since=data["since"],
        accounts=tuple(
            Account(
                agent=Agent(item["agent"]),
                home=Path(item["home"]).expanduser().resolve(),
                group=item["group"],
            )
            for item in data["sources"]
        ),
    )


def format_config(config: Config) -> str:
    """Return the configuration as TOML."""
    accounts: str = "".join(
        f"\n[[sources]]\nagent = {_quote(account.agent)}\nhome = {_quote(str(account.home))}\n"
        f"group = {_quote(account.group)}\n"
        for account in config.accounts
    )
    return (
        "# Sources with the same group read each other's notes.\n"
        "# Sessions that last changed before this time are never summarized.\n"
        f"since = {config.since.isoformat()}\n{accounts}"
    )


def _quote(text: str) -> str:
    """Return a TOML string. A JSON string without Unicode escapes has the same format."""
    return json.dumps(text, ensure_ascii=False)
