"""Declared context planning for complete, never-truncated paper input."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from research_radar.analysis.cli_providers import messages_to_prompt
from research_radar.analysis.providers import LLMProvider, Message
from research_radar.exceptions import AnalysisError


@dataclass(frozen=True)
class ReaderContextBudget:
    """Operator-declared capacity and reserves for one exact model identifier."""

    context_window_tokens: int
    output_reserve_tokens: int
    overhead_reserve_tokens: int
    # Set by the built-in route catalog, not by user-supplied capacity overrides.
    input_encoding: Literal["o200k_base", "deepseek_v4"] | None = None

    def __post_init__(self) -> None:
        values = (
            self.context_window_tokens,
            self.output_reserve_tokens,
            self.overhead_reserve_tokens,
        )
        if any(type(value) is not int or value <= 0 for value in values):
            raise ValueError("Reader context limits must be positive integers.")
        if self.output_reserve_tokens + self.overhead_reserve_tokens >= self.context_window_tokens:
            raise ValueError("Reader context reserves must leave room for input.")


class ReaderInputError(AnalysisError):
    """A complete request cannot safely proceed under the declared input policy."""

    def __init__(self, code: str, message: str, audit: dict[str, object]) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.audit = {**audit, "status": "blocked", "code": code}
        self.reader_attempts: list[dict[str, object]] = []


def _estimate(parts: list[str], encoding: str | None, input_bytes: int) -> tuple[int, str]:
    """Count ordinary text with bundled vocabularies, without a runtime download."""
    if encoding == "o200k_base":
        from toktok import batch_count

        return sum(batch_count(parts, encoding, threads=1)), "o200k_base_estimate"
    if encoding == "deepseek_v4":
        from deepseek_tokenizer import ds_token

        count = sum(len(ds_token.encode(part, add_special_tokens=False)) for part in parts)
        return count, "deepseek_v4_estimate"
    return input_bytes, "utf8_bytes_conservative_estimate"


def check_reader_input(
    messages: list[Message],
    provider: LLMProvider,
    *,
    model: str,
    response_schema: dict[str, object] | None = None,
) -> dict[str, object]:
    """Measure a complete request for auditing and batch planning, never admission.

    Local estimates exclude hidden instructions, framing and reasoning. These
    still need the separately declared reserves.
    """

    parts = [messages_to_prompt(messages)]
    schema = (response_schema if response_schema is not None
              else getattr(provider, "response_schema", None))
    if schema is not None:
        parts.append(json.dumps({
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "paper_reading", "strict": True, "schema": schema,
            }},
        }, sort_keys=True, ensure_ascii=False))
    elif getattr(provider, "json_output", False):
        parts.append(json.dumps({"response_format": {"type": "json_object"}}))
    budget = getattr(provider, "reader_contexts", {}).get(model)
    input_bytes = sum(len(part.encode("utf-8")) for part in parts)
    tokens, measurement = _estimate(parts, getattr(budget, "input_encoding", None), input_bytes)
    audit: dict[str, object] = {
        "model": model,
        "input_utf8_bytes": input_bytes,
        "input_tokens_estimate": tokens,
        "measurement": measurement,
    }
    if budget is None:
        return {**audit, "status": "capacity_unknown"}

    output = max(budget.output_reserve_tokens, getattr(provider, "max_tokens", None) or 0)
    total = tokens + output + budget.overhead_reserve_tokens
    return {
        **audit,
        "context_window_tokens": budget.context_window_tokens,
        "output_reserve_tokens": output,
        "overhead_reserve_tokens": budget.overhead_reserve_tokens,
        "planned_total_tokens": total,
        "status": "exceeds_estimate" if total > budget.context_window_tokens else "fits_estimate",
    }
