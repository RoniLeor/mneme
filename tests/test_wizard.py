"""Press real keys in the setup menus and check what is saved."""

import re
import sys
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import questionary
from prompt_toolkit.application import create_app_session
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from questionary import Choice

from phemios import cli
from phemios.selection import Account, Agent, Config, format_config, load_config, select_project
from phemios.setup import command, prompt
from phemios.setup.login import Login
from phemios.setup.wizard import choose_agents, merge_accounts
from phemios.store import Memory
from phemios.summary import Notes

ENTER: str = "\r"
DOWN: str = "\x1b[B"
UP: str = "\x1b[A"
CTRL_C: str = "\x03"
# The keys for a new agent. The menu shows Work, Personal, Its own, and Back.
WORK: str = UP + UP + ENTER
PERSONAL: str = UP + ENTER
OWN: str = ENTER
BACK: str = DOWN + ENTER
SAVE: str = ENTER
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
    press(ENTER + OWN + OWN + SAVE)

    assert load_config(config).accounts == (claude, codex)


def test_last_line_says_how_to_start(press: Press, capsys: pytest.CaptureFixture[str]) -> None:
    """Each agent is named once, after all other steps."""
    press(ENTER + OWN + OWN + SAVE)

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

    press(ENTER + WORK + PERSONAL + WORK + PERSONAL + SAVE)

    saved: Config = load_config(config)
    assert [account.home for account in saved.group("work")] == [claude.home, codex.home]
    assert [account.home for account in saved.group("personal")] == homes


def test_agents_can_share_and_separate_again(
    press: Press, config: Path, claude: Account, codex: Account
) -> None:
    """The second setup starts with the saved choice and keeps the start time."""
    press(ENTER + WORK + WORK + SAVE)
    shared: Config = load_config(config)
    press(ENTER + ENTER + ENTER + SAVE)
    unchanged: Config = load_config(config)
    press(ENTER + (DOWN * 2 + ENTER) * 2 + SAVE)

    assert shared.accounts == (replace(claude, group="work"), replace(codex, group="work"))
    assert unchanged == shared
    assert load_config(config) == Config(since=shared.since, accounts=(claude, codex))


@pytest.mark.parametrize(
    "keys",
    [
        ENTER + BACK + ENTER + WORK + OWN + SAVE,
        ENTER + PERSONAL + BACK + UP + ENTER + OWN + SAVE,
        ENTER + WORK + OWN + DOWN + ENTER + ENTER + SAVE,
    ],
)
def test_back_repeats_the_question(
    press: Press, config: Path, claude: Account, codex: Account, keys: str
) -> None:
    """A person can go back from each step, and the earlier answer is selected."""
    press(keys)

    assert load_config(config).accounts == (replace(claude, group="work"), codex)


def test_left_out_agent_stays_left_out(press: Press, config: Path, codex: Account) -> None:
    """The next setup shows the agent, but does not select it again."""
    press(" " + ENTER + OWN + SAVE)
    press(ENTER + OWN + SAVE)

    assert load_config(config).accounts == (codex,)


def test_one_agent_is_required(press: Press, config: Path, claude: Account) -> None:
    """Enter with no selection does not continue."""
    press(" " + DOWN + " " + ENTER + UP + " " + ENTER + OWN + SAVE)

    assert load_config(config).accounts == (claude,)


@pytest.mark.parametrize("keys", ["", ENTER, ENTER + OWN + OWN, ENTER + OWN + OWN + DOWN])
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
        press(ENTER + OWN + OWN + DOWN * 2 + ENTER)

    assert not config.exists()


def test_renamed_group_is_kept(press: Press, config: Path, claude: Account, codex: Account) -> None:
    """A second setup keeps a group name that a person changed."""
    named: tuple[Account, ...] = (replace(claude, group="team"), replace(codex, group="team"))
    config.write_text(format_config(Config(since=LONG_AGO, accounts=named)))

    press(ENTER + ENTER + ENTER + SAVE)
    assert load_config(config).accounts == named

    press(ENTER + ENTER + DOWN + ENTER + SAVE)
    assert load_config(config).accounts == (named[0], codex)


