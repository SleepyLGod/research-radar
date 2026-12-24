import pytest

from research_radar.config import ConfigError, parse_config


def test_catalog_budgets_apply_only_to_builtin_routes() -> None:
    providers = parse_config({"topics": []}, require_topics=False).model_providers
    codex = providers["codex"].reader_contexts
    assert {model: budget.context_window_tokens for model, budget in codex.items()} == {
        "gpt-6-luna": 258_400, "gpt-6.1-terra": 475_000,
        "gpt-6.2-sol": 475_000, "gpt-6.3-astra": 258_400,
    }
    flash = providers["deepseek"].reader_contexts["deepseek-flash"]
    assert flash.context_window_tokens == 1_000_000
    custom = parse_config({"topics": [], "model_providers": {
        "deepseek": {"kind": "openai_compatible", "base_url": "https://example.org/custom"},
        "codex": {"kind": "codex_cli", "command": "/opt/wrapper"},
    }}, require_topics=False).model_providers
    assert not custom["deepseek"].reader_contexts
    assert not custom["codex"].reader_contexts


def test_explicit_budget_overrides_only_that_model() -> None:
    providers = parse_config({"topics": [], "model_providers": {"codex": {
        "kind": "codex_cli", "command": "/opt/bin/codex",
        "reader_contexts": {"gpt-6-luna": {
            "context_window_tokens": 5000, "output_reserve_tokens": 900,
            "overhead_reserve_tokens": 100,
        }},
    }}}, require_topics=False).model_providers
    budgets = providers["codex"].reader_contexts
    assert budgets["gpt-6-luna"].context_window_tokens == 5000
    assert budgets["gpt-6.2-sol"].context_window_tokens == 475_000


@pytest.mark.parametrize("budget", [None, 1, 32768])
def test_openai_output_budget_is_optional(budget: int | None) -> None:
    config = parse_config({
        "topics": [{"id": "memory", "queries": ["agent memory"]}],
        "model_providers": {"custom": {"kind": "openai_compatible", "max_tokens": budget}},
    })

    assert config.model_providers["custom"].max_tokens == budget
    assert config.model_providers["deepseek"].max_tokens is None


@pytest.mark.parametrize("budget", [0, -1, True, False, 1.5, "32768"])
def test_invalid_openai_output_budget_is_rejected(budget: object) -> None:
    with pytest.raises(ConfigError, match="max_tokens.*positive integer"):
        parse_config({
            "topics": [{"id": "memory", "queries": ["agent memory"]}],
            "model_providers": {"custom": {"kind": "openai_compatible", "max_tokens": budget}},
        })


def test_output_budget_is_not_silently_ignored_by_cli_provider() -> None:
    with pytest.raises(ConfigError, match="max_tokens.*only valid for openai_compatible"):
        parse_config({
            "topics": [{"id": "memory", "queries": ["agent memory"]}],
            "model_providers": {"codex": {"kind": "codex_cli", "max_tokens": 32768}},
        })


def test_parse_config_allows_empty_topics_only_when_explicitly_requested() -> None:
    with pytest.raises(ConfigError, match="at least one topic"):
        parse_config({"project": {"name": "ResearchRadar"}, "topics": []})

    config = parse_config(
        {"project": {"name": "ResearchRadar"}, "topics": []},
        require_topics=False,
    )

    assert config.topics == []


@pytest.mark.parametrize(
    ("legacy_config", "message"),
    [
        ({"cadence": {"daily_monitor": "09:00"}}, "cadence"),
        ({"publishing": {"auto_publish": False}}, "publishing"),
        ({"security": {"encrypt_storage": True}}, "encrypt_storage"),
    ],
)
def test_parse_config_rejects_removed_settings(
    legacy_config: dict[str, object],
    message: str,
) -> None:
    data = {
        "project": {"name": "ResearchRadar"},
        "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        **legacy_config,
    }

    with pytest.raises(ConfigError, match=message):
        parse_config(data)


