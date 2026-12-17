"""Complete extracted text is preserved independently of context estimates."""

import json
import re
import shlex
import sys
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from research_radar.analysis.cli_providers import CodexCliProvider, messages_to_prompt
from research_radar.analysis.model_cache import CachedLLMProvider
from research_radar.analysis.paper_reading import (
    model_paper_reading_with_attempts,
    paper_reading_prompt,
)
from research_radar.analysis.paper_sections import build_reading_packet
from research_radar.analysis.providers import Message, ModelResponse
from research_radar.analysis.reader_input import (
    ReaderContextBudget,
    ReaderInputError,
    check_reader_input,
)
from research_radar.config import DEEPSEEK_ENDPOINT, parse_config
from research_radar.exceptions import AnalysisError, ConfigError
from research_radar.models import Artifact, SourceCandidate, SourceType


def artifact(text: str) -> Artifact:
    return Artifact(
        source=SourceCandidate(
            title="A complete study",
            url="https://example.test/a",
            source_type=SourceType.PAPER,
            source_name="offline",
        ),
        text=text,
    )


def test_full_input_includes_references_appendix_and_all_whitespace() -> None:
    text = (
        "preface\n[page 1]\nAbstract\n"
        + "A measured observation. " * 2000
        + "\n[page 2]\nReferences\nA cited work.\n\nAppendix A\nFinal condition.  \n"
    )
    packet = build_reading_packet(artifact(text))
    prompt = paper_reading_prompt(artifact(text), packet=packet)
    assert text in re.sub(r"\nsource_id=b[0-9a-f]{16}:\d+\n", "", prompt)
    assert "bounded excerpts" not in prompt
    assert all(row["status"] == "complete" for row in packet.coverage)


def test_reader_projects_literal_tables_without_changing_full_text_or_local_geometry() -> None:
    text = "[page 1]\nTable 3: Results.\nMemOS 0.5539\nAppendix: unchanged.\n"
    table = {"table_id": "table-3", "physical_page": 1, "complete_grid": True,
             "caption": "Table 3: Results.", "box": [0, 1, 2, 3],
             "cells": [{"cell_id": "cell-1", "row_headers": ["MemOS"],
                        "column_headers": ["Average", "AA"], "value": "0.5539",
                        "box": [0, 1, 2, 3],
                        "row_header_boxes": [{"text": "MemOS", "box": [0, 1, 2, 3]}],
                        "column_header_boxes": [{"text": "AA", "box": [0, 1, 2, 3]}]}]}
    source = replace(artifact(text), metadata={"table_evidence": [table]})
    original = deepcopy(source.metadata)
    prompt = paper_reading_prompt(source)
    raw = prompt.split("POSITIONED TABLE SOURCES (literal cells, not approved findings):\n")[1]
    projected, _ = json.JSONDecoder().raw_decode(raw)
    assert projected == [{"table_id": "table-3", "physical_page": 1, "complete_grid": True,
                          "caption": "Table 3: Results.",
                          "cells": [{"cell_id": "cell-1", "row_headers": ["MemOS"],
                                     "column_headers": ["Average", "AA"], "value": "0.5539"}]}]
    assert text in re.sub(r"\nsource_id=b[0-9a-f]{16}:\d+\n", "", prompt)
    assert source.metadata == original


def test_codex_large_unicode_input_uses_stdin_not_command_arguments(tmp_path: Path) -> None:
    script = tmp_path / "offline codex.py"
    script.write_text(
        "import sys,json\nfrom pathlib import Path\n"
        "args=sys.argv[1:]\n"
        "assert args[-1]=='-'\n"
        "output=Path(args[args.index('--output-last-message')+1])\n"
        "output.write_text(json.dumps({'input':sys.stdin.read(),'args':args}))\n",
        encoding="utf-8",
    )
    provider = CodexCliProvider(
        name="offline",
        command=f"{shlex.quote(sys.executable)} {shlex.quote(str(script))}",
    )
    messages = [Message(role="user", content="完整正文 Ω\n" * 100_000)]
    result = json.loads(provider.complete(messages, model="offline").content)
    assert result["input"] == messages_to_prompt(messages)
    assert max(map(len, result["args"])) < 1024


class RecordingReader:
    name = "offline-reader"

    def __init__(self) -> None:
        self.calls: list[list[Message]] = []

    def complete(self, messages: list[Message], *, model: str) -> ModelResponse:
        self.calls.append(messages)
        return ModelResponse(content="not JSON", model=model)


@pytest.mark.parametrize("bad", [True, 0, -1, "1000"])
def test_context_capacity_configuration_requires_positive_integers(bad: object) -> None:
    with pytest.raises(ConfigError):
        parse_config(
            {
                "topics": [{"id": "memory", "queries": ["memory"]}],
                "model_providers": {
                    "offline": {
                        "kind": "codex_cli",
                        "command": "offline",
                        "reader_contexts": {
                            "reader": {
                                "context_window_tokens": bad,
                                "output_reserve_tokens": 1000,
                                "overhead_reserve_tokens": 1000,
                            }
                        },
                    }
                },
            }
        )


