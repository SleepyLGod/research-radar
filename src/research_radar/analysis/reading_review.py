"""Bind paragraph decisions to exact prose, source identity and verified support."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, fields, replace
from pathlib import Path

from research_radar.analysis.experimental_results import bind_experimental_results
from research_radar.analysis.method_flow import (
    MethodFlow,
    method_claim_ids,
    method_flow_payload,
    method_narrative_scope,
    reviewed_method_flow,
)
from research_radar.analysis.paper_reading import (
    EvaluationContext,
    PaperReading,
    ParagraphReview,
    ReaderExplanation,
    ReaderExplanationParagraph,
    canonical_claim_section,
    evaluation_context_payload,
)
from research_radar.analysis.paper_sections import (
    PaperReadingPacket,
    build_reading_packet,
    render_reading_packet,
)
from research_radar.analysis.review_targets import claim_source_bindings
from research_radar.exceptions import AnalysisError
from research_radar.models import Artifact, Claim, dataclass_to_dict

_CONTEXT_SECTIONS = {
    "problem_solution.mechanism": "solution_walkthrough",
    "evaluation_context.available_inputs": "experiment_interpretation",
    "evaluation_context.outcome_measurement": "experiment_interpretation",
}


def context_coverage_requirements(
    claims: list[Claim], *, source_url: str, evaluation_context: EvaluationContext | None = None,
    source_claims: list[Claim] | None = None,
) -> dict[str, list[str]]:
    """Select prose obligations from already fact-reviewed method and evaluation conditions."""
    required: dict[str, list[str]] = {}
    if evaluation_context is not None and evaluation_context.claim_references is not None:
        ids = list(dict.fromkeys(identity for references in
            evaluation_context_payload(evaluation_context).values() for identity in references))
        for identity in ids:
            matches = [c for c in claims if c.metadata.get("paper_reading", {}).get("claim_id")
                       == identity and {a.source_url for a in c.evidence} == {source_url}]
            if len(matches) != 1 or not matches[0].is_publishable():
                catalog = [c for c in source_claims or []
                           if c.metadata.get("paper_reading", {}).get("claim_id") == identity
                           and {a.source_url for a in c.evidence} == {source_url}]
                if (len(catalog) == 1 and not catalog[0].is_publishable()
                        and catalog[0].metadata.get("anchor_resolution", {}).get("status")
                        in {"failed", "needs_review"}
                        and not any(k in catalog[0].metadata
                                    for k in ("model_review", "fact_review"))):
                    continue  # A proposed condition is not an approved positive statement.
                raise AnalysisError(
                    "Evaluation context has unavailable or ambiguous factual support.")
        approved = {c.metadata.get("paper_reading", {}).get("claim_id") for c in claims
                    if c.is_publishable() and {a.source_url for a in c.evidence} == {source_url}}
        if any(references and not approved.intersection(references)
               for references in evaluation_context.claim_references.values()):
            raise AnalysisError("Evaluation context has no approved support for a declared role.")
        ids = [identity for identity in ids if identity in approved]
        return {"experiment_interpretation": ids} if ids else {}
    for claim in claims:
        identity = claim.metadata.get("paper_reading", {})
        section = _CONTEXT_SECTIONS.get(identity.get("context_field"))
        if (not section or identity.get("source") != "reading_context"
                or not claim.is_publishable()
                or {a.source_url for a in claim.evidence} != {source_url}):
            continue
        claim_id = identity.get("claim_id")
        if not isinstance(claim_id, str) or not claim_id.strip():
            raise AnalysisError("Context coverage requires an explicit claim identity.")
        required.setdefault(section, []).append(claim_id)
    return required


def uncovered_context(
    required: dict[str, list[str]], paragraphs: dict[str, list[ReaderExplanationParagraph]],
    *, confirmed_only: bool = False,
) -> dict[str, list[str]]:
    """Check one paper's prose. Checklist groups identify obligations, not paragraph locations."""
    present: set[str] = set()
    for group in paragraphs.values():
        for paragraph in group:
            if not confirmed_only:
                present.update(paragraph.supporting_claim_ids)
            elif paragraph.review:
                present.update(paragraph.review.covered_claim_ids)
    return {role: absent for role, ids in required.items()
            if (absent := [identity for identity in ids if identity not in present])}


