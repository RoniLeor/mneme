"""Run the cheapest model through the official agent command line."""

import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from mneme.selection import Agent, select_model

ACTIVE: str = "MNEME_ACTIVE"
INSTRUCTIONS: Path = Path(__file__).with_name("instructions.md")
TIMEOUT_SECONDS: int = 180
EXTRA_PATH: str = f"{Path.home() / '.local/bin'}:/opt/homebrew/bin"
CREDENTIAL_PREFIXES: tuple[str, ...] = ("ANTHROPIC_", "CLAUDE", "CODEX_", "OPENAI_")
CODEX_FEATURES_OFF: tuple[str, ...] = (
    "apps",
    "browser_use",
    "code_mode",
    "computer_use",
    "goals",
    "hooks",
    "image_generation",
    "memories",
    "multi_agent",
    "plugins",
    "shell_tool",
    "tool_suggest",
    "unified_exec",
    "view_image",
)
CODEX_SETTINGS: tuple[str, ...] = (
    "include_apps_instructions=false",
    "include_collaboration_mode_instructions=false",
    "include_environment_context=false",
    "include_permissions_instructions=false",
    "model_reasoning_effort=low",
    "project_doc_max_bytes=0",
    "skills.include_instructions=false",
    'web_search="disabled"',
    f"model_instructions_file={json.dumps(str(INSTRUCTIONS))}",
)


class RunnerError(RuntimeError):
    """The agent command failed, so a later sweep can try again."""


def run_model(agent: Agent, home: Path, prompt: str) -> str:
    """Return the reply of the cheapest model on the subscription of this home."""
    model: str = select_model(agent=agent, home=home)
    command: list[str] = _claude(model) if agent is Agent.CLAUDE else _codex(model)
    with TemporaryDirectory(prefix="mneme-") as folder:
        try:
            result: subprocess.CompletedProcess[str] = subprocess.run(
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

    if result.returncode != 0:
        details: str = " | ".join(text.strip()[-200:] for text in (result.stderr, result.stdout))
        raise RunnerError(f"{agent} failed: {details}")
    return result.stdout


def _claude(model: str) -> list[str]:
    """Build a Claude command without tools, settings, hooks, or saved sessions."""
    return [
        *("claude", "--print", "--model", model, "--effort", "low", "--tools", ""),
        *("--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands"),
        *("--no-session-persistence", "--system-prompt-file", str(INSTRUCTIONS)),
    ]


def _codex(model: str) -> list[str]:
    """Build a read-only Codex command without tools, hooks, or saved sessions."""
    return [
        *("codex", "exec", "--model", model, "--ephemeral", "--ignore-user-config", "--ignore-rules"),
        *("--skip-git-repo-check", "--sandbox", "read-only"),
        *(part for feature in CODEX_FEATURES_OFF for part in ("--disable", feature)),
        *(part for setting in CODEX_SETTINGS for part in ("-c", setting)),
        "-",
    ]


def agent_environment(agent: Agent, home: Path) -> dict[str, str]:
    """Remove inherited logins, select the home, and stop hook recursion."""
    env: dict[str, str] = {
        name: value for name, value in os.environ.items() if not name.startswith(CREDENTIAL_PREFIXES)
    }
    env[ACTIVE] = "1"
    env["PATH"] = f"{env.get('PATH', os.defpath)}:{EXTRA_PATH}"
    if agent is Agent.CODEX:
        env["CODEX_HOME"] = str(home)
    elif home != (Path.home() / ".claude").resolve():
        env["CLAUDE_CONFIG_DIR"] = str(home)
    return env
