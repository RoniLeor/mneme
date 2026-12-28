"""Check account, model, and project selection."""

import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from phemios.selection import (
    Account,
    Agent,
    Config,
    format_config,
    load_config,
    select_account,
    select_model,
    select_project,
)

SINCE: datetime = datetime(2026, 12, 26, tzinfo=UTC)


def account(home: str | Path, agent: Agent = Agent.CLAUDE, group: str = "work") -> Account:
    """Build an account."""
    return Account(agent=agent, home=Path(home), group=group)


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/h/.claude-personal/projects/x", "claude-personal"),
        ("/h/.claude/projects/x", "claude"),
        ("/h/.claude/../elsewhere/x", None),
        ("/h/.codex/x", None),
        ("/other/x", None),
    ],
)
def test_path_selects_its_own_account(path: str, expected: str | None) -> None:
    """Similar names stay separate, and other folders or agents are ignored."""
    accounts: tuple[Account, ...] = (
        account("/h/.claude"),
        account("/h/.claude-personal"),
        account("/h/.codex", agent=Agent.CODEX),
    )

    selected: Account | None = select_account(accounts=accounts, agent=Agent.CLAUDE, path=Path(path))

    assert (selected.name if selected else None) == expected


def test_symlink_selects_real_owner(tmp_path: Path) -> None:
    """A link in one home to another home belongs to the real home."""
    root: Path = tmp_path.resolve()
    for name in ("p", "e"):
        (root / name).mkdir()
    (root / "p/link").symlink_to(root / "e")

    selected: Account | None = select_account(
        accounts=(account(root / "p"), account(root / "e")), agent=Agent.CLAUDE, path=root / "p/link/x.jsonl"
    )

    assert selected and selected.name == "e"


@pytest.mark.parametrize("other", ["/h/p", "/h/p/nested", "/x/P"])
def test_shared_home_or_name_is_rejected(other: str) -> None:
    """Two accounts cannot use one folder or one storage name."""
    with pytest.raises(ValueError, match="separate"):
        Config(since=SINCE, accounts=(account("/h/p"), account(other)))


@pytest.mark.parametrize("group", ["", "../x", "a b"])
def test_unsafe_group_is_rejected(group: str) -> None:
    """Group names are safe in commands."""
    with pytest.raises(ValueError, match="Names"):
        Config(since=SINCE, accounts=(account("/h/p", group=group),))


def test_config_is_saved_and_loaded(tmp_path: Path) -> None:
    """A saved configuration is read without changes."""
    config: Config = Config(
        since=SINCE, accounts=(account('/h "q" 😀/.claude'), account("/h/.codex", agent=Agent.CODEX))
    )
    path: Path = tmp_path / "sources.toml"
    path.write_text(format_config(config))

    assert load_config(path) == config
    assert [item.name for item in config.group("work")] == ["claude", "codex"]
    assert config.group("other") == []


def test_installed_configuration_keeps_its_format(tmp_path: Path) -> None:
    """The file of an earlier version is read, and saving it changes nothing."""
    text: str = (
        "# Sources with the same group read each other's notes.\n"
        "# Sessions that last changed before this time are never summarized.\n"
        "since = 2026-12-26T00:00:00+00:00\n\n"
        '[[sources]]\nagent = "claude"\nhome = "/h/.claude"\ngroup = "work"\n'
    )
    path: Path = tmp_path / "sources.toml"
    path.write_text(text)

    assert load_config(path) == Config(since=SINCE, accounts=(account("/h/.claude"),))
    assert format_config(load_config(path)) == text


def test_since_must_be_a_time(tmp_path: Path) -> None:
    """A text value for since is invalid."""
    path: Path = tmp_path / "sources.toml"
    path.write_text('since = "today"\nsources = []\n')

    with pytest.raises(ValueError, match="since"):
        load_config(path)


@pytest.mark.parametrize(
    ("cache", "expected"),
    [
        ('{"slug": "gpt-5.6-luna"}, {"slug": "gpt-6-luna"}, {"slug": "gpt-6.3-sol"}', "gpt-6-luna"),
        ('"gpt-6.9-luna" "gpt-6.10-luna"', "gpt-6.10-luna"),
        ("{}", "gpt-6-luna"),
        (None, "gpt-6-luna"),
    ],
)
def test_newest_luna_is_selected(tmp_path: Path, cache: str | None, expected: str) -> None:
    """Versions sort by number, with a default when none is listed."""
    if cache is not None:
        (tmp_path / "models_cache.json").write_text(cache)

    assert select_model(Agent.CODEX, tmp_path) == expected


def test_claude_uses_haiku(tmp_path: Path) -> None:
    """Claude always uses the Haiku alias."""
    assert select_model(Agent.CLAUDE, tmp_path) == "haiku"


def test_deleted_worktree_uses_repository(tmp_path: Path) -> None:
    """A deleted folder inside a repository keeps the repository memo."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    assert select_project(tmp_path / ".claude/worktrees/gone") == select_project(tmp_path)


def test_same_folder_name_has_different_slug(tmp_path: Path) -> None:
    """Two projects with one name do not share a memo."""
    slugs: set[str] = {select_project(tmp_path / parent / "app").slug for parent in ("a", "b")}

    assert len(slugs) == 2
