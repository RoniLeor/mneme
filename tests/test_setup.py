"""Check agent detection, logins, and the animation."""

from io import StringIO
from pathlib import Path

import pytest

from phemios.selection import Agent, Source
from phemios.setup.animation import frame, play
from phemios.setup.login import Login, check_logins, login_command
from phemios.setup.particle import HEIGHT, PLAYED, WIDTH, pixels
from phemios.setup.shape import LOGO, Pixels
from phemios.setup.wizard import find_sources


class Screen(StringIO):
    """Output that behaves like a terminal."""

    def isatty(self) -> bool:
        """Return that this is a terminal."""
        return True


def test_real_homes_are_found_once(tmp_path: Path) -> None:
    """Links and helper folders do not add sources."""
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

    found: list[Source] = find_sources(tmp_path)

    assert sorted((source.name, source.group) for source in found) == [
        (name, name) for name in ("antigravity", "claude", "claude-work", "codex")
    ]


@pytest.mark.parametrize(
    ("name", "title"),
    [(".claude", "Claude"), (".claude-personal", "Claude personal"), (".codex_work", "Codex work")],
)
def test_title_names_the_agent_once(name: str, title: str) -> None:
    """A title has no repeated agent name."""
    assert Source(agent=Agent.CLAUDE, home=Path("/h") / name, group="x").title == title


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
    claude: Source,
    codex: Source,
    antigravity: Source,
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
    source: Source = {"claude": claude, "codex": codex, "agy": antigravity}[command]

    assert check_logins([source]) == {source.home: expected}


def test_missing_command_does_not_stop_setup(monkeypatch: pytest.MonkeyPatch, codex: Source) -> None:
    """The person learns which command is not installed."""
    monkeypatch.setenv("PATH", "/nowhere")
    monkeypatch.setattr("phemios.summary.process.EXTRA_PATH", "")

    assert check_logins([codex]) == {codex.home: Login.MISSING}


def test_missing_home_is_not_checked(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The agent command cannot create a folder for a home that is gone."""
    (tmp_path / "codex").write_text("#!/bin/sh\nmkdir -p $CODEX_HOME\n")
    (tmp_path / "codex").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    gone: Source = Source(agent=Agent.CODEX, home=tmp_path / "gone", group="x")

    assert check_logins([gone]) == {gone.home: Login.UNKNOWN}
    assert not gone.home.exists()


def test_login_command_selects_the_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The default Claude home needs no variable, and other paths are quoted."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    default: Source = Source(agent=Agent.CLAUDE, home=(tmp_path / ".claude").resolve(), group="x")
    other: Source = Source(agent=Agent.CLAUDE, home=Path("/a b/.claude-x"), group="x")
    codex: Source = Source(agent=Agent.CODEX, home=Path("/h/.codex"), group="x")

    assert login_command(default) == "env -u CLAUDE_CONFIG_DIR claude auth login"
    assert login_command(other) == "CLAUDE_CONFIG_DIR='/a b/.claude-x' claude auth login"
    assert login_command(Source(agent=Agent.ANTIGRAVITY, home=Path("/h/.gemini"), group="x")) == "agy login"
    assert login_command(codex) == "CODEX_HOME=/h/.codex codex login"


def test_animation_ends_with_the_calm_logo() -> None:
    """The last picture is the exact logo, and the first has no pixel in place."""
    canvas: Pixels = pixels(1)

    assert {place: canvas[place] for place in LOGO} == LOGO
    assert not any(pixels(0).get(place) == color for place, color in LOGO.items())


def test_strings_play_after_the_logo_forms() -> None:
    """The sound moves the strings and then the letters."""
    formed, start, end = (pixels(progress).keys() for progress in (PLAYED, 0.72, 0.9))

    assert LOGO.keys() <= formed
    assert not {place for place in LOGO if place[0] > 60} - start
    assert {place for place in LOGO if place[0] > 60} - end


@pytest.mark.parametrize("progress", [0, 0.3, 0.6, 0.75, 0.9, 1])
def test_frame_has_a_fixed_size(progress: float) -> None:
    """Pixels outside the picture never move the cursor."""
    lines: list[str] = frame(progress).split("\n")

    assert len(lines) == HEIGHT // 2
    assert all(sum(line.count(cell) for cell in " ▀▄") == WIDTH for line in lines)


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
