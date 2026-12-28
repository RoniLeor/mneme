"""Summarize the finished sessions of one account."""

import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from time import time

from phemios.selection import Account, Agent, Project, select_project
from phemios.store import (
    Lesson,
    Memory,
    Progress,
    ProgressLog,
    learn,
    load_lessons,
    recorded_sessions,
    save_lessons,
    try_lock,
)
from phemios.summary import (
    Notes,
    ReplyError,
    RunnerError,
    build_prompt,
    parse_reply,
    parse_requests,
    run_model,
)
from phemios.transcript import Batch, Session, find_sessions, open_session, read_batch

type Runner = Callable[[Agent, Path, str], str]

IDLE_SECONDS: int = 30 * 60
MAX_CALLS: int = 5
MAX_FAILURES: int = 2
BATCH_LIMIT: int = 100_000
MINIMUM_TEXT: dict[Agent, int] = {Agent.CLAUDE: 1_500, Agent.CODEX: 6_000, Agent.ANTIGRAVITY: 6_000}
log: logging.Logger = logging.getLogger(__name__)


def sweep(
    account: Account, since: datetime, root: Path, ended: Path | None = None, runner: Runner = run_model
) -> int:
    """Summarize waiting text and return the number of model calls."""
    with try_lock(root / ".lock") as locked:
        if not locked:
            return 0
        progress: ProgressLog = ProgressLog(root / "progress.json")
        recorded: dict[Path, Session] = recorded_sessions(root)
        calls: int = 0
        for path in _finished(account=account, since=since, ended=ended, recorded=list(recorded)):
            if calls >= MAX_CALLS:
                break
            try:
                session: Session | None = recorded.get(path) or open_session(path=path, agent=account.agent)
                if session:
                    calls += _summarize(
                        session=session,
                        home=account.home,
                        memory=Memory(root),
                        progress=progress,
                        runner=runner,
                        budget=MAX_CALLS - calls,
                    )
            except (OSError, ValueError) as error:
                log.warning("%s: %s", path, error)
        return calls


def _finished(account: Account, since: datetime, ended: Path | None, recorded: list[Path]) -> list[Path]:
    """Return the sessions that ended or became idle. Antigravity has only recorded sessions."""
    found: list[tuple[float, Path]] = sorted((path.stat().st_mtime, path) for path in recorded)
    if account.agent is not Agent.ANTIGRAVITY:
        found = find_sessions(home=account.home, agent=account.agent)
    idle_before: float = time() - IDLE_SECONDS
    return [
        path
        for changed, path in found
        if changed >= since.timestamp() and (changed <= idle_before or path == ended)
    ]


def _summarize(
    session: Session, home: Path, memory: Memory, progress: ProgressLog, runner: Runner, budget: int
) -> int:
    """Merge the new text of one session and return the number of model calls."""
    project: Project | None = None
    for call in range(budget):
        current: Progress = progress.get(session.path)
        batch: Batch = read_batch(session=session, offset=current.offset, limit=BATCH_LIMIT)
        if len(batch.text) < MINIMUM_TEXT[session.agent]:
            return call

        project = project or select_project(session.cwd)
        notes: Notes = memory.load(project=project, session=session.id)
        lessons: list[Lesson] = load_lessons(memory.root)
        prompt: str = build_prompt(notes=notes, known=[lesson.text for lesson in lessons], text=batch.text)
        try:
            reply: str = runner(session.agent, home, prompt)
            memory.save(project=project, session=session.id, notes=parse_reply(reply))
            save_lessons(
                root=memory.root,
                lessons=learn(lessons=lessons, requests=parse_requests(reply), session=session.id),
            )
        except (OSError, RunnerError) as error:
            log.warning("%s: %s", session.id, error)
            return call + 1
        except ReplyError as error:
            log.warning("%s: %s", session.id, error)
            failures: int = current.failures + 1
            skipped: bool = failures >= MAX_FAILURES
            progress.set(
                session.path, Progress(offset=batch.end) if skipped else Progress(current.offset, failures)
            )
            return call + 1

        progress.set(session.path, Progress(offset=batch.end))
        log.info("%s: summarized %d characters", session.id, len(batch.text))
    return budget
