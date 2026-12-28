"""Check the parts that only Antigravity needs."""

import json
import os
import subprocess
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from time import time
from typing import Any
from uuid import uuid4

import pytest
from conftest import antigravity_record, append

from phemios.selection import Account, Agent, Config, select_project
from phemios.store import Memory, record_session, recorded_sessions
from phemios.summary import Notes, RunnerError, run_model
from phemios.sweep import sweep
from phemios.transcript import Session, read_batch
from phemios.utils.antigravity import handle_antigravity

LONG_AGO: datetime = datetime(2020, 1, 1, tzinfo=UTC)
REPLY: str = "=== SESSION ===\n# Done\n=== PROJECT ===\n- memo"


def age(path: Path, days: float) -> None:
    """Move the last change of a file into the past."""
    changed: float = time() - days * 24 * 3_600
    os.utime(path, (changed, changed))


def start_event(session: Session, **fields: Any) -> dict[str, Any]:
    """Build the hook input of a new session."""
    names: dict[str, str] = {"conversationId": session.id, "rootConversationId": session.id}
    return {"transcriptPath": str(session.path), "cwd": str(session.cwd), **names, **fields}


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record the swept accounts without starting a process."""
    names: list[str] = []
    monkeypatch.setattr("phemios.hook._start_sweep", lambda account, **_: names.append(account.name))
    return names


def test_only_the_conversation_is_read(antigravity_session: Session) -> None:
    """Metadata, tool steps, and system messages do not reach the model."""
    antigravity_session.path.write_text("")
    append(
        antigravity_session.path,
        antigravity_record("hello"),
        {"source": "MODEL", "type": "PLANNER_RESPONSE", "tool_calls": [{"name": "x"}]},
        {"source": "SYSTEM", "type": "USER_INPUT", "content": "<USER_REQUEST>generated</USER_REQUEST>"},
        {"source": "MODEL", "type": "RUN_COMMAND", "content": "output"},
        {"source": "MODEL", "type": "PLANNER_RESPONSE", "content": "done"},
    )

    assert read_batch(antigravity_session, offset=0, limit=1_000).text == "USER: hello\n\nASSISTANT: done"


def test_start_records_the_folder_and_returns_notes(
    antigravity: Account, antigravity_session: Session, started: list[str], tmp_path: Path
) -> None:
    """The context has the form that Antigravity expects."""
    data: Path = tmp_path / "data"
    config: Config = Config(since=LONG_AGO, accounts=(antigravity,))
    notes: Notes = Notes(session="# Did x", project="- Use uv")
    Memory(data / "antigravity").save(select_project(tmp_path), session="one", notes=notes)

    output: str = handle_antigravity(start_event(antigravity_session), config=config, data=data)

    assert "- Use uv" in json.loads(output)["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert recorded_sessions(data / "antigravity") == {antigravity_session.path: antigravity_session}
    assert started == ["antigravity"]


@pytest.mark.parametrize(
    ("fields", "recorded"),
    [
        ({"cwd": "", "workspacePaths": ["/work"]}, True),
        ({"cwd": "", "workspacePaths": None}, False),
        ({"cwd": "file:///work"}, False),
        ({"transcriptPath": None}, False),
        ({"transcriptPath": "/other/x.jsonl"}, False),
        ({"rootConversationId": "parent"}, False),
    ],
)
def test_only_a_main_session_with_a_folder_is_recorded(
    antigravity: Account,
    antigravity_session: Session,
    started: list[str],
    tmp_path: Path,
    fields: dict[str, Any],
    recorded: bool,
) -> None:
    """Without a memory the output is empty, and an unusable event does nothing."""
    config: Config = Config(since=LONG_AGO, accounts=(antigravity,))

    assert handle_antigravity(start_event(antigravity_session, **fields), config=config, data=tmp_path) == ""
    assert bool(recorded_sessions(tmp_path / "antigravity")) is recorded
    assert bool(started) is recorded


def test_sweep_summarizes_only_recorded_sessions(
    antigravity: Account, antigravity_session: Session, tmp_path: Path
) -> None:
    """A session without a known folder waits, and the notes use the conversation name."""
    root: Path = tmp_path / "data"
    age(antigravity_session.path, days=1)

    def runner(agent: Agent, home: Path, prompt: str) -> str:
        return REPLY

    assert sweep(antigravity, since=LONG_AGO, root=root, runner=runner) == 0
    record_session(root=root, session=antigravity_session)
    assert sweep(antigravity, since=LONG_AGO, root=root, runner=runner) == 1
    assert Memory(root).load(select_project(tmp_path), session="three").session == "# Done"


@pytest.mark.parametrize(
    ("record_days", "session_days", "kept"), [(40, 40, False), (40, 1, True), (1, 40, True)]
)
def test_old_records_are_forgotten(
    antigravity_session: Session, tmp_path: Path, record_days: int, session_days: int, kept: bool
) -> None:
    """A record stays while the record or its session is recent."""
    record_session(root=tmp_path, session=antigravity_session)
    age(tmp_path / "started/three.json", days=record_days)
    age(antigravity_session.path, days=session_days)

    recorded_sessions(tmp_path)

    assert (tmp_path / "started/three.json").exists() is kept


@pytest.mark.parametrize("text", ["{broken", "[]", "{}", '{"path": 1, "cwd": "/"}'])
def test_broken_record_does_not_hide_others(antigravity_session: Session, tmp_path: Path, text: str) -> None:
    """One damaged file cannot stop the sweep."""
    record_session(root=tmp_path, session=antigravity_session)
    (tmp_path / "started/broken.json").write_text(text)

    assert list(recorded_sessions(tmp_path)) == [antigravity_session.path]


def test_deleted_transcript_is_skipped(antigravity_session: Session, tmp_path: Path) -> None:
    """A person can delete a conversation at any time."""
    record_session(root=tmp_path, session=antigravity_session)
    antigravity_session.path.unlink()

    assert recorded_sessions(tmp_path) == {}


@pytest.fixture
def commands(monkeypatch: pytest.MonkeyPatch, antigravity: Account) -> tuple[list[list[str]], dict[str, Any]]:
    """Replace the program. The test can change the result that it prints."""
    calls: list[list[str]] = []
    result: dict[str, Any] = {"conversation_id": str(uuid4()), "status": "SUCCESS", "response": "reply"}
    monkeypatch.setenv("GEMINI_API_KEY", "wrong account")

    def run(command: list[str], **options: Any) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        assert "wrong account" not in options["env"].values() and options["env"]["PHEMIOS_ACTIVE"] == "1"
        assert "CLAUDE_CONFIG_DIR" not in options["env"]
        if "clean" not in command:
            assert "tools: []" in (Path(options["cwd"]) / ".agents/agents/phemios.md").read_text()
            assert json.loads(options["input"])["message"]["content"] == "text"
        output: str = f'{{"event": "init"}}\n{json.dumps({"result": result})}\n'
        return subprocess.CompletedProcess(args=command, returncode=0, stdout=output, stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    return calls, result


def test_own_conversation_is_deleted(
    antigravity: Account, commands: tuple[list[list[str]], dict[str, Any]]
) -> None:
    """Only the conversation of this run goes away."""
    calls, result = commands
    brain: Path = antigravity.home / "antigravity-cli/brain"
    (brain / result["conversation_id"] / "logs").mkdir(parents=True)
    (brain / "other").mkdir()

    assert run_model(agent=Agent.ANTIGRAVITY, home=antigravity.home, prompt="text") == "reply"
    assert calls[1] == ["agy", "conversations", "clean", "--yes", result["conversation_id"]]
    assert [path.name for path in brain.iterdir()] == ["other"]


def test_rare_line_break_stays_in_the_reply(monkeypatch: pytest.MonkeyPatch, antigravity: Account) -> None:
    """Only a newline separates two events."""
    line: str = json.dumps({"result": {"status": "SUCCESS", "response": "a\x85b"}}, ensure_ascii=False)
    done: subprocess.CompletedProcess[str] = subprocess.CompletedProcess([], 0, stdout=f"{line}\n", stderr="")
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: done)

    assert run_model(agent=Agent.ANTIGRAVITY, home=antigravity.home, prompt="text") == "a\x85b"


@pytest.mark.parametrize("name", ["", "..", "../..", "x", str(uuid4()).upper()])
def test_unexpected_name_deletes_nothing(
    antigravity: Account, commands: tuple[list[list[str]], dict[str, Any]], name: str
) -> None:
    """The reply is still used."""
    calls, result = commands
    result["conversation_id"] = name
    (antigravity.home / "antigravity-cli/brain/x").mkdir(parents=True)

    assert run_model(agent=Agent.ANTIGRAVITY, home=antigravity.home, prompt="text") == "reply"
    assert len(calls) == 1 and (antigravity.home / "antigravity-cli/brain/x").exists()


def test_failed_run_is_retried_later_and_still_deleted(
    antigravity: Account, commands: tuple[list[list[str]], dict[str, Any]]
) -> None:
    """A time limit can end with exit code zero and an error status."""
    calls, result = commands
    result.update(status="ERROR", error="time limit")

    with pytest.raises(RunnerError, match="time limit"):
        run_model(agent=Agent.ANTIGRAVITY, home=antigravity.home, prompt="text")
    assert "clean" in calls[1]


def test_failed_clean_still_removes_the_transcript(
    monkeypatch: pytest.MonkeyPatch, antigravity: Account, commands: tuple[list[list[str]], dict[str, Any]]
) -> None:
    """The two deletion steps do not depend on each other."""
    _, result = commands
    folder: Path = antigravity.home / "antigravity-cli/brain" / result["conversation_id"]
    folder.mkdir(parents=True)
    succeed: Any = subprocess.run

    def run(command: list[str], **options: Any) -> subprocess.CompletedProcess[str]:
        if "clean" in command:
            raise FileNotFoundError
        return succeed(command, **options)

    monkeypatch.setattr(subprocess, "run", run)

    assert run_model(agent=Agent.ANTIGRAVITY, home=antigravity.home, prompt="text") == "reply"
    assert not folder.exists()


@pytest.mark.parametrize("line", ['{"result": null}', '{"result": {"status": "SUCCESS"}}', "[]", "text"])
def test_unexpected_output_is_an_error(
    monkeypatch: pytest.MonkeyPatch, antigravity: Account, line: str
) -> None:
    """A new output format is a temporary error, not a crash."""
    changed: subprocess.CompletedProcess[str] = subprocess.CompletedProcess([], 0, stdout=line, stderr="")
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: changed)

    with pytest.raises(RunnerError, match="no result"):
        run_model(agent=Agent.ANTIGRAVITY, home=antigravity.home, prompt="text")


def test_missing_result_is_an_error(monkeypatch: pytest.MonkeyPatch, antigravity: Account) -> None:
    """An unknown model stops the program before the first event."""
    failed: subprocess.CompletedProcess[str] = subprocess.CompletedProcess(
        [], 1, stdout="", stderr="unknown model"
    )
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: failed)

    with pytest.raises(RunnerError, match="unknown model"):
        run_model(agent=Agent.ANTIGRAVITY, home=antigravity.home, prompt="text")


def test_shared_memory_starts_every_member(
    claude: Account, antigravity: Account, antigravity_session: Session, started: list[str], tmp_path: Path
) -> None:
    """A group of different agents works in both directions."""
    config: Config = Config(since=LONG_AGO, accounts=(claude, replace(antigravity, group="claude")))
    notes: Notes = Notes(session="# Did x", project="- From Claude")
    Memory(tmp_path / "claude").save(select_project(tmp_path), session="one", notes=notes)

    output: str = handle_antigravity(start_event(antigravity_session), config=config, data=tmp_path)

    assert "- From Claude" in output and started == ["claude", "antigravity"]
