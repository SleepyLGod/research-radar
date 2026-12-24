import json
import os
import shlex
from http.client import IncompleteRead
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError

import pytest

from research_radar.analysis.anthropic import AnthropicMessagesProvider
from research_radar.analysis.cli_providers import ClaudeCodeCliProvider, CodexCliProvider
from research_radar.analysis.openai_compatible import OpenAICompatibleProvider
from research_radar.analysis.providers import Message
from research_radar.analysis.routing import (
    build_provider,
    resolve_task_route,
    resolve_task_route_preview,
)
from research_radar.config import AppConfig, ConfigError, parse_config
from research_radar.exceptions import AnalysisError
from research_radar.security.secrets import InMemorySecretBackend, SecretManager


def test_parse_config_accepts_model_providers_and_task_routes() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "model_providers": {
                "custom_openai": {
                    "kind": "openai_compatible",
                    "base_url": "https://api.example.test/chat/completions",
                    "api_key_secret": "openai.api_key",
                }
            },
            "models": {
                "task_routes": {
                    "deep_reading": {
                        "provider": "custom_openai",
                        "model": "example-model",
                    }
                }
            },
        }
    )

    assert config.model_providers["custom_openai"].kind == "openai_compatible"
    assert config.models.task_routes["deep_reading"].provider == "custom_openai"
    assert config.models.task_routes["deep_reading"].model == "example-model"


def test_unknown_provider_instance_fails() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        }
    )
    manager = SecretManager(InMemorySecretBackend())

    try:
        build_provider(config, manager, "missing")
    except ConfigError as exc:
        assert "Unknown model provider" in str(exc)
    else:
        raise AssertionError("Expected ConfigError")


def test_missing_cli_command_fails_health_check() -> None:
    provider = CodexCliProvider(name="codex", command="/missing/research-radar-codex")

    try:
        provider.health_check()
    except AnalysisError as exc:
        assert "Provider command not found" in str(exc)
    else:
        raise AssertionError("Expected AnalysisError")


def test_openai_and_deepseek_use_openai_compatible_provider() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        }
    )
    manager = SecretManager(InMemorySecretBackend())

    assert isinstance(build_provider(config, manager, "deepseek"), OpenAICompatibleProvider)
    assert isinstance(build_provider(config, manager, "openai"), OpenAICompatibleProvider)


def test_xiaomi_uses_openai_compatible_provider() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        }
    )
    manager = SecretManager(InMemorySecretBackend())

    provider = build_provider(config, manager, "xiaomi")

    assert isinstance(provider, OpenAICompatibleProvider)
    assert provider.name == "xiaomi"


def test_custom_named_openai_compatible_provider_builds_without_vendor_code() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "model_providers": {
                "kimi": {
                    "kind": "openai_compatible",
                    "base_url": "https://api.example.test/v1/chat/completions",
                    "api_key_secret": "kimi.api_key",
                }
            },
        }
    )
    manager = SecretManager(InMemorySecretBackend())

    provider = build_provider(config, manager, "kimi")

    assert isinstance(provider, OpenAICompatibleProvider)
    assert provider.name == "kimi"


def test_xiaomi_default_timeout_is_longer_than_deepseek() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        }
    )

    assert config.model_providers["xiaomi"].timeout_seconds == 900
    assert config.model_providers["deepseek"].timeout_seconds == 120


def test_openai_compatible_sends_explicit_thinking_without_temperature(monkeypatch) -> None:
    manager = SecretManager(InMemorySecretBackend())
    manager.set_deepseek_api_key("fake-key")
    provider = OpenAICompatibleProvider(
        name="deepseek",
        endpoint="https://api.deepseek.com/chat/completions",
        api_key_secret="deepseek.api_key",
        secrets=manager,
        thinking="enabled",
        reasoning_effort="high",
    )
    captured: dict[str, object] = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback) -> None:
            return None

        def read(self) -> bytes:
            return json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode()

    def fake_urlopen(request, **kwargs):
        captured["payload"] = json.loads(request.data)
        return FakeResponse()

    monkeypatch.setattr("research_radar.analysis.openai_compatible.urlopen", fake_urlopen)

    response = provider.complete([Message(role="user", content="hello")], model="deepseek-flash")

    assert response.content == "ok"
    assert captured["payload"] == {
        "model": "deepseek-flash",
        "messages": [{"role": "user", "content": "hello"}],
        "thinking": {"type": "enabled"},
        "reasoning_effort": "high",
    }


