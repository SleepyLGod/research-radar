"""Editorial source-grounded controls, not repaired or newly generated model answers."""

import copy
import json
from dataclasses import replace
from pathlib import Path

from publication_fixtures import Composer
from reader_fixtures import OFFLINE_READER_CONTEXTS, reading_fields, source_response
from review_fixtures import SchemaReviewer

from research_radar.analysis.anchor_repair import apply_anchor_resolution
from research_radar.analysis.paper_reading import (
    PaperReading,
    parse_paper_reading,
    validate_paper_reading,
)
from research_radar.analysis.providers import Message, ModelResponse
from research_radar.analysis.source_references import build_source_index
from research_radar.exceptions import AnalysisError
from research_radar.models import Artifact, Claim, SourceCandidate, SourceType

FIXTURES = Path(__file__).parent / "fixtures/method_flow"


def fixture(name: str) -> tuple[Artifact, dict, dict]:
    """Editorial extraction controls cite verbatim saved source excerpts, not live outputs."""
    data = json.loads((FIXTURES / f"{name}.json").read_text())
    source = SourceCandidate(data["title"], data["source_url"], SourceType.PAPER, "offline")
    artifact = Artifact(source, "\n\n".join(data["source_excerpts"]))
    body = reading_fields()
    body["related_work"]["prior_work"] = [body["area_context"]["background"]]
    for key in ("area_context", "problem_solution", "related_work", "limitations",
                "critical_assessment"):
        body[key]["evidence"] = [{"quote": data["source_excerpts"][0]}]
    body["claim_units"] = data["claim_units"]
    body["reader_explanation"] = {}
    body["problem_solution"]["mechanism"] = "unknown"
    body["method_flow"] = data["method_flow"]
    return artifact, {"deep_readings": body}, data


def fact_provider(data: dict, *, link_status: str = "supported") -> Composer:
    return Composer({"decisions": [{"claim_index": i, "status": "supported",
        "reason": "Offline editorial fact control, not live review."}
        for i in range(1, len(data["claim_units"]) + 1)], "method_flow_decisions": [{
            "source_url": data["source_url"], "status": "supported",
            "reason": "Offline check of actual input, operation and output roles."}],
        "method_operation_decisions": [{
            "source_url": data["source_url"], "operation_claim_id": op["operation_claim_id"],
            "status": "supported", "reason": "Offline identified operation control."}
            for op in data["operation_records"]],
        "method_link_decisions": [{
            "source_url": data["source_url"], "from_claim_id": link["from_claim_id"],
            "to_claim_id": link["to_claim_id"], "status": link_status,
            "reason": "Offline link check against quoted source."}
            for link in data["method_flow"]["links"]]})


def extract(name: str) -> tuple[Artifact, PaperReading, list[Claim], dict]:
    artifact, response, data = fixture(name)
    reading = parse_paper_reading(json.dumps(response), artifact)
    claims, _ = validate_paper_reading(reading, artifact)
    claims, _, _ = apply_anchor_resolution(claims, artifact)
    assert all(c.is_publishable() for c in claims)
    contextual, _ = validate_paper_reading(reading, artifact, include_context_claims=True)
    assert len(contextual) == len(claims)  # The broad summary is not a second method assertion.
    return artifact, reading, claims, data


def operations(name: str) -> dict:
    """Editorial role controls; no roles are inferred from legacy list position."""
    data = fixture(name)[2]
    return {"operations": data["operation_records"],
        "links": data["method_flow"]["links"], "gaps": []}


