"""App-owned declarations reach shared providers without guessed capacities."""

from pathlib import Path

import pytest
from test_app_bridge_configuration import _app_config, _write_config

from research_radar.analysis.reader_input import ReaderContextBudget
from research_radar.analysis.routing import build_provider
from research_radar.app_bridge.configuration import AppConfigurationError, load_app_configuration
from research_radar.security.secrets import InMemorySecretBackend, SecretManager


def test_preflight_does_not_require_capacity_or_access_providers_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    from research_radar.app_bridge import handlers, runner

    value = _app_config(tmp_path)
    for route in value["routes"]:
        route["model"] = "uncatalogued"
    loaded = load_app_configuration(_write_config(tmp_path, value), require_topics=False)
    monkeypatch.setattr(runner, "dependency_report", lambda: {"offline": {"available": True}})

    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("Offline readiness must not probe providers or read secrets")

    monkeypatch.setattr(handlers, "resolve_task_route", forbidden)
    result = handlers.handle_preflight(
        SimpleNamespace(payload=SimpleNamespace(live_probe=False)), config=loaded,
        secrets=SecretManager(InMemorySecretBackend()), events=object(), pdf_helper_path=None,
    )
    assert result["ready"] is True


@pytest.mark.parametrize("live", [False, True])
def test_preflight_local_routes_need_no_reader_budget_or_provider_probe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, live: bool,
) -> None:
    from types import SimpleNamespace

    from research_radar.app_bridge import handlers, runner

    value = _app_config(tmp_path)
    value["providers"] = [{"id": "local", "kind": "local", "timeout_seconds": 120}]
    for route in value["routes"]:
        route.update(provider_id="local", model="local")
    value["discovery"]["web_search_provider"] = None
    loaded = load_app_configuration(_write_config(tmp_path, value), require_topics=False)

    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("Local preflight must not construct or probe a provider")

    monkeypatch.setattr(runner, "dependency_report", lambda: {"offline": {"available": True}})
    monkeypatch.setattr(handlers, "resolve_task_route", forbidden)
    monkeypatch.setattr(handlers, "probe_provider", forbidden)
    result = handlers.handle_preflight(
        SimpleNamespace(payload=SimpleNamespace(live_probe=live)), config=loaded,
        secrets=SecretManager(InMemorySecretBackend()), events=object(), pdf_helper_path=None,
    )
    assert result["ready"] is True
    assert loaded.research.model_providers["local"].reader_contexts == {}


def test_app_exact_model_budget_reaches_the_shared_provider(tmp_path: Path) -> None:
    value = _app_config(tmp_path)
    limits = {"context_window_tokens": 200000, "output_reserve_tokens": 10000,
              "overhead_reserve_tokens": 5000}
    value["providers"][0]["reader_contexts"] = {"offline-model": limits}
    loaded = load_app_configuration(_write_config(tmp_path, value), require_topics=False)
    provider = build_provider(loaded.research, SecretManager(InMemorySecretBackend()), "deepseek")
    assert provider.reader_contexts["offline-model"] == ReaderContextBudget(**limits)
    assert provider.reader_contexts["deepseek-flash"].context_window_tokens == 1_000_000
    assert "unknown" not in provider.reader_contexts


@pytest.mark.parametrize("value", [[], False, 42, "auto"])
def test_invalid_budget_container_is_not_silently_defaulted(tmp_path: Path, value: object) -> None:
    config = _app_config(tmp_path)
    config["providers"][0]["reader_contexts"] = value
    with pytest.raises(AppConfigurationError):
        load_app_configuration(_write_config(tmp_path, config), require_topics=False)


@pytest.mark.parametrize("budget", [
    {"context_window_tokens": True, "output_reserve_tokens": 1, "overhead_reserve_tokens": 1},
    {"context_window_tokens": 100, "output_reserve_tokens": 99, "overhead_reserve_tokens": 1},
    {"context_window_tokens": 100, "output_reserve_tokens": -1, "overhead_reserve_tokens": 1},
    {"context_window_tokens": 100, "output_reserve_tokens": 1},
    {"context_window_tokens": 100, "output_reserve_tokens": 1, "overhead_reserve_tokens": 1,
     "api_key": "not-permitted"},
])
def test_app_invalid_budget_is_rejected_without_provider_calls(
    tmp_path: Path, budget: object,
) -> None:
    value = _app_config(tmp_path)
    value["providers"][0]["reader_contexts"] = {"offline-model": budget}
    with pytest.raises(AppConfigurationError):
        load_app_configuration(_write_config(tmp_path, value), require_topics=False)