def test_openai_compatible_without_thinking_keeps_temperature(monkeypatch) -> None:
    manager = SecretManager(InMemorySecretBackend())
    manager.set_openai_api_key("fake-key")
    provider = OpenAICompatibleProvider(
        name="openai",
        endpoint="https://api.example.test/chat/completions",
        api_key_secret="openai.api_key",
        secrets=manager,
    )
    captured: dict[str, object] = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback) -> None:
            return None

        def read(self) -> bytes:
            return json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode()

    def fake_urlopen(request, **kwargs):
        captured["payload"] = json.loads(request.data)
        return FakeResponse()

    monkeypatch.setattr("research_radar.analysis.openai_compatible.urlopen", fake_urlopen)

    provider.complete([Message(role="user", content="hello")], model="gpt-test")

    assert captured["payload"] == {
        "model": "gpt-test",
        "messages": [{"role": "user", "content": "hello"}],
        "temperature": 0.2,
    }


def test_openai_compatible_wraps_incomplete_http_reads(monkeypatch) -> None:
    manager = SecretManager(InMemorySecretBackend())
    manager.set_openai_api_key("fake-key")
    provider = OpenAICompatibleProvider(
        name="openai",
        endpoint="https://api.example.test/chat/completions",
        api_key_secret="openai.api_key",
        secrets=manager,
    )

    def fake_urlopen(*args, **kwargs):
        raise IncompleteRead(b"")

    monkeypatch.setattr("research_radar.analysis.openai_compatible.urlopen", fake_urlopen)

    try:
        provider.complete([Message(role="user", content="hello")], model="fake")
    except AnalysisError as exc:
        message = str(exc)
        diagnostics = getattr(exc, "diagnostics", {})
    else:
        raise AssertionError("Expected AnalysisError")

    assert "openai request failed" in message
    assert "partial_byte_count=0" in message
    assert "transport_state=empty_partial" in message
    assert diagnostics["partial_byte_count"] == 0
    assert diagnostics["transport_state"] == "empty_partial"


def test_openai_compatible_reports_incomplete_read_partial_diagnostics(monkeypatch) -> None:
    manager = SecretManager(InMemorySecretBackend())
    manager.set_openai_api_key("fake-key")
    provider = OpenAICompatibleProvider(
        name="openai",
        endpoint="https://api.example.test/chat/completions",
        api_key_secret="openai.api_key",
        secrets=manager,
        timeout_seconds=17,
    )
    partial = b'{"choices":[{"message":{"content":"partial model answer'

    def fake_urlopen(*args, **kwargs):
        raise IncompleteRead(partial, expected=100)

    monkeypatch.setattr("research_radar.analysis.openai_compatible.urlopen", fake_urlopen)

    try:
        provider.complete([Message(role="user", content="private prompt")], model="gpt-test")
    except AnalysisError as exc:
        message = str(exc)
        diagnostics = getattr(exc, "diagnostics", {})
    else:
        raise AssertionError("Expected AnalysisError")

    assert "openai request failed" in message
    assert "model=gpt-test" in message
    assert "error_type=IncompleteRead" in message
    assert f"partial_byte_count={len(partial)}" in message
    assert "expected_byte_count=100" in message
    assert "transport_state=partial_model_response" in message
    assert "partial model answer" not in message
    assert "response_excerpt" not in diagnostics
    assert "private prompt" not in message
    assert diagnostics["partial_byte_count"] == len(partial)
    assert diagnostics["expected_byte_count"] == 100
    assert diagnostics["transport_state"] == "partial_model_response"


