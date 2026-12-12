"""Built-in model choices for task routing, not a live account availability check."""

from dataclasses import dataclass

from research_radar.exceptions import ConfigError


@dataclass(frozen=True)
class ModelOption:
    """A selectable model and its distinct reasoning levels."""

    provider_id: str
    model: str
    title: str
    efforts: tuple[str, ...]
    default_effort: str = "high"


_LUNA = ("low", "medium", "high", "xhigh", "max")
_SOL = (*_LUNA, "ultra")
CODEX_EFFORTS = (*_SOL, "persistent")
MODEL_OPTIONS = (
    ModelOption("codex", "gpt-6.3-astra", "GPT-6.3 Astra", CODEX_EFFORTS),
    ModelOption("codex", "gpt-6.2-sol", "GPT-6.2 Sol", _SOL),
    ModelOption("codex", "gpt-6.1-terra", "GPT-6.1 Terra", _SOL),
    ModelOption("codex", "gpt-6-luna", "GPT-6 Luna", _LUNA, "xhigh"),
    ModelOption("deepseek", "deepseek-flash", "DeepSeek Flash", ("low", "high", "max")),
)


def validate_model_effort(provider: str, model: str, effort: str | None) -> None:
    """Check the effective level only for catalogued provider/model pairs."""
    if effort is None:
        return
    for option in MODEL_OPTIONS:
        if (option.provider_id, option.model) == (provider, model) and effort not in option.efforts:
            raise ConfigError(
                f"reasoning_effort {effort!r} is invalid for {provider}/{model}; "
                f"choose one of {', '.join(option.efforts)}."
            )