def control(name: str):
    """Declare roles, relation endpoints and Chinese expectations explicitly for two papers."""
    artifact, response, data = fixture(name)
    body = response["deep_readings"]
    body["method_flow"] = {
        "operations": copy.deepcopy(data["operation_records"]),
        "links": [],
        "gaps": [],
    }
    relations = {
        "memconflict": {
            "r1": ("m1", "m2"),
            "r2": ("m2", "m3"),
            "r3": ("m3", "m4"),
            "r4": ("m4", "m5"),
        },
        "memguide": {"r1": ("m2", "m3"), "r2": ("m3", "m4")},
    }[name]
    operation_ids = {op["operation_claim_id"] for op in data["operation_records"]}
    for unit in body["claim_units"]:
        identity = unit["claim_id"]
        unit["method"] = None
        if identity in operation_ids:
            unit["method"] = {"kind": "operation", "from_claim_id": None, "to_claim_id": None}
        if identity in relations:
            start, end = relations[identity]
            unit["method"] = {"kind": "precedes", "from_claim_id": start, "to_claim_id": end}
            body["method_flow"]["links"].append(
                {"from_claim_id": start, "to_claim_id": end, "relation_claim_id": identity}
            )
    # r5 states shared query identity, not a separate chronology fact; no r5 edge is invented.
    if name == "memconflict":
        unit = next(unit for unit in body["claim_units"] if unit["claim_id"] == "m5")
        unit["text"] = (
            "The framework issues a query after the corresponding evaluable session "
            "has been ingested and uses only the available history prefix."
        )
        extra = [
            (
                "e1",
                "experiment",
                "The main white-box evaluation uses K=3.",
                "The main white-box evaluation uses 𝐾= 3.",
                "Experiment: 主要白盒评估使用 K=3。",
            ),
            (
                "e2",
                "experiment",
                "Overall averages are macro-averages over conflict types.",
                "we report metrics separately by conflict type and compute overall averages "
                "as macro-averages over\nconflict types",
                "Experiment: 总体平均按冲突类型取宏平均。",
            ),
            (
                "e3",
                "experiment",
                "The authors report that no system dominates all metrics and conflict types.",
                "No system dominates\nall metrics and conflict types.",
                "Experiment: 作者报告，没有系统在所有指标与冲突类型上占优。",
            ),
            (
                "l1",
                "limitations",
                "The benchmark is constructed through controlled simulation rather than "
                "naturally occurring long-term human interactions.",
                "it is still constructed through controlled simulation\nrather than collected "
                "from naturally occurring long-term human interactions.",
                "Limitations: 基准通过受控模拟构建，而非采集自然发生的长期人类交互。",
            ),
        ]
        experiment = [
            {
                "text": ("这些是两种不同的评测视角：黑盒检查答案，白盒检查检索和排序。"
                         "白盒默认取 top-3 条记忆；总体分数按冲突类型做宏平均，"
                         "而不是让数量更多的一类主导总分。"
                         "作者报告，没有系统在所有指标和冲突类型上占优。"),
                "supporting_claim_ids": ["m6", "e1", "e2", "e3"],
            }
        ]
        limitations = [
            {
                "text": "这些结论来自受控模拟的交互，不能当作自然发生的长期人类交互实验。",
                "supporting_claim_ids": ["l1"],
            }
        ]
    else:
        unit = next(unit for unit in body["claim_units"] if unit["claim_id"] == "m4")
        unit["text"] = (
            "Response Generation produces a response using dialogue context, core "
            "memory facts and missing slots, omitting auxiliary questions."
        )
        extra = [
            (
                "e1",
                "experiment",
                "The evaluation uses MS-TOD sessions annotated with confirmation-type responses.",
                "we evaluate MemGuide on ses-\nsions from the MS-TOD benchmark that are "
                "annotated with\nconfirmation-type responses",
                "Experiment: 评估使用带有确认型回复标注的 MS-TOD 会话。",
            ),
            (
                "e2",
                "experiment",
                "With Mistral-7B as the reader, the authors report JGA increasing from 0.73 "
                "to 0.80 and DTE decreasing from 2.52 to 1.21.",
                "when using Mistral-7B as the\nLLM Reader, MemGuide increases JGA from "
                "0.73 to 0.80\nand reduces DTE from 2.52 to 1.21",
                "Experiment: 在 Mistral-7B reader 设置下，作者报告 JGA 从 0.73 升至 0.80，"
                "DTE 从 2.52 降至 1.21。",
            ),
            (
                "l1",
                "limitations",
                "The single-session MemGuide variant disables missing slot guided filtering "
                "while retaining QA memory.",
                "MemGuide∗ is a single-session variant of\nMemGuide, where the missing slot "
                "guided filtering is dis-\nabled while retaining the QA memory.",
                "Limitations: 单会话 MemGuide 变体关闭缺失槽位引导筛选，但保留 QA 记忆。",
            ),
        ]
        experiment = [
            {
                "text": ("实验使用 MS-TOD 中带有确认型回复标注的会话。"
                         "在 Mistral-7B reader 这一设置下，作者报告 JGA 从 0.73 升至 0.80，"
                         "DTE 从 2.52 降至 1.21；这组数值对应该模型与任务设置，"
                         "不是所有模型的统一结果。"),
                "supporting_claim_ids": ["e1", "e2"],
            }
        ]
        limitations = [
            {
                "text": ("单会话实验还使用一个关闭缺失槽位引导筛选、保留 QA 记忆的变体。"
                         "它不是完整多会话流程，阅读单会话结果时需要保留这个区别。"),
                "supporting_claim_ids": ["l1"],
            }
        ]
    for identity, section, text, quote, translated in extra:
        body["claim_units"].append(
            {
                "claim_id": identity,
                "section": section,
                "claim_kind": "fact",
                "text": text,
                "evidence": [{"quote": quote}],
                "publishable_default": True,
                "method": None,
            }
        )
        data["writer_control"]["claims"].append({"claim_id": identity, "text": translated})
    body["reader_explanation"] = {}
    data["writer_control"]["reader_explanation"].update(
        experiment_interpretation=experiment, limitations_discussion=limitations
    )
    artifact = replace(artifact, text=artifact.text + "\n\n" + "\n\n".join(row[3] for row in extra))
    return artifact, response, data["writer_control"]


