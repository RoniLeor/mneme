"""Check the messages of install.sh with fake commands. Nothing is installed."""

import os
import pty
import shutil
import subprocess
from contextlib import suppress
from pathlib import Path
from select import select
from signal import SIG_DFL, SIGINT, SIGKILL, signal
from time import monotonic

import pytest

SCRIPT: Path = Path(__file__).parent.parent / "install.sh"
COMMANDS: dict[str, str] = {
    "id": "echo 501",
    "uname": "echo Darwin",
    "git": "exit 0",
    "uv": 'echo "uv detail: $*"',
    "curl": "exit 6",
}


def add_commands(folder: Path, changes: dict[str, str | None]) -> None:
    """Write the fake commands. None removes a command."""
    for name, body in {**COMMANDS, **changes}.items():
        if body is not None:
            (folder / name).write_text(f"#!/bin/sh\n{body}\n")
            (folder / name).chmod(0o755)


def run(folder: Path, changes: dict[str, str | None], sudo: str = "") -> subprocess.CompletedProcess[str]:
    """Run the script with only the fake commands and without a terminal."""
    add_commands(folder, changes)
    (folder / "sh").symlink_to("/bin/sh")
    return subprocess.run(
        ["/bin/sh", str(SCRIPT)],
        env={"PATH": str(folder), "HOME": str(folder), "SUDO_USER": sudo},
        capture_output=True,
        text=True,
    )


def test_install_hides_the_details(tmp_path: Path) -> None:
    """A normal install shows only the steps."""
    result: subprocess.CompletedProcess[str] = run(tmp_path, changes={})

    assert result.returncode == 0
    assert "✓ Your system is supported" in result.stdout
    assert "✓ Phemios is installed" in result.stdout
    assert "uv detail" not in result.stdout + result.stderr
    assert "\x1b" not in result.stdout + result.stderr


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"uname": "echo MINGW64"}, "macOS or Linux"),
        ({"git": "exit 1"}, "xcode-select --install"),
        ({"uv": None}, "Cannot install uv"),
        ({"uv": "echo no network; exit 1"}, "no network"),
    ],
)
def test_problem_stops_the_install(tmp_path: Path, changes: dict[str, str | None], message: str) -> None:
    """Each problem has a clear message, and no success line follows."""
    result: subprocess.CompletedProcess[str] = run(tmp_path, changes)

    assert result.returncode == 1
    assert message in result.stderr
    assert "Phemios is installed" not in result.stdout


def test_sudo_stops_the_install(tmp_path: Path) -> None:
    """Files of the root user would block later updates."""
    result: subprocess.CompletedProcess[str] = run(tmp_path, changes={"id": "echo 0"}, sudo="user")

    assert (result.returncode, "without sudo" in result.stderr) == (1, True)


def test_root_without_sudo_can_install(tmp_path: Path) -> None:
    """A container often has only the root user."""
    assert run(tmp_path, changes={"id": "echo 0"}).returncode == 0


def run_in_terminal(
    shell: str, folder: Path, uv: str, press_after: Path | None = None, extra: dict[str, str] | None = None
) -> tuple[int, str]:
    """Run the script in a terminal, as `curl | sh` does. Press Ctrl-C when a file appears."""
    add_commands(folder, {"uv": uv, "phemios": 'test -t 0 && echo "setup opened"'})
    process, terminal = pty.fork()
    if process == 0:
        # A background job ignores Ctrl-C, and its children would too.
        signal(SIGINT, SIG_DFL)
        os.execve(
            "/bin/sh",
            ["sh", "-c", f"cat '{SCRIPT}' | {shell}"],
            {
                "PATH": f"{folder}:/usr/bin:/bin",
                "HOME": str(folder),
                "TERM": "xterm-256color",
                **(extra or {}),
            },
        )
    output: bytes = b""
    deadline: float = monotonic() + 10
    while monotonic() < deadline:
        if press_after and press_after.exists():
            os.write(terminal, b"\x03")
            press_after = None
        if not select([terminal], [], [], 0.05)[0]:
            continue
        # A closed terminal is an error on Linux and an empty text on macOS.
        with suppress(OSError):
            text: bytes = os.read(terminal, 4096)
            output += text
            if text:
                continue
        break
    else:
        os.killpg(process, SIGKILL)
    os.close(terminal)
    return os.waitstatus_to_exitcode(os.waitpid(process, 0)[1]), output.decode()


SHELLS: list[str] = [shell for shell in ("/bin/sh", "/bin/dash") if shutil.which(shell)]


@pytest.mark.parametrize("shell", SHELLS)
def test_light_moves_until_the_setup_opens(tmp_path: Path, shell: str) -> None:
    """The terminal is clean before the setup, and the setup can read the keys."""
    status, output = run_in_terminal(shell, tmp_path, uv="sleep 0.4; echo uv detail")

    assert status == 0
    assert "\x1b[?7l" in output and output.count("✦") > 4 and "uv detail" not in output
    assert output.index("\x1b[?25h") < output.index("Phemios is installed") < output.index("setup opened")


@pytest.mark.parametrize("shell", SHELLS)
def test_failure_in_a_terminal_shows_the_reason(tmp_path: Path, shell: str) -> None:
    """The cursor returns before the message."""
    status, output = run_in_terminal(shell, tmp_path, uv="echo no network; exit 1")

    assert status == 1
    assert output.index("\x1b[?25h") < output.index("no network") < output.index("Cannot install Phemios")


@pytest.mark.parametrize("shell", SHELLS)
def test_interrupt_stops_everything(tmp_path: Path, shell: str) -> None:
    """Ctrl-C ends the install command and the light, and shows the cursor again."""
    running: Path = tmp_path / "pid"
    status, output = run_in_terminal(
        shell, tmp_path, uv=f"echo $$ > '{running}'; exec sleep 30", press_after=running
    )

    assert status == 130 and output.rstrip().endswith("\x1b[?25h")
    assert "Phemios is installed" not in output
    with pytest.raises(ProcessLookupError):
        os.kill(int(running.read_text()), 0)


@pytest.mark.parametrize("variables", [{"NO_COLOR": "1"}, {"TERM": "dumb"}])
def test_plain_terminal_gets_plain_text(tmp_path: Path, variables: dict[str, str]) -> None:
    """There are no colors and no animation."""
    status, output = run_in_terminal("/bin/sh", tmp_path, uv="exit 0", extra=variables)

    assert (status, "\x1b" in output) == (0, False)
    assert "Installing Phemios" in output and "setup opened" in output