def test_parse_config_accepts_default_plan_shape() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [
                {
                    "id": "agent-memory",
                    "queries": ["agent memory systems"],
                    "paper_queries": ["Memory in the LLM Era"],
                    "web_queries": ["agent memory systems paper"],
                    "exclusion_terms": ["translation memory"],
                    "priority_sources": ["arxiv.org", "github.com"],
                }
            ],
            "security": {"secret_backend": "keychain"},
        }
    )

    assert config.project.name == "ResearchRadar"
    assert config.topic("agent-memory").queries == ["agent memory systems"]
    assert config.topic("agent-memory").paper_queries == ["Memory in the LLM Era"]
    assert config.topic("agent-memory").web_queries == ["agent memory systems paper"]
    assert config.topic("agent-memory").exclusion_terms == ["translation memory"]
    assert config.topic("agent-memory").required_phrases == []
    assert config.topic("agent-memory").negative_phrases == []
    assert config.topic("agent-memory").report_language == "en"
    assert config.discovery.trusted_domains == []
    assert config.discovery.web_search.endpoint is None
    assert config.topic("agent-memory").source_intent == "research_brief"
    assert config.security.secret_backend == "keychain"


def test_parse_config_accepts_archive_git_publish_settings(tmp_path) -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "archive": {
                "checkout": str(tmp_path / "pages"),
                "output_subdir": "archive",
                "base_url": "https://example.com/research-radar/archive",
                "site_language": "zh",
                "remote": "origin",
                "branch": "gh-pages",
            },
        }
    )

    assert config.archive.checkout == tmp_path / "pages"
    assert config.archive.output_subdir == "archive"
    assert config.archive.base_url == "https://example.com/research-radar/archive"
    assert config.archive.site_language == "zh"
    assert config.archive.remote == "origin"
    assert config.archive.branch == "gh-pages"


@pytest.mark.parametrize(
    "output_subdir",
    ["../archive", "/tmp/archive", ".", "C:\\archive", "C:archive"],
)
def test_parse_config_rejects_unsafe_archive_output_subdir(output_subdir: str) -> None:
    with pytest.raises(ConfigError, match="output_subdir"):
        parse_config(
            {
                "project": {"name": "ResearchRadar"},
                "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
                "archive": {"output_subdir": output_subdir},
            }
        )


def test_parse_config_accepts_private_email_settings() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "email": {
                "smtp_host": "smtp.example.com",
                "smtp_port": 587,
                "security": "starttls",
                "username": "reader@example.com",
                "password_secret": "email.smtp_password",
                "from_address": "reader@example.com",
                "to_address": "reader@example.com",
            },
        }
    )

    assert config.email.smtp_host == "smtp.example.com"
    assert config.email.smtp_port == 587
    assert config.email.security == "starttls"
    assert config.email.password_secret == "email.smtp_password"


def test_parse_config_rejects_plaintext_email_transport() -> None:
    with pytest.raises(ConfigError, match="tls or starttls"):
        parse_config(
            {
                "project": {"name": "ResearchRadar"},
                "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
                "email": {"security": "plaintext"},
            }
        )


def test_parse_config_accepts_implementation_scan_source_intent() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [
                {
                    "id": "agent-memory",
                    "queries": ["agent memory systems"],
                    "source_intent": "implementation_scan",
                }
            ],
        }
    )

    assert config.topic("agent-memory").source_intent == "implementation_scan"


def test_parse_config_accepts_topic_precision_and_language() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [
                {
                    "id": "agent-memory",
                    "queries": ["agent memory systems"],
                    "required_phrases": ["agent memory"],
                    "negative_phrases": ["prefill serving"],
                    "concept_groups": {
                        "agent_context": ["agent memory"],
                        "memory_mechanism": ["persistent recall"],
                    },
                    "report_language": "zh",
                }
            ],
        }
    )

    topic = config.topic("agent-memory")

    assert topic.required_phrases == ["agent memory"]
    assert topic.negative_phrases == ["prefill serving"]
    assert topic.concept_groups == {
        "agent_context": ["agent memory"],
        "memory_mechanism": ["persistent recall"],
    }
    assert topic.report_language == "zh"


