"""Press real keys in the setup and check what is saved."""

import sys
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from prompt_toolkit.application import create_app_session
from prompt_toolkit.data_structures import Size
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from phemios import cli
from phemios.selection import Account, Agent, Config, format_config, load_config, select_project
from phemios.setup import command
from phemios.setup.login import Login
from phemios.setup.page import Drawing, Key
from phemios.setup.screen import Screen
from phemios.setup.wizard import merge_accounts
from phemios.store import Memory
from phemios.summary import Notes

ENTER: str = "\r"
UP: str = "\x1b[A"
DOWN: str = "\x1b[B"
RIGHT: str = "\x1b[C"
LEFT: str = "\x1b[D"
ESCAPE: str = "\x1b"
CTRL_C: str = "\x03"
# The options are Off, Own, Work, and Personal. A new agent starts with Own. Then go to the next agent.
OFF: str = LEFT + DOWN
OWN: str = DOWN
WORK: str = RIGHT + DOWN
PERSONAL: str = RIGHT * 2 + DOWN
SAVE: str = ENTER + ENTER
LONG_AGO: datetime = datetime(2026, 1, 1, tzinfo=UTC)
type Press = Callable[[str], None]


@pytest.fixture
def config(tmp_path: Path) -> Path:
    """Return the configuration path."""
    return tmp_path / "sources.toml"


@pytest.fixture
def press(
    monkeypatch: pytest.MonkeyPatch, claude: Account, codex: Account, tmp_path: Path, config: Path
) -> Iterator[Press]:
    """Run the setup with typed keys inside a temporary home."""
    (claude.home / "settings.json").write_text("{}")
    (codex.home / "config.toml").touch()
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr("phemios.setup.command.shutil.which", lambda _: "/bin/phemios")
    monkeypatch.setattr(command, "is_interactive", lambda: True)
    monkeypatch.setattr(
        command, "check_logins", lambda accounts: {account.home: Login.SIGNED_IN for account in accounts}
    )
    with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):

        def run(keys: str) -> None:
            pipe.send_text(keys)
            command.run_setup(path=config, data=tmp_path / "data")

        yield run


def test_new_agents_stay_separate_by_default(
    press: Press, config: Path, claude: Account, codex: Account
) -> None:
    """Sharing always needs a choice."""
    press(SAVE)

    assert load_config(config).accounts == (claude, codex)


def test_last_line_says_how_to_start(press: Press, capsys: pytest.CaptureFixture[str]) -> None:
    """Each agent is named once, after all other steps."""
    press(SAVE)

    assert capsys.readouterr().out.endswith(
        "\n  Open Claude or Codex and work as usual.\n  Your next session will remember this one.\n\n"
    )


def test_work_and_personal_never_mix(
    press: Press, config: Path, claude: Account, codex: Account, tmp_path: Path
) -> None:
    """Two accounts of each agent use two memories."""
    homes: list[Path] = [tmp_path.resolve() / name for name in (".claude-home", ".codex-home")]
    (homes[0] / "projects").mkdir(parents=True)
    (homes[0] / "settings.json").write_text("{}")
    (homes[1] / "sessions").mkdir(parents=True)
    (homes[1] / "config.toml").touch()

    press(WORK + PERSONAL + WORK + PERSONAL + SAVE)

    saved: Config = load_config(config)
    assert [account.home for account in saved.group("work")] == [claude.home, codex.home]
    assert [account.home for account in saved.group("personal")] == homes


def test_agents_can_share_and_separate_again(
    press: Press, config: Path, claude: Account, codex: Account
) -> None:
    """The second setup starts with the saved choice and keeps the start time."""
    press(WORK + WORK + SAVE)
    shared: Config = load_config(config)
    press(SAVE)
    unchanged: Config = load_config(config)
    press((LEFT + DOWN) * 2 + SAVE)

    assert shared.accounts == (replace(claude, group="work"), replace(codex, group="work"))
    assert unchanged == shared
    assert load_config(config) == Config(since=shared.since, accounts=(claude, codex))


@pytest.mark.parametrize("back", [ESCAPE, DOWN + ENTER])
def test_back_keeps_the_choices(
    press: Press, config: Path, claude: Account, codex: Account, back: str
) -> None:
    """A person can return from the review and change one agent."""
    press(WORK + WORK + ENTER + back + LEFT + SAVE)

    assert load_config(config).accounts == (replace(claude, group="work"), codex)


def test_left_out_agent_stays_left_out(press: Press, config: Path, codex: Account) -> None:
    """The next setup shows the agent, but does not select it again."""
    press(OFF + SAVE)
    press(SAVE)

    assert load_config(config).accounts == (codex,)


