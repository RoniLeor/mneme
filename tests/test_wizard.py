"""Press real keys in the setup menus and check what is saved."""

import sys
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from prompt_toolkit.application import create_app_session
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from questionary import Choice

from mneme import cli
from mneme.selection import Agent, Config, Source, format_config, load_config, select_project
from mneme.setup import command
from mneme.setup.login import Login
from mneme.setup.wizard import choose_agents
from mneme.store import Memory
from mneme.summary import Notes

ENTER: str = "\r"
DOWN: str = "\x1b[B"
UP: str = "\x1b[A"
CTRL_C: str = "\x03"
type Press = Callable[[str], None]


@pytest.fixture
def config(tmp_path: Path) -> Path:
    """Return the configuration path."""
    return tmp_path / "sources.toml"


@pytest.fixture
def press(
    monkeypatch: pytest.MonkeyPatch, claude: Source, codex: Source, tmp_path: Path, config: Path
) -> Iterator[Press]:
    """Run the setup with typed keys inside a temporary home."""
    (claude.home / "settings.json").write_text("{}")
    (codex.home / "config.toml").touch()
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr("mneme.setup.command.shutil.which", lambda _: "/bin/mneme")
    monkeypatch.setattr(command, "is_interactive", lambda: True)
    monkeypatch.setattr(command, "check_logins", lambda sources: {s.home: Login.SIGNED_IN for s in sources})
    with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):

        def run(keys: str) -> None:
            pipe.send_text(keys)
            command.run_setup(config)

        yield run


def test_new_agents_stay_separate_by_default(
    press: Press, config: Path, claude: Source, codex: Source
) -> None:
    """Sharing always needs a choice."""
    press(ENTER + ENTER + ENTER)

    assert load_config(config).sources == (claude, codex)


def test_agents_can_share_and_separate_again(
    press: Press, config: Path, claude: Source, codex: Source
) -> None:
    """The second setup starts with the saved choice and keeps the start time."""
    press(ENTER + DOWN + ENTER + ENTER)
    shared: Config = load_config(config)
    press(ENTER + ENTER + ENTER)
    unchanged: Config = load_config(config)
    press(ENTER + UP + ENTER + ENTER)

    assert shared.sources == (claude, replace(codex, group="claude"))
    assert unchanged == shared
    assert load_config(config) == Config(since=shared.since, sources=(claude, codex))


def test_left_out_agent_stays_left_out(press: Press, config: Path, codex: Source) -> None:
    """The next setup shows the agent, but does not select it again."""
    press(" " + ENTER + ENTER)
    press(ENTER + ENTER)

    assert load_config(config).sources == (codex,)


def test_one_agent_is_required(press: Press, config: Path, claude: Source) -> None:
    """Enter with no selection does not continue."""
    press(" " + DOWN + " " + ENTER + UP + " " + ENTER + ENTER)

    assert load_config(config).sources == (claude,)


@pytest.mark.parametrize("keys", [CTRL_C, ENTER + CTRL_C, ENTER + ENTER + "n", ENTER + ENTER + CTRL_C])
def test_stopped_setup_changes_nothing(press: Press, config: Path, claude: Source, keys: str) -> None:
    """A refusal or Ctrl-C at any step writes no file."""
    with pytest.raises(SystemExit, match="Nothing changed"):
        press(keys)

    assert not config.exists()
    assert (claude.home / "settings.json").read_text() == "{}"
    assert not (claude.home / "settings.json.mneme.bak").exists()


def test_renamed_group_is_kept(press: Press, config: Path, claude: Source, codex: Source) -> None:
    """A second setup keeps a group name that a person changed."""
    named: tuple[Source, ...] = (replace(claude, group="enterprise"), replace(codex, group="enterprise"))
    config.write_text(format_config(Config(since=datetime(2026, 1, 1, tzinfo=UTC), sources=named)))

    press(ENTER + ENTER + ENTER)
    assert load_config(config).sources == named

    press(ENTER + UP + ENTER + ENTER)
    assert load_config(config).sources == (named[0], codex)


def test_group_name_cannot_join_codex_by_accident(press: Press, config: Path, claude: Source) -> None:
    """A Claude group with the name of a Codex folder would share its notes."""
    named: Source = replace(claude, group="codex")
    config.write_text(format_config(Config(since=datetime(2026, 1, 1, tzinfo=UTC), sources=(named,))))

    with pytest.raises(SystemExit, match="group of Claude is named codex"):
        press(" " + DOWN + " " + UP + " " + ENTER)


@pytest.mark.parametrize(
    ("keys", "codex_group", "group"),
    [
        (ENTER + ENTER, "codex", "antigravity"),
        (ENTER + DOWN + ENTER, "codex", "claude"),
        (ENTER + DOWN + DOWN + ENTER, "codex", "codex"),
        (DOWN + ENTER + DOWN + ENTER, "claude", "claude"),
    ],
)
def test_antigravity_can_join_any_group(
    press: Press,
    config: Path,
    claude: Source,
    codex: Source,
    antigravity: Source,
    keys: str,
    codex_group: str,
    group: str,
) -> None:
    """The third agent can stay alone, join one agent, or join both."""
    press(ENTER + keys + ENTER)

    expected: tuple[Source, ...] = (
        claude,
        replace(codex, group=codex_group),
        replace(antigravity, group=group),
    )
    assert load_config(config).sources == expected