def exclusive_roles(reading: PaperReading) -> tuple[set[str], set[str]]:
    """Mixed-role facts cannot stand alone as either setup or outcome."""
    roles = reading.evaluation_context.claim_references or {}
    inputs = set(roles.get("data_construction", ())) | set(roles.get("available_inputs", ()))
    outcomes = set(roles.get("outcome_measurement", ()))
    return inputs - outcomes, outcomes - inputs


def cited_claim_ids(reading: PaperReading) -> set[str]:
    """Return the facts cited by the supplied draft, across all sections."""
    return {cid for section in fields(ReaderExplanation)
            for p in getattr(reading.reader_explanation, section.name)
            for cid in p.supporting_claim_ids}


def prose_scope(
    reading: PaperReading, catalog: dict[str, list[str]],
    *, withheld: set[str] | None = None,
) -> tuple[PaperReading, dict[str, list[str]]]:
    """Keep the prerequisites of chosen findings without requiring sibling outcomes."""
    if reading.evaluation_context.claim_references is None:
        # Legacy context assertions do not identify the facts playing each role.
        return reading, catalog
    cited = cited_claim_ids(reading)
    setup, outcomes = exclusive_roles(reading)
    approved = set(catalog.get("experiment_interpretation", ()))
    unclassified = approved.difference(*reading.evaluation_context.claim_references.values())
    conditions: dict[str, set[str]] = {}
    selected = []
    bound = set()
    uses = Counter(cid for r in reading.experimental_results for cid in r.supporting_claim_ids)
    for result in reading.experimental_results:
        ids = set(result.supporting_claim_ids)
        missing = ids - cited
        if missing:
            findings = ids & cited & outcomes
            # With only setup missing, a cited fact outside the role index can
            # carry the full comparison. Mixed roles still cannot trigger it.
            if result.allows_independent_outcomes and missing <= setup:
                findings |= ids & cited & unclassified
            if result.source_kind == "table":
                # A shared metric alone does not select every comparison using it.
                findings = {cid for cid in findings if uses[cid] == 1}
                if missing <= outcomes:
                    # Keep the verified statement, not the unbound comparison.
                    bound.update(u.claim_id for u in reading.claim_units
                                 if u.claim_id in findings and u.claim_id in approved
                                 and result.is_caption_only(u))
            if not findings or result.binding_status != "text_bound":
                continue
            # Offer the full table comparison for review. Only the verifier
            # can say which of its findings the paragraph actually states.
            needed = missing - outcomes if result.allows_independent_outcomes else missing
            if not needed <= approved or not needed <= setup | outcomes:
                continue
            if needed:
                for cid in findings:
                    conditions.setdefault(cid, set()).update(needed)
        selected.append(result)
        bound.update(ids)
    if unbound := (uses.keys() & cited) - setup - bound:
        if withheld is None:
            raise AnalysisError(f"Missing experimental result coverage for {sorted(unbound)}.")
        withheld.update(unbound)
        # Never strip citations from a sentence. Recompute dependencies because
        # a removed paragraph may have supplied another comparison's setup.
        kept = ReaderExplanation(**{
            section.name: [p for p in getattr(reading.reader_explanation, section.name)
                           if unbound.isdisjoint(p.supporting_claim_ids)]
            for section in fields(ReaderExplanation)})
        return prose_scope(replace(reading, reader_explanation=kept), catalog, withheld=withheld)
    if conditions:
        def bind(p: ReaderExplanationParagraph) -> ReaderExplanationParagraph:
            extra = set().union(*(conditions.get(cid, ()) for cid in p.supporting_claim_ids))
            return replace(p, supporting_claim_ids=[*p.supporting_claim_ids, *sorted(extra)])

        explanation = ReaderExplanation(**{
            section.name: [bind(p) for p in getattr(reading.reader_explanation, section.name)]
            for section in fields(ReaderExplanation)})
        reading = replace(reading, reader_explanation=explanation)
        cited.update(*conditions.values())
    required = {section: [cid for cid in ids if cid in cited]
                for section, ids in catalog.items()}
    return replace(reading, experimental_results=selected), required


