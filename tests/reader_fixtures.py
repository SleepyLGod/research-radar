"""Explicit synthetic context limits and source selections for offline model doubles."""

import json
from dataclasses import replace

from fixtures.offline_frozen.source_reply import source_response as source_response

from research_radar.analysis.paper_reading import (
    PaperReading,
    ReaderExplanation,
    ReaderExplanationParagraph,
    parse_paper_reading,
)
from research_radar.analysis.providers import Message, ModelResponse, StaticProvider
from research_radar.analysis.reader_input import ReaderContextBudget
from research_radar.analysis.source_references import build_source_index
from research_radar.discovery.base import DiscoveryContext
from research_radar.models import Artifact, EvidenceAnchor, SourceCandidate, SourceType

FIXTURE_TEXT = "Memory benchmark fixture."
OFFLINE_READER_CONTEXTS = {
    model: ReaderContextBudget(1_000_000, 32_768, 4_096)
    for model in (
        "fake-reader",
        "fake-verifier",
        "fake-reviewer",
        "fake-model",
        "offline",
        "offline-model",
        "offline-reader",
        "offline-verifier",
        "fixture-reader",
        "fixture-verifier",
        "deepseek-flash",
        "alias",
        "gpt-6-luna",
        "fake-analyst",
        "gpt-test",
        "codex_or_openai_high_reasoning",
    )
}


class OfflineStaticProvider(StaticProvider):
    """Fixture answer with declared fake capacity; never a production capacity claim."""

    reader_contexts = OFFLINE_READER_CONTEXTS

    def complete(self, messages: list[Message], *, model: str) -> ModelResponse:
        response = super().complete(messages, model=model)
        return replace(response, content=source_response(response.content, messages))


def legacy_saved_anchors(records: list[dict]) -> list[EvidenceAnchor]:
    """Keep saved quotes and human locations, not full-paper IDs invalid on excerpt fixtures."""
    anchors = []
    for record in records:
        anchor = EvidenceAnchor(**record)
        location = anchor.location.partition("; source block ")[0] if anchor.location else None
        anchors.append(replace(anchor, location=location))
    return anchors


class CapturingProvider(OfflineStaticProvider):
    """Repeat one response and record every call."""

    name = "capturing"

    def __init__(self, content: str) -> None:
        super().__init__(content)
        self.messages: list[list[Message]] = []

    def complete(self, messages: list[Message], *, model: str) -> ModelResponse:
        self.messages.append(messages)
        return super().complete(messages, model=model)


class SequenceProvider:
    """Test provider that returns a sequence of model responses."""

    name = "sequence"
    reader_contexts = OFFLINE_READER_CONTEXTS

    def __init__(self, responses: list[str]) -> None:
        self.responses = responses
        self.messages: list[list[Message]] = []

    def complete(self, messages: list[Message], *, model: str) -> ModelResponse:
        """Return the next response and record the prompt."""

        self.messages.append(messages)
        if not self.responses:
            raise AssertionError("No more fixture responses")
        return ModelResponse(content=source_response(self.responses.pop(0), messages), model=model)


def supporting_verifier(count: int = 7) -> SequenceProvider:
    """Approve the seven claims in _deep_reading_json or a specified fixture count."""
    return SequenceProvider([json.dumps({"decisions": [
        {"claim_index": i, "status": "supported", "reason": "Fixture evidence matches."}
        for i in range(1, count + 1)
    ]})])


DEEP_READING_FIXTURE_TEXT = """
Agent memory systems require grounded retrieval.
Require cited memory evidence before crediting answers.
The paper studies grounded answerability rather than answer match alone.
The system only evaluates benchmark-style tasks.
The useful contribution is the evaluation lens.
Memory benchmarks reward unsupported answers.
The evaluation runs on a fixture benchmark.
Accuracy is the main fixture metric.
The fixture result shows grounded answers score higher.
""".strip()


def _complete_paper_fixture_text() -> str:
    return "\n".join(
        [
            "[page 1]",
            "Abstract\nAgent memory systems require grounded retrieval.",
            "[page 2]",
            "Introduction\nMemory benchmarks reward unsupported answers.",
            "[page 3]",
            "Method\nRequire cited memory evidence before crediting answers.",
            "The paper studies grounded answerability rather than answer match alone.",
            "[page 4]",
            "Evaluation\nThe evaluation runs on a fixture benchmark.",
            "Accuracy is the main fixture metric.",
            "The fixture result shows grounded answers score higher.",
            "[page 5]",
            "Limitations\nThe system only evaluates benchmark-style tasks.",
            "[page 6]",
            "Conclusion\nThe useful contribution is the evaluation lens.",
            "Additional full paper context.\n" * 500,
        ]
    )


class FakeConnector:
    name = "fake"

    def discover(self, context: DiscoveryContext) -> list[SourceCandidate]:
        return [
            SourceCandidate(
                title="A careful paper",
                url="https://example.com/paper",
                source_type=SourceType.PAPER,
                source_name=self.name,
                summary="This paper reports an agent memory benchmark with clear evidence.",
                score=1.0,
            )
        ]