def test_openai_compatible_redacts_incomplete_read_partial_body(monkeypatch) -> None:
    manager = SecretManager(InMemorySecretBackend())
    manager.set_openai_api_key("fake-key")
    provider = OpenAICompatibleProvider(
        name="openai",
        endpoint="https://api.example.test/chat/completions",
        api_key_secret="openai.api_key",
        secrets=manager,
    )
    partial = b'{"error":{"message":"bad","access_token":"fake-token-12345"}'

    def fake_urlopen(*args, **kwargs):
        raise IncompleteRead(partial, expected=80)

    monkeypatch.setattr("research_radar.analysis.openai_compatible.urlopen", fake_urlopen)

    try:
        provider.complete([Message(role="user", content="private prompt")], model="gpt-test")
    except AnalysisError as exc:
        message = str(exc)
        diagnostics = getattr(exc, "diagnostics", {})
    else:
        raise AssertionError("Expected AnalysisError")

    assert "transport_state=partial_provider_error" in message
    assert "fake-token-12345" not in message
    assert diagnostics["transport_state"] == "partial_provider_error"
    assert "response_excerpt" not in diagnostics
    assert "fake-token-12345" not in str(diagnostics)


def test_openai_compatible_error_includes_redacted_diagnostics(monkeypatch) -> None:
    manager = SecretManager(InMemorySecretBackend())
    manager.set_openai_api_key("fake-key")
    provider = OpenAICompatibleProvider(
        name="openai",
        endpoint="https://api.example.test/chat/completions",
        api_key_secret="openai.api_key",
        secrets=manager,
        timeout_seconds=17,
    )

    def fake_urlopen(*args, **kwargs):
        raise HTTPError(
            "https://api.example.test/chat/completions",
            429,
            "Too Many Requests",
            hdrs=None,
            fp=BytesIO(b'{"error":"rate limited","access_token":"fake-token-12345"}'),
        )

    monkeypatch.setattr("research_radar.analysis.openai_compatible.urlopen", fake_urlopen)

    try:
        provider.complete([Message(role="user", content="private prompt")], model="gpt-test")
    except AnalysisError as exc:
        message = str(exc)
    else:
        raise AssertionError("Expected AnalysisError")

    assert "openai request failed" in message
    assert "model=gpt-test" in message
    assert "host=api.example.test" in message
    assert "timeout=17s" in message
    assert "HTTPError" in message
    assert "status=429" in message
    assert "rate limited" in message
    assert "fake-token-12345" not in message
    assert "private prompt" not in message


def test_openai_compatible_invalid_json_reports_provider_context(monkeypatch) -> None:
    manager = SecretManager(InMemorySecretBackend())
    manager.set_openai_api_key("fake-key")
    provider = OpenAICompatibleProvider(
        name="openai",
        endpoint="https://api.example.test/chat/completions",
        api_key_secret="openai.api_key",
        secrets=manager,
        timeout_seconds=17,
    )

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback) -> None:
            return None

        def read(self) -> bytes:
            return b"not json"

    def fake_urlopen(*args, **kwargs):
        return FakeResponse()

    monkeypatch.setattr("research_radar.analysis.openai_compatible.urlopen", fake_urlopen)

    try:
        provider.complete([Message(role="user", content="private prompt")], model="gpt-test")
    except AnalysisError as exc:
        message = str(exc)
    else:
        raise AssertionError("Expected AnalysisError")

    assert "openai request failed" in message
    assert "model=gpt-test" in message
    assert "JSONDecodeError" in message
    assert "response_state=invalid_response_json" in message
    assert "response_excerpt" not in message
    assert "private prompt" not in message


def test_anthropic_provider_parses_messages_response(monkeypatch) -> None:
    manager = SecretManager(InMemorySecretBackend())
    manager.set_anthropic_api_key("fake-key")
    provider = AnthropicMessagesProvider(
        name="anthropic",
        api_key_secret="anthropic.api_key",
        secrets=manager,
    )

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback) -> None:
            return None

        def read(self) -> bytes:
            return json.dumps({"content": [{"text": "anthropic response"}]}).encode()

    monkeypatch.setattr(
        "research_radar.analysis.anthropic.urlopen",
        lambda *args, **kwargs: FakeResponse(),
    )

    response = provider.complete([Message(role="user", content="hello")], model="sonnet")

    assert response.content == "anthropic response"
    assert response.metadata["provider"] == "anthropic"


def test_codex_cli_provider_reads_output_last_message(tmp_path: Path) -> None:
    command = _fake_codex_command(tmp_path)
    provider = CodexCliProvider(name="codex", command=str(command))

    response = provider.complete([Message(role="user", content="hello")], model="fake-model")

    assert response.content == "codex response"
    assert response.metadata["provider"] == "codex"