def publication_coverage_requirements(
    claims: list[Claim], reading: PaperReading, *, source_claims: list[Claim] | None = None,
    require_result_support: bool = False,
) -> dict[str, list[str]]:
    """Index already reviewed method, setup and declared results once for writing and review."""
    required = context_coverage_requirements(claims, source_url=reading.source_url,
        evaluation_context=reading.evaluation_context, source_claims=source_claims)
    if method_ids := method_claim_ids(reading.method_flow):
        required.setdefault("solution_walkthrough", []).extend(method_ids)
    catalog = claims if source_claims is None else source_claims
    for result in reading.experimental_results:
        for identity in result.supporting_claim_ids:
            same_source = [c for c in catalog
                if c.metadata.get("paper_reading", {}).get("claim_id") == identity
                and {e.source_url for e in c.evidence} == {reading.source_url}]
            approved = [c for c in claims
                if c.metadata.get("paper_reading", {}).get("claim_id") == identity
                and {e.source_url for e in c.evidence} == {reading.source_url}
                and c.is_publishable()]
            if (len(same_source) != 1 or len(approved) > 1
                    or (require_result_support and not approved)):
                raise AnalysisError(
                    "Experimental result has unavailable or ambiguous factual support.")
            if approved:
                required.setdefault("experiment_interpretation", []).append(identity)
    return {section: list(dict.fromkeys(ids)) for section, ids in required.items()}


@dataclass(frozen=True)
class PublicationReadingPlan:
    """Coverage and unresolved experimental evidence for one reviewed paper."""

    required: dict[str, list[str]]
    missing_results: tuple[str, ...]
    unscoped_evaluation_claim_ids: tuple[str, ...]
    invalid_result_bindings: tuple[str, ...]

    @property
    def gaps(self) -> dict[str, tuple[str, ...]]:
        """Distinguish incomplete comparisons from unverified evaluation scope."""
        return {key: values for key, values in (
            ("missing_result_ids", self.missing_results),
            ("invalid_result_bindings", self.invalid_result_bindings),
            ("unscoped_evaluation_claim_ids", self.unscoped_evaluation_claim_ids),
        ) if values}


def _withheld_link_ids(flow: MethodFlow) -> set[str]:
    return {claim_id for link in flow.links
            if not link.review or link.review.status != "supported"
            for claim_id in link.supporting_claim_ids}


def plan_publication_reading(
    approved: list[Claim], reading: PaperReading, *, source_claims: list[Claim],
    unconfirmed_results: set[str] | None = None,
) -> PublicationReadingPlan:
    """Plan Chinese prose from approved facts without treating role tags as approval."""
    refs = reading.evaluation_context.claim_references
    required = (context_coverage_requirements(approved, source_url=reading.source_url)
                if refs is None else {})
    catalog: dict[str, int] = {}
    for claim in source_claims:
        identity = claim.metadata.get("paper_reading", {}).get("claim_id")
        if identity and {a.source_url for a in claim.evidence} == {reading.source_url}:
            catalog[identity] = catalog.get(identity, 0) + 1
    ids = {c.metadata.get("paper_reading", {}).get("claim_id") for c in approved
           if c.is_publishable() and {a.source_url for a in c.evidence} == {reading.source_url}}
    # A comparison cannot depend on a link assertion withheld from the writer.
    ids.difference_update(_withheld_link_ids(reading.method_flow))
    roles = list(dict.fromkeys(i for group in (refs or {}).values() for i in group))
    results = reading.experimental_results
    referenced = {i for result in results for i in result.supporting_claim_ids}
    if any(catalog.get(i) != 1 for i in set(roles) | referenced):
        raise AnalysisError("Publication has missing or ambiguous same-paper fact identities.")
    blocked = unconfirmed_results or set()
    missing = tuple(result.result_id for result in results
                    if result.result_id in blocked or not result.supporting_claim_ids
                    or not ids.issuperset(result.supporting_claim_ids))
    has_experiments = bool(results or reading.rejected_experiments) or any(
        canonical_claim_section(unit.section) == "experiment" and unit.claim_id in ids
        for unit in reading.claim_units
    )
    # An unlinked setup gap is not evidence against any particular comparison.
    unscoped = (
        tuple(i for i in roles if i not in ids and i not in referenced) if has_experiments else ()
    )
    if method_ids := method_claim_ids(reading.method_flow):
        required.setdefault("solution_walkthrough", []).extend(method_ids)
    experiment = [i for i in roles if i in ids]
    experiment.extend(i for result in results if result.result_id not in missing
                      for i in result.supporting_claim_ids)
    if experiment:
        required.setdefault("experiment_interpretation", []).extend(experiment)
    return PublicationReadingPlan(
        {section: list(dict.fromkeys(values)) for section, values in required.items()},
        missing,
        unscoped,
        tuple(reading.rejected_experiments),
    )


