"""Run an agent command with the login of one home."""

import os
import subprocess
from pathlib import Path

from phemios.selection import Agent

ACTIVE: str = "PHEMIOS_ACTIVE"
TIMEOUT_SECONDS: int = 180
EXTRA_PATH: str = f"{Path.home() / '.local/bin'}:/opt/homebrew/bin"
CREDENTIALS: tuple[str, ...] = (
    "ANTHROPIC_",
    "CLAUDE",
    "CODEX_",
    "GEMINI_",
    "GOOGLE_API_KEY",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "OPENAI_",
)


class RunnerError(RuntimeError):
    """The agent command failed, so a later sweep can try again."""


def execute(
    command: list[str], agent: Agent, home: Path, folder: str, prompt: str
) -> subprocess.CompletedProcess[str]:
    """Run the command in a folder and send the prompt to its input."""
    try:
        return subprocess.run(
            command,
            input=prompt,
            env=agent_environment(agent=agent, home=home),
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RunnerError(f"{agent} did not finish: {type(error).__name__}") from error


def check(result: subprocess.CompletedProcess[str], agent: Agent) -> None:
    """Raise an error with the last output of a failed command."""
    if result.returncode != 0:
        details: str = " | ".join(text.strip()[-200:] for text in (result.stderr, result.stdout))
        raise RunnerError(f"{agent} failed: {details}")


def agent_environment(agent: Agent, home: Path) -> dict[str, str]:
    """Remove inherited logins, select the home, and stop hook recursion."""
    env: dict[str, str] = {
        name: value for name, value in os.environ.items() if not name.startswith(CREDENTIALS)
    }
    env[ACTIVE] = "1"
    env["PATH"] = f"{env.get('PATH', os.defpath)}:{EXTRA_PATH}"
    if agent is Agent.CODEX:
        env["CODEX_HOME"] = str(home)
    elif agent is Agent.CLAUDE and home != (Path.home() / ".claude").resolve():
        env["CLAUDE_CONFIG_DIR"] = str(home)
    return env
