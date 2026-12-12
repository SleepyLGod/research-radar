"""Offline Chinese writing inputs and responses shared by publication tests."""

import json

from reader_fixtures import (
    FIXTURE_TEXT,
    OFFLINE_READER_CONTEXTS,
    SequenceProvider,
    _claim_units_fixture,
    source_response,
)

from research_radar.analysis import review
from research_radar.analysis.paper_reading import (
    PaperReading,
    parse_paper_reading,
    reading_to_claims,
)
from research_radar.analysis.providers import Message, ModelResponse
from research_radar.analysis.reader_input import ReaderContextBudget
from research_radar.models import Artifact, Claim, SourceCandidate, SourceType

URL = "https://example.com/paper"
FACT = "The authors evaluate 12 simulated users."


class OfflineProvider(SequenceProvider):
    """Record the order of production calls, including attempts that fail."""

    name = "offline-publication"
    reader_contexts = {**OFFLINE_READER_CONTEXTS,
                       "fake-localizer": ReaderContextBudget(1000000, 32768, 8192)}

    def __init__(self, responses: list[str], order: list[str], label: str) -> None:
        super().__init__(list(responses))
        self.order = order
        self.label = label

    def complete(self, messages: list[Message], *, model: str) -> ModelResponse:
        self.order.append(self.label)
        return super().complete(messages, model=model)


def reading_response() -> str:
    """One explicit source-bound claim and one candidate explanation."""
    payload = json.loads(_claim_units_fixture([FIXTURE_TEXT]))
    body = payload["deep_readings"]
    body["claim_units"][0]["claim_id"] = "c1"
    body["reader_explanation"] = {
        "solution_walkthrough": [{"text": FIXTURE_TEXT, "supporting_claim_ids": ["c1"]}],
    }
    return json.dumps(payload)


class Composer:
    """Controlled answers; parsing and publication decisions use production code."""

    name = "offline"
    reader_contexts = {"offline": ReaderContextBudget(1000000, 32768, 8192)}

    def __init__(self, payload: dict | list[dict]) -> None:
        self.payloads = list(payload) if isinstance(payload, list) else [payload]
        self.requests: list[list[Message]] = []

    def complete(self, messages: list[Message], *, model: str) -> ModelResponse:
        self.requests.append(messages)
        assert self.payloads, "Unexpected extra model call"
        return ModelResponse(source_response(json.dumps(self.payloads.pop(0), ensure_ascii=False),
                                             messages), model)


def candidates() -> tuple[PaperReading, Claim]:
    """Return a reading and a candidate fact, without a review decision."""
    artifact = Artifact(SourceCandidate("Paper", URL, SourceType.PAPER, "fixture"), FACT)
    payload = json.loads(_claim_units_fixture([FACT], text=FACT))
    payload["deep_readings"]["claim_units"][0]["claim_id"] = "c1"
    reading = parse_paper_reading(json.dumps(payload), artifact)
    claim, = reading_to_claims(reading)
    return reading, claim


def approved_fact() -> tuple[PaperReading, Claim]:
    """Review a literal fixture fact through the shared review entry, not a status flag."""
    reading, claim = candidates()
    artifact = Artifact(SourceCandidate("Paper", URL, SourceType.PAPER, "fixture"), FACT)
    provider = Composer({"decisions": [{"claim_index": 1, "status": "supported",
                                       "reason": "Offline source-grounded fixture."}]})
    result = review.review_publication_facts([claim], provider, model="offline",
        readings=[reading], artifacts=[artifact])
    return reading, result.claims[0]