def scope_paper_publication(
    reading: PaperReading, reviewed: list[Claim], plan: PublicationReadingPlan,
    gaps: dict[str, tuple[str, ...]],
    *, table_facts: dict[tuple[str, str], set[str]] | None = None,
) -> tuple[PaperReading, list[Claim], dict[str, list[str]]]:
    """Remove unsupported result groups from the ordinary writing and final review inputs."""
    results = [r for r in reading.experimental_results if r.result_id not in plan.missing_results]
    shared = {i for result in results for i in result.supporting_claim_ids}
    _, outcomes = exclusive_roles(reading)
    withheld = set()
    for result in reading.experimental_results:
        if result.result_id not in plan.missing_results:
            continue
        ids = set(result.supporting_claim_ids)
        # Only peer measurements can stand alone. Never detach a setup or a mixed role.
        if (table_facts and result.source_kind == "table" and result.binding_status == "text_bound"
                and ids <= outcomes):
            ids.difference_update(table_facts.get((reading.source_url, result.result_id), ()))
        withheld.update(ids)
    withheld.update(i for ids in reading.rejected_experiments.values() for i in ids)
    claims = [c for c in reviewed if {a.source_url for a in c.evidence} == {reading.source_url}]
    flow = reading.method_flow
    if method_claim_ids(flow):
        try:
            reviewed_method_flow(flow, claims, source_url=reading.source_url)
            shared.update(method_claim_ids(flow))
        except AnalysisError as exc:
            # Keep independently verified method facts, not unsupported order or roles.
            gaps["method_flow"] = (str(exc),)
            withheld.update(_withheld_link_ids(flow))
            flow = MethodFlow()
    # A missing comparison must not take a verified method step with it.
    excluded = withheld - shared
    claims = [c for c in claims
              if c.metadata.get("paper_reading", {}).get("claim_id") not in excluded]
    ids = {c.metadata.get("paper_reading", {}).get("claim_id") for c in claims}
    refs = reading.evaluation_context.claim_references
    context = reading.evaluation_context if refs is None else replace(
        reading.evaluation_context,
        claim_references={key: [claim_id for claim_id in values if claim_id in ids]
                          for key, values in refs.items()},
    )
    coverage = {key: [claim_id for claim_id in values if claim_id in ids]
                for key, values in plan.required.items()
                if key != "solution_walkthrough" or "method_flow" not in gaps}
    return replace(reading, experimental_results=results, rejected_experiments={},
                   evaluation_context=context, method_flow=flow), claims, coverage


@dataclass(frozen=True)
class ReadingReviewInput:
    """Canonical review context plus the original packets for scoped presentation."""

    context: str
    packets: dict[str, PaperReadingPacket]


def build_reading_review_context(
    readings: list[PaperReading], claims: list[Claim], artifacts: list[Artifact],
    *, required_coverage: dict[str, dict[str, list[str]]] | None = None,
    source_claims: list[Claim] | None = None,
) -> tuple[str, set[str]]:
    """Return the canonical context and source identities for review."""
    inputs = build_reading_review_input(readings, claims, artifacts,
        required_coverage=required_coverage, source_claims=source_claims)
    return inputs.context, set(inputs.packets)


