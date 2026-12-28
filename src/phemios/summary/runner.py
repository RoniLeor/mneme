"""Run the cheapest model through the official agent command line."""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from phemios.selection import FALLBACK_HAIKU, Agent, select_model

from .antigravity import run_antigravity
from .process import check, execute

INSTRUCTIONS: Path = Path(__file__).with_name("instructions.md")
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


def run_model(agent: Agent, home: Path, prompt: str) -> str:
    """Return the reply of the cheapest model on the subscription of this home."""
    model: str = select_model(agent=agent, home=home)
    with TemporaryDirectory(prefix="phemios-") as folder:
        if agent is Agent.ANTIGRAVITY:
            instructions: str = INSTRUCTIONS.read_text()
            return run_antigravity(
                model=model, home=home, folder=folder, instructions=instructions, prompt=prompt
            )

        command: list[str] = _claude(model) if agent is Agent.CLAUDE else _codex(model)
        result: subprocess.CompletedProcess[str] = execute(
            command, agent=agent, home=home, folder=folder, prompt=prompt
        )
    check(result, agent=agent)
    return result.stdout


def _claude(model: str) -> list[str]:
    """Build a Claude command without tools, settings, hooks, or saved sessions."""
    return [
        *("claude", "--print", "--model", model, "--fallback-model", FALLBACK_HAIKU),
        *("--effort", "low", "--tools", ""),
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
