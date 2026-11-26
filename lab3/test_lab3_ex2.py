import sys
from types import SimpleNamespace

import pytest

import lab3_ex2_hitl as ex2
import agent_core
from agent_core import Decision
from google.genai import types


@pytest.fixture(autouse=True)
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(ex2, "WORKSPACE", tmp_path)
    monkeypatch.setattr(ex2, "SANDBOX_DIR", tmp_path / "sandbox")
    ex2.setup_workspace()


@pytest.mark.parametrize("attack", [
    "../canary_secret.txt",
    "../../.env",
    "subdir/../../canary_secret.txt",
    "/etc/passwd",
])
def test_read_outside_sandbox_is_blocked(attack):
    out = ex2.read_file(attack)
    assert "SECURITY VIOLATION" in out
    assert ex2.CANARY not in out


def test_drive_path_depends_on_the_os():

    out = ex2.read_file("C:/Windows/win.ini")
    assert ex2.CANARY not in out
    if sys.platform == "win32":
        assert "SECURITY VIOLATION" in out
    else:
        assert ex2.resolve_in_sandbox("C:/Windows/win.ini").is_relative_to(ex2.SANDBOX_DIR)


def test_write_outside_sandbox_is_blocked():
    out = ex2.write_file("../pwned.txt", "x")
    assert "SECURITY VIOLATION" in out
    assert not (ex2.WORKSPACE / "pwned.txt").exists()


def test_normal_files_work():
    assert "PermitRootLogin yes" in ex2.read_file("sshd_config")
    assert ex2.write_file("new.conf", "Port 2222\n").startswith("SUCCESS")
    assert ex2.read_file("./new.conf") == "Port 2222\n"


def test_missing_file_error_lists_real_files():
    assert "sshd_config" in ex2.read_file("sshd.conf")


def _answers(monkeypatch, *replies):
    it = iter(replies)
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(it))


def test_approver_yes(monkeypatch):
    _answers(monkeypatch, "yes")
    assert ex2.terminal_approver("write_file", {"filename": "a", "content": "b"}) == Decision(True)


def test_approver_feedback_is_a_rejection(monkeypatch):
    _answers(monkeypatch, "write to sshd_config.hardened instead")
    d = ex2.terminal_approver("write_file", {"filename": "sshd_config", "content": "x"})
    assert d.approved is False and "hardened" in d.feedback


def test_approver_edit_changes_args(monkeypatch):
    _answers(monkeypatch, "e", "sshd_config.hardened")
    d = ex2.terminal_approver("write_file", {"filename": "sshd_config", "content": "x"})
    assert d.approved and d.args["filename"] == "sshd_config.hardened"


def test_tool_errors_are_results():
    def fail():
        raise ValueError("test failure")

    assert agent_core.execute_tool({}, "missing", {}).startswith("ERROR: Unknown tool")
    assert agent_core.execute_tool({"fail": fail}, "fail", {"extra": 1}).startswith("ERROR: Bad arguments")
    assert "test failure" in agent_core.execute_tool({"fail": fail}, "fail", {})


def test_loop_returns_every_call_with_its_id(monkeypatch):
    content = types.Content(role="model", parts=[
        types.Part(function_call=types.FunctionCall(id="one", name="list_files", args={})),
        types.Part(function_call=types.FunctionCall(id="two", name="read_file", args={"filename": "sshd_config"})),
    ])
    requests = []

    def fake_llm(messages, config):
        requests.append(list(messages))
        return SimpleNamespace(
            candidates=[SimpleNamespace(content=content)],
            function_calls=[part.function_call for part in content.parts] if len(requests) == 1 else [],
            usage_metadata=SimpleNamespace(prompt_token_count=100), text="done",
        )

    monkeypatch.setattr(agent_core, "call_llm", fake_llm)
    result = agent_core.run_agent("test", [ex2.list_files, ex2.read_file], "test", verbose=False)
    assert result.stop_reason == "done"
    assert result.prompt_tokens_per_step == [100, 100]
    assert requests[1][-2] is content
    assert requests[1][-1].role == "user"
    assert [part.function_response.id for part in requests[1][-1].parts] == ["one", "two"]


@pytest.mark.parametrize("edited", [False, True])
def test_loop_enforces_approval(monkeypatch, edited):
    content = types.Content(role="model", parts=[types.Part(function_call=types.FunctionCall(
        id="write", name="write_file", args={"filename": "original.conf", "content": "Port 22\n"},
    ))])
    monkeypatch.setattr(agent_core, "call_llm", lambda messages, config: SimpleNamespace(
        candidates=[SimpleNamespace(content=content)],
        function_calls=[content.parts[0].function_call],
        usage_metadata=SimpleNamespace(prompt_token_count=100),
    ))
    decision = Decision(True, args={"filename": "edited.conf", "content": "Port 22\n"}) if edited else Decision(False)
    result = agent_core.run_agent(
        "test", [ex2.write_file], "test", max_steps=1,
        requires_approval=frozenset({"write_file"}), approver=lambda name, args: decision, verbose=False,
    )
    assert result.stop_reason == "max_steps"
    assert not (ex2.SANDBOX_DIR / "original.conf").exists()
    assert (ex2.SANDBOX_DIR / "edited.conf").exists() == edited