def test_parse_config_rejects_invalid_concept_groups() -> None:
    data = {
        "project": {"name": "ResearchRadar"},
        "topics": [
            {
                "id": "agent-memory",
                "queries": ["agent memory"],
                "concept_groups": {"agent_context": "agent memory"},
            }
        ],
    }

    try:
        parse_config(data)
    except ConfigError as exc:
        assert "concept_groups.agent_context" in str(exc)
    else:
        raise AssertionError("Expected ConfigError")


def test_parse_config_rejects_invalid_report_language() -> None:
    data = {
        "project": {"name": "ResearchRadar"},
        "topics": [
            {
                "id": "agent-memory",
                "queries": ["agent memory"],
                "report_language": "fr",
            }
        ],
    }

    try:
        parse_config(data)
    except ConfigError as exc:
        assert "report_language" in str(exc)
    else:
        raise AssertionError("Expected ConfigError")


def test_parse_config_rejects_invalid_source_intent() -> None:
    data = {
        "project": {"name": "ResearchRadar"},
        "topics": [
            {
                "id": "agent-memory",
                "queries": ["agent memory"],
                "source_intent": "project_recommendation",
            }
        ],
    }

    try:
        parse_config(data)
    except ConfigError as exc:
        assert "source_intent" in str(exc)
    else:
        raise AssertionError("Expected ConfigError")


def test_parse_config_accepts_discovery_settings() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "discovery": {
                "trusted_domains": ["arxiv.org", "openreview.net"],
                "web_search": {
                    "provider": "generic",
                    "endpoint": "https://search.example.test/api",
                    "header_secret_name": "web_search.api_key",
                    "max_results": 7,
                    "search_depth": "fast",
                    "timeout_seconds": 12,
                },
            },
        }
    )

    assert config.discovery.trusted_domains == ["arxiv.org", "openreview.net"]
    assert config.discovery.web_search.provider == "generic"
    assert config.discovery.web_search.endpoint == "https://search.example.test/api"
    assert config.discovery.web_search.header_secret_name == "web_search.api_key"
    assert config.discovery.web_search.max_results == 7
    assert config.discovery.web_search.search_depth == "fast"
    assert config.discovery.web_search.timeout_seconds == 12


def test_parse_config_accepts_tavily_web_search() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "discovery": {
                "web_search": {
                    "provider": "tavily",
                    "header_secret_name": "web_search.api_key",
                    "search_depth": "basic",
                },
            },
        }
    )

    assert config.discovery.web_search.provider == "tavily"
    assert config.discovery.web_search.endpoint is None
    assert config.discovery.web_search.header_secret_name == "web_search.api_key"
    assert config.discovery.web_search.timeout_seconds == 30


def test_parse_config_rejects_unknown_web_search_provider() -> None:
    data = {
        "project": {"name": "ResearchRadar"},
        "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        "discovery": {
            "web_search": {
                "provider": "unknown",
            }
        },
    }

    try:
        parse_config(data)
    except ConfigError as exc:
        assert "discovery.web_search.provider" in str(exc)
    else:
        raise AssertionError("Expected ConfigError")


def test_default_command_providers_have_longer_timeout() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        }
    )

    assert config.model_providers["codex"].timeout_seconds == 1800
    assert config.model_providers["codex"].reasoning_effort == "xhigh"
    assert config.model_providers["claude"].timeout_seconds == 900
    assert [name for name, provider in config.model_providers.items()
            if provider.kind == "claude_code_cli"] == ["claude"]


