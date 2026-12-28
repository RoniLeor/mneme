"""Check that hooks are added without damage to settings."""

import json
import shlex
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from phemios.install import plan_hooks, save_hooks
from phemios.selection import Agent, Source


def install_hooks(sources: tuple[Source, ...], executable: Path) -> list[Path]:
    """Plan and save, then return the changed files."""
    updates: dict[Path, dict[str, Any]] = plan_hooks(sources=sources, executable=executable)
    save_hooks(updates)
    return list(updates)


def test_install_keeps_settings_and_runs_once(claude: Source, codex: Source) -> None:
    """Existing hooks stay, a backup is saved, and a repeat changes nothing."""
    settings: Path = claude.home / "settings.json"
    original: dict[str, Any] = {"model": "opus", "hooks": {"SessionStart": [{"hooks": []}]}}
    settings.write_text(json.dumps(original))

    first: list[Path] = install_hooks((claude, codex), Path("/bin/phemios"))
    second: list[Path] = install_hooks((claude, codex), Path("/bin/phemios"))

    updated: dict[str, Any] = json.loads(settings.read_text())
    assert (len(first), second) == (2, [])
    assert updated["model"] == "opus"
    assert updated["hooks"]["SessionStart"][0] == {"hooks": []}
    assert len(updated["hooks"]["SessionStart"]) == 2
    assert json.loads((claude.home / "settings.json.phemios.bak").read_text()) == original


def test_antigravity_hook_is_set_once(antigravity: Source) -> None:
    """Other hooks stay, and an old Phemios command is replaced."""
    settings: Path = antigravity.home / "config/hooks.json"
    settings.parent.mkdir()
    settings.write_text('{"lint": {"Stop": []}, "phemios": {"SessionStart": []}}')

    first: list[Path] = install_hooks(sources=(antigravity,), executable=Path("/bin/phemios"))
    second: list[Path] = install_hooks(sources=(antigravity,), executable=Path("/bin/phemios"))

    hook: dict[str, Any] = {"type": "command", "command": "/bin/phemios hook antigravity", "timeout": 10}
    assert (first, second) == ([settings], [])
    assert json.loads(settings.read_text()) == {"lint": {"Stop": []}, "phemios": {"SessionStart": [hook]}}


def test_shared_settings_file_is_updated_once(codex: Source, tmp_path: Path) -> None:
    """Two Codex homes can link to one hooks file."""
    other: Source = Source(agent=Agent.CODEX, home=tmp_path / "codex2", group="other")
    other.home.mkdir()
    (codex.home / "hooks.json").write_text("{}")
    (other.home / "hooks.json").symlink_to(codex.home / "hooks.json")

    install_hooks(sources=(codex, other), executable=Path("/bin/phemios"))

    assert (other.home / "hooks.json").is_symlink()
    assert len(json.loads((codex.home / "hooks.json").read_text())["hooks"]["SessionEnd"]) == 1


def test_each_claude_may_search_only_its_group(claude: Source, codex: Source) -> None:
    """A new group replaces the old Phemios rule, and other rules stay."""
    settings: Path = claude.home / "settings.json"
    settings.write_text(
        '{"permissions": {"allow": ["Bash(ls:*)", "Bash(phemios search:*)"], "deny": ["Read(x)"]}}'
    )

    install_hooks(sources=(claude, codex), executable=Path("/bin/phemios"))
    renamed: Source = replace(claude, group="enterprise")
    changed: list[Path] = install_hooks(sources=(renamed, codex), executable=Path("/bin/phemios"))

    assert changed == [settings]
    assert json.loads(settings.read_text())["permissions"] == {
        "allow": ["Bash(ls:*)", "Bash(phemios search:*)", "Bash(phemios search --group enterprise:*)"],
        "deny": ["Read(x)"],
    }
    assert "permissions" not in json.loads((codex.home / "hooks.json").read_text())


def test_one_settings_file_cannot_serve_two_groups(claude: Source, tmp_path: Path) -> None:
    """Linked settings would allow each Claude to search the other group."""
    other: Source = Source(agent=Agent.CLAUDE, home=tmp_path / "claude2", group="other")
    other.home.mkdir()
    (claude.home / "settings.json").write_text("{}")
    (other.home / "settings.json").symlink_to(claude.home / "settings.json")

    with pytest.raises(ValueError, match="one settings file"):
        plan_hooks(sources=(claude, other), executable=Path("/bin/phemios"))


def test_invalid_settings_change_nothing(claude: Source, codex: Source) -> None:
    """All files are checked before the first change."""
    (claude.home / "settings.json").write_text("{}")
    (codex.home / "hooks.json").write_text("{broken")

    with pytest.raises(ValueError):
        install_hooks(sources=(claude, codex), executable=Path("/bin/phemios"))

    assert (claude.home / "settings.json").read_text() == "{}"


def test_install_skips_missing_home_and_keeps_mode(claude: Source, tmp_path: Path) -> None:
    """A home can be missing, and file permissions stay the same."""
    missing: Source = Source(agent=Agent.CODEX, home=tmp_path / "missing", group="other")
    settings: Path = claude.home / "settings.json"
    settings.write_text("{}")
    settings.chmod(0o644)

    assert install_hooks(sources=(claude, missing), executable=Path("/it's/phemios")) == [settings]
    command: str = json.loads(settings.read_text())["hooks"]["SessionEnd"][0]["hooks"][0]["command"]
    assert shlex.split(command) == ["/it's/phemios", "hook", "claude"]
    assert settings.stat().st_mode & 0o777 == 0o644
