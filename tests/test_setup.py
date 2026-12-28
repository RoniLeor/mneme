"""Check agent detection, logins, and the animation."""

import re
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path

import pytest

from phemios.selection import Account, Agent, Config
from phemios.setup.animation import frame, pixels, play
from phemios.setup.login import Login, check_logins, login_command
from phemios.setup.logo import WORD_LEFT, WORD_TOP
from phemios.setup.review import review_text
from phemios.setup.shape import STRING_COLOR, WORD
from phemios.setup.sky import HEIGHT, MOON, WIDTH, Place
from phemios.setup.style import Color, nearest
from phemios.setup.wizard import find_accounts


class Screen(StringIO):
    """Output that behaves like a terminal."""

    def isatty(self) -> bool:
        """Return that this is a terminal."""
        return True


def test_real_homes_are_found_once(tmp_path: Path) -> None:
    """Links and helper folders do not add accounts."""
    for folder in (
        ".claude/projects",
        ".claude-work/projects",
        ".codex/sessions",
        ".codex-crew/runs",
        ".gemini/antigravity/brain",
    ):
        (tmp_path / folder).mkdir(parents=True)
    for file in (".claude/settings.json", ".claude-work/settings.json", ".codex/config.toml"):
        (tmp_path / file).touch()
    (tmp_path / ".claude-link").symlink_to(tmp_path / ".claude")

    found: list[Account] = find_accounts(tmp_path)

    assert sorted((account.name, account.group) for account in found) == [
        (name, name) for name in ("antigravity", "claude", "claude-work", "codex")
    ]


@pytest.mark.parametrize(
    ("name", "title"),
    [(".claude", "Claude"), (".claude-personal", "Claude personal"), (".codex_work", "Codex work")],
)
def test_title_names_the_agent_once(name: str, title: str) -> None:
    """A title has no repeated agent name."""
    assert Account(agent=Agent.CLAUDE, home=Path("/h") / name, group="x").title == title


@pytest.mark.parametrize(
    ("command", "output", "code", "expected"),
    [
        ("claude", '{"loggedIn": true}', 0, Login.SIGNED_IN),
        ("claude", '{"loggedIn": false}', 1, Login.SIGNED_OUT),
        ("claude", "unexpected", 0, Login.UNKNOWN),
        ("codex", "Logged in using ChatGPT", 0, Login.SIGNED_IN),
        ("codex", "Not logged in", 1, Login.SIGNED_OUT),
        ("codex", "unknown command", 2, Login.UNKNOWN),
        ("agy", "Signed in", 0, Login.SIGNED_IN),
        ("agy", "Error: not signed in; run agy login", 1, Login.SIGNED_OUT),
    ],
)
def test_login_state_is_read(
    monkeypatch: pytest.MonkeyPatch,
    claude: Account,
    codex: Account,
    antigravity: Account,
    tmp_path: Path,
    command: str,
    output: str,
    code: int,
    expected: Login,
) -> None:
    """Only a clear answer counts as signed in or signed out."""
    script: Path = tmp_path / command
    script.write_text(f"#!/bin/sh\necho '{output}'\nexit {code}\n")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    account: Account = {"claude": claude, "codex": codex, "agy": antigravity}[command]

    assert check_logins([account]) == {account.home: expected}


def test_missing_command_does_not_stop_setup(monkeypatch: pytest.MonkeyPatch, codex: Account) -> None:
    """The person learns which command is not installed."""
    monkeypatch.setenv("PATH", "/nowhere")
    monkeypatch.setattr("phemios.summary.process.EXTRA_PATH", "")

    assert check_logins([codex]) == {codex.home: Login.MISSING}


