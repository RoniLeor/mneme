"""Check the login of each source without using a model."""

import json
import shlex
import subprocess
from concurrent.futures import ThreadPoolExecutor
from enum import StrEnum
from pathlib import Path

from mneme.selection import Agent, Source
from mneme.summary import agent_environment

TIMEOUT_SECONDS: int = 10


class Login(StrEnum):
    """The login state of one source."""

    SIGNED_IN = "signed in"
    SIGNED_OUT = "sign-in needed"
    UNKNOWN = "login not checked"


def check_logins(sources: list[Source]) -> dict[Path, Login]:
    """Return the login state for each home folder."""
    with ThreadPoolExecutor() as pool:
        return dict(zip((source.home for source in sources), pool.map(_check, sources), strict=True))


def login_command(source: Source) -> str:
    """Return the shell command that signs in to this source."""
    if source.agent is Agent.CODEX:
        return f"CODEX_HOME={shlex.quote(str(source.home))} codex login"
    if source.home == (Path.home() / ".claude").resolve():
        return "env -u CLAUDE_CONFIG_DIR claude auth login"
    return f"CLAUDE_CONFIG_DIR={shlex.quote(str(source.home))} claude auth login"


def _check(source: Source) -> Login:
    """Ask the agent command. Never show its output, because it can contain personal data."""
    if not source.home.is_dir():
        return Login.UNKNOWN

    command: list[str] = (
        ["claude", "auth", "status"] if source.agent is Agent.CLAUDE else ["codex", "login", "status"]
    )
    try:
        result: subprocess.CompletedProcess[str] = subprocess.run(
            command,
            env=agent_environment(agent=source.agent, home=source.home),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
        if source.agent is Agent.CLAUDE:
            return Login.SIGNED_IN if json.loads(result.stdout)["loggedIn"] else Login.SIGNED_OUT
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return Login.UNKNOWN

    if result.returncode == 0:
        return Login.SIGNED_IN
    return Login.SIGNED_OUT if "Not logged in" in result.stdout + result.stderr else Login.UNKNOWN
