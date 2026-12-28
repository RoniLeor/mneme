"""Check prompts, replies, and model commands."""

import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from phemios.selection import Agent
from phemios.summary import (
    Notes,
    ReplyError,
    Request,
    RunnerError,
    build_prompt,
    parse_reply,
    parse_requests,
    run_model,
)
from phemios.summary.prompt import PROJECT_LIMIT


def test_prompt_includes_current_notes() -> None:
    """The model receives everything that it must merge."""
    prompt: str = build_prompt(
        notes=Notes(session="old session", project="old memo"), known=["old request"], text="new text"
    )

    assert all(part in prompt for part in ("old session", "old memo", "1: old request", "new text"))


@pytest.mark.parametrize("prefix", ["", "Here are the notes:\n\n"])
def test_reply_is_split(prefix: str) -> None:
    """Both sections become notes, and text before them is ignored."""
    reply: str = f"{prefix}=== SESSION ===\nDid x\n\n=== PROJECT ===\n- Fact\n"

    assert parse_reply(reply) == Notes(session="Did x", project="- Fact")


@pytest.mark.parametrize(
    "reply",
    [
        "",
        "Sorry",
        "=== SESSION ===\nx",
        "=== SESSION ===\n \n=== PROJECT ===\n- x",
        "=== SESSION ===\ns\n=== PROJECT ===\n\n=== REQUESTS ===\nnew: x",
    ],
)
def test_incomplete_reply_is_rejected(reply: str) -> None:
    """A bad reply cannot replace good notes."""
    with pytest.raises(ReplyError):
        parse_reply(reply)


@pytest.mark.parametrize(
    ("section", "expected"),
    [
        ("", []),
        ("\n\n=== REQUESTS ===\nnone", []),
        ("\n=== REQUESTS ===\nnew: none", []),
        ("\n=== REQUESTS ===\nSorry", []),
        ("\n=== Requests ===\nnew: a", [Request(number=None, text="a")]),
        ("\nREQUESTS:\nnew: a", [Request(number=None, text="a")]),
        ("\n## REQUESTS\n- 3: Do x", [Request(number=3, text="Do x")]),
        (
            "\n=== REQUESTS ===\nnew: a\n1: b\n2: c",
            [Request(number=None, text="a"), Request(number=1, text="b")],
        ),
        (f"\n=== REQUESTS ===\nnew: {'word ' * 60}", [Request(number=None, text=("word " * 48).strip())]),
    ],
)
def test_requests_stay_out_of_the_memo(section: str, expected: list[Request]) -> None:
    """Valid requests are read, and every other form keeps the good notes."""
    reply: str = f"=== SESSION ===\ns\n=== PROJECT ===\n- Fact{section}"

    assert parse_requests(reply) == expected
    assert parse_reply(reply) == Notes(session="s", project="- Fact")


def test_memo_can_mention_requests() -> None:
    """Only a complete heading line ends the memo."""
    memo: str = "- Fact\n* REQUESTS go to the queue\n- Other"

    assert parse_reply(f"=== SESSION ===\ns\n=== PROJECT ===\n{memo}").project == memo


def test_memo_limit_keeps_complete_lines() -> None:
    """A long memo loses its last lines, not half a line."""
    line: str = f"- {'x' * 97}"
    memo: str = parse_reply("=== SESSION ===\ns\n=== PROJECT ===\n" + "\n".join([line] * 50)).project

    assert len(memo) <= PROJECT_LIMIT
    assert set(memo.splitlines()) == {line}


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Record subprocess calls and return a successful result."""
    recorded: list[dict[str, Any]] = []

    def record(command: list[str], **options: Any) -> subprocess.CompletedProcess[str]:
        recorded.append({"command": command, **options})
        return subprocess.CompletedProcess(args=command, returncode=0, stdout="reply")

    monkeypatch.setattr(subprocess, "run", record)
    return recorded


@pytest.mark.parametrize(
    ("agent", "variable"), [(Agent.CLAUDE, "CLAUDE_CONFIG_DIR"), (Agent.CODEX, "CODEX_HOME")]
)
def test_model_uses_only_its_own_login(
    monkeypatch: pytest.MonkeyPatch, calls: list[dict[str, Any]], tmp_path: Path, agent: Agent, variable: str
) -> None:
    """Inherited logins are removed and the account home is selected."""
    for name in ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "OPENAI_API_KEY", "CODEX_API_KEY"):
        monkeypatch.setenv(name, "wrong account")

    assert run_model(agent=agent, home=tmp_path, prompt="text") == "reply"
    env: dict[str, str] = calls[0]["env"]
    assert "wrong account" not in env.values()
    assert (env[variable], env["PHEMIOS_ACTIVE"]) == (str(tmp_path), "1")


def test_default_claude_home_is_not_set(calls: list[dict[str, Any]]) -> None:
    """The default login works only without an explicit folder."""
    run_model(agent=Agent.CLAUDE, home=(Path.home() / ".claude").resolve(), prompt="text")

    assert "CLAUDE_CONFIG_DIR" not in calls[0]["env"]


def test_refused_haiku_has_a_fallback(calls: list[dict[str, Any]], tmp_path: Path) -> None:
    """The account's own Haiku comes first."""
    run_model(agent=Agent.CLAUDE, home=tmp_path, prompt="text")

    command: list[str] = calls[0]["command"]
    assert command[2:6] == ["--model", "haiku", "--fallback-model", "claude-haiku-5-5"]


@pytest.mark.parametrize(
    "script",
    [
        None,
        "#!/bin/sh\necho warning >&2\necho expired\nexit 1\n",
        "#!/bin/sh\necho expired >&2\nprintf %500s x\nexit 1\n",
    ],
)
def test_failed_command_raises(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, script: str | None) -> None:
    """A missing or failing command is a temporary error."""
    if script:
        command: Path = tmp_path / "codex"
        command.write_text(script)
        command.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) if script else os.devnull)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr("phemios.summary.process.EXTRA_PATH", "")

    with pytest.raises(RunnerError, match="expired" if script else "FileNotFoundError"):
        run_model(agent=Agent.CODEX, home=tmp_path, prompt="text")