def test_command_provider_timeout_can_be_overridden() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "model_providers": {
                "custom": {"kind": "codex_cli", "command": "codex"},
                "codex": {
                    "kind": "codex_cli",
                    "command": "codex",
                    "timeout_seconds": 120,
                }
            },
        }
    )

    assert config.model_providers["codex"].timeout_seconds == 120
    assert config.model_providers["custom"].timeout_seconds == 1800


def test_codex_reasoning_effort_is_configurable() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "model_providers": {
                "codex": {
                    "kind": "codex_cli",
                    "command": "codex",
                    "reasoning_effort": "xhigh",
                }
            },
        }
    )

    assert config.model_providers["codex"].reasoning_effort == "xhigh"


def test_openai_compatible_thinking_and_reasoning_effort_are_configurable() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "model_providers": {
                "deepseek": {
                    "kind": "openai_compatible",
                    "base_url": "https://api.deepseek.com/chat/completions",
                    "api_key_secret": "deepseek.api_key",
                    "thinking": "enabled",
                    "reasoning_effort": "high",
                }
            },
        }
    )

    assert config.model_providers["deepseek"].thinking == "enabled"
    assert config.model_providers["deepseek"].reasoning_effort == "high"


def test_default_deepseek_provider_uses_flash_thinking_high() -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        }
    )

    assert config.models.analyst == "deepseek-flash"
    assert config.model_providers["deepseek"].thinking == "enabled"
    assert config.model_providers["deepseek"].reasoning_effort == "high"


def test_thinking_is_rejected_for_non_openai_compatible_provider() -> None:
    data = {
        "project": {"name": "ResearchRadar"},
        "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        "model_providers": {
            "codex": {
                "kind": "codex_cli",
                "command": "codex",
                "thinking": "enabled",
            }
        },
    }

    with pytest.raises(ConfigError, match="only valid for openai_compatible"):
        parse_config(data)


@pytest.mark.parametrize("effort", ["none", "minimal", "low", "medium", "high", "xhigh", "max"])
def test_openai_compatible_accepts_common_reasoning_effort_values(effort: str) -> None:
    config = parse_config(
        {
            "project": {"name": "ResearchRadar"},
            "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
            "model_providers": {
                "openai": {
                    "kind": "openai_compatible",
                    "base_url": "https://api.openai.com/v1/chat/completions",
                    "api_key_secret": "openai.api_key",
                    "reasoning_effort": effort,
                }
            },
        }
    )

    assert config.model_providers["openai"].reasoning_effort == effort


def test_openai_compatible_reasoning_effort_rejects_unknown_value() -> None:
    data = {
        "project": {"name": "ResearchRadar"},
        "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        "model_providers": {
            "deepseek": {
                "kind": "openai_compatible",
                "base_url": "https://api.deepseek.com/chat/completions",
                "api_key_secret": "deepseek.api_key",
                "reasoning_effort": "ultra",
            }
        },
    }

    with pytest.raises(ConfigError, match="none, minimal, low, medium, high, xhigh, or max"):
        parse_config(data)


def test_codex_reasoning_effort_rejects_unknown_value() -> None:
    data = {
        "project": {"name": "ResearchRadar"},
        "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        "model_providers": {
            "codex": {
                "kind": "codex_cli",
                "command": "codex",
                "reasoning_effort": "unsupported",
            }
        },
    }

    with pytest.raises(ConfigError, match="reasoning_effort"):
        parse_config(data)


def test_parse_config_rejects_empty_web_search_endpoint() -> None:
    data = {
        "project": {"name": "ResearchRadar"},
        "topics": [{"id": "agent-memory", "queries": ["agent memory"]}],
        "discovery": {
            "web_search": {
                "endpoint": "",
            }
        },
    }

    try:
        parse_config(data)
    except ConfigError as exc:
        assert "discovery.web_search.endpoint" in str(exc)
    else:
        raise AssertionError("Expected ConfigError")
