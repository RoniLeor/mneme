"""Check the login of each account without using a model."""

import json
import shlex
import subprocess
from concurrent.futures import ThreadPoolExecutor
from enum import StrEnum
from pathlib import Path

from phemios.selection import Account, Agent
from phemios.summary import agent_environment

TIMEOUT_SECONDS: int = 10
STATUS: dict[Agent, list[str]] = {
    Agent.CLAUDE: ["claude", "auth", "status"],
    Agent.CODEX: ["codex", "login", "status"],
    Agent.ANTIGRAVITY: ["agy", "login", "--status"],
}


class Login(StrEnum):
    """The login state of one account."""

    SIGNED_IN = "signed in"
    SIGNED_OUT = "sign-in needed"
    MISSING = "command not installed"
    UNKNOWN = "login not checked"


def check_logins(accounts: list[Account]) -> dict[Path, Login]:
    """Return the login state for each home folder."""
    with ThreadPoolExecutor() as pool:
        return dict(zip((account.home for account in accounts), pool.map(_check, accounts), strict=True))


def login_command(account: Account) -> str:
    """Return the shell command that signs in to this account."""
    if account.agent is Agent.ANTIGRAVITY:
        return "agy login"
    if account.agent is Agent.CODEX:
        return f"CODEX_HOME={shlex.quote(str(account.home))} codex login"
    if account.home == (Path.home() / ".claude").resolve():
        return "env -u CLAUDE_CONFIG_DIR claude auth login"
    return f"CLAUDE_CONFIG_DIR={shlex.quote(str(account.home))} claude auth login"


def _check(account: Account) -> Login:
    """Ask the agent command. Never show its output, because it can contain personal data."""
    if not account.home.is_dir():
        return Login.UNKNOWN

    try:
        result: subprocess.CompletedProcess[str] = subprocess.run(
            STATUS[account.agent],
            env=agent_environment(agent=account.agent, home=account.home),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
        if account.agent is Agent.CLAUDE:
            return Login.SIGNED_IN if json.loads(result.stdout)["loggedIn"] else Login.SIGNED_OUT
    except FileNotFoundError:
        return Login.MISSING
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return Login.UNKNOWN

    if result.returncode == 0:
        return Login.SIGNED_IN
    answer: str = (result.stdout + result.stderr).lower()
    return Login.SIGNED_OUT if "not logged in" in answer or "not signed in" in answer else Login.UNKNOWN
