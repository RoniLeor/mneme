"""Read and write the configured sources."""

import json
import re
import tomllib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .source import Agent, Source


@dataclass(frozen=True)
class Config:
    """The configured sources and the earliest session time."""

    since: datetime
    sources: tuple[Source, ...]

    def __post_init__(self) -> None:
        """Reject names and folders that could mix the notes of two sources."""
        if not isinstance(self.since, datetime):
            raise ValueError("since must be a date and time")

        names: list[str] = [source.name for source in self.sources]
        groups: list[str] = [source.group for source in self.sources]
        if any(not re.fullmatch(r"\w[\w.-]*", name) for name in names + groups):
            raise ValueError("Names use letters, digits, dots, hyphens, and underscores")

        homes: list[Path] = sorted(source.home for source in self.sources)
        nested: bool = any(
            right.is_relative_to(left) for i, left in enumerate(homes) for right in homes[i + 1 :]
        )
        if nested or len({name.lower() for name in names}) < len(names):
            raise ValueError("Each source needs a separate home folder with a unique name")

    def group(self, name: str) -> list[Source]:
        """Return the sources that share notes under this group name."""
        return [source for source in self.sources if source.group == name]


def load_config(path: Path) -> Config:
    """Read the configuration file."""
    data: dict[str, Any] = tomllib.loads(path.read_text())
    return Config(
        since=data["since"],
        sources=tuple(
            Source(
                agent=Agent(item["agent"]),
                home=Path(item["home"]).expanduser().resolve(),
                group=item["group"],
            )
            for item in data["sources"]
        ),
    )


def format_config(config: Config) -> str:
    """Return the configuration as TOML."""
    sources: str = "".join(
        f"\n[[sources]]\nagent = {_quote(source.agent)}\nhome = {_quote(str(source.home))}\n"
        f"group = {_quote(source.group)}\n"
        for source in config.sources
    )
    return (
        "# Sources with the same group read each other's notes.\n"
        "# Sessions that last changed before this time are never summarized.\n"
        f"since = {config.since.isoformat()}\n{sources}"
    )


def _quote(text: str) -> str:
    """Return a TOML string. A JSON string without Unicode escapes has the same format."""
    return json.dumps(text, ensure_ascii=False)
