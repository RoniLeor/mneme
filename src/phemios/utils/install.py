"""Add the Phemios hooks and the search permission to the agent settings files."""

import json
import re
import shlex
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from phemios.selection import Account, Agent
from phemios.store import write_atomic

SETTINGS: dict[Agent, str] = {
    Agent.CLAUDE: "settings.json",
    Agent.CODEX: "hooks.json",
    Agent.ANTIGRAVITY: "config/hooks.json",
}
SEARCH_RULE: re.Pattern[str] = re.compile(r"Bash\(phemios search --group [\w.-]+:\*\)")


def plan_hooks(accounts: tuple[Account, ...], executable: Path) -> dict[Path, dict[str, Any]]:
    """Return the new content of each settings file that must change. Write nothing."""
    targets: dict[Path, Account] = {}
    for account in accounts:
        if not account.home.is_dir():
            continue
        path: Path = (account.home / SETTINGS[account.agent]).resolve()
        other: Account = targets.setdefault(path, account)
        if account.agent is Agent.CLAUDE and other.group != account.group:
            raise ValueError(f"{other.home} and {account.home} use one settings file, so they need one group")

    updates: dict[Path, dict[str, Any]] = {}
    for path, account in targets.items():
        try:
            settings: dict[str, Any] = json.loads(path.read_text()) if path.exists() else {}
        except (OSError, ValueError) as error:
            raise ValueError(f"Cannot read {path}: {error}") from error
        add: Callable[[dict[str, Any], str], bool] = (
            _add_antigravity_hook if account.agent is Agent.ANTIGRAVITY else _add_hooks
        )
        changed: bool = add(settings, f"{shlex.quote(str(executable))} hook {account.agent}")
        if account.agent is Agent.CLAUDE:
            changed |= _allow_search(settings=settings, group=account.group)
        if changed:
            updates[path] = settings
    return updates


def save_hooks(updates: dict[Path, dict[str, Any]]) -> None:
    """Write the planned settings files."""
    for path, settings in updates.items():
        _save(path=path, settings=settings)


def _add_hooks(settings: dict[str, Any], command: str) -> bool:
    """Append the missing hooks and return whether the settings changed."""
    hooks: dict[str, list[dict[str, Any]]] = settings.setdefault("hooks", {})
    entry: dict[str, Any] = {"hooks": [{"type": "command", "command": command, "timeout": 10}]}
    wanted: dict[str, dict[str, Any]] = {
        "SessionStart": {"matcher": "startup|clear", **entry},
        "SessionEnd": entry,
    }
    missing: list[str] = [
        event
        for event in wanted
        if not any(
            hook.get("command") == command for group in hooks.get(event, []) for hook in group["hooks"]
        )
    ]
    for event in missing:
        hooks.setdefault(event, []).append(wanted[event])
    return bool(missing)


def _add_antigravity_hook(settings: dict[str, Any], command: str) -> bool:
    """Set the hook under its own name, and return whether the settings changed."""
    wanted: dict[str, Any] = {"SessionStart": [{"type": "command", "command": command, "timeout": 10}]}
    changed: bool = settings.get("phemios") != wanted
    settings["phemios"] = wanted
    return changed


def _allow_search(settings: dict[str, Any], group: str) -> bool:
    """Let Claude search only its own group without a question. Return whether the settings changed."""
    permissions: dict[str, Any] = settings.setdefault("permissions", {})
    current: list[str] = permissions.get("allow", [])
    rule: str = f"Bash(phemios search --group {group}:*)"
    if [item for item in current if SEARCH_RULE.fullmatch(item)] == [rule]:
        return False

    permissions["allow"] = [*(item for item in current if not SEARCH_RULE.fullmatch(item)), rule]
    return True


def _save(path: Path, settings: dict[str, Any]) -> None:
    """Replace the file, but keep its permissions and the first backup."""
    text: str = f"{json.dumps(settings, indent=2, ensure_ascii=False)}\n"
    if not path.exists():
        write_atomic(path=path, text=text)
        return

    backup: Path = path.with_name(f"{path.name}.phemios.bak")
    if not backup.exists():
        shutil.copy2(path, backup)
    mode: int = path.stat().st_mode
    write_atomic(path=path, text=text)
    path.chmod(mode)
