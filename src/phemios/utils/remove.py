"""Remove the Phemios hooks and the search permission from the agent settings files."""

import json
import shlex
from pathlib import Path
from typing import Any

from phemios.selection import Account, Agent
from phemios.utils.install import SEARCH_RULE, SETTINGS


def plan_removal(accounts: list[Account]) -> dict[Path, dict[str, Any]]:
    """Return the new content of each settings file that must change. Write nothing."""
    updates: dict[Path, dict[str, Any]] = {}
    for account in accounts:
        path: Path = (account.home / SETTINGS[account.agent]).resolve()
        if not path.exists():
            continue
        try:
            settings: dict[str, Any] = json.loads(path.read_text())
            if account.agent is Agent.ANTIGRAVITY:
                changed: bool = settings.pop("phemios", None) is not None
            else:
                changed = _remove_hooks(settings) | _remove_permission(settings)
        except (OSError, ValueError, AttributeError, TypeError) as error:
            raise ValueError(f"Cannot read {path}: {error}") from error
        if changed:
            updates[path] = settings
    return updates


def _remove_hooks(settings: dict[str, Any]) -> bool:
    """Remove only Phemios hooks and what they leave empty. Return whether the settings changed."""
    events: dict[str, list[dict[str, Any]]] = settings.get("hooks", {})
    changed: bool = False
    for event, groups in list(events.items()):
        kept: list[dict[str, Any]] = []
        for group in groups:
            hooks: list[dict[str, Any]] = group.get("hooks", [])
            others: list[dict[str, Any]] = [hook for hook in hooks if not _is_phemios(hook)]
            if len(others) == len(hooks):
                kept.append(group)
            elif others:
                kept.append({**group, "hooks": others})
        if kept == groups:
            continue
        changed = True
        events[event] = kept
        if not kept:
            del events[event]
    if changed and not events:
        del settings["hooks"]
    return changed


def _is_phemios(hook: dict[str, Any]) -> bool:
    """Return whether the hook runs only Phemios. A longer command belongs to the user."""
    try:
        words: list[str] = shlex.split(hook.get("command", ""))
    except ValueError:
        return False
    match words:
        case [program, "hook", agent]:
            return Path(program).name == "phemios" and agent in list(Agent)
        case _:
            return False


def _remove_permission(settings: dict[str, Any]) -> bool:
    """Remove the search rule and what it leaves empty. Return whether the settings changed."""
    permissions: dict[str, Any] = settings.get("permissions", {})
    rules: list[str] = permissions.get("allow", [])
    kept: list[str] = [rule for rule in rules if not SEARCH_RULE.fullmatch(rule)]
    if kept == rules:
        return False

    permissions["allow"] = kept
    if not kept:
        del permissions["allow"]
    if not permissions:
        del settings["permissions"]
    return True