def _deep_reading_json() -> str:
    return """
    {
      "deep_readings": {
        "area_context": {
          "background": "Agent memory systems require grounded retrieval.",
          "active_questions": ["How should memory evidence be scored?"],
          "common_baselines": ["Answer-only scoring"],
          "evidence": [{"quote": "Agent memory systems require grounded retrieval."}]
        },
        "problem_solution": {
          "problem": "Memory benchmarks reward unsupported answers.",
          "why_it_matters": "Scores can hide ungrounded guessing.",
          "hidden_assumptions": ["Retrieved memory evidence exists."],
          "solution": "Require cited memory evidence before crediting answers.",
          "mechanism": "The evaluator checks answers against retrieved memory items.",
          "evidence": [{"quote": "Require cited memory evidence before crediting answers."}]
        },
        "related_work": {
          "prior_work": ["Answer-only memory benchmarks"],
          "novelty": "It evaluates grounded answerability rather than answer match alone.",
          "repackaging_risk": "It is an evaluation lens, not a new memory store.",
          "evidence": [{"quote": "grounded answerability rather than answer match"}]
        },
        "experiments": {
          "setup": "The evaluation runs on a fixture benchmark.",
          "metrics_benchmarks": ["Accuracy is the main fixture metric."],
          "main_findings": "The fixture result shows grounded answers score higher.",
          "cost_robustness_findings": "unknown",
          "known_caveats": "unknown",
          "evidence": [{"quote": "The evaluation runs on a fixture benchmark."}]
        },
        "limitations": {
          "explicit_limitations": ["It only evaluates benchmark-style tasks."],
          "inferred_weaknesses": ["Deployment behavior remains untested."],
          "evidence": [{"quote": "only evaluates benchmark-style tasks"}]
        },
        "critical_assessment": {
          "overclaiming_risk": "Medium",
          "weak_evaluations": ["No long-horizon deployment evaluation"],
          "missing_ablations": ["No retrieval-format ablation"],
          "bottom_line": "The useful contribution is the evaluation lens.",
          "evidence": [{"quote": "useful contribution is the evaluation lens"}]
        },
        "plain_language_example": "A correct answer without evidence should not get full credit.",
        "essence": "The source reframes memory quality as grounded recall.",
        "unsupported_or_rejected_claims": []
      }
    }
    """


def _deep_reading_claim_units_json() -> str:
    payload = json.loads(_deep_reading_json())
    body = payload["deep_readings"]
    del body["experiments"]
    body["claim_units"] = [
        {"section": "problem", "claim_kind": "fact", "publishable_default": True,
         "text": "Memory benchmarks reward unsupported answers.",
         "evidence": [{"quote": "Memory benchmarks reward unsupported answers."}]},
        {"section": "experiment", "claim_kind": "interpretation", "publishable_default": True,
         "text": "The paper proves all agent memory evaluations are solved.",
         "evidence": [{
             "quote": "The paper studies grounded answerability rather than answer match alone."
         }]},
    ]
    return json.dumps(payload)


def _artifact() -> Artifact:
    return Artifact(
        source=SourceCandidate(
            title="Evidence-Checked Memory Agents",
            url="https://example.com/evidence-memory",
            source_type=SourceType.PAPER,
            source_name="fixture",
        ),
        text=FIXTURE_TEXT,
    )


def reading_fields(text: str = FIXTURE_TEXT) -> dict:
    """The original Reader fields, without claim units or reader-facing prose."""
    return {
        "area_context": {"background": text, "evidence": [{"quote": text}]},
        "problem_solution": {
            "problem": text, "why_it_matters": text, "hidden_assumptions": [],
            "solution": text, "mechanism": text, "evidence": [{"quote": text}],
        },
        "related_work": {"prior_work": [], "novelty": text, "repackaging_risk": text,
                         "evidence": [{"quote": text}]},
        "limitations": {"explicit_limitations": [text], "inferred_weaknesses": [],
                        "evidence": [{"quote": text}]},
        "critical_assessment": {"overclaiming_risk": "Low", "weak_evaluations": [],
                                "missing_ablations": [], "bottom_line": text,
                                "evidence": [{"quote": text}]},
        "essence": text,
        "plain_language_example": text,
    }


def _claim_units_fixture(
    texts: list[str], *, section: str = "experiment", claim_kind: str = "fact",
    text: str = FIXTURE_TEXT,
) -> str:
    body = reading_fields(text)
    body["related_work"]["prior_work"] = [text]
    body["claim_units"] = [
        {"section": section, "claim_kind": claim_kind, "text": claim,
         "evidence": [{"quote": text}], "publishable_default": True}
        for claim in texts
    ]
    return json.dumps({"deep_readings": body})


def missing_anchor_reading(table_quote: str) -> str:
    """The source contains the table row, but the claim lacks its own citation."""
    body = reading_fields(table_quote)
    body["claim_units"] = [{
        "section": "experiment", "claim_kind": "fact", "publishable_default": True,
        "text": "Ours reaches 38.79 overall F1 in Table 7.", "evidence": [],
    }]
    return json.dumps({"deep_readings": body})



def _reading(text: str, ids: list[str]) -> PaperReading:
    artifact = _artifact()
    reading = parse_paper_reading(_claim_units_fixture([artifact.text]), artifact)
    return replace(reading, reader_explanation=ReaderExplanation(
        opening_context=[ReaderExplanationParagraph(text=text, supporting_claim_ids=ids)],
    ))


def current_source_anchors(artifact: Artifact, records: list[dict]) -> list[EvidenceAnchor]:
    """Readdress only unique literal quotes that equal complete current source blocks."""
    index = build_source_index(artifact)
    anchors = []
    for record in records:
        anchor = EvidenceAnchor(**record)
        quote = anchor.quote.strip()
        start = artifact.text.find(quote)
        if (anchor.source_url != artifact.source.url or not quote or start < 0
                or artifact.text.find(quote, start + 1) >= 0):
            raise ValueError("Fixture quote must have one exact occurrence in its source.")
        reference = index.reference_for_span(start, start + len(quote))
        selected = index.resolve(reference)
        if selected["quote"].strip() != quote:
            raise ValueError("Fixture quote differs from the complete current source block.")
        anchors.append(replace(anchor, location=selected["location"]))
    return anchors
