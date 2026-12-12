"""Offline review targets, prompt expansion and controlled schema replies."""

import json

from research_radar.analysis.providers import Message, ModelResponse
from research_radar.analysis.reader_input import ReaderContextBudget
from research_radar.analysis.review_targets import ReviewTargets
from research_radar.models import Claim, ClaimStatus, EvidenceAnchor

URL = "https://example.test/paper"
PROSE = "We constructed 12 benchmark instances for the experiments."
ROW = "Method A 0.5"


def mixed_claim() -> Claim:
    """Mirror the real c47 case: sample count in text, point estimate in a table."""
    return Claim(
        "The experiments use 12 instances and report a point estimate of 0.5.",
        ClaimStatus.SUPPORTED,
        evidence=[EvidenceAnchor(URL, PROSE), EvidenceAnchor(URL, ROW)],
        metadata={"paper_reading": {"claim_id": "c47"}, "anchor_resolution": {
            "evidence_contexts": [{"source_url": URL, "quote": ROW, "positioned": {
                "selected_cell_ids": ["cell1"], "table": {
                    "table_id": "document-bound-table", "physical_page": 1,
                    "cells": [{"cell_id": "cell1", "row_headers": ["Method A"],
                               "column_headers": ["Score"], "value": "0.5"}],
                },
            }}],
        }},
    )


def selection_reply(contract: ReviewTargets, *, status: str = "supported") -> dict:
    """Explicit offline decisions; source selection itself never supplies approval."""
    return {"decisions": {key: {
        "status": status, "reason": "Explicit offline judgment, not a real model result.",
        "evidence_refs": list(target["direct_evidence"]),
    } for key, target in contract.targets.items()}}


def expand_presentation(payload: dict) -> dict:
    """Decode test request data only; never infer or modify a model response or its decisions."""
    records = payload["source_records"]
    context = payload["source_context"]
    tables: dict[str, dict] = {}
    packets = {packet["packet_id"]: packet["source_parts"]
               for source in context.get("full_sources", [])
               if isinstance(packet := source.get("reading_packet"), dict)}

    def expand(value: object) -> object:
        if isinstance(value, list):
            return [expand(item) for item in value]
        if not isinstance(value, dict):
            return value
        if set(value) == {"source_record_ref"}:
            return expand(records[value["source_record_ref"]])
        if set(value) == {"source_value_ref"}:
            return context["source_values"][value["source_value_ref"]]
        if set(value) == {"$"}:
            ref = value["$"]
            if ref.startswith("v"):
                return context["source_values"][ref]
            assert ref.startswith("s")
            return expand(records[ref])
        if set(value) == {"source_parts_ref"}:
            packet, first, last = value["source_parts_ref"]
            parts = packets[packet]
            positions = {key: i for i, (key, _) in enumerate(parts)}
            assert positions[first] <= positions[last]
            return "".join(text for _, text in parts[positions[first]:positions[last] + 1])
        if {"packet_id", "section_rows", "source_parts"} <= value.keys():
            lines = value["section_prefix"].split("\n")
            for i, role, page, reason, heading, span in value["section_rows"]:
                lines.extend([f"[chunk {i}] role={value['roles'][role]} "
                              f"pages={value['pages'][page]} reason={value['reasons'][reason]}",
                              f"Section: {heading}; source span: {span}", ""])
            return ("\n".join(lines) + "\nSOURCE TEXT\n"
                    + "".join(text for _, text in value["source_parts"]) + "\nEND SOURCE TEXT\n")
        if set(value) == {"field_names", "field_rows"}:
            fields = value["field_names"]
            assert len(fields) == len(set(fields))
            return [expand(dict(zip(fields, row, strict=True))) for row in value["field_rows"]]
        if "cell_ref" in value:
            alias, identity = value["cell_ref"]
            if alias not in tables:
                tables[alias] = expand(context["table_sources"][context["table_aliases"][alias]])
            table = tables[alias]
            cell, = [item for item in table["cells"] if item["cell_id"] == identity]
            shared = {k: cell[k] for k in ("cell_id", "row_headers", "column_headers", "value")}
            if value.get("table_scope"):
                shared.update({k: table[k] for k in ("table_id", "source_url",
                    "source_text_sha256", "document_sha256", "physical_page")})
            return shared | {k: expand(v) for k, v in value.items()
                             if k not in {"cell_ref", "table_scope"}}
        if "span_ref" in value:
            span = expand(records[value["span_ref"]])
            shared = {k: span[k] for k in ("source_text_sha256", "start", "end")}
            shared[value.get("span_literal", "text")] = span["literal"]
            return shared | {k: expand(v) for k, v in value.items()
                             if k not in {"span_ref", "span_literal"}}
        return {key: ([expand(records[ref]) for ref in item]
                     if key == "evidence" and isinstance(item, list)
                     and all(isinstance(ref, str) for ref in item)
                     else {choice: expand(records[ref]) for choice, ref in item.items()}
                     if key == "direct_evidence" and isinstance(item, dict)
                     and all(isinstance(ref, str) for ref in item.values())
                     else expand(item)) for key, item in value.items()}

    decoded = {"source_context": expand({k: v for k, v in context.items()
                                         if k not in {"table_aliases", "source_values"}}),
               "targets": expand(payload["targets"])}
    for target in decoded["targets"].values():
        if target["kind"] in ("fact", "paragraph"):
            target["text"] = target.pop("assertion")["text"]
    return decoded


