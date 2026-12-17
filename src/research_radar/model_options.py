"""Built-in model choices for task routing, not a live account availability check."""

from dataclasses import dataclass

from research_radar.analysis.reader_input import ReaderContextBudget
from research_radar.exceptions import ConfigError


@dataclass(frozen=True)
class ModelOption:
    """A selectable model and its distinct reasoning levels."""

    provider_id: str
    model: str
    title: str
    efforts: tuple[str, ...]
    budget: ReaderContextBudget
    default_effort: str = "high"


_LUNA = ("low", "medium", "high", "xhigh", "max")
_SOL = (*_LUNA, "ultra")
CODEX_EFFORTS = (*_SOL, "persistent")
# Planning limits, not account entitlements. See docs/reader-input-evidence.md.
_CODEX_STANDARD = ReaderContextBudget(258_400, 65_536, 8_192, input_encoding="o200k_base")
_CODEX_LARGE = ReaderContextBudget(475_000, 65_536, 8_192, input_encoding="o200k_base")
_FLASH = ReaderContextBudget(1_000_000, 131_072, 8_192, input_encoding="deepseek_v4")
MODEL_OPTIONS = (
    ModelOption("codex", "gpt-6.3-astra", "GPT-6.3 Astra", CODEX_EFFORTS, _CODEX_STANDARD),
    ModelOption("codex", "gpt-6.2-sol", "GPT-6.2 Sol", _SOL, _CODEX_LARGE),
    ModelOption("codex", "gpt-6.1-terra", "GPT-6.1 Terra", _SOL, _CODEX_LARGE),
    ModelOption("codex", "gpt-6-luna", "GPT-6 Luna", _LUNA, _CODEX_STANDARD, "xhigh"),
    ModelOption("deepseek", "deepseek-flash", "DeepSeek Flash", ("low", "high", "max"), _FLASH),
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
