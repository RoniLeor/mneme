"""Respond to a session start from Antigravity, which has its own event format."""

import json
from pathlib import Path
from typing import Any

from phemios.hook import handle_event
from phemios.selection import Account, Agent, Config, select_account
from phemios.store import record_session
from phemios.transcript import Session


def handle_antigravity(event: dict[str, Any], config: Config, data: Path) -> str:
    """Record the session folder and return the context as an extra step for the model."""
    folders: list[str | None] = [event.get("cwd"), *(event.get("workspacePaths") or [])]
    folder: str | None = next((path for path in folders if path and path.startswith("/")), None)
    transcript: str | None = event.get("transcriptPath")
    is_subagent: bool = event.get("rootConversationId") not in (None, event.get("conversationId"))
    if not transcript or not folder or is_subagent:
        return ""

    path: Path = Path(transcript).resolve()
    account: Account | None = select_account(accounts=config.accounts, agent=Agent.ANTIGRAVITY, path=path)
    if account is None:
        return ""

    session: Session = Session(path=path, agent=Agent.ANTIGRAVITY, cwd=Path(folder))
    record_session(root=data / account.name, session=session)
    start: dict[str, Any] = {"hook_event_name": "SessionStart", "transcript_path": transcript, "cwd": folder}
    context: str = handle_event(agent=Agent.ANTIGRAVITY, event=start, config=config, data=data)
    return json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": context}}]}) if context else ""
