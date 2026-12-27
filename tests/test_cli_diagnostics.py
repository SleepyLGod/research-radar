"""Offline regressions for bounded command-provider failure diagnostics."""

import json
import shlex
import subprocess
import sys
import traceback
from pathlib import Path

import pytest

from research_radar.analysis.cli_providers import CodexCliProvider
from research_radar.analysis.providers import Message
from research_radar.app_bridge.events import safe_message
from research_radar.application.provider_probe import probe_excerpt
from research_radar.exceptions import AnalysisError
from research_radar.pipeline.progress import ProgressWriter


def _codex_failure(
    monkeypatch: pytest.MonkeyPatch, *, stderr: str = "", stdout: str = "",
) -> str:
    calls = []

    def fail(command: list[str], **kwargs: object) -> None:
        calls.append(command)

        def echo(output: str) -> str:
            prompt = str(kwargs["input"])
            return output.replace("<PROMPT>", prompt).replace(
                "<CRLF_PROMPT>", prompt.replace("\n", "\r\n"),
            )

        raise subprocess.CalledProcessError(
            17, command, output=echo(stdout), stderr=echo(stderr),
        )

    monkeypatch.setattr(subprocess, "run", fail)
    provider = CodexCliProvider(name="codex", command=shlex.quote(sys.executable))
    private_prompt = "PRIVATE_READING_PACKET " * 1000
    with pytest.raises(AnalysisError) as caught:
        provider.complete(
            [Message(role="user", content=private_prompt)],
            model="offline-model",
        )
    assert len(calls) == 1
    assert caught.value.__cause__ is None
    assert caught.value.__suppress_context__
    assert "PRIVATE_READING_PACKET" not in "".join(traceback.format_exception(caught.value))
    return str(caught.value)