def test_codex_cli_preserves_quoted_executable_and_configured_arguments(tmp_path: Path) -> None:
    tools_dir = tmp_path / "Research Tools"
    tools_dir.mkdir()
    args_path = tmp_path / "args.txt"
    executable = _fake_codex_command(tools_dir, args_path=args_path)
    command = f"{shlex.quote(str(executable))} --profile 'offline research'"
    config = parse_config({
        "topics": [{"id": "memory", "queries": ["agent memory"]}],
        "model_providers": {"codex": {"kind": "codex_cli", "command": command}},
    })
    provider = build_provider(config, SecretManager(InMemorySecretBackend()), "codex")

    response = provider.complete([Message(role="user", content="offline")], model="fake-model")

    assert response.content == "codex response"
    assert config.model_providers["codex"].command == command
    assert args_path.read_text(encoding="utf-8").splitlines()[:3] == [
        "--profile", "offline research", "exec",
    ]


def test_task_effort_matches_codex_arguments_preview_and_cache(tmp_path: Path) -> None:
    args_path = tmp_path / "args.txt"
    command = tmp_path / "fake-codex"
    command.write_text(
        "#!/bin/sh\n"
        f"printf '%s\\n' \"$@\" > {args_path}\n"
        "output=''\n"
        "prev=''\n"
        "for arg in \"$@\"; do\n"
        "  if [ \"$prev\" = '--output-last-message' ]; then output=\"$arg\"; fi\n"
        "  prev=\"$arg\"\n"
        "done\n"
        "printf 'codex response\\n' > \"$output\"\n",
        encoding="utf-8",
    )
    command.chmod(0o755)
    choices = {
        "deep_reading": ("gpt-6.2-sol", "medium"),
        "report_localization": ("gpt-6.3-astra", "high"),
        "verifier": ("gpt-6-luna", "xhigh"),
        "anchor_repair": ("gpt-6.2-sol", "low"),
    }
    routes = {task: dict(provider="codex", model=model, reasoning_effort=effort)
              for task, (model, effort) in choices.items()}
    del routes["verifier"]["reasoning_effort"]  # Inherit the shared provider default.
    config = parse_config({
        "topics": [],
        "model_providers": {"codex": {"kind": "codex_cli", "command": shlex.quote(str(command))}},
        "models": {"task_routes": routes},
    }, require_topics=False)
    cache = {}
    for task, (model, effort) in choices.items():
        route = resolve_task_route(config, SecretManager(InMemorySecretBackend()), task)
        assert resolve_task_route_preview(config, task).reasoning_effort == effort
        assert isinstance(route.provider, CodexCliProvider)
        response = route.provider.complete([Message(role="user", content="hello")],
                                           model=route.model)
        args = args_path.read_text(encoding="utf-8").splitlines()
        assert response.metadata["reasoning_effort"] == effort
        assert args[args.index("-m") + 1] == model
        assert f'model_reasoning_effort="{effort}"' in args
        cache[task] = route.provider.cache_identity
    assert cache["deep_reading"] != cache["anchor_repair"]
    assert config.model_providers["codex"].reasoning_effort == "xhigh"
    other = resolve_task_route_preview(config, "deep_reading", provider_override="deepseek")
    assert other.reasoning_effort == "high"
    assert resolve_task_route_preview(
        config, "deep_reading", model_override="gpt-6-luna",
    ).reasoning_effort == "xhigh"


@pytest.mark.parametrize(("provider", "model", "effort"), [
    ("codex", "gpt-6-luna", "ultra"),
    ("codex", "gpt-6.2-sol", "persistent"),
    ("deepseek", "deepseek-flash", "medium"),
])
def test_invalid_task_effort_is_rejected_before_running(provider, model, effort) -> None:
    route = dict(provider=provider, model=model, reasoning_effort=effort)
    with pytest.raises(ConfigError, match="reasoning_effort"):
        parse_config({"topics": [], "models": {"task_routes": {"verifier": route}}},
                     require_topics=False)