class Reading:
    """A declared editorial extraction passed through the same schema call as a real Reader."""

    name = "offline-reader"
    supports_response_schema = True
    reader_contexts = OFFLINE_READER_CONTEXTS

    def __init__(self, response: dict, order: list[str]) -> None:
        self.response, self.order = response, order

    def complete(self, *_args: object, **_kwargs: object) -> ModelResponse:
        raise AssertionError("No Reader fallback")

    def complete_with_schema(
        self, messages: list[Message], *, model: str, response_schema: dict,
    ) -> ModelResponse:
        if "revisions" in response_schema["properties"]:
            self.order.append("amend")
            return ModelResponse(json.dumps({"revisions": {
                identity: {"text": None, "evidence": [],
                           "reason": "Offline control declines to change the extraction."}
                for identity in response_schema["properties"]["revisions"]["properties"]
            }}), model)
        self.order.append("reader")
        body = response_schema["properties"]["deep_readings"]["items"]["properties"]
        assert all("method" in variant["required"]
                   for variant in body["claim_units"]["items"]["anyOf"])
        return ModelResponse(source_response(json.dumps(self.response), messages), model)


class Writing:
    """Human-authored Chinese control, not a live writing-quality measurement."""

    name = "offline-writer"
    reader_contexts = OFFLINE_READER_CONTEXTS

    def __init__(self, response: dict, order: list[str]) -> None:
        self.response, self.order = response, order

    def complete(self, messages: list[Message], *, model: str) -> ModelResponse:
        self.order.append("writer")
        return ModelResponse(json.dumps(self.response, ensure_ascii=False), model)


class Reviewing(SchemaReviewer):
    def __init__(self, order: list[str], bad: str = "") -> None:
        super().__init__(bad)
        self.order = order

    def complete_with_schema(self, *args: object, **kwargs: object) -> ModelResponse:
        self.order.append("review")
        return super().complete_with_schema(*args, **kwargs)


class Reviewer(SchemaReviewer):
    """The initial uncertain decision and subsequent approvals are explicit offline controls."""

    def __init__(self, status: str = "needs_review") -> None:
        super().__init__()
        self.initial_status = status

    def complete_with_schema(
        self, messages: list[Message], *, model: str, response_schema: dict,
    ) -> ModelResponse:
        first = not self.requests
        result = super().complete_with_schema(messages, model=model,
                                             response_schema=response_schema)
        if first:
            data = json.loads(result.content)
            for key, target in self.requests[-1][2].items():
                if target["kind"] == "fact" and target["claim_id"] == "m1":
                    data["decisions"][key].update(status=self.initial_status,
                        reason="Offline control: the proposed method detail is incomplete.")
            return replace(result, content=json.dumps(data))
        return result


class Reviser:
    """Return a declared amendment using only an offered source block."""

    name = "offline-reviser"
    supports_response_schema = True
    reader_contexts = OFFLINE_READER_CONTEXTS

    def __init__(self, artifact: Artifact, unit: dict, bad: str = "") -> None:
        self.artifact, self.unit, self.bad = artifact, unit, bad
        self.requests = []

    def complete_with_schema(
        self, messages: list[Message], *, model: str, response_schema: dict, **kwargs: object,
    ) -> ModelResponse:
        self.requests.append((messages, response_schema))
        quote = self.unit["evidence"][0]["quote"]
        start = self.artifact.text.index(quote)
        references = build_source_index(self.artifact).references_for_span(
            start, start + len(quote))
        item = {"text": self.unit["text"], "evidence": references,
                "reason": "Offline source-bound amendment, not model acceptance."}
        payload = {"revisions": {self.unit["claim_id"]: item}}
        if self.bad == "declined":
            item.update(text=None, evidence=[], reason="No supported amendment offered.")
        elif self.bad == "missing":
            payload["revisions"] = {}
        elif self.bad == "unknown":
            payload["revisions"] = {"invented": item}
        elif self.bad == "foreign":
            item["evidence"] = [{"source_id": "b0000000000000000:1"}]
        elif self.bad == "empty":
            item["text"] = " "
        elif self.bad == "extra":
            item["status"] = "supported"
        elif self.bad == "duplicate":
            row = json.dumps(item)
            return ModelResponse('{"revisions":{"m1":' + row + ',"m1":' + row + '}}', model)
        elif self.bad == "transport":
            raise AnalysisError("Offline transport failure; do not retry.")
        content = json.dumps(payload)
        if "validate_response" in kwargs:
            kwargs["validate_response"](content)
        return ModelResponse(content, model)