def test_missing_command_is_named(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], press: Press, antigravity: Source
) -> None:
    """The person learns which program writes the notes."""
    monkeypatch.setattr(command, "check_logins", lambda sources: {s.home: Login.MISSING for s in sources})

    press(ENTER + ENTER + ENTER + ENTER)

    assert "Install the `agy` command" in capsys.readouterr().out


def test_missing_configured_home_is_kept(press: Press, config: Path, claude: Source, tmp_path: Path) -> None:
    """A folder on a disconnected disk stays in the configuration."""
    missing: Source = Source(agent=Agent.CLAUDE, home=tmp_path.resolve() / "disk/.claude-x", group="claude-x")
    config.write_text(
        format_config(Config(since=datetime(2026, 1, 1, tzinfo=UTC), sources=(claude, missing)))
    )

    press(ENTER + ENTER)

    assert load_config(config).sources == (claude, missing)


def test_unsafe_folder_name_stops_setup(press: Press, config: Path, tmp_path: Path) -> None:
    """A folder name that cannot be used gives a clear message."""
    (tmp_path / ".claude copy/projects").mkdir(parents=True)
    (tmp_path / ".claude copy/settings.json").write_text("{}")

    with pytest.raises(SystemExit, match="Names use .* Nothing changed"):
        press(ENTER + ENTER)
    assert not config.exists()


def test_broken_files_are_named(press: Press, config: Path, claude: Source) -> None:
    """The message says which file a person must correct."""
    (claude.home / "settings.json").write_text("{broken")
    with pytest.raises(SystemExit, match="settings.json.*Nothing changed"):
        press(ENTER + ENTER)

    config.write_text("sources = 1")
    with pytest.raises(SystemExit, match="Cannot read .*sources.toml"):
        press("")


def test_review_and_next_steps_are_shown(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], press: Press
) -> None:
    """The person sees groups, agent files, the permission, and a missing login."""
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setattr(command, "check_logins", lambda sources: {s.home: Login.SIGNED_OUT for s in sources})

    press(ENTER + DOWN + ENTER + ENTER)

    output: str = capsys.readouterr().out
    assert "✻ Claude  +  >_ Codex  shared memory" in output
    assert "~/.claude/settings.json" in output and "~/.codex/hooks.json" in output
    assert "Sign in to Claude:\n      env -u CLAUDE_CONFIG_DIR claude auth login" in output
    assert "can then search its own and shared memory" in output
    assert "type /hooks" in output


def test_second_setup_shows_no_files(capsys: pytest.CaptureFixture[str], press: Press) -> None:
    """An unchanged setup does not say that it changes agent files."""
    press(ENTER + ENTER + ENTER)
    assert ".mneme.bak" in capsys.readouterr().out

    press(ENTER + ENTER + ENTER)
    assert ".mneme.bak" not in capsys.readouterr().out


def test_interrupted_login_check_changes_nothing(
    monkeypatch: pytest.MonkeyPatch, press: Press, config: Path
) -> None:
    """Ctrl-C before the first question also stops without a traceback."""

    def interrupt(sources: list[Source]) -> dict[Path, Login]:
        raise KeyboardInterrupt

    monkeypatch.setattr(command, "check_logins", interrupt)
    with pytest.raises(SystemExit, match="Nothing changed"):
        press("")
    assert not config.exists()


@pytest.mark.parametrize("login", Login)
def test_only_a_login_problem_is_shown(monkeypatch: pytest.MonkeyPatch, claude: Source, login: Login) -> None:
    """A signed-in agent needs no remark."""
    shown: list[str] = []

    def pick(message: str, choices: list[Choice]) -> list[Source]:
        shown.append(str(choices[0].title))
        return [claude]

    monkeypatch.setattr("mneme.setup.wizard.pick_many", pick)
    choose_agents(sources=[claude], current=(), logins={claude.home: login})

    assert (login in shown[0]) is (login is not Login.SIGNED_IN)


@pytest.mark.parametrize(("choice", "shared"), [(DOWN, True), ("", False)])
def test_search_follows_the_choice(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    press: Press,
    config: Path,
    tmp_path: Path,
    choice: str,
    shared: bool,
) -> None:
    """Search includes Codex only when a person shared it with Claude."""
    for name in ("claude", "codex"):
        notes: Notes = Notes(session=f"# Lock in {name}", project="p")
        Memory(tmp_path / "data" / name).save(select_project(tmp_path), session="one", notes=notes)
    press(ENTER + choice + ENTER + ENTER)
    capsys.readouterr()
    monkeypatch.setattr(cli, "CONFIG", config)
    monkeypatch.setattr(cli, "DATA", tmp_path / "data")
    monkeypatch.setattr(sys, "argv", ["mneme", "search", "--group", "claude", "lock"])

    cli.main()

    output: str = capsys.readouterr().out
    assert "Lock in claude" in output and ("Lock in codex" in output) is shared