def test_one_agent_is_required(press: Press, config: Path, claude: Account) -> None:
    """Enter does not continue when every agent is off."""
    press(OFF + OFF + ENTER + UP + RIGHT + SAVE)

    assert load_config(config).accounts == (claude,)


@pytest.mark.parametrize("keys", ["", WORK, ENTER, ENTER + DOWN])
def test_stopped_setup_changes_nothing(press: Press, config: Path, claude: Account, keys: str) -> None:
    """Ctrl-C at any step writes no file."""
    with pytest.raises(SystemExit, match="Nothing changed"):
        press(keys + CTRL_C)

    assert not config.exists()
    assert (claude.home / "settings.json").read_text() == "{}"
    assert not (claude.home / "settings.json.phemios.bak").exists()


def test_cancel_changes_nothing(press: Press, config: Path) -> None:
    """The last menu has a way out."""
    with pytest.raises(SystemExit, match="Nothing changed"):
        press(ENTER + DOWN * 2 + ENTER)

    assert not config.exists()


def test_renamed_group_is_kept(press: Press, config: Path, claude: Account, codex: Account) -> None:
    """A second setup keeps a group name that a person changed."""
    named: tuple[Account, ...] = (replace(claude, group="team"), replace(codex, group="team"))
    config.write_text(format_config(Config(since=LONG_AGO, accounts=named)))

    press(SAVE)
    assert load_config(config).accounts == named

    press(DOWN + LEFT * 3 + SAVE)
    assert load_config(config).accounts == (named[0], codex)


def test_own_memory_never_joins_an_old_shared_group(
    press: Press, config: Path, claude: Account, codex: Account
) -> None:
    """Older versions named a shared group after an agent."""
    old: tuple[Account, ...] = (claude, replace(codex, group="claude"))
    config.write_text(format_config(Config(since=LONG_AGO, accounts=old)))

    press(SAVE)
    kept: tuple[Account, ...] = load_config(config).accounts
    press(LEFT * 3 + SAVE)
    separated: tuple[Account, ...] = load_config(config).accounts

    assert {account.group for account in kept} == {"claude-shared"}
    assert [account.group for account in separated] == ["claude", "claude-shared"]


def test_new_agent_never_joins_a_group_with_its_name(claude: Account, codex: Account) -> None:
    """The saved group gets a new name, and the new agent keeps its own."""
    saved: Account = replace(codex, group="claude")

    assert merge_accounts(found=[claude], current=(saved,)) == [claude, replace(codex, group="claude-shared")]


def test_renamed_group_never_joins_another(claude: Account, codex: Account) -> None:
    """The new name must be free."""
    current: tuple[Account, ...] = (replace(claude, group="claude-shared"), replace(codex, group="claude"))

    assert [account.group for account in merge_accounts(found=[], current=current)] == [
        "claude-shared",
        "claude-shared-shared",
    ]


def test_all_three_agents_can_share(
    press: Press, config: Path, claude: Account, codex: Account, antigravity: Account
) -> None:
    """The third agent gets the same choices."""
    press(WORK * 3 + SAVE)

    assert load_config(config).group("work") == [
        replace(account, group="work") for account in (claude, codex, antigravity)
    ]


def test_missing_command_is_named(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], press: Press, antigravity: Account
) -> None:
    """The person learns which program writes the notes."""
    monkeypatch.setattr(
        command, "check_logins", lambda accounts: {account.home: Login.MISSING for account in accounts}
    )

    press(SAVE)

    assert "Install the `agy` command" in capsys.readouterr().out


def test_missing_configured_home_is_kept(press: Press, config: Path, claude: Account, tmp_path: Path) -> None:
    """A folder on a disconnected disk stays in the configuration."""
    missing: Account = Account(
        agent=Agent.CLAUDE, home=tmp_path.resolve() / "disk/.claude-x", group="claude-x"
    )
    config.write_text(format_config(Config(since=LONG_AGO, accounts=(claude, missing))))

    press(SAVE)

    assert load_config(config).accounts == (claude, missing)


