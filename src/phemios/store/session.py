"""Remember the folder of each Antigravity session, because its transcript does not contain it."""

import json
import logging
from pathlib import Path
from time import time

from phemios.selection import Agent
from phemios.transcript import Session

from .file import write_atomic

KEEP_SECONDS: int = 30 * 24 * 60 * 60
log: logging.Logger = logging.getLogger(__name__)


def record_session(root: Path, session: Session) -> None:
    """Save the transcript path and folder when a session starts."""
    record: dict[str, str] = {"path": str(session.path), "cwd": str(session.cwd)}
    write_atomic(path=root / "started" / f"{session.id}.json", text=json.dumps(record))


def recorded_sessions(root: Path) -> dict[Path, Session]:
    """Return the sessions by transcript path. Forget old ones and those without a transcript."""
    sessions: dict[Path, Session] = {}
    for file in (root / "started").glob("*.json"):
        try:
            record: dict[str, str] = json.loads(file.read_text())
            path: Path = Path(record["path"])
            cwd: Path = Path(record["cwd"])
            changed: float = max(item.stat().st_mtime for item in (file, path) if item.exists())
        except (OSError, ValueError, KeyError, TypeError) as error:
            log.warning("Cannot read %s: %s", file, error)
            continue
        if path.exists():
            sessions[path] = Session(path=path, agent=Agent.ANTIGRAVITY, cwd=cwd)
        if changed < time() - KEEP_SECONDS:
            file.unlink()
    return sessions