def configure(provider: RecordingReader, window: int = 1_000_000) -> RecordingReader:
    provider.reader_contexts = {"reader": ReaderContextBudget(window, 1000, 1000)}
    return provider


def test_capacity_includes_instructions_unicode_output_and_overhead() -> None:
    messages = [Message("system", "Instruction" * 50), Message("user", "论文 Ω" * 30)]
    provider = configure(RecordingReader(), window=2100)
    audit = check_reader_input(messages, provider, model="reader")
    assert audit["status"] == "exceeds_estimate"
    assert audit["input_utf8_bytes"] > sum(len(m.content) for m in messages)
    assert audit["planned_total_tokens"] == audit["input_utf8_bytes"] + 2000
    assert provider.calls == []


@pytest.mark.parametrize(("route", "model", "measurement"), [
    ("codex", "gpt-6-luna", "o200k_base_estimate"),
    ("deepseek", "deepseek-flash", "deepseek_v4_estimate"),
])
def test_catalog_counts_complete_input_against_overridden_limits(
    route: str, model: str, measurement: str,
) -> None:
    messages = [Message("user", "研究结果 Table 1: memory recall 0.42\n" * 100)]
    provider = RecordingReader()
    limits = {"context_window_tokens": 3000, "output_reserve_tokens": 500,
              "overhead_reserve_tokens": 500}
    endpoint = ({"kind": "codex_cli", "command": "codex"} if route == "codex" else
                {"kind": "openai_compatible", "base_url": DEEPSEEK_ENDPOINT})
    config = parse_config({"topics": [], "model_providers": {
        route: {**endpoint, "reader_contexts": {model: limits}},
    }}, require_topics=False)
    provider.reader_contexts = config.model_providers[route].reader_contexts
    audit = check_reader_input(messages, provider, model=model)
    assert audit["measurement"] == measurement
    assert audit["planned_total_tokens"] == audit["input_tokens_estimate"] + 1000
    assert audit["planned_total_tokens"] <= 3000 < audit["input_utf8_bytes"]
    larger = check_reader_input(messages, provider, model=model,
                                response_schema={"description": "source evidence " * 1200})
    assert larger["status"] == "exceeds_estimate"


@pytest.mark.parametrize("declared", [False, True])
def test_full_source_survives_estimates_and_bad_repairs_are_not_cached(
    tmp_path: Path, declared: bool,
) -> None:
    provider = RecordingReader()
    if declared:
        configure(provider, window=3000)
    cached = CachedLLMProvider(provider, cache_dir=tmp_path, task_name="deep_reading")
    source = artifact("Full source." * 3000)
    with pytest.raises(AnalysisError, match="after 2 attempts"):
        model_paper_reading_with_attempts(source, cached, model="reader")
    assert len(provider.calls) == 2
    for messages in provider.calls:
        assert source.text in re.sub(r"\nsource_id=b[0-9a-f]{16}:\d+\n", "", messages[1].content)
    assert cached.hit_count == 0
    assert not list(cached.cache_dir.glob("*.json"))


def test_mismatched_packet_stops_without_model_or_repair() -> None:
    provider = configure(RecordingReader())
    with pytest.raises(ReaderInputError, match="reader_input_incomplete"):
        model_paper_reading_with_attempts(
            artifact("Actual text"),
            provider,
            model="reader",
            packet=build_reading_packet(artifact("Other text")),
        )
    assert not provider.calls


def test_capacity_configuration_reaches_cache_without_guessing_other_models(tmp_path: Path) -> None:
    from research_radar.analysis.routing import build_provider
    from research_radar.security.secrets import InMemorySecretBackend, SecretManager

    config = parse_config({
        "topics": [{"id": "memory", "queries": ["memory"]}],
        "model_providers": {"offline": {"kind": "local", "reader_contexts": {
            "reader": {"context_window_tokens": 100_000, "output_reserve_tokens": 4096,
                       "overhead_reserve_tokens": 2048},
        }}},
    })
    provider = build_provider(config, SecretManager(InMemorySecretBackend()), "offline")
    cached = CachedLLMProvider(provider, cache_dir=tmp_path, task_name="deep_reading")
    assert check_reader_input([Message("user", "source")], cached, model="reader")[
        "status"
    ] == "fits_estimate"
    other = check_reader_input([Message("user", "source")], cached, model="another-model")
    assert other["status"] == "capacity_unknown"
    assert other["input_tokens_estimate"] > 0 and "context_window_tokens" not in other


def test_output_cap_informs_estimate_without_rejecting_request(tmp_path: Path) -> None:
    from research_radar.analysis.anthropic import AnthropicMessagesProvider
    from research_radar.security.secrets import InMemorySecretBackend, SecretManager

    provider = AnthropicMessagesProvider(name="offline", api_key_secret="offline.key",
                                         secrets=SecretManager(InMemorySecretBackend()))
    provider.reader_contexts = {"reader": ReaderContextBudget(100_000, 1, 1024)}
    for instance in (provider, CachedLLMProvider(provider, cache_dir=tmp_path, task_name="reader")):
        audit = check_reader_input([Message("user", "source")], instance, model="reader")
        assert audit["output_reserve_tokens"] == provider.max_tokens
