"""Check the login of each source without using a model."""

import json
import shlex
import subprocess
from concurrent.futures import ThreadPoolExecutor
from enum import StrEnum
from pathlib import Path

from phemios.selection import Agent, Source
from phemios.summary import agent_environment

TIMEOUT_SECONDS: int = 10
STATUS: dict[Agent, list[str]] = {
    Agent.CLAUDE: ["claude", "auth", "status"],
    Agent.CODEX: ["codex", "login", "status"],
    Agent.ANTIGRAVITY: ["agy", "login", "--status"],
}


class Login(StrEnum):
    """The login state of one source."""

    SIGNED_IN = "signed in"
    SIGNED_OUT = "sign-in needed"
    MISSING = "command not installed"
    UNKNOWN = "login not checked"


def check_logins(sources: list[Source]) -> dict[Path, Login]:
    """Return the login state for each home folder."""
    with ThreadPoolExecutor() as pool:
        return dict(zip((source.home for source in sources), pool.map(_check, sources), strict=True))


def login_command(source: Source) -> str:
    """Return the shell command that signs in to this source."""
    if source.agent is Agent.ANTIGRAVITY:
        return "agy login"
    if source.agent is Agent.CODEX:
        return f"CODEX_HOME={shlex.quote(str(source.home))} codex login"
    if source.home == (Path.home() / ".claude").resolve():
        return "env -u CLAUDE_CONFIG_DIR claude auth login"
    return f"CLAUDE_CONFIG_DIR={shlex.quote(str(source.home))} claude auth login"


def _check(source: Source) -> Login:
    """Ask the agent command. Never show its output, because it can contain personal data."""
    if not source.home.is_dir():
        return Login.UNKNOWN

    try:
        result: subprocess.CompletedProcess[str] = subprocess.run(
            STATUS[source.agent],
            env=agent_environment(agent=source.agent, home=source.home),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
        if source.agent is Agent.CLAUDE:
            return Login.SIGNED_IN if json.loads(result.stdout)["loggedIn"] else Login.SIGNED_OUT
    except FileNotFoundError:
        return Login.MISSING
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return Login.UNKNOWN

    if result.returncode == 0:
        return Login.SIGNED_IN
    answer: str = (result.stdout + result.stderr).lower()
    return Login.SIGNED_OUT if "not logged in" in answer or "not signed in" in answer else Login.UNKNOWN