def build_reading_review_input(
    readings: list[PaperReading], claims: list[Claim], artifacts: list[Artifact],
    *, required_coverage: dict[str, dict[str, list[str]]] | None = None,
    source_claims: list[Claim] | None = None,
) -> ReadingReviewInput:
    """Supply complete source-addressed text, not another truncated evidence selection."""
    sources: dict[str, Artifact] = {}
    wanted = {r.source_url for r in readings} | {a.source_url for c in claims for a in c.evidence}
    for artifact in artifacts:
        url = artifact.source.url
        if url not in wanted or not artifact.text.strip():
            continue
        if url in sources and sources[url].text != artifact.text:
            raise AnalysisError("Conflicting full texts for one verifier source identity.")
        sources[url] = artifact
    packets = {url: build_reading_packet(artifact) for url, artifact in sources.items()}
    table_sources = {t["table_id"]: t for artifact in sources.values()
                     for t in artifact.metadata.get("table_evidence", [])}
    for claim in claims:
        for evidence_context in claim.metadata.get("anchor_resolution", {}).get(
            "evidence_contexts", []
        ):
            if not (positioned := evidence_context.get("positioned")):
                continue
            table = positioned["table"]
            identity = table["table_id"]
            if identity in table_sources and table_sources[identity] != table:
                raise AnalysisError("Conflicting positioned source for one table identity.")
            table_sources[identity] = table
    catalog = claims if source_claims is None else source_claims
    review_positions = {id(claim): i for i, claim in enumerate(claims, 1)}
    context = {
        "table_sources": table_sources,
        "text_evidence_contexts": _matched_text_contexts(claims, sources),
        "paragraphs": explanation_review_items(
            readings, claims, required_coverage=required_coverage),
        "required_coverage": required_coverage or {},
        "method_flow_proposals": [{"source_url": r.source_url,
            **method_flow_payload(r.method_flow),
            "narrative_scope": method_narrative_scope(r.method_flow),
            "supporting_claims": [{
                "claim_id": c.metadata["paper_reading"]["claim_id"],
                "claim_index": review_positions.get(id(c)), "text": c.text,
                "status": c.status.value,
            } for c in catalog
                if c.metadata.get("paper_reading", {}).get("claim_id")
                in method_claim_ids(r.method_flow)
                and {a.source_url for a in c.evidence} == {r.source_url}],
        } for r in readings],
        "evaluation_context_proposals": [{
            "source_url": r.source_url,
            "conditions": evaluation_context_payload(r.evaluation_context),
            "unavailable_claim_ids": [identity
                for ids in (r.evaluation_context.claim_references or {}).values()
                for identity in ids
                if any(c.metadata.get("paper_reading", {}).get("claim_id") == identity
                       and {e.source_url for e in c.evidence} == {r.source_url}
                       and not c.is_publishable() for c in catalog)],
        } for r in readings],
        "experimental_result_proposals": [{
            "source_url": r.source_url, "visual_input": "not_supplied",
            "results": [dataclass_to_dict(item) for item in r.experimental_results],
            "bindings": [{"result_id": record["proposal"]["result_id"],
                          **{key: value for key, value in record.items() if key != "proposal"}}
                         for record in bind_experimental_results(
                             r.experimental_results, sources[r.source_url], catalog)]
                        if r.source_url in sources else [],
        } for r in readings],
        "full_sources": [{"source_url": url,
                          "text_sha256": hashlib.sha256(a.text.encode()).hexdigest(),
                          "original_document": _document_provenance(a),
                          "reading_packet": render_reading_packet(packets[url])}
                         for url, a in sources.items()],
    }
    return ReadingReviewInput(json.dumps(context, ensure_ascii=False), packets)


def _matched_text_contexts(claims: list[Claim], sources: dict[str, Artifact]) -> list[dict]:
    """Keep existing literal context only, without retrieving evidence for missing premises."""
    result = []
    for claim in claims:
        resolution = claim.metadata.get("anchor_resolution", {})
        if resolution.get("status") != "matched":
            continue
        for anchor in claim.evidence:
            source = sources.get(anchor.source_url)
            if source is None:
                continue
            for context in resolution.get("evidence_contexts", []):
                text = context.get("text")
                if (context.get("source_url") != anchor.source_url
                        or context.get("quote") != anchor.quote or context.get("positioned")
                        or not isinstance(text, str) or not text.strip()
                        or not anchor.quote or anchor.quote not in text):
                    continue
                start = source.text.find(text)
                if start < 0 or source.text.find(text, start + 1) >= 0:
                    continue  # Unverified or ambiguous context cannot become selectable proof.
                record = {"claim_id": claim.metadata.get("paper_reading", {}).get("claim_id"),
                    "claim_text": claim.text, "source_url": anchor.source_url,
                    "quote": anchor.quote, "anchor_location": anchor.location,
                    "context": {"text": text,
                        "source_text_sha256": hashlib.sha256(source.text.encode()).hexdigest(),
                        "start": start, "end": start + len(text)}}
                if record not in result:
                    result.append(record)
    return result


