"""Run Antigravity without tools, then delete the conversation that it always saves."""

import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any
from uuid import UUID

from phemios.selection import Agent

from .process import RunnerError, check, execute

ACTIONS: tuple[str, ...] = ("command", "read_file", "write_file", "read_url", "execute_url", "mcp")
SETTINGS: dict[str, Any] = {"permissions": {"deny": [f"{action}(*)" for action in ACTIONS]}}
# This agent has only these instructions. The denied actions protect if a later version ignores `tools`.
AGENT: str = """---
name: phemios
description: Writes session notes.
tools: []
excludeDefaultComponents: true
subagent: false
commandExecutionPolicy: "off"
---
"""
log: logging.Logger = logging.getLogger(__name__)


def run_antigravity(model: str, home: Path, folder: str, instructions: str, prompt: str) -> str:
    """Return the reply of the model."""
    agents: Path = Path(folder) / ".agents/agents"
    agents.mkdir(parents=True)
    (agents / "phemios.md").write_text(AGENT + instructions)
    # The time limit is below the limit of `execute`, so the command still reports its conversation.
    command: list[str] = [
        *("agy", "--model", model, "--agent", "phemios", "--settings", json.dumps(SETTINGS)),
        *("--no-server", "--disable-slash-commands", "--print-timeout", "150s"),
        *("--log-file", str(Path(folder) / "agy.log")),
        *("--input-format", "stream-json", "--output-format", "stream-json", "--print="),
    ]
    message: dict[str, Any] = {"event": "user", "message": {"content": prompt}}
    result: subprocess.CompletedProcess[str] = execute(
        command, agent=Agent.ANTIGRAVITY, home=home, folder=folder, prompt=f"{json.dumps(message)}\n"
    )
    reply: dict[str, Any] = _result(result.stdout)
    if reply.get("conversation_id"):
        _delete_conversation(name=reply["conversation_id"], home=home, folder=folder)
    check(result, agent=Agent.ANTIGRAVITY)
    text: Any = reply.get("response")
    if reply.get("status") != "SUCCESS" or not isinstance(text, str):
        raise RunnerError(f"antigravity failed: {reply.get('error') or 'no result'}")
    return text


def _result(output: str) -> dict[str, Any]:
    """Return the last event, or an empty result when the command stopped early."""
    try:
        result: Any = json.loads(output.strip().split("\n")[-1])["result"]
    except (IndexError, KeyError, TypeError, ValueError):
        return {}
    return result if isinstance(result, dict) else {}


def _delete_conversation(name: str, home: Path, folder: str) -> None:
    """Delete one conversation. The official command keeps the transcript, so remove that too."""
    command: list[str] = ["agy", "conversations", "clean", "--yes", name]
    try:
        if str(UUID(name)) != name:
            raise ValueError(f"unexpected conversation name: {name}")
        try:
            check(
                execute(command, agent=Agent.ANTIGRAVITY, home=home, folder=folder, prompt=""),
                agent=Agent.ANTIGRAVITY,
            )
        finally:
            shutil.rmtree(home / "antigravity-cli/brain" / name)
    except (AttributeError, OSError, RunnerError, ValueError) as error:
        log.warning("Cannot delete the Antigravity conversation of Phemios: %s", error)
