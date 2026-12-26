"""Select the project that a working folder belongs to."""

import subprocess
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path


@dataclass(frozen=True)
class Project:
    """A project root and its storage name."""

    root: Path

    @property
    def slug(self) -> str:
        """Return a readable name that is unique for the root."""
        return f"{self.root.name or 'root'}-{sha256(str(self.root).encode()).hexdigest()[:8]}"


def select_project(cwd: Path) -> Project:
    """Return the repository of a folder, so that all its worktrees share one memo."""
    existing: Path = next(path for path in (cwd, *cwd.parents) if path.is_dir())
    result: subprocess.CompletedProcess[str] = subprocess.run(
        ["git", "-C", str(existing), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return Project(root=cwd)

    common: Path = Path(result.stdout.strip())
    return Project(root=common.parent if common.name == ".git" else common)