def test_task_effort_checks_the_effective_model_and_allows_explicit_override() -> None:
    route = {"provider": "codex", "model": "gpt-6-luna"}
    raw = {
        "topics": [],
        "model_providers": {"codex": {"kind": "codex_cli", "reasoning_effort": "persistent"}},
        "models": {"task_routes": {"verifier": route}},
    }
    with pytest.raises(ConfigError, match="reasoning_effort.*gpt-6-luna"):
        parse_config(raw, require_topics=False)

    route["reasoning_effort"] = "xhigh"
    config = parse_config(raw, require_topics=False)
    assert resolve_task_route_preview(config, "verifier").reasoning_effort == "xhigh"
    assert resolve_task_route_preview(
        config, "verifier", model_override="gpt-6.3-astra",
    ).reasoning_effort == "persistent"
    with pytest.raises(ConfigError, match="reasoning_effort.*gpt-6.2-sol"):
        resolve_task_route(config, SecretManager(InMemorySecretBackend()), "verifier",
                           model_override="gpt-6.2-sol")


def test_claude_code_cli_provider_reads_stdout(tmp_path: Path) -> None:
    command = _fake_claude_command(tmp_path)
    config = parse_config({
        "topics": [],
        "model_providers": {"custom_claude": {"kind": "claude_code_cli", "command": str(command)}},
    }, require_topics=False)
    provider = build_provider(config, SecretManager(InMemorySecretBackend()), "custom_claude")

    response = provider.complete([Message(role="user", content="hello")], model="sonnet")

    assert response.content == "claude response"
    assert response.metadata["provider"] == "custom_claude"


def test_cli_provider_failure_reports_stdout_when_stderr_is_empty(tmp_path: Path) -> None:
    command = tmp_path / "fake-failing-claude"
    command.write_text("#!/bin/sh\nprintf 'API error from stdout\\n'\nexit 1\n", encoding="utf-8")
    command.chmod(0o755)
    provider = ClaudeCodeCliProvider(name="claude", command=str(command))

    try:
        provider.complete([Message(role="user", content="hello")], model="sonnet")
    except AnalysisError as exc:
        assert "API error from stdout" in str(exc)
    else:
        raise AssertionError("Expected AnalysisError")


def test_cli_provider_timeout_reports_configured_seconds(tmp_path: Path) -> None:
    command = tmp_path / "fake-slow-codex"
    command.write_text("#!/bin/sh\nsleep 2\n", encoding="utf-8")
    command.chmod(0o755)
    provider = CodexCliProvider(name="codex", command=str(command), timeout_seconds=1)

    try:
        provider.complete([Message(role="user", content="hello")], model="fake-model")
    except AnalysisError as exc:
        message = str(exc)
    else:
        raise AssertionError("Expected AnalysisError")

    assert "codex command timed out after 1 seconds" in message


def test_task_specific_override_beats_global_provider(tmp_path: Path) -> None:
    command = _fake_codex_command(tmp_path)
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "model_providers": {
                "codex": {"kind": "codex_cli", "command": str(command)},
            },
        }
    )
    manager = SecretManager(InMemorySecretBackend())

    route = resolve_task_route(
        config,
        manager,
        "verifier",
        provider_override="codex",
        global_provider="deepseek",
        global_model="deepseek-flash",
        default_local=False,
    )

    assert route.provider_name == "codex"
    assert route.model == "gpt-6-luna"
    assert isinstance(route.provider, CodexCliProvider)


def test_deep_reading_route_defaults_to_deepseek_v4_flash() -> None:
    config = _deepseek_route_config()
    manager = SecretManager(InMemorySecretBackend())

    route = resolve_task_route(config, manager, "deep_reading")

    assert route.provider_name == "deepseek"
    assert route.model == "deepseek-flash"
    assert isinstance(route.provider, OpenAICompatibleProvider)


def test_provider_override_keeps_matching_task_model() -> None:
    config = _deepseek_route_config()
    manager = SecretManager(InMemorySecretBackend())

    route = resolve_task_route(
        config,
        manager,
        "deep_reading",
        provider_override="deepseek",
    )

    assert route.provider_name == "deepseek"
    assert route.model == "deepseek-flash"


def test_model_override_wins_over_matching_task_model() -> None:
    config = _deepseek_route_config()
    manager = SecretManager(InMemorySecretBackend())

    route = resolve_task_route(
        config,
        manager,
        "deep_reading",
        provider_override="deepseek",
        model_override="deepseek-explicit",
    )

    assert route.provider_name == "deepseek"
    assert route.model == "deepseek-explicit"