def _document_provenance(artifact: Artifact) -> dict[str, object]:
    """Identify the saved original without disclosing its path or implying vision input."""
    record: dict[str, object] = {"visual_input": "not_supplied", "sha256": None}
    if artifact.content_type != "application/pdf" or not artifact.artifact_path:
        return record
    path = Path(artifact.artifact_path)
    if not path.is_file():
        return record
    try:
        with path.open("rb") as stream:
            record["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError:
        record["status"] = "unreadable"
    return record


def paragraph_binding(
    paragraph: ReaderExplanationParagraph, claims: list[Claim], source_url: str,
) -> str | None:
    """Return a digest only for unique, same-paper support with explicit approval."""
    ids = paragraph.supporting_claim_ids
    if not source_url or not ids or len(set(ids)) != len(ids):
        return None
    supporting = []
    for claim_id in ids:
        matches = [claim for claim in claims
                   if claim.metadata.get("paper_reading", {}).get("claim_id") == claim_id
                   and {anchor.source_url for anchor in claim.evidence} == {source_url}]
        if len(matches) != 1:
            return None
        claim = matches[0]
        if (not claim.is_publishable()
                or claim.metadata.get("model_review", {}).get("status") != "supported"
                or claim.metadata.get("model_review", {}).get("requested_status") != "supported"):
            return None
        supporting.append(dataclass_to_dict(claim))
    encoded = json.dumps({"text": paragraph.text, "ids": ids, "source_url": source_url,
                          "claims": supporting}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def paragraph_is_public(
    paragraph: ReaderExplanationParagraph, claims: list[Claim], *, source_url: str,
) -> bool:
    """Recheck the binding at composition, including after translation or downgrades."""
    review = paragraph.review
    return bool(
        review and source_url and review.source_url == source_url
        and review.status == "supported" and review.binding_sha256
        and review.binding_sha256 == paragraph_binding(paragraph, claims, review.source_url)
    )


def _required_ids(
    required_coverage: dict[str, dict[str, list[str]]] | None, source_url: str,
) -> set[str]:
    groups = (required_coverage or {}).get(source_url, {})
    return {identity for ids in groups.values() for identity in ids}


def explanation_review_items(
    readings: list[PaperReading], claims: list[Claim], *,
    required_coverage: dict[str, dict[str, list[str]]] | None = None,
) -> list[dict]:
    """Bind each exact paragraph to source-scoped IDs and request-local review positions."""
    result = []
    for paper_index, reading in enumerate(readings, 1):
        required = _required_ids(required_coverage, reading.source_url)
        for section in fields(ReaderExplanation):
            for index, paragraph in enumerate(getattr(reading.reader_explanation, section.name), 1):
                expected = required.intersection(paragraph.supporting_claim_ids)
                result.append({
                    "paragraph_id": f"p{paper_index}.{section.name}.{index}",
                    "source_url": reading.source_url, "text": paragraph.text,
                    "supporting_claim_ids": paragraph.supporting_claim_ids,
                    **({"required_covered_claim_ids": sorted(expected)} if expected else {}),
                    "supporting_claims": [{
                        "claim_id": claim.metadata["paper_reading"]["claim_id"],
                        "claim_index": i, "source_url": reading.source_url, "text": claim.text,
                        "evidence": [dataclass_to_dict(a) for a in claim.evidence],
                        "source_bindings": claim_source_bindings(claim),
                    } for i, claim in enumerate(claims, 1)
                        if claim.metadata.get("paper_reading", {}).get("claim_id")
                        in paragraph.supporting_claim_ids
                        and {a.source_url for a in claim.evidence} == {reading.source_url}],
                })
    return result


def apply_explanation_decisions(
    readings: list[PaperReading], claims: list[Claim], payload: object,
    *, source_urls: set[str], required_coverage: dict[str, dict[str, list[str]]] | None = None,
    context_outcomes: dict[str, set[str]] | None = None,
) -> list[PaperReading]:
    """Retain every original paragraph; missing or ambiguous decisions cannot approve it."""
    items = explanation_review_items(readings, claims)
    known = {item["paragraph_id"] for item in items}
    decisions = payload.get("explanation_decisions", []) if isinstance(payload, dict) else []
    valid_envelope = isinstance(decisions, list) and all(
        isinstance(item, dict) and isinstance(item.get("paragraph_id"), str)
        and item["paragraph_id"] in known for item in decisions
    )
    by_id: dict[str, list[dict]] = {}
    if valid_envelope:
        for item in decisions:
            by_id.setdefault(item["paragraph_id"], []).append(item)
    reviewed = []
    for paper_index, reading in enumerate(readings, 1):
        sections = {}
        context = (context_outcomes or {}).get(reading.source_url, set())
        required = _required_ids(required_coverage, reading.source_url)
        confirmed: set[str] = set()
        for section in fields(ReaderExplanation):
            paragraphs = []
            for index, paragraph in enumerate(getattr(reading.reader_explanation, section.name), 1):
                candidates = by_id.get(f"p{paper_index}.{section.name}.{index}", [])
                decision = candidates[0] if len(candidates) == 1 else {}
                status = decision.get("status")
                reason = decision.get("reason")
                valid = (status in ("supported", "unsupported", "needs_review", "speculative")
                         and isinstance(reason, str) and bool(reason.strip()))
                expected = required.intersection(paragraph.supporting_claim_ids)
                covered = decision.get("covered_claim_ids", None if expected else [])
                if valid and status == "supported":
                    if (not isinstance(covered, list)
                            or any(not isinstance(identity, str) for identity in covered)
                            or len(set(covered)) != len(covered)
                            or not set(covered).issubset(paragraph.supporting_claim_ids)):
                        status = "needs_review"
                        reason = "Required context coverage was not explicitly confirmed."
                binding = (paragraph_binding(paragraph, claims, reading.source_url)
                           if valid and reading.source_url in source_urls else None)
                # Validate the full input first. Bind the published paragraph to
                # explicit citations and only the extra outcomes actually stated.
                if valid and status == "supported" and binding and context:
                    ids = [cid for cid in paragraph.supporting_claim_ids
                           if cid not in context or cid in covered]
                    if ids != paragraph.supporting_claim_ids:
                        paragraph = replace(paragraph, supporting_claim_ids=ids)
                        binding = paragraph_binding(paragraph, claims, reading.source_url)
                if valid and status == "supported" and binding is None:
                    status = "needs_review"
                    reason = (f"{reason} Publication blocked: supporting facts or the exact source "
                              "binding are not approved.")
                if valid and status == "supported":
                    confirmed.update(expected.intersection(covered))
                paragraphs.append(replace(paragraph, review=ParagraphReview(
                    status=status if valid else "needs_review",
                    reason=reason if valid else "Missing or invalid paragraph review decision.",
                    source_url=reading.source_url, binding_sha256=binding or "",
                    covered_claim_ids=covered if valid and status == "supported" else [],
                )))
            sections[section.name] = paragraphs
        # A summary can precede the details. Never count an unbound or rejected paragraph.
        if missing := required - confirmed:
            for paragraphs in sections.values():
                for i, paragraph in enumerate(paragraphs):
                    review = paragraph.review
                    if (review and review.status == "supported" and not review.covered_claim_ids
                            and not missing.isdisjoint(paragraph.supporting_claim_ids)):
                        paragraphs[i] = replace(paragraph, review=replace(
                            review, status="needs_review",
                            reason="Required context coverage was not explicitly confirmed."))
        reviewed.append(replace(reading, reader_explanation=ReaderExplanation(**sections)))
    return reviewed