def test_own_memory_never_joins_an_old_shared_group(
    press: Press, config: Path, claude: Account, codex: Account
) -> None:
    """Older versions named a shared group after an agent."""
    old: tuple[Account, ...] = (claude, replace(codex, group="claude"))
    config.write_text(format_config(Config(since=LONG_AGO, accounts=old)))

    press(ENTER + ENTER + ENTER + SAVE)
    kept: tuple[Account, ...] = load_config(config).accounts
    press(ENTER + DOWN + ENTER + ENTER + SAVE)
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
    press(ENTER + WORK * 3 + SAVE)

    assert load_config(config).group("work") == [
        replace(account, group="work") for account in (claude, codex, antigravity)
    ]


def test_agent_list_shows_how_each_agent_is_set(
    monkeypatch: pytest.MonkeyPatch, claude: Account, codex: Account, antigravity: Account
) -> None:
    """A person does not need to remember the last setup."""
    rows: list[str] = []

    def pick(message: str, choices: list[Choice], above: str) -> list[Account]:
        rows.extend(str(choice.title) for choice in choices)
        return []

    monkeypatch.setattr("phemios.setup.wizard.pick_many", pick)
    team: list[Account] = [replace(claude, group="work"), replace(codex, group="team"), antigravity]
    logins: dict[Path, Login] = {account.home: Login.SIGNED_IN for account in team}
    choose_agents(accounts=team, checked=team[:2], new=[antigravity], logins=logins, above="")

    assert "Work" in rows[0] and "As now, team" in rows[1] and "new" in rows[2]


def test_missing_command_is_named(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], press: Press, antigravity: Account
) -> None:
    """The person learns which program writes the notes."""
    monkeypatch.setattr(
        command, "check_logins", lambda accounts: {account.home: Login.MISSING for account in accounts}
    )

    press(ENTER + OWN * 3 + SAVE)

    assert "Install the `agy` command" in capsys.readouterr().out


def test_missing_configured_home_is_kept(press: Press, config: Path, claude: Account, tmp_path: Path) -> None:
    """A folder on a disconnected disk stays in the configuration."""
    missing: Account = Account(
        agent=Agent.CLAUDE, home=tmp_path.resolve() / "disk/.claude-x", group="claude-x"
    )
    config.write_text(format_config(Config(since=LONG_AGO, accounts=(claude, missing))))

    press(ENTER + ENTER + ENTER + SAVE)

    assert load_config(config).accounts == (claude, missing)