def test_codex_failure_does_not_infer_limits_from_echoed_material_or_prose(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    diagnostic = 'data: {"input_error_code":"input_too_large","max_chars":12,"actual_chars":13}'

    def fail(command: list[str], **kwargs: object) -> None:
        raise subprocess.CalledProcessError(
            1, command, stderr=f"{kwargs['input']}\nUnexpected input_too_large in document",
        )

    monkeypatch.setattr(subprocess, "run", fail)
    provider = CodexCliProvider(name="codex", command=shlex.quote(sys.executable))
    with pytest.raises(AnalysisError) as caught:
        provider.complete([Message(role="user", content=diagnostic)], model="offline")
    assert "Unexpected input_too_large in document" in str(caught.value)


def test_codex_failure_tail_survives_progress_and_wire_limits(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    message = _codex_failure(
        monkeypatch,
        stderr="Reading input\nuser\n<PROMPT>\n" + "startup chatter\n" * 200
        + "ERROR: OFFLINE_TERMINAL_REASON",
    )
    writer = ProgressWriter(tmp_path / "progress.jsonl")
    writer.record("verifier", "failed", error=message)
    stored = json.loads(writer.path.read_text())["error"]

    assert "OFFLINE_TERMINAL_REASON" in stored
    assert "PRIVATE_READING_PACKET" not in message
    assert "exit 17" in message
    assert "[truncated]" in message
    assert 0 < len(message) <= 500
    assert stored == message == safe_message(message)
    assert probe_excerpt(message).endswith("OFFLINE_TERMINAL_REASON")


def test_codex_json_diagnostics_exclude_event_payloads(monkeypatch: pytest.MonkeyPatch) -> None:
    events = (
        '{"type":"turn.started","id":"private-id"}\n'
        '{"type":"item.started","item":{"type":"mcp_tool_call","text":"private-tool"}}\n'
        '{"type":"private-kind"}\n{"type":"error","message":"private-error"}\n'
        '{"type":"item.completed","text":"private-text'
    )
    for stream in ("stdout", "stderr"):
        message = _codex_failure(monkeypatch, **{stream: events + "\nOFFLINE_TERMINAL_REASON"})
        assert "private" not in message and "error=1" in message
        assert "OFFLINE_TERMINAL_REASON" in message

    def timeout(command: list[str], **kwargs: object) -> None:
        assert "--json" in command and "--no-subagents" in command
        assert Path(command[command.index("-C") + 1]) == Path(
            command[command.index("--output-last-message") + 1]).parent
        raise subprocess.TimeoutExpired(command, 900, output=events.encode() + b"\xe4",
                                        stderr=b"private-stderr")

    monkeypatch.setattr(subprocess, "run", timeout)
    provider = CodexCliProvider(name="codex", command=sys.executable, timeout_seconds=900)
    with pytest.raises(AnalysisError, match="900 seconds") as caught:
        provider.complete([Message("user", "private-input")], model="offline")
    assert "turn.started=1" in str(caught.value) and "tools=1" in str(caught.value)
    assert "private" not in str(caught.value)


@pytest.mark.parametrize("failure", ["timeout", "missing"])
def test_codex_launch_errors_do_not_chain_raw_command_or_prompt(
    monkeypatch: pytest.MonkeyPatch, failure: str,
) -> None:
    def fail(command: list[str], **kwargs: object) -> None:
        if failure == "timeout":
            raise subprocess.TimeoutExpired(command, 1)
        raise FileNotFoundError(2, "not found", command[0])

    monkeypatch.setattr(subprocess, "run", fail)
    provider = CodexCliProvider(name="codex", command=shlex.quote(sys.executable))
    private_prompt = "PRIVATE_READING_PACKET " * 1000
    with pytest.raises(AnalysisError) as caught:
        provider.complete(
            [Message(role="user", content=private_prompt)], model="offline",
        )

    assert caught.value.__cause__ is None and caught.value.__suppress_context__
    assert "PRIVATE_READING_PACKET" not in "".join(traceback.format_exception(caught.value))


def test_codex_failure_redacts_both_streams_before_bounding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = "sk-" + "Q" * 1000
    local_path = "/" + "Users/offline/private-file"
    local_url = "http://" + "localhost" + ":12345"
    message = _codex_failure(
        monkeypatch,
        stderr=f"{token}\n<PROMPT>\n" + "progress\n" * 200 + f"token={token}",
        stdout=f"app_secret=offline-private-canary\n{local_path}\n{local_url}\n"
        "ERROR: OFFLINE_STDOUT_REASON",
    )
    for private in (token, "Q" * 20, "offline-private-canary", local_path, local_url,
                    "PRIVATE_READING_PACKET"):
        assert private not in message
    assert "OFFLINE_STDOUT_REASON" in message
    assert "stderr:" in message and "stdout:" in message
    assert len(message) <= 500


@pytest.mark.parametrize("stream", ["stderr", "stdout"])
def test_codex_failure_handles_empty_or_short_output(
    monkeypatch: pytest.MonkeyPatch, stream: str,
) -> None:
    message = _codex_failure(monkeypatch, **{stream: "OFFLINE_SHORT_REASON"})
    assert "OFFLINE_SHORT_REASON" in message
    assert "exit 17" in message
    assert "[truncated]" not in message
    assert len(message) <= 500


def test_codex_failure_with_no_output_still_records_exit_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    message = _codex_failure(monkeypatch)
    assert "exit 17" in message
    assert len(message) <= 500


def test_codex_failure_omits_full_path_with_spaces_from_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    message = _codex_failure(
        monkeypatch, stderr="warning",
        stdout="cwd: /" + "Users/offline/Private Project/secret.txt\nERROR: OFFLINE_FINAL_REASON",
    )

    assert "Private" not in message and "Project/secret.txt" not in message
    assert "OFFLINE_FINAL_REASON" in message
    assert len(message) <= 500


@pytest.mark.parametrize("length", [1, 450, 500, 501, 20000])
def test_codex_failure_bounds_unicode_and_omits_crlf_prompt_echo(
    monkeypatch: pytest.MonkeyPatch, length: int,
) -> None:
    message = _codex_failure(
        monkeypatch, stderr="<CRLF_PROMPT>\r\n" + "诊断" * length + "\nOFFLINE_FINAL_REASON",
    )
    assert "PRIVATE_READING_PACKET" not in message
    assert "OFFLINE_FINAL_REASON" in message
    assert len(message) <= 500