class SchemaReviewer:
    """Explicit editorial decisions, never an adapter for real or unidentified responses."""

    name = "offline-schema"
    supports_response_schema = True
    reader_contexts = {"offline": ReaderContextBudget(1000000, 32768, 8192)}

    def __init__(self, bad: str = "") -> None:
        self.bad = bad
        self.requests = []

    def complete(self, *_args: object, **_kwargs: object) -> ModelResponse:
        """Reject unexpected plain requests."""
        raise AssertionError("Schema review must not fall back to an unconstrained request")

    def complete_with_schema(
        self, messages: list[Message], *, model: str, response_schema: dict,
    ) -> ModelResponse:
        """Respond to the actual requested targets, optionally with a deliberate defect."""
        content = messages[-1].content
        manifest = json.loads(content.split("REVIEW TARGETS (JSON):\n")[1])
        if "SHARED SOURCE RECORDS (JSON):\n" in content:
            records = json.loads(content.split("SHARED SOURCE RECORDS (JSON):\n")[1].split(
                "\nFULL SOURCE CONTEXT (JSON):\n")[0])
            context = json.loads(content.split("FULL SOURCE CONTEXT (JSON):\n")[1].split(
                "\nREVIEW TARGETS (JSON):\n")[0])
            manifest = expand_presentation({"source_records": records, "source_context": context,
                                            "targets": manifest})["targets"]
        self.requests.append((messages, response_schema, manifest))
        keys = set(manifest)
        decisions_schema = response_schema["properties"]["decisions"]
        assert set(decisions_schema["properties"]) == set(decisions_schema["required"]) == keys
        assert decisions_schema["additionalProperties"] is False
        response = {
            key: {"status": "supported", "reason": "Offline source-bound control."}
            for key in manifest
        }
        for key, target in manifest.items():
            shape = decisions_schema["properties"][key]["properties"]
            if "direct_evidence" in target:
                if "evidence_refs" in shape:
                    response[key]["evidence_refs"] = shape["evidence_refs"]["items"].get("enum", [])
                else:
                    response[key]["evidence_selection"] = dict.fromkeys(
                        target["direct_evidence"], True)
            if target["kind"] == "paragraph":
                response[key]["covered_claim_ids"] = target["supporting_claim_ids"]
            if "comparison_checks" in shape:
                response[key]["comparison_checks"] = {ref: item.get("enum") != [False]
                    for ref, item in shape["comparison_checks"]["properties"].items()}
                if not all(response[key]["comparison_checks"].values()):
                    response[key]["status"] = "needs_review"
        if self.bad == "missing":
            response.pop(next(reversed(response)))
        elif self.bad == "unknown":
            response["not-a-target"] = response.pop(next(iter(response)))
        elif self.bad == "state":
            response[next(iter(response))]["status"] = "maybe"
        elif self.bad == "reason":
            response[next(iter(response))]["reason"] = " "
        elif self.bad == "extra":
            response[next(iter(response))]["claim_index"] = 1
        elif self.bad == "duplicate":
            key = next(iter(response))
            row = json.dumps(response[key])
            return ModelResponse(
                '{"decisions":{'
                + json.dumps(key)
                + ":"
                + row
                + ","
                + json.dumps(key)
                + ":"
                + row
                + "}}",
                model,
            )
        return ModelResponse(json.dumps({"decisions": response}), model)
