"""Select the agent home that owns a session."""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class Agent(StrEnum):
    """Supported coding agents."""

    CLAUDE = "claude"
    CODEX = "codex"
    ANTIGRAVITY = "antigravity"


@dataclass(frozen=True)
class Source:
    """One agent home. Sources of the same group read each other's notes."""

    agent: Agent
    home: Path
    group: str

    @property
    def name(self) -> str:
        """Return the home folder name without its leading dot. Antigravity uses ~/.gemini."""
        return self.agent if self.agent is Agent.ANTIGRAVITY else self.home.name.lstrip(".")

    @property
    def title(self) -> str:
        """Return a readable name, such as "Claude personal" for ~/.claude-personal."""
        words: str = self.name.replace("-", " ").replace("_", " ")
        return words[:1].upper() + words[1:]


def select_source(sources: tuple[Source, ...], agent: Agent, path: Path) -> Source | None:
    """Return the source whose home contains the path."""
    resolved: Path = path.expanduser().resolve()
    return next(
        (source for source in sources if source.agent is agent and resolved.is_relative_to(source.home)), None
    )