@pytest.fixture
def shown(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record the text of the page after each key."""
    texts: list[str] = []
    press_key: Callable[[Screen[object], Key], None] = Screen._press

    def record(screen: Screen[object], key: Key) -> None:
        press_key(screen, key)
        drawing: Drawing = screen.page.draw(Size(rows=40, columns=80), seconds=0)
        texts.append("\n".join("".join(text for _, text in line) for line in drawing.body + drawing.footer))

    monkeypatch.setattr(Screen, "_press", record)
    return texts


def test_unsafe_folder_name_returns_to_the_list(
    press: Press, config: Path, claude: Account, tmp_path: Path, shown: list[str]
) -> None:
    """The person can leave out the folder and continue."""
    (tmp_path / ".claude copy/projects").mkdir(parents=True)
    (tmp_path / ".claude copy/settings.json").write_text("{}")

    press(ENTER + DOWN + OFF + OFF + SAVE)

    assert "Names use" in shown[0] and "Choose a memory" in shown[0] and "Names use" not in shown[1]
    assert load_config(config).accounts == (claude,)


def test_broken_files_are_named(press: Press, config: Path, claude: Account, shown: list[str]) -> None:
    """The message says which file a person must correct."""
    (claude.home / "settings.json").write_text("{broken")
    with pytest.raises(SystemExit, match="Nothing changed"):
        press(ENTER + CTRL_C)
    assert "Cannot read" in shown[0] and "settings.json" in shown[0]

    config.write_text("sources = 1")
    with pytest.raises(SystemExit, match="Cannot read .*sources.toml"):
        press("")


def test_review_and_next_steps_are_shown(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], press: Press, shown: list[str]
) -> None:
    """The person sees the groups, agent files, the permission, and a missing login."""
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setattr(
        command, "check_logins", lambda accounts: {account.home: Login.SIGNED_OUT for account in accounts}
    )

    press(WORK + WORK + SAVE)

    output: str = capsys.readouterr().out
    review: str = shown[4]
    assert "Codex shares notes with Claude." in shown[3] and "sign-in needed" in shown[3]
    assert "☾ Work memory      ✻ Claude  +  >_ Codex\n" in review
    assert "~/.claude/settings.json" in review and "~/.codex/hooks.json" in review
    assert "can then search its own and shared memory" in review and "notes move" not in review
    assert "☾ Work memory      ✻ Claude  +  >_ Codex\n" in output and "type /hooks" in output
    assert "Sign in to Claude:\n      env -u CLAUDE_CONFIG_DIR claude auth login" in output


def save_note(root: Path, project: Path) -> None:
    """Write the note of one session."""
    notes: Notes = Notes(session=f"# Lock in {root.name}", project="p")
    Memory(root).save(select_project(project), session="one", notes=notes)


def test_second_setup_shows_only_changes(
    press: Press, shown: list[str], antigravity: Account, tmp_path: Path
) -> None:
    """The review names agents whose earlier notes move, and no unchanged files."""
    save_note(tmp_path / "data/codex", project=tmp_path)
    press(DOWN * 2 + OFF + SAVE)
    assert ".phemios.bak" in shown[-1]

    press(DOWN + PERSONAL + SAVE)
    assert "Antigravity   new " in shown[-3]
    assert "notes move too: Codex." in shown[-1] and ".phemios.bak" not in shown[-1]


def test_returning_agent_with_notes_is_named(press: Press, shown: list[str], tmp_path: Path) -> None:
    """An agent that was left out can bring old personal notes into the work memory."""
    save_note(tmp_path / "data/codex", project=tmp_path)
    press(WORK + OFF + SAVE)
    press(DOWN + RIGHT * 2 + SAVE)

    assert "notes move too: Codex." in shown[-1]


def test_linked_settings_return_to_the_list(
    press: Press, config: Path, claude: Account, codex: Account, tmp_path: Path, shown: list[str]
) -> None:
    """Accounts with one settings file cannot be separate. The message goes away after the answer."""
    other: Path = tmp_path / ".claude-home"
    (other / "projects").mkdir(parents=True)
    (other / "settings.json").symlink_to(claude.home / "settings.json")

    press(WORK + PERSONAL + ENTER + UP + LEFT + SAVE)

    assert "need one group" in shown[5] and "need one group" not in shown[6]
    assert [account.group for account in load_config(config).accounts] == ["work", "work", "codex"]


def test_interrupted_login_check_changes_nothing(
    monkeypatch: pytest.MonkeyPatch, press: Press, config: Path
) -> None:
    """Ctrl-C before the first question also stops without a traceback."""

    def interrupt(accounts: list[Account]) -> dict[Path, Login]:
        raise KeyboardInterrupt

    monkeypatch.setattr(command, "check_logins", interrupt)
    with pytest.raises(SystemExit, match="Nothing changed"):
        press("")
    assert not config.exists()


@pytest.mark.parametrize(("choice", "shared"), [(WORK, True), (PERSONAL, False), (OWN, False)])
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
        save_note(tmp_path / "data" / name, project=tmp_path)
    press(WORK + choice + SAVE)
    capsys.readouterr()
    monkeypatch.setattr(cli, "CONFIG", config)
    monkeypatch.setattr(cli, "DATA", tmp_path / "data")
    monkeypatch.setattr(sys, "argv", ["phemios", "search", "--group", "work", "lock"])

    cli.main()

    output: str = capsys.readouterr().out
    assert "Lock in claude" in output and ("Lock in codex" in output) is shared