@pytest.fixture
def shown(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record the text of each menu, without colors."""
    texts: list[str] = []

    def record_above(question: questionary.Question, above: str) -> Any:
        texts[-1] = f"{re.sub(r'\x1b\[[0-9;]*m', '', above)}{texts[-1]}"
        return ask_menu(question, above=above)

    ask_menu: Callable[..., Any] = prompt._ask
    monkeypatch.setattr(prompt, "_ask", record_above)

    def record(name: str, menu: Callable[..., questionary.Question]) -> None:
        def ask(message: str, **options: Any) -> questionary.Question:
            texts.append(message)
            return menu(message, **options)

        monkeypatch.setattr(questionary, name, ask)

    record("checkbox", questionary.checkbox)
    record("select", questionary.select)
    return texts


def test_unsafe_folder_name_returns_to_the_list(
    press: Press, config: Path, claude: Account, tmp_path: Path, shown: list[str]
) -> None:
    """The person can leave out the folder and continue."""
    (tmp_path / ".claude copy/projects").mkdir(parents=True)
    (tmp_path / ".claude copy/settings.json").write_text("{}")

    press(ENTER + OWN * 3 + DOWN + " " + DOWN + " " + ENTER + OWN + SAVE)

    assert "Names use" in shown[4] and "Which agents" in shown[4]
    assert load_config(config).accounts == (claude,)


def test_broken_files_are_named(press: Press, config: Path, claude: Account, shown: list[str]) -> None:
    """The message says which file a person must correct."""
    (claude.home / "settings.json").write_text("{broken")
    with pytest.raises(SystemExit, match="Nothing changed"):
        press(ENTER + OWN + OWN + CTRL_C)
    assert "Cannot read" in shown[3] and "settings.json" in shown[3]

    config.write_text("sources = 1")
    with pytest.raises(SystemExit, match="Cannot read .*sources.toml"):
        press("")


def test_review_and_next_steps_are_shown(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], press: Press, shown: list[str]
) -> None:
    """The person sees the answers, groups, agent files, the permission, and a missing login."""
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setattr(
        command, "check_logins", lambda accounts: {account.home: Login.SIGNED_OUT for account in accounts}
    )

    press(ENTER + WORK + WORK + SAVE)

    output: str = capsys.readouterr().out
    assert "✻  Claude  Work\n" in shown[2]
    assert "Agent 2 of 2" in shown[2] and "Agent" not in shown[3]
    assert "☾ Work memory      ✻ Claude  +  >_ Codex\n" in shown[3]
    assert "~/.claude/settings.json" in shown[3] and "~/.codex/hooks.json" in shown[3]
    assert "can then search its own and shared memory" in shown[3] and "notes move" not in shown[3]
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
    press(DOWN * 2 + " " + ENTER + OWN + OWN + SAVE)
    assert ".phemios.bak" in shown[-1]

    press(ENTER + OWN + PERSONAL + SAVE)
    assert "New: Antigravity" in shown[4]
    assert "notes move too: Codex." in shown[-1] and ".phemios.bak" not in shown[-1]


def test_returning_agent_with_notes_is_named(press: Press, shown: list[str], tmp_path: Path) -> None:
    """An agent that was left out can bring old personal notes into the work memory."""
    save_note(tmp_path / "data/codex", project=tmp_path)
    press(DOWN + " " + ENTER + WORK + SAVE)
    press(DOWN + " " + ENTER + ENTER + WORK + SAVE)

    assert "notes move too: Codex." in shown[-1]


def test_linked_settings_return_to_the_list(
    press: Press, config: Path, claude: Account, codex: Account, tmp_path: Path, shown: list[str]
) -> None:
    """Accounts with one settings file cannot be separate. The message goes away after the answer."""
    other: Path = tmp_path / ".claude-home"
    (other / "projects").mkdir(parents=True)
    (other / "settings.json").symlink_to(claude.home / "settings.json")

    back: str = UP + ENTER
    join_work: str = UP + ENTER

    press(ENTER + WORK + PERSONAL + OWN + ENTER + back + ENTER + ENTER + join_work + ENTER + SAVE)

    assert "Change the selection" in shown[4] and "Change the selection" not in shown[6]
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


@pytest.mark.parametrize("login", Login)
def test_only_a_login_problem_is_shown(
    monkeypatch: pytest.MonkeyPatch, claude: Account, login: Login
) -> None:
    """A signed-in agent needs no remark."""
    shown: list[str] = []

    def pick(message: str, choices: list[Choice], above: str) -> list[Account]:
        shown.append(str(choices[0].title))
        return [claude]

    monkeypatch.setattr("phemios.setup.wizard.pick_many", pick)
    choose_agents(accounts=[claude], checked=[], new=[], logins={claude.home: login}, above="")

    assert (login in shown[0]) is (login is not Login.SIGNED_IN)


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
    press(ENTER + WORK + choice + SAVE)
    capsys.readouterr()
    monkeypatch.setattr(cli, "CONFIG", config)
    monkeypatch.setattr(cli, "DATA", tmp_path / "data")
    monkeypatch.setattr(sys, "argv", ["phemios", "search", "--group", "work", "lock"])

    cli.main()

    output: str = capsys.readouterr().out
    assert "Lock in claude" in output and ("Lock in codex" in output) is shared