def test_source_gist_route_stays_on_lightweight_deepseek_model() -> None:
    config = _deepseek_route_config()
    manager = SecretManager(InMemorySecretBackend())

    route = resolve_task_route(
        config,
        manager,
        "source_gist",
        provider_override="deepseek",
    )

    assert route.provider_name == "deepseek"
    assert route.model == "deepseek-flash"


def test_anchor_repair_route_defaults_to_deepseek_v4_flash() -> None:
    config = _deepseek_route_config()
    manager = SecretManager(InMemorySecretBackend())

    route = resolve_task_route(config, manager, "anchor_repair")

    assert route.provider_name == "deepseek"
    assert route.model == "deepseek-flash"
    assert isinstance(route.provider, OpenAICompatibleProvider)


def test_deepseek_provider_replacement_uses_xiaomi_default_model() -> None:
    config = _deepseek_route_config()
    manager = SecretManager(InMemorySecretBackend())

    route = resolve_task_route(
        config,
        manager,
        "deep_reading",
        provider_replacements={"deepseek": "xiaomi"},
    )

    assert route.provider_name == "xiaomi"
    assert route.model == "mimo-v2.5-pro"
    assert isinstance(route.provider, OpenAICompatibleProvider)


def test_deepseek_provider_replacement_keeps_non_deepseek_verifier(tmp_path: Path) -> None:
    command = _fake_codex_command(tmp_path)
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "model_providers": {
                "codex": {"kind": "codex_cli", "command": str(command)},
            },
            "models": {
                "task_routes": {
                    "verifier": {"provider": "codex", "model": "gpt-5.4"},
                }
            },
        }
    )
    manager = SecretManager(InMemorySecretBackend())

    route = resolve_task_route(
        config,
        manager,
        "verifier",
        provider_replacements={"deepseek": "xiaomi"},
    )

    assert route.provider_name == "codex"
    assert route.model == "gpt-5.4"
    assert isinstance(route.provider, CodexCliProvider)


def test_task_specific_provider_override_beats_deepseek_replacement() -> None:
    config = _deepseek_route_config()
    manager = SecretManager(InMemorySecretBackend())

    route = resolve_task_route(
        config,
        manager,
        "deep_reading",
        provider_override="deepseek",
        provider_replacements={"deepseek": "xiaomi"},
    )

    assert route.provider_name == "deepseek"
    assert route.model == "deepseek-flash"


def test_global_provider_override_keeps_global_behavior() -> None:
    config = _deepseek_route_config()
    manager = SecretManager(InMemorySecretBackend())

    route = resolve_task_route(
        config,
        manager,
        "source_gist",
        global_provider="xiaomi",
        provider_replacements={"deepseek": "openai"},
    )

    assert route.provider_name == "xiaomi"
    assert route.model == "mimo-v2.5-pro"


def _deepseek_route_config() -> AppConfig:
    return parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "models": {
                "task_routes": {
                    "source_gist": {"provider": "deepseek", "model": "deepseek-flash"},
                    "deep_reading": {
                        "provider": "deepseek",
                        "model": "deepseek-flash",
                    },
                    "anchor_repair": {
                        "provider": "deepseek",
                        "model": "deepseek-flash",
                    },
                }
            },
        }
    )


def _fake_codex_command(tmp_path: Path, *, args_path: Path | None = None) -> Path:
    command = tmp_path / "fake-codex"
    record_args = f'printf \'%s\\n\' "$@" > {shlex.quote(str(args_path))}\n' if args_path else ""
    command.write_text(
        "#!/bin/sh\n"
        f"{record_args}"
        "output=''\n"
        "prev=''\n"
        "for arg in \"$@\"; do\n"
        "  if [ \"$prev\" = '--output-last-message' ]; then output=\"$arg\"; fi\n"
        "  prev=\"$arg\"\n"
        "done\n"
        "printf 'codex response\\n' > \"$output\"\n",
        encoding="utf-8",
    )
    command.chmod(0o755)
    return command


def _fake_claude_command(tmp_path: Path) -> Path:
    command = tmp_path / "fake-claude"
    command.write_text("#!/bin/sh\nprintf 'claude response\\n'\n", encoding="utf-8")
    command.chmod(0o755)
    os.environ["PATH"] = f"{tmp_path}:{os.environ.get('PATH', '')}"
    return command
