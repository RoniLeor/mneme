"""Check the messages of install.sh with fake commands. Nothing is installed."""

import subprocess
from pathlib import Path

import pytest

SCRIPT: Path = Path(__file__).parent.parent / "install.sh"
COMMANDS: dict[str, str] = {
    "id": "echo 501",
    "uname": "echo Darwin",
    "git": "exit 0",
    "uv": 'echo "uv detail: $*"',
    "curl": "exit 6",
}


def run(folder: Path, changes: dict[str, str | None], sudo: str = "") -> subprocess.CompletedProcess[str]:
    """Run the script with only the fake commands. None removes a command."""
    for name, body in {**COMMANDS, **changes}.items():
        if body is not None:
            (folder / name).write_text(f"#!/bin/sh\n{body}\n")
            (folder / name).chmod(0o755)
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