def test_missing_home_is_not_checked(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The agent command cannot create a folder for a home that is gone."""
    (tmp_path / "codex").write_text("#!/bin/sh\nmkdir -p $CODEX_HOME\n")
    (tmp_path / "codex").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    gone: Account = Account(agent=Agent.CODEX, home=tmp_path / "gone", group="x")

    assert check_logins([gone]) == {gone.home: Login.UNKNOWN}
    assert not gone.home.exists()


def test_login_command_selects_the_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The default Claude home needs no variable, and other paths are quoted."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    default: Account = Account(agent=Agent.CLAUDE, home=(tmp_path / ".claude").resolve(), group="x")
    other: Account = Account(agent=Agent.CLAUDE, home=Path("/a b/.claude-x"), group="x")
    codex: Account = Account(agent=Agent.CODEX, home=Path("/h/.codex"), group="x")

    assert login_command(default) == "env -u CLAUDE_CONFIG_DIR claude auth login"
    assert login_command(other) == "CLAUDE_CONFIG_DIR='/a b/.claude-x' claude auth login"
    assert login_command(Account(agent=Agent.ANTIGRAVITY, home=Path("/h/.gemini"), group="x")) == "agy login"
    assert login_command(codex) == "CODEX_HOME=/h/.codex codex login"


def cells(text: str) -> list[int]:
    """Return the number of visible characters in each line."""
    return [len(re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", line)) for line in text.split("\n")]


@pytest.mark.parametrize("color", ["truecolor", ""])
@pytest.mark.parametrize("time", [0, 0.1, 0.3, 0.42, 0.6, 0.8, 0.9, 1])
def test_frame_has_a_fixed_size(monkeypatch: pytest.MonkeyPatch, time: float, color: str) -> None:
    """Nothing is drawn outside the picture, so the cursor returns to the same place."""
    monkeypatch.setenv("COLORTERM", color)

    assert len(pixels(time)) == WIDTH * HEIGHT
    assert cells(frame(time)) == [WIDTH] * (HEIGHT // 2)


def test_name_and_moon_rise_from_the_water() -> None:
    """The night starts empty, and the last picture shows every letter and the lyre."""
    letters: set[Place] = {
        (WORD_LEFT + x, WORD_TOP + y)
        for y, line in enumerate(WORD)
        for x, mark in enumerate(line)
        if mark != "."
    }
    empty, full = pixels(0), pixels(1)

    assert not any(empty[place] == full[place] for place in letters)
    assert all(full[place][0] >= 240 for place in letters)
    assert full[MOON[0], MOON[1] + 3] == STRING_COLOR and STRING_COLOR not in empty.values()


@pytest.mark.parametrize(
    ("color", "expected"),
    [((255, 255, 255), 255), ((0, 0, 0), 232), ((0, 95, 135), 24), ((217, 119, 87), 173)],
)
def test_nearest_color_of_the_table(color: Color, expected: int) -> None:
    """Terminals without full color get a similar color."""
    assert nearest(color) == expected


@pytest.fixture
def terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    """Describe a large color terminal and remove the waits."""
    for name, value in {"TERM": "xterm-256color", "COLUMNS": "100", "LINES": "40"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setattr("phemios.setup.animation.sleep", lambda _: None)


@pytest.mark.usefixtures("terminal")
def test_interrupt_shows_last_frame(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ctrl-C skips the animation and restores the cursor."""

    def interrupt(_: float) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr("phemios.setup.animation.sleep", interrupt)
    screen: Screen = Screen()

    play(screen)

    assert screen.getvalue().endswith(f"{frame(1)}\n\033[?25h")


@pytest.mark.usefixtures("terminal")
@pytest.mark.parametrize(
    ("name", "value"), [("NO_COLOR", "1"), ("TERM", "dumb"), ("COLUMNS", "60"), ("LINES", "8")]
)
def test_animation_is_skipped(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    """A small or plain terminal shows no escape codes."""
    monkeypatch.setenv(name, value)
    screen: Screen = Screen()

    play(screen)

    assert screen.getvalue() == ""


def test_review_shows_effects_before_files() -> None:
    """A window with 24 rows shows every effect, also with five agents."""
    accounts: tuple[Account, ...] = tuple(
        Account(agent=Agent.CLAUDE, home=Path(f"/h/.claude-{name}"), group=name) for name in "abcde"
    )
    config: Config = Config(since=datetime(2026, 1, 1, tzinfo=UTC), accounts=accounts)

    text: str = review_text(config, moved=[accounts[0]], files=[account.home for account in accounts])

    assert text.index("without asking") < text.index("notes move") < text.index("Phemios updates")
    assert text[: text.index("Phemios updates")].count("\n") < 12
