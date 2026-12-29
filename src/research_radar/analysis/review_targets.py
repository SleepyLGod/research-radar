"""Source-bound required review targets for the existing constrained-output channel."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Iterator
from copy import deepcopy
from dataclasses import dataclass, field, replace

from research_radar.analysis.anchor_repair import table_binds_measurements
from research_radar.analysis.experimental_results import (
    experimental_assertion_identity,
    named_setup_cells,
    states_setup_values,
    table_comparison_unit,
)
from research_radar.analysis.providers import request_ids
from research_radar.exceptions import AnalysisError
from research_radar.models import Claim, dataclass_to_dict

REVIEW_SCHEMA_ID = "urn:research-radar:review-targets:v4"
COMPARISON_SCHEMA_ID = "urn:research-radar:review-targets:v6"
LEGACY_SELECTION_SCHEMA_ID = "urn:research-radar:review-targets:v3"
LEGACY_EVIDENCE_SCHEMA_ID = "urn:research-radar:review-targets:v2"
_CITATION_ISSUES = ("invalid_facts", "invalid_paragraphs", "invalid_comparisons")


def _share_source_values(payload: dict) -> dict:
    """Share exact repeated field values without factoring whole roles or changing bindings."""
    fields = {"row_headers", "column_headers", "row_header_boxes", "column_header_boxes",
              "quote", "location", "literal", "text", "source_url", "source_text_sha256",
              "document_sha256"}
    counts: Counter[str] = Counter()
    values: dict[str, object] = {}
    keys: dict[str, str] = {}

    def visit(value: object, *, writing: bool = False, field: str = "") -> object:
        if field in fields and isinstance(value, (str, list)):
            encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
            if writing and encoded in keys:
                return {"source_value_ref": keys[encoded]}
            if not writing and len(encoded.encode()) >= 32:
                counts[encoded] += 1
            return value
        if isinstance(value, list):
            return [visit(item, writing=writing) for item in value]
        if not isinstance(value, dict):
            return value
        literal = {"full_sources", "paragraphs"} | ({"text"} if field == "assertion" else set())
        return {k: v if k in literal
                else visit(v, writing=writing, field=k) for k, v in value.items()}

    visit(payload)
    for encoded, count in counts.items():
        key = f"v{len(values) + 1}"
        # Include the directory entry and every reference before factoring short values.
        if (count - 1) * len(encoded.encode()) <= (
            count * len(f'{{"source_value_ref":"{key}"}}') + len(key) + 4
        ):
            continue
        keys[encoded] = key
        values[key] = json.loads(encoded)
    if not values:
        return payload
    packed = visit(payload, writing=True)
    packed["source_context"]["source_values"] = values
    return packed


def _pack_source_rows(value: object) -> object:
    """Compact uniform arrays and existing references in the scoped wire payload."""
    if isinstance(value, dict):
        keys = set(value)
        if keys == {"$"} or keys == {"field_names", "field_rows"}:
            raise ReviewContractError("review_reserved_source_encoding")
        if keys == {"source_record_ref"}:
            return {"$": value["source_record_ref"]}
        if keys == {"source_value_ref"}:
            return {"$": value["source_value_ref"]}
        return {key: item if key in {"full_sources", "paragraphs"} else _pack_source_rows(item)
                for key, item in value.items()}
    if not isinstance(value, list):
        return value
    rows = [_pack_source_rows(item) for item in value]
    if (len(rows) < 3 or not isinstance(rows[0], dict) or not rows[0]
            or not all(isinstance(row, dict) and row.keys() == rows[0].keys() for row in rows)):
        return rows
    fields = list(rows[0])
    packed = {"field_names": fields,
              "field_rows": [[row[field] for field in fields] for row in rows]}

    def size(item: object) -> int:
        return len(json.dumps(item, ensure_ascii=False, separators=(",", ":")).encode())

    return packed if size(packed) < size(rows) else rows


def claim_source_bindings(claim: Claim) -> list[dict]:
    """Bind an assertion to selected cells, not to an unversioned reconstructed table."""
    return [{"table_id": p["table"]["table_id"], "cell_ids": p["selected_cell_ids"],
             "binding_sha256": hashlib.sha256(
                 json.dumps(p["table"], sort_keys=True, ensure_ascii=False).encode()).hexdigest()}
            for context in claim.metadata.get("anchor_resolution", {}).get("evidence_contexts", [])
            if (p := context.get("positioned"))]


def _direct_evidence(claim: Claim, *, setup: bool = False) -> dict[str, dict]:
    result = {}
    contexts = claim.metadata.get("anchor_resolution", {}).get("evidence_contexts", [])
    source_bindings = claim_source_bindings(claim)
    for anchor_index, anchor in enumerate(claim.evidence):
        cells = []
        for context in contexts:
            if (context.get("source_url") != anchor.source_url
                    or context.get("quote") != anchor.quote
                    or not (positioned := context.get("positioned"))):
                continue
            table = positioned["table"]
            selected = set(positioned["selected_cell_ids"])
            if not selected or not selected <= {c["cell_id"] for c in table.get("cells", [])}:
                raise ReviewContractError("review_missing_positioned_evidence")
            choices = [c for c in table["cells"] if c["cell_id"] in selected]
            if setup:
                choices = named_setup_cells(claim.text, choices)
            cells.extend({"table_id": table["table_id"],
                          "physical_page": table.get("physical_page"),
                          "document_sha256": table.get("document_sha256"), "cell": cell}
                         for cell in choices)
        for binding in cells or [None]:
            value = {"assertion": claim.text, "claim_identity": claim.metadata.get("paper_reading"),
                     "anchor": dataclass_to_dict(anchor),
                     "source_bindings": source_bindings, "positioned_cell": binding}
            identity = "e" + hashlib.sha256(
                json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            if binding:
                cell = binding["cell"]
                result[identity] = {"source_url": anchor.source_url, "anchor_index": anchor_index,
                    "table_id": binding["table_id"], "cell_id": cell["cell_id"],
                    "physical_page": binding["physical_page"], "row_headers": cell["row_headers"],
                    "column_headers": cell["column_headers"], "value": cell["value"]}
            else:
                result[identity] = dataclass_to_dict(anchor)
    return result


def _without_bundled_evidence(proofs: dict[str, dict], comparisons: Iterable[dict]) -> dict:
    """A complete comparison confirms its exact source context, not independent extra text."""
    def anchor_identity(record: dict) -> tuple | None:
        if record.get("source_contexts"):
            return None  # A caption inside a comparison does not cover its additional context.
        values = [record.get(key) for key in ("source_url", "quote", "location", "source_title")]
        if any(not isinstance(value, str) for value in values) or not all(values[:3]):
            return None
        return values[0], values[1].strip(), values[2], values[3]

    bundled = {identity for unit in comparisons if unit["complete"]
               for anchor in unit["proposal"]["evidence"]
               if (identity := anchor_identity(anchor)) is not None}
    return {ref: proof for ref, proof in proofs.items()
            if (identity := anchor_identity(proof)) is None or identity not in bundled}


def _setup_context_covered(target: dict, refs: list[str], confirmed: list[dict]) -> bool:
    """A complete cited row can reuse its confirmed table context, not extra conditions."""
    proofs = target["direct_evidence"]
    text = {ref: p for ref, p in proofs.items() if "cell_id" not in p}
    if not text or not text.keys().isdisjoint(refs):
        return True
    cell = proofs[refs[0]]
    row = {ref: p for ref, p in proofs.items() if p.get("table_id") == cell["table_id"]
           and p.get("row_headers") == cell["row_headers"]}
    if row.keys() != set(refs) or not states_setup_values(target["text"], list(row.values())):
        return False
    units = (u for u in confirmed if target["claim_id"] in u["proposal"]["supporting_claim_ids"]
             and any(t["table_id"] == cell["table_id"] for t in u["tables"]))
    return not _without_bundled_evidence(text, units)


def _tables_cover(target: dict, units: set[str], selected: set[str]) -> bool:
    """Extra text cannot replace a missing column. A shared fact needs only one source."""
    proofs = target["direct_evidence"]

    def claims(refs: set[str]) -> set[str]:
        return {cid for ref in refs for cid in proofs[ref]["proposal"]["supporting_claim_ids"]}

    required = (set(target["supporting_claim_ids"]) if target["kind"] == "paragraph"
                else {target["claim_id"]})
    if selected <= units and proofs.keys() != units:
        # Omitting offered text requires a complete, independently reviewed table basis.
        if not selected.issubset(target.get("standalone_units", ())):
            return False
    else:
        required &= claims(units)
    return required <= claims(units & selected)


class ReviewContractError(AnalysisError):
    """A structured response cannot cover or identify its offered review targets."""

    def __init__(self, code: str, *, detail: str = "", **details: object) -> None:
        suffix = f" ({detail})" if detail else ""
        super().__init__(f"Review contract failed: {code}{suffix}")
        self.diagnostics = {"code": code, **details}


def _object(properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def validate_review_response(raw: str, schema: dict, *, targets: dict | None = None) -> dict:
    """Validate our finite response shape locally, including duplicate JSON keys."""

    def unique(pairs: list[tuple[str, object]]) -> dict:
        result = {}
        for key, value in pairs:
            if key in result:
                raise ReviewContractError("review_duplicate_key", key=key[:100])
            result[key] = value
        return result

    def invalid_constant(_value: str) -> None:
        raise ReviewContractError("review_invalid_json")

    try:
        payload = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant)
    except (ValueError, RecursionError) as exc:
        raise ReviewContractError("review_invalid_json") from exc
    if not isinstance(payload, dict) or set(payload) != {"decisions"}:
        raise ReviewContractError("review_invalid_root")
    decisions = payload["decisions"]
    offered = schema["properties"]["decisions"]["properties"]
    if not isinstance(decisions, dict):
        raise ReviewContractError("review_expected_target_object")
    if set(decisions) != set(offered):
        raise ReviewContractError(
            "review_target_set_mismatch",
            missing=sorted(set(offered) - set(decisions)),
            unexpected=sorted(set(decisions) - set(offered))[:20],
        )
    for key, decision in decisions.items():
        shape = offered[key]["properties"]
        if not isinstance(decision, dict) or set(decision) != set(shape):
            raise ReviewContractError("review_invalid_decision_fields", target_id=key)
        if (
            decision["status"] not in shape["status"]["enum"]
            or not isinstance(decision["reason"], str)
            or not decision["reason"].strip()
        ):
            raise ReviewContractError("review_invalid_decision", target_id=key)
        if "covered_claim_ids" in shape:
            ids = decision["covered_claim_ids"]
            allowed = shape["covered_claim_ids"]["items"]["enum"]
            if (
                not isinstance(ids, list)
                or any(not isinstance(i, str) or i not in allowed for i in ids)
                or len(ids) != len(set(ids))
            ):
                raise ReviewContractError("review_invalid_coverage", target_id=key)
        if "evidence_ids" in shape:
            ids = decision["evidence_ids"]
            allowed = shape["evidence_ids"]["items"].get("enum", [])
            if (not isinstance(ids, list)
                    or any(not isinstance(i, str) or i not in allowed for i in ids)
                    or len(ids) != len(set(ids))
                    or (allowed and not ids)):
                raise ReviewContractError("review_invalid_evidence", target_id=key)
        if "evidence_selection" in shape:
            selection = decision["evidence_selection"]
            allowed = shape["evidence_selection"]["properties"]
            if (not isinstance(selection, dict) or set(selection) != set(allowed)
                    or any(type(value) is not bool for value in selection.values())):
                raise ReviewContractError("review_invalid_evidence_selection", target_id=key)
            if allowed and decision["status"] == "supported" and not any(selection.values()):
                raise ReviewContractError("review_supported_without_evidence", target_id=key)
        if "evidence_refs" in shape:
            refs = decision["evidence_refs"]
            allowed = shape["evidence_refs"]["items"].get("enum", [])
            if not isinstance(refs, list) or any(not isinstance(ref, str) for ref in refs):
                raise ReviewContractError("review_invalid_evidence_refs", target_id=key)
            target = targets[key] if targets is not None else {}
            units = set(target.get("comparison_units", []))
            table_refs = units
            if target.get("setup_cells"):
                table_refs = {ref for ref, proof in target["direct_evidence"].items()
                              if "cell_id" in proof}
            selected = set(refs)
            supported = decision["status"] == "supported"
            if not selected.issubset(allowed):
                issue = "foreign_reference"
            elif supported and not selected:
                issue = "missing_reference"
            elif supported and table_refs and table_refs.isdisjoint(selected):
                issue = "missing_comparison_reference" if units else "missing_reference"
            elif supported and units and not _tables_cover(target, units, selected):
                issue = "missing_reference"
            else:
                # Repeating an offered citation adds no evidence. Keep the raw receipt intact.
                decision["evidence_refs"] = list(dict.fromkeys(refs))
                continue
            kind = targets[key]["kind"] if targets is not None else None
            if kind not in ("fact", "paragraph", "comparison"):
                code = ("review_invalid_evidence_refs" if refs
                        else "review_supported_without_evidence")
                raise ReviewContractError(code, target_id=key, issue=issue)
            # Keep the raw decision for receipt replay, never as approval or coverage.
            payload.setdefault(f"invalid_{kind}s", {})[key] = issue
    return payload


@dataclass(frozen=True)
class ReviewTargets:
    """One immutable-in-use manifest binds each response key to exactly one offered target."""

    targets: dict[str, dict]
    evidence_bindings: dict[str, dict[str, str]] = field(default_factory=dict)
    aliases: dict[str, str] = field(default_factory=dict)

    def for_request(self) -> ReviewTargets:
        """Number only this batch; evidence choices and internal identities stay intact."""
        return replace(self, aliases=request_ids("t", self.targets))

    def _wire(self, items: dict) -> dict:
        if not self.aliases:
            return items
        return {alias: items[key] for alias, key in self.aliases.items()}

    def presentation(self, reading_context: str, *, share_source_parts: bool = False) -> dict:
        """Share exact evidence records on input without changing audited targets or decisions."""
        records: dict[str, dict] = {}
        references: dict[str, str] = {}

        def record_key(record: dict) -> str:
            try:
                return json.dumps(record, sort_keys=True, ensure_ascii=False, allow_nan=False)
            except (TypeError, ValueError) as exc:
                raise ReviewContractError("review_invalid_source_record") from exc

        def reference(record: object) -> str:
            if not isinstance(record, dict):
                raise ReviewContractError("review_invalid_source_record")
            encoded = record_key(record)
            if encoded not in references:
                identity = f"s{len(records) + 1}"
                references[encoded] = identity
                records[identity] = deepcopy(record)
            return references[encoded]

        def compact(value: object) -> object:
            if isinstance(value, list):
                return [compact(item) for item in value]
            if not isinstance(value, dict):
                return value
            result = {}
            for key, item in value.items():
                if key == "evidence" and isinstance(item, list):
                    result[key] = [reference(record) for record in item]
                elif key == "direct_evidence" and isinstance(item, dict):
                    result[key] = {choice: reference(record) for choice, record in item.items()}
                else:
                    result[key] = compact(item)
            return result

        context = compact(json.loads(reading_context) if reading_context else {})
        targets = compact(self.targets)
        if share_source_parts:
            # Only exact projections may borrow table fields. Role-specific fields stay inline.
            tables = context.get("table_sources", {})
            cell_fields = ("cell_id", "row_headers", "column_headers", "value")
            scope_fields = ("table_id", "source_url", "source_text_sha256",
                            "document_sha256", "physical_page")
            span_fields = ("source_text_sha256", "start", "end")
            cells = {}
            aliases = {}
            for table_id, table in tables.items():
                if not all(k in table for k in scope_fields) or table["table_id"] != table_id:
                    continue
                for cell in table.get("cells", []):
                    if all(k in cell for k in cell_fields):
                        key = (table_id, cell["cell_id"])
                        cells[key] = cell if key not in cells else None

            def source_parts(value: object, table_id: str | None = None) -> object:
                if isinstance(value, list):
                    return [source_parts(item, table_id) for item in value]
                if not isinstance(value, dict):
                    return value
                table_id = value.get("table_id", table_id)
                cell = cells.get((table_id, value.get("cell_id")))
                if cell is not None and all(value.get(k) == cell[k] for k in cell_fields):
                    table = tables[table_id]
                    if all(value[k] == table[k] for k in scope_fields if k in value):
                        alias = aliases.setdefault(table_id, f"t{len(aliases) + 1}")
                        shared = set(cell_fields)
                        scoped = all(k in value for k in scope_fields)
                        if scoped:
                            shared.update(scope_fields)
                        return {"cell_ref": [alias, cell["cell_id"]],
                                **({"table_scope": True} if scoped else {}),
                                **{k: source_parts(v, table_id) for k, v in value.items()
                                   if k not in shared}}
                literal = "text" if "text" in value else "quote"
                if (isinstance(value.get(literal), str) and all(k in value for k in span_fields)
                        and isinstance(value["source_text_sha256"], str)
                        and type(value["start"]) is type(value["end"]) is int):
                    span = {k: value[k] for k in span_fields} | {"literal": value[literal]}
                    return {"span_ref": reference(span),
                            **({"span_literal": "quote"} if literal == "quote" else {}),
                            **{k: source_parts(v, table_id) for k, v in value.items()
                               if k not in span_fields and k != literal}}
                return {k: v if k == "table_sources" else source_parts(v, table_id)
                        for k, v in value.items()}

            for identity, record in list(records.items()):
                records[identity] = source_parts(record)
            context = source_parts(context)
            targets = source_parts(targets)
            if aliases:
                context["table_aliases"] = {alias: table_id for table_id, alias in aliases.items()}
        for target in targets.values():
            if target["kind"] in ("fact", "paragraph"):
                if "assertion" in target or not isinstance(target.get("text"), str):
                    raise ReviewContractError("review_invalid_target_assertion")
                target["assertion"] = {"text": target.pop("text")}

        # Cells, bound spans and experiment assertions recur inside otherwise distinct proofs.
        # Factor exact records only when the reference is materially shorter than the record.
        counts: Counter[str] = Counter()
        inline = {"assertion", "direct_evidence"}

        def count_nested(value: object, *, root: bool = False) -> None:
            if isinstance(value, list):
                for item in value:
                    count_nested(item)
            elif isinstance(value, dict):
                if set(value) == {"source_record_ref"}:
                    raise ReviewContractError("review_invalid_source_record")
                if not root:
                    encoded = record_key(value)
                    if len(encoded.encode()) >= 160:
                        counts[encoded] += 1
                for key, item in value.items():
                    count_nested(item, root=key in inline)

        original_records = list(records.items())
        for root in [context, *targets.values(), *records.values()]:
            count_nested(root, root=True)
        factored_records: dict[str, dict] = {}

        def factor(value: object, *, root: bool = False) -> object:
            if isinstance(value, list):
                return [factor(item) for item in value]
            if not isinstance(value, dict):
                return value
            if not root and counts[record_key(value)] > 1:
                identity = reference(value)
                if identity not in factored_records:
                    factored_records[identity] = factor_record(value)
                return {"source_record_ref": identity}
            return factor_record(value)

        def factor_record(record: dict) -> dict:
            return {key: factor(item, root=key in inline) for key, item in record.items()}

        context = factor_record(context)
        targets = {key: factor_record(target) for key, target in targets.items()}
        for identity, record in original_records:
            if identity not in factored_records:
                factored_records[identity] = factor_record(record)
        payload = {"source_context": context, "targets": self._wire(targets),
                   "source_records": factored_records}
        return _pack_source_rows(_share_source_values(payload)) if share_source_parts else payload

    @property
    def schema(self) -> dict:
        """Require every offered target, with no free-form response identity fields."""
        properties = {}
        for key, target in self.targets.items():
            statuses = ["supported", "unsupported", "needs_review"]
            if target.get("blocked_claim_ids"):
                statuses.remove("supported")
            if target["kind"] in ("fact", "paragraph"):
                statuses.append("speculative")
            if target["kind"] == "comparison":
                unit, = target["direct_evidence"].values()
                if not unit["complete"]:
                    statuses.remove("supported")
            fields = {
                "status": {"type": "string", "enum": statuses},
                "reason": {"type": "string", "minLength": 1},
            }
            if target["kind"] == "paragraph":
                fields["covered_claim_ids"] = {
                    "type": "array",
                    "items": {"type": "string", "enum": target["supporting_claim_ids"]},
                }
            if "direct_evidence" in target:
                identities = list(target["direct_evidence"])
                if self.evidence_bindings:
                    fields["evidence_refs"] = {"type": "array", "items":
                        {"type": "string", "enum": identities} if identities
                        else {"type": "string"}, "maxItems": len(identities)}
                else:
                    fields["evidence_ids"] = {"type": "array", "items":
                        {"type": "string", "enum": identities} if identities
                        else {"type": "string"}, "minItems": 1 if identities else 0,
                        **({} if identities else {"maxItems": 0})}
            properties[key] = _object(fields)
        has_comparisons = any(t["kind"] == "comparison" or t.get("comparison_units")
                              for t in self.targets.values())
        identity = (COMPARISON_SCHEMA_ID if has_comparisons
                    else REVIEW_SCHEMA_ID if self.evidence_bindings else LEGACY_EVIDENCE_SCHEMA_ID
                    if any("direct_evidence" in t for t in self.targets.values())
                    else "urn:research-radar:review-targets:v1")
        return {"$id": identity, **_object({"decisions": _object(self._wire(properties))})}

    def validate(self, raw: str) -> dict:
        """Validate target decisions. Coverage is assessed on the surviving report."""
        payload = validate_review_response(raw, self.schema, targets=self._wire(self.targets))
        if self.aliases:
            # Both decisions and citation issues are keyed by the validated request IDs.
            payload = {name: {self.aliases[k]: v for k, v in group.items()}
                       for name, group in payload.items()}
        # Batch selection preserves the same request-local references. Re-evaluate
        # dependencies on the assembled receipt, including reused decisions.
        denied, confirmed = set(), []
        for key, target in self.targets.items():
            if target["kind"] != "comparison":
                continue
            if (key in payload.get("invalid_comparisons", {})
                    or payload["decisions"][key]["status"] != "supported"):
                denied.update(target["direct_evidence"])
            else:
                confirmed.extend(target["direct_evidence"].values())
        for key, target in self.targets.items():
            decision = payload["decisions"][key]
            if (target.get("setup_cells") and decision["status"] == "supported"
                    and key not in payload.get("invalid_facts", {})
                    and not _setup_context_covered(target, decision["evidence_refs"], confirmed)):
                payload.setdefault("invalid_facts", {})[key] = "missing_reference"
            if (target["kind"] in ("fact", "paragraph") and decision["status"] == "supported"
                    and not denied.isdisjoint(decision.get("evidence_refs", []))):
                issues = payload.setdefault(f"invalid_{target['kind']}s", {})
                issues[key] = "unconfirmed_comparison"
        return payload

    def cacheable(self, raw: str) -> bool:
        """Require explicit coverage within this batch, not repetition in every paragraph."""
        payload = self.validate(raw)
        if any(payload.get(name) for name in _CITATION_ISSUES):
            return False
        decisions = payload["decisions"]
        required, confirmed = set(), set()
        for key, target in self.targets.items():
            if target["kind"] == "paragraph" and decisions[key]["status"] == "supported":
                url = target["source_url"]
                required.update((url, cid) for cid in target.get("required_covered_claim_ids", ()))
                confirmed.update((url, cid) for cid in decisions[key]["covered_claim_ids"])
        return required <= confirmed

    def normalize(self, raw: str) -> str:
        """Adapt explicit targets to existing review consumers, preserving exact raw output."""
        receipt, _ = self._validated_receipt(raw)
        return json.dumps(receipt, ensure_ascii=False)

    def _validated_receipt(self, raw: str) -> tuple[dict, dict]:
        payload = self.validate(raw)
        result = self._normalized_payload(payload)
        result["structured_review"]["raw_response"] = raw
        if self.aliases:
            result["structured_review"]["target_order"] = list(self.aliases.values())
        return result, payload["decisions"]

    def select(self, identities: set[str]) -> ReviewTargets:
        """Select explicit targets without renumbering their evidence references."""
        if not identities <= self.targets.keys():
            raise ReviewContractError("review_unknown_subset_target")
        return ReviewTargets(
            {k: deepcopy(t) for k, t in self.targets.items() if k in identities},
            {k: deepcopy(b) for k, b in self.evidence_bindings.items() if k in identities},
        )

    def source_groups(self, context: dict) -> Iterator[tuple[ReviewTargets, dict]]:
        """Partition by exact source set, keeping joint assertions and global IDs intact."""
        if len(context.get("full_sources", [])) <= 1:
            yield self, context
            return

        groups: dict[tuple[str, ...], set[str]] = {}
        for key, target in self.targets.items():
            urls = (tuple(target["source_urls"]) if target["kind"] == "fact"
                    else (target["source_url"],))
            groups.setdefault(urls, set()).add(key)

        for urls, keys in groups.items():
            group = self.select(keys)
            scoped = group.context_for_batch(context)
            for name in ("full_sources", "paragraphs", "method_flow_proposals",
                         "evaluation_context_proposals"):
                if name in scoped:
                    scoped[name] = [row for row in scoped[name] if row["source_url"] in urls]
            if "required_coverage" in context:
                scoped["required_coverage"] = {
                    url: items for url, items in context["required_coverage"].items()
                    if url in urls
                }
            yield group, scoped

    def context_for_batch(self, context: dict) -> dict:
        """Keep whole prose and source packets; scope auxiliary evidence by exact dependencies."""
        claim_keys: set[tuple[str, str | None]] = set()
        binding_keys: set[tuple[str, str | None]] = set()
        table_ids: set[str] = set()

        def collect_tables(value: object) -> None:
            if isinstance(value, dict):
                if isinstance(table := value.get("table_id"), str):
                    table_ids.add(table)
                for item in value.values():
                    collect_tables(item)
            elif isinstance(value, list):
                for item in value:
                    collect_tables(item)

        for target in self.targets.values():
            if target["kind"] == "fact":
                keys = {(url, target.get("claim_id")) for url in target["source_urls"]}
                if target.get("comparison_units") or any(
                    "table_id" in proof for proof in target["direct_evidence"].values()
                ):
                    binding_keys.update(keys)
            else:
                keys = {(target["source_url"], claim["claim_id"])
                        for claim in target.get("supporting_claims", [])}
                binding_keys.update(keys)
            claim_keys.update(keys)
            collect_tables(target)

        projected = dict(context)
        if "paragraphs" in context:
            # Each offered paragraph already contains its own unabridged supporting claims.
            projected["paragraphs"] = [{k: v for k, v in row.items() if k != "supporting_claims"}
                                       for row in context["paragraphs"]]
        if "text_evidence_contexts" in context:
            projected["text_evidence_contexts"] = [
                row for row in context["text_evidence_contexts"]
                if (row["source_url"], row["claim_id"]) in claim_keys]
        if "experimental_result_proposals" in context:
            experiments = []
            for source in context["experimental_result_proposals"]:
                url = source["source_url"]
                results = {r["result_id"]: r for r in source["results"]
                           if any((url, cid) in claim_keys for cid in r["supporting_claim_ids"])}
                if not results:
                    continue
                bindings = []
                for record in source["bindings"]:
                    result = results.get(record["result_id"])
                    if not result:
                        continue
                    assertions = [a for a in record["assertions"]
                                  if (url, a["claim_id"]) in claim_keys]
                    # A setup fact supports a result, not the reverse. Keep the proposal and
                    # quotes, without expanding its proofs for a text fact with no bound cell.
                    if result.get("binding_status") == "text_bound" and all(
                        a["status"] == "unresolved" and (url, a["claim_id"]) not in binding_keys
                        for a in assertions
                    ):
                        continue
                    bindings.append({**record, "assertions": assertions})
                related = {**source, "results": list(results.values()), "bindings": bindings}
                collect_tables(related)
                experiments.append(related)
            projected["experimental_result_proposals"] = experiments
        if "table_sources" in context:
            projected["table_sources"] = {
                key: table for key, table in context["table_sources"].items() if key in table_ids}
        return projected

    def source_affinity(self, context: dict) -> tuple[tuple[str, ...], tuple[tuple[str, str], ...]]:
        """Group requests by explicit, source-scoped table and experiment dependencies."""
        projected = self.context_for_batch(context)
        return (tuple(sorted(projected.get("table_sources", {}))),
                tuple(sorted((item["source_url"], result["result_id"])
                             for item in projected.get("experimental_result_proposals", [])
                             for result in item["results"])))

    def _canonical_target(self, identity: str) -> dict:
        target = deepcopy(self.targets[identity])
        target.pop("claim_index", None)
        if set(target.get("direct_evidence", {})) != set(self.evidence_bindings.get(identity, {})):
            raise ReviewContractError("review_invalid_receipt_bindings")
        target["direct_evidence"] = {
            self.evidence_bindings[identity][reference]: value
            for reference, value in target.get("direct_evidence", {}).items()
        }
        for field_name in ("comparison_units", "standalone_units"):
            if field_name in target:
                target[field_name] = [self.evidence_bindings[identity][ref]
                                      for ref in target[field_name]]
        encoded = json.dumps(target, sort_keys=True, ensure_ascii=False, allow_nan=False)
        if "t" + hashlib.sha256(encoded.encode()).hexdigest() != identity:
            raise ReviewContractError("review_invalid_receipt_identity")
        return target

    @staticmethod
    def _read_receipt(receipt: dict, *, fresh: bool = False) -> tuple[ReviewTargets, dict]:
        try:
            saved = receipt["structured_review"]
            prior = ReviewTargets(saved["targets"], saved["evidence_bindings"])
            if not fresh and saved["schema_id"] not in {REVIEW_SCHEMA_ID, COMPARISON_SCHEMA_ID}:
                raise ReviewContractError("review_receipt_schema_unsupported")
            for identity in prior.targets:
                prior._canonical_target(identity)
            if saved.get("kind") == "assembled_receipts":
                if fresh:
                    raise ReviewContractError("review_expected_original_batch_receipt")
                originals = saved["receipts"]
                if not isinstance(originals, list) or not originals:
                    raise ReviewContractError("review_invalid_receipt")
                # Historical assemblies contain batches, or a prior receipt followed by batches.
                # Rebuild either valid form from its originals; never trust the merged approvals.
                for has_previous in (False, True):
                    try:
                        rebuilt, answers = prior._assemble_batches(
                            originals[1:] if has_previous else originals,
                            previous=originals[0] if has_previous else None)
                    except ReviewContractError:
                        continue
                    if rebuilt == receipt:
                        return prior, answers
                raise ReviewContractError("review_receipt_changed")
            # A JSON round trip can sort the target map independently of the request.
            request = prior
            if "target_order" in saved:
                order = saved["target_order"]
                if len(order) != len(prior.targets) or set(order) != prior.targets.keys():
                    raise ReviewContractError("review_receipt_changed")
                request = replace(prior, targets={k: prior.targets[k] for k in order}).for_request()
            rebuilt, decisions = request._validated_receipt(saved["raw_response"])
            if rebuilt != receipt:
                raise ReviewContractError("review_receipt_changed")
            return prior, decisions
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ReviewContractError("review_invalid_receipt") from exc

    def reuse_supported(self, receipt: dict) -> dict[str, dict]:
        """Reuse only exact original approvals; callers must also pin original source bytes."""
        prior, decisions = self._read_receipt(receipt)
        reusable = {}
        audit = receipt["structured_review"]
        for identity in self.targets.keys() & prior.targets.keys():
            if (any(identity in audit.get(name, {}) for name in _CITATION_ISSUES)
                    or decisions[identity]["status"] != "supported"
                    or self._canonical_target(identity) != prior._canonical_target(identity)):
                continue
            decision = deepcopy(decisions[identity])
            references = {proof: ref for ref, proof in self.evidence_bindings[identity].items()}
            decision["evidence_refs"] = [references[prior.evidence_bindings[identity][ref]]
                                         for ref in decision["evidence_refs"]]
            reusable[identity] = decision
        return reusable

    def assemble(self, previous: dict, fresh: dict | None) -> dict:
        """Derive complete decisions with separate original receipts, not a synthetic reply."""
        if not (self.targets.keys() - self.reuse_supported(previous).keys()) and fresh is not None:
            raise ReviewContractError("review_unexpected_fresh_receipt")
        return self.assemble_batches([fresh] if fresh is not None else [], previous=previous)

    def assemble_batches(self, fresh: list[dict], *, previous: dict | None = None) -> dict:
        """Merge only a complete, disjoint partition of the exact pending targets."""
        return self._assemble_batches(fresh, previous=previous)[0]

    def _assemble_batches(
        self, fresh: list[dict], *, previous: dict | None = None,
    ) -> tuple[dict, dict]:
        decisions = self.reuse_supported(previous) if previous is not None else {}
        reused_ids = sorted(decisions)
        for receipt in fresh:
            received, answers = self._read_receipt(receipt, fresh=True)
            if not answers or answers.keys() & decisions.keys():
                raise ReviewContractError("review_fresh_receipt_target_mismatch")
            expected = self.select(set(answers))
            if (received.targets != expected.targets
                    or received.evidence_bindings != expected.evidence_bindings):
                raise ReviewContractError("review_fresh_receipt_target_mismatch")
            decisions.update(answers)
        payload = self.validate(json.dumps({"decisions": decisions}))
        receipts = [previous, *fresh] if previous is not None else fresh
        result = self._normalized_payload(payload)
        result["structured_review"].update(kind="assembled_receipts", receipts=deepcopy(receipts),
            reused_target_ids=reused_ids)
        return result, payload["decisions"]

    def _normalized_payload(self, payload: dict) -> dict:
        result = {
            key: []
            for key in (
                "decisions",
                "explanation_decisions",
                "method_operation_decisions",
                "method_link_decisions",
                "method_flow_decisions",
            )
        }
        invalid = {name: payload[name] for name in _CITATION_ISSUES if name in payload}
        rejected = {key for group in invalid.values() for key in group}
        for identity, target in self.targets.items():
            if identity in rejected:
                continue
            # Keep source citations in the exact raw envelope; existing consumers stay strict.
            decision = {k: v for k, v in payload["decisions"][identity].items()
                        if k not in ("evidence_ids", "evidence_selection", "evidence_refs")}
            kind = target["kind"]
            if kind == "comparison":
                result.setdefault("comparison_decisions", []).append({
                    "target_id": identity, "source_url": target["source_url"],
                    "result_id": target["result_id"], **decision})
                continue
            if kind == "fact":
                result["decisions"].append({"claim_index": target["claim_index"], **decision})
            elif kind == "paragraph":
                result["explanation_decisions"].append(
                    {"paragraph_id": target["paragraph_id"], **decision}
                )
            else:
                keys = {
                    "operation": ("operation_claim_id",),
                    "link": ("from_claim_id", "to_claim_id"),
                    "flow": (),
                }[kind]
                name = {
                    "operation": "method_operation_decisions",
                    "link": "method_link_decisions",
                    "flow": "method_flow_decisions",
                }[kind]
                result[name].append(
                    {
                        "source_url": target["source_url"],
                        **{key: target[key] for key in keys},
                        **decision,
                    }
                )
        schema = self.schema
        result["structured_review"] = {
            "schema_id": schema["$id"],
            "targets": self.targets,
            "schema_sha256": hashlib.sha256(
                json.dumps(schema, sort_keys=True).encode()
            ).hexdigest(),
        }
        result["structured_review"].update(invalid)
        if self.evidence_bindings:
            selected_evidence = {}
            for key, bindings in self.evidence_bindings.items():
                if key in rejected:
                    continue
                decision = payload["decisions"][key]
                selected_evidence[key] = [bindings[ref] for ref in decision["evidence_refs"]]
            result["structured_review"].update(
                evidence_bindings=self.evidence_bindings,
                selected_evidence=selected_evidence,
            )
        return result


def build_review_targets(
    claims: list[Claim],
    reading_context: str,
    *,
    method_sources: set[str] | None = None,
    reviewed_facts: set[tuple[str, str]] | None = None,
    recheck_facts: bool = False,
    setup_facts: set[tuple[str, str]] | None = None,
    outcome_facts: set[tuple[str, str]] | None = None,
    source_claims: list[Claim] | None = None,
) -> ReviewTargets:
    """Generate identities from exact supplied content, never from model reasons or ID suffixes."""
    targets: dict[str, dict] = {}
    fact_evidence: dict[tuple[str, str], tuple[dict, list[str]]] = {}
    comparison_sources: dict[str, dict] = {}

    catalog = claims if source_claims is None else source_claims

    def source_claim(identity: str, source: str, *, method: bool = False) -> Claim:
        found = [c for c in (catalog if method else claims)
                 if c.metadata.get("paper_reading", {}).get("claim_id") == identity
                 and {a.source_url for a in c.evidence} == {source}]
        if len(found) != 1:
            raise ReviewContractError("review_unavailable_direct_fact", claim_id=identity)
        return found[0]

    def assertion(claim: Claim) -> dict:
        return {"claim_id": claim.metadata.get("paper_reading", {}).get("claim_id"),
                "text": claim.text, "evidence": [dataclass_to_dict(a) for a in claim.evidence],
                "source_bindings": claim_source_bindings(claim), "status": claim.status.value}

    def method_support(identities: set[str], source: str) -> dict:
        records = [source_claim(identity, source, method=True) for identity in sorted(identities)]
        blocked = [c.metadata["paper_reading"]["claim_id"] for c in records
                   if not c.is_publishable()]
        return {"supporting_claims": [assertion(c) for c in records],
                **({"blocked_claim_ids": blocked} if blocked else {})}

    def add(kind: str, value: dict) -> None:
        content = {"kind": kind, **value}
        units = content.get("comparison_units")
        if (units and reviewed_facts and len(units) < len(content["direct_evidence"])
                and (kind == "paragraph" or (recheck_facts and not content.get("original_text")))):
            url = content.get("source_url") or content["source_urls"][0]
            ids = content.get("supporting_claim_ids") or [content["claim_id"]]
            # Membership in a proposal alone cannot prove a text-only condition.
            complete = [ref for ref in units if content["direct_evidence"][ref]["complete"]]
            if complete and all((url, cid) in reviewed_facts and fact_evidence[url, cid][1]
                                for cid in ids):
                content["standalone_units"] = complete
        if kind != "flow" and "direct_evidence" in content and not content["direct_evidence"]:
            raise ReviewContractError("review_missing_direct_evidence", kind=kind)
        # Positions route normalized decisions but do not define the reviewed fact identity.
        binding = {key: item for key, item in content.items() if key != "claim_index"}
        encoded = json.dumps(binding, sort_keys=True, ensure_ascii=False, allow_nan=False)
        identity = "t" + hashlib.sha256(encoded.encode()).hexdigest()
        if identity in targets:
            raise ReviewContractError("review_duplicate_target")
        targets[identity] = content

    context = json.loads(reading_context) if reading_context else {}
    offered = {experimental_assertion_identity(c): c for c in claims}
    for index, claim in enumerate(claims, 1):
        experiments = []
        identity = claim.metadata.get("paper_reading", {}).get("claim_id")
        setup = bool(setup_facts and any((a.source_url, identity) in setup_facts
                                         for a in claim.evidence))
        proofs = _direct_evidence(claim, setup=setup)
        # The table ID binds the document and grid. Keep the claim's original choice
        # when a result points to the same cell; its full binding stays in experiments.
        anchored_cells = {(p["table_id"], p["cell_id"]) for p in proofs.values()
                          if "cell_id" in p}
        comparisons = []
        standalone = []
        grouped_tables = set()
        for source in context.get("experimental_result_proposals", []):
            if {a.source_url for a in claim.evidence} != {source["source_url"]}:
                continue
            for record in source.get("bindings", []):
                for binding in record["assertions"]:
                    if binding["claim_id"] != identity:
                        continue
                    if binding.get("assertion_sha256") != experimental_assertion_identity(claim):
                        raise AnalysisError(
                            "Experimental review assertion changed or is ambiguous.")
                    proposals = [p for p in source.get("results", [])
                                 if p["result_id"] == record["result_id"]]
                    # Literal cell bindings locate the observations; the reviewer judges
                    # the comparison in its original column, not a second choice of cells.
                    if (len(proposals) == 1 and proposals[0]["source_kind"] == "table"
                            and any(value.get("table_id") for value in proofs.values())):
                        # The result owns the column; each offered fact may cite just its row.
                        support = [offered[a["assertion_sha256"]] for a in record["assertions"]
                                   if a.get("assertion_sha256") in offered]
                        unit = table_comparison_unit(support, proposals[0],
                                                     record["source_evidence"]["cells"])
                        encoded = json.dumps(unit, sort_keys=True, ensure_ascii=False).encode()
                        reference = "e" + hashlib.sha256(encoded).hexdigest()
                        comparison_sources[reference] = {"source_url": source["source_url"],
                            "result_id": record["result_id"], "direct_evidence": {reference: unit}}
                        # A shared condition can stand without a comparison's outcome.
                        if setup and len(record["assertions"]) > 1:
                            continue
                        proofs[reference] = unit
                        comparisons.append(reference)
                        if (outcome_facts and (source["source_url"], identity) in outcome_facts
                                and claim.metadata["paper_reading"].get("claim_kind") == "fact"
                                and not claim.metadata.get("localization", {}).get("original_text")
                                and unit["complete"] and unit["metric_binding"] == "exact"
                                and unit["proposal"]["binding_status"] == "text_bound"
                                and table_binds_measurements(claim, binding["cells"])):
                            standalone.append(reference)
                        grouped_tables.update(t["table_id"] for t in unit["tables"])
                    experiments.append({"result_id": record["result_id"],
                        "binding_sha256": record["binding_sha256"], "assertion": binding})
                    for cell in binding.get("cells", []):
                        if (cell["table_id"], cell["cell_id"]) in anchored_cells:
                            continue
                        encoded = json.dumps({"assertion": binding["assertion_sha256"],
                            "cell": cell}, sort_keys=True, ensure_ascii=False).encode()
                        proofs["e" + hashlib.sha256(encoded).hexdigest()] = cell
        proofs = {ref: value for ref, value in proofs.items()
                  if value.get("table_id") not in grouped_tables}
        proofs = _without_bundled_evidence(proofs, (proofs[ref] for ref in comparisons))
        for proof in proofs.values():
            attached = [record["context"] for record in context.get("text_evidence_contexts", [])
                if record["claim_id"] == claim.metadata.get("paper_reading", {}).get("claim_id")
                and record["claim_text"] == claim.text
                and record["source_url"] == proof.get("source_url")
                and record["quote"] == proof.get("quote")
                and record["anchor_location"] == proof.get("location")]
            if attached:
                proof["source_contexts"] = attached
        for url in {e.source_url for e in claim.evidence}:
            fact_evidence[(url, identity)] = (proofs, comparisons)
        add(
            "fact",
            {
                "claim_index": index,
                "claim_id": identity,
                "source_urls": sorted({a.source_url for a in claim.evidence}),
                "text": claim.text,
                "evidence": [dataclass_to_dict(a) for a in claim.evidence],
                "original_text": claim.metadata.get("localization", {}).get("original_text"),
                **({"revision_of": claim.metadata["fact_revision"]}
                   if claim.metadata.get("fact_revision") else {}),
                "direct_evidence": proofs,
                **({"setup_cells": True} if setup and anchored_cells and not comparisons else {}),
                **({"experimental_results": experiments} if experiments else {}),
                **({"standalone_units": standalone}
                   if standalone and len(proofs) > len(comparisons) else {}),
                **({"comparison_units": comparisons} if comparisons else {}),
            },
        )
    for paragraph in context.get("paragraphs", []):
        if not paragraph["supporting_claim_ids"]:
            raise ReviewContractError("review_paragraph_has_no_support")
        proofs = {}
        comparisons = []
        for identity in paragraph["supporting_claim_ids"]:
            source_claim(identity, paragraph["source_url"])
            fact_proofs, units = fact_evidence[(paragraph["source_url"], identity)]
            proofs.update(fact_proofs)
            comparisons.extend(ref for ref in units if ref not in comparisons)
        # A complete inventory can itself be a comparison, even if each row is setup.
        for ref, comparison in comparison_sources.items():
            if ref in proofs or comparison["source_url"] != paragraph["source_url"]:
                continue
            unit = comparison["direct_evidence"][ref]
            if set(paragraph["supporting_claim_ids"]).issuperset(
                    unit["proposal"]["supporting_claim_ids"]):
                proofs[ref] = unit
                comparisons.append(ref)
        proofs = _without_bundled_evidence(proofs, (proofs[ref] for ref in comparisons))
        add("paragraph", {**paragraph, "direct_evidence": proofs,
                           **({"comparison_units": comparisons} if comparisons else {})})
    for flow in context.get("method_flow_proposals", []):
        source = flow["source_url"]
        if method_sources is not None and source not in method_sources:
            continue
        if "operations" in flow:
            for operation in flow["operations"]:
                own = source_claim(operation["operation_claim_id"], source, method=True)
                ids = {operation["operation_claim_id"]} | {
                    identity for role in ("inputs", "outputs", "conditions")
                    for value in operation[role] for identity in value["supporting_claim_ids"]}
                add("operation", {"source_url": source, **operation,
                    "assertion": assertion(own), **method_support(ids, source),
                    "direct_evidence": _direct_evidence(own)})
        elif any(
            flow.get(key) for key in ("input_claim_ids", "step_claim_ids", "output_claim_ids")
        ):
            proofs = {}
            ids = {identity for role in ("input_claim_ids", "step_claim_ids", "output_claim_ids")
                   for identity in flow[role]}
            for identity in sorted(ids):
                proofs.update(_direct_evidence(source_claim(identity, source, method=True)))
            add("flow", {**flow, **method_support(ids, source), "direct_evidence": proofs})
        for link in flow["links"]:
            if "relation_claim_id" not in link:
                ids = {link["from_claim_id"], link["to_claim_id"], *link["supporting_claim_ids"]}
                add("link", {"source_url": source, **link, **method_support(ids, source)})
                continue
            own = source_claim(link["relation_claim_id"], source, method=True)
            ids = {link["from_claim_id"], link["to_claim_id"], link["relation_claim_id"]}
            add("link", {"source_url": source, **link, "assertion": assertion(own),
                         **method_support(ids, source), "direct_evidence": _direct_evidence(own)})
    # A comparison is judged once. Facts and paragraphs cite the slices they actually use.
    for comparison in comparison_sources.values():
        add("comparison", comparison)

    # Short request-local choices never replace the content-bound identities used for audit.
    references = {identity: f"e{index}" for index, identity in enumerate(sorted({
        identity for target in targets.values() for identity in target.get("direct_evidence", {})
    }), 1)}
    bindings = {}
    for key, target in targets.items():
        if "direct_evidence" in target:
            proofs = target["direct_evidence"]
            # The schema hashes the evidence enum in order, even after JSON key sorting.
            bindings[key] = dict(sorted((references[identity], identity) for identity in proofs))
            target["direct_evidence"] = {ref: proofs[identity]
                                         for ref, identity in bindings[key].items()}
            for field_name in ("comparison_units", "standalone_units"):
                if field_name in target:
                    target[field_name] = [references[identity] for identity in target[field_name]]
    return ReviewTargets(targets, bindings)
