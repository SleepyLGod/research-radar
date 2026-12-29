"""Offline knowledge organization: source boundaries, references and atomic promotion."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from research_radar.analysis.knowledge_inputs import KnowledgeInput, build_knowledge_input
from research_radar.analysis.providers import Message, ModelResponse
from research_radar.analysis.reader_input import ReaderContextBudget
from research_radar.analysis.review import _fact_binding
from research_radar.analysis.topic_knowledge import (
    KnowledgeError,
    organization_messages,
    validate_organization,
    validate_organization_value,
)
from research_radar.application.topic_knowledge import (
    list_studies,
    load_current_knowledge,
    load_study,
    organize_topic,
)
from research_radar.compose.draft_io import claim_from_dict
from research_radar.exceptions import AnalysisError, OperationCancelled
from research_radar.storage.paper_ledger import LedgerReport, build_paper_ledger


def reviewed_claims(entries: list[dict]) -> list[dict]:
    """Build offline saved receipts for the public projections in a test report."""
    rows = []
    for entry in entries:
        for public in entry["claims"]:
            row = {**public, "status": "supported"}
            row["metadata"] = {"fact_review": {
                "status": "supported", "requested_status": "supported",
                "reviewed_text": row["text"], "binding_sha256": _fact_binding(claim_from_dict(row)),
            }}
            rows.append(row)
    return rows


def report(
    root: Path, name: str, *, version: str = "v1", topic: str = "memory",
    claim: str = "The method selects memory under a fixed token budget.",
) -> LedgerReport:
    run = root / "runs" / name
    run.mkdir(parents=True)
    url = f"https://arxiv.org/abs/2601.01234{version}"
    entry = {
        "title": "Memory selection",
        "source": {"title": "Memory selection", "url": url, "version": version},
        "claims": [
            {
                "text": claim,
                "evidence": [
                    {"source_url": url, "quote": "We use a fixed budget.", "location": "Section 3"}
                ],
            }
        ],
        "reader_explanation": "Unverified prose must not become an input.",
    }
    draft = {
        "topic_id": topic,
        "claims": reviewed_claims([entry]),
        "sections": [{"metadata": {"kind": "deep_reads", "deep_reads": [entry]}}],
    }
    (run / "article_draft.json").write_text(json.dumps(draft), encoding="utf-8")
    (run / "wechat.html").write_text("<p>已有报告</p>", encoding="utf-8")
    return LedgerReport(name, "2026-10-28", run)


def change_entry(item: LedgerReport, update: dict) -> None:
    path = item.run_dir / "article_draft.json"
    draft = json.loads(path.read_text())
    entries = draft["sections"][0]["metadata"]["deep_reads"]
    entries[0].update(update)
    if "claims" in update:
        draft["claims"] = reviewed_claims(entries)
    path.write_text(json.dumps(draft), encoding="utf-8")


def organization(papers: list[dict]) -> dict:
    first_ref = papers[0]["ref_ids"][0]
    output = {
        "facets": [{"id": "mechanism", "label": "Mechanism", "description": "Memory use"}],
        "papers": [],
        "groups": [],
        "relations": [],
        "synthesis": [
            {
                "text": "The supplied material describes budgeted selection.",
                "basis": "synthesis",
                "ref_ids": [first_ref],
            }
        ],
        "open_questions": [
            {
                "text": "Does selection preserve conflicting evidence?",
                "ref_ids": [first_ref],
            }
        ],
    }
    members = []
    for paper in papers:
        ids = paper["ref_ids"]
        output["papers"].append(
            {
                "paper_key": paper["paper_key"],
                "keywords": [{"label": "budget", "ref_ids": ids}],
                "features": [
                    {
                        "name": "Mechanism",
                        "value": "Budgeted selection",
                        "basis": "source_statement",
                        "ref_ids": ids,
                        "missing_reason": None,
                    }
                ],
            }
        )
        members.append(
            {
                "paper_key": paper["paper_key"],
                "reason": "Budget constrains selection.",
                "ref_ids": ids,
            }
        )
    output["groups"] = [
        {"facet_id": "mechanism", "label": "Budgeted selection", "members": members}
    ]
    return output


def request_papers(messages: list[Message]) -> list[dict]:
    return [
        {"paper_key": p["paper_key"], "ref_ids": list(p["references"])}
        for p in json.loads(messages[1].content)["papers"]
    ]


def model_papers(materials: KnowledgeInput) -> list[dict]:
    return request_papers(organization_messages(materials, research_question="Why?", language="en"))


class OfflineProvider:
    name = "offline"

    def __init__(self, action=None) -> None:
        self.calls = 0
        self.action = action
        self.messages: list[Message] = []

    def complete(self, messages: list[Message], *, model: str) -> ModelResponse:
        self.calls += 1
        self.messages = messages
        result = organization(request_papers(messages))
        if self.action:
            self.action(result)
        return ModelResponse(json.dumps(result), model, {"private_extra": "not persisted"})


def run(root: Path, reports: list[LedgerReport], provider=None, **kwargs):
    return organize_topic(
        root,
        "memory",
        reports,
        research_question="How is memory selected?",
        provider=provider or OfflineProvider(),
        model="offline-model",
        **kwargs,
    )


def test_focused_study_preserves_topic_and_isolates_versions_in_one_daily(tmp_path: Path) -> None:
    item = report(tmp_path, "daily")
    other = report(tmp_path, "other", version="v2", claim="Only in version two")
    path = item.run_dir / "article_draft.json"
    draft = json.loads(path.read_text())
    draft["metadata"] = {"partial": True}
    rows = draft["sections"][0]["metadata"]["deep_reads"]
    second = json.loads((other.run_dir / "article_draft.json").read_text())
    rows.extend(second["sections"][0]["metadata"]["deep_reads"])
    draft["claims"].extend(second["claims"])
    path.write_text(json.dumps(draft))
    (item.run_dir / "publication_gaps.json").write_text(json.dumps({
        rows[0]["source"]["url"]: {
            "missing_result_ids": ["internal-id"], "method_flow": ["private"],
        },
    }))
    topic = run(tmp_path, [item])
    papers = {p["version"]: p for p in topic.snapshot["inputs"]["papers"]}
    assert "limitations" not in papers["v2"]
    provider = OfflineProvider(lambda result: result["synthesis"][0].update(role="answer"))
    study = run(tmp_path, [item], provider, paper_keys=frozenset([papers["v1"]["paper_key"]]))
    request = provider.messages[1].content
    assert json.loads(request)["papers"][0]["limitations"] == ["comparison", "method"]
    assert all(text not in request for text in ("Only in version two", "internal-id", "private"))
    all_keys = frozenset(p["paper_key"] for p in papers.values())
    both = run(tmp_path, [item], paper_keys=all_keys)
    assert [s["paper_count"] for s in list_studies(tmp_path, "memory")] == [2, 1]
    assert load_current_knowledge(tmp_path, "memory") == topic.snapshot
    reopened = load_study(tmp_path, "memory", study.snapshot["snapshot_id"])
    assert reopened == study.snapshot
    assert reopened["organization"]["synthesis"][0]["role"] == "answer"
    with pytest.raises(KnowledgeError):
        load_study(tmp_path, "memory", topic.snapshot["snapshot_id"])
    with pytest.raises(KnowledgeError):
        run(tmp_path, [item], provider, paper_keys=all_keys | {"a" * 64})
    assert provider.calls == 1
    both.path.write_bytes(b"{}")
    with pytest.raises(KnowledgeError, match="checksum"):
        load_study(tmp_path, "memory", both.snapshot["snapshot_id"])


def test_input_uses_ledger_identity_versions_and_exact_source_provenance(tmp_path: Path) -> None:
    a, b, c = [
        report(tmp_path, name, version=version)
        for name, version in [("one", "v1"), ("two", "v1"), ("three", "v2")]
    ]
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    materials = build_knowledge_input(tmp_path, "memory", [c, b, a, a])
    assert len(materials.papers) == 2
    assert len(materials.references) == 3
    assert {p["paper_id"] for p in materials.papers} == {
        build_paper_ledger(tmp_path, "memory", [a])["papers"][0]["paper_id"]
    }
    assert sorted(p["version"] for p in materials.papers) == ["v1", "v2"]
    ref = materials.references[0]
    assert ref["json_pointer"] == "/sections/0/metadata/deep_reads/0/claims/0"
    assert ref["evidence"][0]["quote"] == "We use a fixed budget."
    assert "Unverified prose" not in json.dumps(materials.to_payload())
    assert str(tmp_path) not in json.dumps(materials.to_payload())
    assert materials.fingerprint == build_knowledge_input(tmp_path, "memory", [a, b, c]).fingerprint
    assert all(p.read_bytes() == data for p, data in before.items())


@pytest.mark.parametrize("mutation", ["topic", "missing", "outside", "symlink", "conflict"])
def test_invalid_requested_reports_fail_instead_of_silently_replacing_scope(
    tmp_path: Path,
    mutation: str,
) -> None:
    item = report(tmp_path, "one", topic="other" if mutation == "topic" else "memory")
    reports = [item]
    if mutation == "missing":
        reports = [LedgerReport("absent", "2026-10-28", tmp_path / "missing")]
    elif mutation == "outside":
        reports = [LedgerReport("outside", "2026-10-28", tmp_path.parent)]
    elif mutation == "symlink":
        alias = tmp_path / "alias"
        alias.symlink_to(item.run_dir, target_is_directory=True)
        reports = [LedgerReport("alias", "2026-10-28", alias)]
    elif mutation == "conflict":
        reports.append(LedgerReport("one", "2026-10-27", item.run_dir))
    with pytest.raises(KnowledgeError):
        build_knowledge_input(tmp_path, "memory", reports)


@pytest.mark.parametrize("status", ["unsupported", "uncertain"])
def test_nonpublic_claim_is_not_promoted_and_empty_input_never_calls_provider(
    tmp_path: Path,
    status: str,
) -> None:
    item = report(tmp_path, "one")
    change_entry(item, {"claims": [{"text": "Rejected fact", "status": status, "evidence": []}]})
    provider = OfflineProvider()
    with pytest.raises(KnowledgeError, match="usable"):
        run(tmp_path, [item], provider)
    assert provider.calls == 0


@pytest.mark.parametrize("change", ["missing", "rejected", "modified", "quote", "binding"])
def test_public_copy_cannot_replace_a_matching_fact_receipt(tmp_path: Path, change: str) -> None:
    item = report(tmp_path, "daily")
    path = item.run_dir / "article_draft.json"
    draft = json.loads(path.read_text())
    claim = draft["claims"][0]
    public = draft["sections"][0]["metadata"]["deep_reads"][0]["claims"][0]
    if change == "missing":
        del draft["claims"]
    elif change == "rejected":
        claim["metadata"]["fact_review"]["status"] = "needs_review"
    elif change == "modified":
        public["text"] = "Another finding from the same passage."
    elif change == "quote":
        public["evidence"][0]["quote"] = "A different passage."
    else:
        claim["evidence"][0]["location"] = public["evidence"][0]["location"] = "p. 99"
    path.write_text(json.dumps(draft))
    provider = OfflineProvider()
    with pytest.raises(KnowledgeError, match="usable"):
        run(tmp_path, [item], provider)
    assert provider.calls == 0


def test_no_receipt_preserves_history_but_cannot_silently_shrink_a_study(tmp_path: Path) -> None:
    a, b = report(tmp_path, "a"), report(tmp_path, "b", version="v2")
    saved = run(tmp_path, [a, b]).snapshot
    path = b.run_dir / "article_draft.json"
    draft = json.loads(path.read_text())
    del draft["claims"][0]["metadata"]["fact_review"]
    path.write_text(json.dumps(draft))
    materials = build_knowledge_input(tmp_path, "memory", [a, b])
    assert [p["version"] for p in materials.papers] == ["v1"]
    assert materials.coverage["readings_without_public_claims"] == 1
    provider = OfflineProvider()
    keys = frozenset(p["paper_key"] for p in saved["inputs"]["papers"])
    with pytest.raises(KnowledgeError, match="Selected paper versions"):
        run(tmp_path, [a, b], provider, paper_keys=keys)
    assert provider.calls == 0
    assert load_current_knowledge(tmp_path, "memory") == saved


def test_mixed_report_keeps_original_claim_index_and_localized_prefix(tmp_path: Path) -> None:
    item = report(tmp_path, "daily", claim="Experiment: Only this result is supported.")
    path = item.run_dir / "article_draft.json"
    draft = json.loads(path.read_text())
    draft["metadata"] = {"language": "zh"}
    claims = draft["sections"][0]["metadata"]["deep_reads"][0]["claims"]
    claims[0]["text"] = "实验：Only this result is supported."
    claims.insert(0, {**claims[0], "text": "Unreviewed"})
    path.write_text(json.dumps(draft))
    materials = build_knowledge_input(tmp_path, "memory", [item])
    ref, = materials.references
    assert ref["text"] == claims[1]["text"]
    assert ref["json_pointer"].endswith("/claims/1")
    assert materials.coverage["excluded_claims"] == 1


def test_cross_paper_evidence_cannot_become_a_feature_input(tmp_path: Path) -> None:
    item = report(tmp_path, "one")
    change_entry(
        item,
        {
            "claims": [
                {
                    "text": "Fact",
                    "evidence": [
                        {
                            "source_url": "https://arxiv.org/abs/2601.99999v1",
                            "quote": "Other paper",
                            "location": "p. 1",
                        }
                    ],
                }
            ]
        },
    )
    with pytest.raises(KnowledgeError, match="evidence"):
        build_knowledge_input(tmp_path, "memory", [item])


def test_optional_analysis_uses_the_entry_references(tmp_path: Path) -> None:
    materials = build_knowledge_input(tmp_path, "memory", [report(tmp_path, "one")])
    data = organization(model_papers(materials))
    data["synthesis"][0].update(role="answer", detail="The selection budget is fixed.")
    question = data["open_questions"][0]
    question["detail"] = "Compare both methods under the same budget."
    result = validate_organization(json.dumps(data), materials)
    assert result["synthesis"][0]["ref_ids"] == materials.papers[0]["ref_ids"]
    assert result["open_questions"][0]["detail"] == question["detail"]
    question["detail"] = " "
    with pytest.raises(KnowledgeError, match="text"):
        validate_organization(json.dumps(data), materials)
    del question["detail"]
    data["synthesis"][0]["role"] = "ranking"
    with pytest.raises(KnowledgeError, match="role"):
        validate_organization(json.dumps(data), materials)
    data["synthesis"][0]["role"] = "test"
    data["synthesis"][0]["ref_ids"] = ["invented"]
    with pytest.raises(KnowledgeError, match="reference"):
        validate_organization(json.dumps(data), materials)


def test_topic_omits_only_uncited_judgments(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    item = report(tmp_path, "one")
    materials = build_knowledge_input(tmp_path, "memory", [item])
    expected = organization(materials.papers)
    second = "Selection uses a fixed budget."

    def insert_uncited(data: dict) -> None:
        first = data["synthesis"][0]
        data["synthesis"].extend([
            {**first, "text": "Private claim", "detail": "Private detail", "ref_ids": []},
            {**first, "text": second},
        ])

    provider = OfflineProvider(insert_uncited)
    current = run(tmp_path, [item], provider).snapshot
    expected["synthesis"].append({**expected["synthesis"][0], "text": second})
    assert current["organization"] == expected
    assert provider.calls == 1 and load_current_knowledge(tmp_path, "memory") == current
    assert "synthesis[1]" in caplog.text and "Private" not in caplog.text

    keys = frozenset(p["paper_key"] for p in materials.papers)
    with pytest.raises(KnowledgeError, match="empty list"):
        run(tmp_path, [item], OfflineProvider(insert_uncited), paper_keys=keys)
    assert not list_studies(tmp_path, "memory")
    current["organization"]["synthesis"][1]["ref_ids"] = []
    with pytest.raises(KnowledgeError, match="empty list"):
        validate_organization_value(current["organization"], materials)


@pytest.mark.parametrize("failure", ["all_uncited", "unknown", "malformed", "question"])
def test_omission_does_not_mask_invalid_output(tmp_path: Path, failure: str) -> None:
    item = report(tmp_path, "one")
    prior = run(tmp_path, [item])

    def invalidate(data: dict) -> None:
        first = data["synthesis"][0]
        data["synthesis"].insert(0, {**first, "ref_ids": []})
        if failure == "all_uncited":
            first["ref_ids"] = []
        elif failure == "unknown":
            first["ref_ids"] = ["invented"]
        elif failure == "malformed":
            data["synthesis"][0]["basis"] = "verified"
        else:
            data["open_questions"][0]["ref_ids"] = []

    with pytest.raises(KnowledgeError):
        run(tmp_path, [item], OfflineProvider(invalidate))
    assert load_current_knowledge(tmp_path, "memory") == prior.snapshot


def test_strict_output_accepts_multilabel_groups_and_explicit_unknown(tmp_path: Path) -> None:
    materials = build_knowledge_input(tmp_path, "memory", [report(tmp_path, "one")])
    data = organization(model_papers(materials))
    data["groups"].append({**data["groups"][0], "label": "Retrieval"})
    data["papers"][0]["features"].append(
        {
            "name": "Evaluation split",
            "value": None,
            "basis": "unknown",
            "ref_ids": [],
            "missing_reason": "The supplied public claims do not cover the split.",
        }
    )
    result = validate_organization(json.dumps(data), materials)
    assert len(result["groups"]) == 2
    assert result["papers"][0]["features"][1]["value"] is None
    del data["papers"][0]["features"][1]["missing_reason"]
    with pytest.raises(KnowledgeError, match="missing_reason"):
        validate_organization(json.dumps(data), materials)


@pytest.mark.parametrize(
    ("change", "location", "reason"),
    [
        ("missing", "groups[0].members[0]", "unexpected=1"),
        ("empty", "groups[0].members[0].ref_ids", "empty list"),
        ("type", "groups[0].members[0].ref_ids", "got str"),
        ("members", "groups[0].members", "empty list"),
        ("section", "synthesis", "got dict"),
    ],
)
def test_field_error_identifies_location_without_echoing_model_data(
    tmp_path: Path, change: str, location: str, reason: str,
) -> None:
    item = report(tmp_path, "one")
    prior = run(tmp_path, [item])

    def malformed(data: dict) -> None:
        member = data["groups"][0]["members"][0]
        if change == "missing":
            del member["ref_ids"]
            member["private model key"] = "private model text"
        elif change == "members":
            data["groups"][0]["members"] = []
        elif change == "section":
            data["synthesis"] = {"private model key": "private model text"}
        else:
            member["ref_ids"] = [] if change == "empty" else "private model text"

    with pytest.raises(KnowledgeError) as error:
        run(tmp_path, [item], OfflineProvider(malformed))
    message = str(error.value)
    assert location in message and reason in message and "private" not in message
    assert list(prior.path.parent.glob("*.json")) == [prior.path]
    assert load_current_knowledge(tmp_path, "memory") == prior.snapshot


@pytest.mark.parametrize(
    "mutation",
    [
        "unknown_ref",
        "duplicate_ref",
        "other_paper_ref",
        "unknown_field",
        "missing_paper",
        "duplicate_paper",
        "bad_basis",
        "empty_refs",
        "unknown_facet",
        "unknown_without_reason",
        "forged_metadata",
        "duplicate_json_key",
        "code_fence",
        "nonfinite",
    ],
)
def test_invalid_model_outputs_are_rejected(tmp_path: Path, mutation: str) -> None:
    materials = build_knowledge_input(
        tmp_path, "memory", [report(tmp_path, "one"), report(tmp_path, "two", version="v2")]
    )
    papers = model_papers(materials)
    data = organization(papers)
    feature = data["papers"][0]["features"][0]
    if mutation == "unknown_ref":
        feature["ref_ids"] = ["invented"]
    elif mutation == "duplicate_ref":
        feature["ref_ids"] = papers[0]["ref_ids"] * 2
    elif mutation == "other_paper_ref":
        feature["ref_ids"] = papers[1]["ref_ids"]
    elif mutation == "unknown_field":
        feature["confidence"] = 0.99
    elif mutation == "missing_paper":
        data["papers"].pop()
    elif mutation == "duplicate_paper":
        data["papers"].append(data["papers"][0])
    elif mutation == "bad_basis":
        feature["basis"] = "verified"
    elif mutation == "empty_refs":
        feature["ref_ids"] = []
    elif mutation == "unknown_facet":
        data["groups"][0]["facet_id"] = "invented"
    elif mutation == "unknown_without_reason":
        feature.update(value=None, basis="unknown", ref_ids=[])
    elif mutation == "forged_metadata":
        data["provider"] = "trusted"
    content = json.dumps(data)
    if mutation == "duplicate_json_key":
        content = content.replace('"facets":', '"papers": [], "facets":', 1)
    elif mutation == "code_fence":
        content = "```json\n" + content + "\n```"
    elif mutation == "nonfinite":
        content = content.replace('"synthesis":', '"extra": NaN, "synthesis":', 1)
    with pytest.raises(KnowledgeError):
        validate_organization(content, materials)


@pytest.mark.parametrize("mutation", ["one_side", "self", "invented_kind", "duplicate", "distinct"])
def test_relation_identity_and_evidence(tmp_path: Path, mutation: str) -> None:
    materials = build_knowledge_input(
        tmp_path, "memory", [report(tmp_path, "one"), report(tmp_path, "two", version="v2")]
    )
    a, b = model_papers(materials)
    data = organization([a, b])
    data["relations"] = [
        {
            "source": a["paper_key"],
            "target": b["paper_key"],
            "kind": "shared_problem",
            "basis": "synthesis",
            "reason": "Both concern memory selection.",
            "ref_ids": a["ref_ids"] + b["ref_ids"],
        }
    ]
    if mutation == "one_side":
        data["relations"][0]["ref_ids"] = a["ref_ids"]
    elif mutation == "self":
        data["relations"][0]["target"] = a["paper_key"]
    elif mutation == "invented_kind":
        data["relations"][0]["kind"] = "outperforms"
    else:
        second = {**data["relations"][0], "source": b["paper_key"], "target": a["paper_key"]}
        data["relations"].append(second)
        if mutation == "distinct":
            second["reason"] = "Both study errors after retrieval."
            result = validate_organization(json.dumps(data), materials)
            assert len(result["relations"]) == len(data["relations"])
            return
    with pytest.raises(KnowledgeError):
        validate_organization(json.dumps(data), materials)


def test_saved_snapshot_is_self_contained_private_and_leaves_reports_unchanged(
    tmp_path: Path,
) -> None:
    item = report(tmp_path, "one")
    before = {p: p.read_bytes() for p in item.run_dir.iterdir()}
    provider = OfflineProvider()
    result = run(tmp_path, [item], provider)
    current = load_current_knowledge(tmp_path, "memory")
    assert current == result.snapshot
    assert current["provider"] == "offline" and current["model"] == "offline-model"
    assert current["inputs"]["references"][0]["evidence"][0]["quote"] == "We use a fixed budget."
    assert current["organization"]["groups"][0]["members"]
    assert provider.calls == 1
    assert "private_extra" not in result.path.read_text()
    assert str(tmp_path) not in result.path.read_text()
    assert result.path.stat().st_mode & 0o777 == 0o600
    assert result.path.parent.stat().st_mode & 0o777 == 0o700
    assert all(p.read_bytes() == data for p, data in before.items())


@pytest.mark.parametrize("failure", ["provider", "bad_output", "cancel", "changed_input"])
def test_failed_organization_preserves_previous_current(tmp_path: Path, failure: str) -> None:
    item = report(tmp_path, "one")
    first = run(tmp_path, [item])
    stopped = False

    def action(data: dict) -> None:
        nonlocal stopped
        if failure == "provider":
            raise AnalysisError("Offline failure")
        if failure == "bad_output":
            data["papers"][0]["keywords"][0]["ref_ids"] = ["invented"]
        if failure == "cancel":
            stopped = True
        if failure == "changed_input":
            change_entry(item, {"title": "Changed while organizing"})

    with pytest.raises((KnowledgeError, AnalysisError, OperationCancelled)):
        run(tmp_path, [item], OfflineProvider(action), cancelled=lambda: stopped)
    assert load_current_knowledge(tmp_path, "memory") == first.snapshot


def test_cancellation_before_provider_does_not_start_a_call(tmp_path: Path) -> None:
    item = report(tmp_path, "one")
    provider = OfflineProvider()
    with pytest.raises(OperationCancelled):
        run(tmp_path, [item], provider, cancelled=lambda: True)
    assert provider.calls == 0


def test_corrupt_pointer_is_preserved_and_prevents_model_call(tmp_path: Path) -> None:
    item = report(tmp_path, "one")
    first = run(tmp_path, [item])
    pointer = first.path.parent.parent / "current.json"
    pointer.write_bytes(b"{broken")
    provider = OfflineProvider()
    with pytest.raises(KnowledgeError):
        run(tmp_path, [item], provider)
    assert pointer.read_bytes() == b"{broken" and provider.calls == 0


def test_symlinked_knowledge_root_is_not_written(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    item = report(workspace, "one")
    other = tmp_path / "other"
    other.mkdir()
    (workspace / "knowledge").symlink_to(other, target_is_directory=True)
    with pytest.raises(KnowledgeError):
        run(workspace, [item])
    assert list(other.iterdir()) == []


def test_pointer_write_failure_retains_previous_snapshot_and_bytes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from research_radar.application import topic_knowledge

    item = report(tmp_path, "one")
    first = run(tmp_path, [item])
    pointer = first.path.parent.parent / "current.json"
    before = pointer.read_bytes()
    original_write = topic_knowledge.write_json

    def fail_pointer(path: Path, value: object, *, before_replace=None) -> None:
        if path == pointer:
            raise PermissionError("Offline pointer write denied")
        original_write(path, value, before_replace=before_replace)

    monkeypatch.setattr(topic_knowledge, "write_json", fail_pointer)
    with pytest.raises(PermissionError):
        run(tmp_path, [item])
    assert pointer.read_bytes() == before
    assert load_current_knowledge(tmp_path, "memory") == first.snapshot
    assert len(list(first.path.parent.glob("*.json"))) == 2


def test_cancel_after_snapshot_write_does_not_promote_it(tmp_path: Path) -> None:
    item = report(tmp_path, "one")
    first = run(tmp_path, [item])
    with pytest.raises(OperationCancelled):
        run(tmp_path, [item], cancelled=lambda: len(list(first.path.parent.glob("*.json"))) > 1)
    assert load_current_knowledge(tmp_path, "memory") == first.snapshot
    assert len(list(first.path.parent.glob("*.json"))) == 2


def test_overlapping_same_topic_is_rejected_and_lock_released_after_failure(tmp_path: Path) -> None:
    item = report(tmp_path, "one")
    nested = OfflineProvider()

    def overlap(data: dict) -> None:
        run(tmp_path, [item], nested)

    with pytest.raises(KnowledgeError, match="already running"):
        run(tmp_path, [item], OfflineProvider(overlap))
    assert nested.calls == 0
    assert run(tmp_path, [item]).snapshot == load_current_knowledge(tmp_path, "memory")


def test_same_family_mirror_merges_but_query_identified_papers_do_not(tmp_path: Path) -> None:
    a, b = report(tmp_path, "one"), report(tmp_path, "two")
    change_entry(b, {"source": {"url": "https://arxiv.org/pdf/2601.01234v1"}})
    materials = build_knowledge_input(tmp_path, "memory", [a, b])
    assert len(materials.papers) == 1 and len(materials.references) == 2
    for item, query in [(a, "first"), (b, "second")]:
        url = f"https://openreview.net/forum?id={query}"
        change_entry(
            item,
            {
                "source": {"url": url},
                "claims": [
                    {
                        "text": "Public claim",
                        "evidence": [{"source_url": url, "quote": "Original", "location": "p. 2"}],
                    }
                ],
            },
        )
    materials = build_knowledge_input(tmp_path, "memory", [a, b])
    assert len(materials.papers) == 2
    assert {p["version"] for p in materials.papers} == {None}


def test_response_may_leave_papers_ungrouped_without_forced_edges(tmp_path: Path) -> None:
    materials = build_knowledge_input(tmp_path, "memory", [report(tmp_path, "one")])
    data = organization(model_papers(materials))
    data.update(facets=[], groups=[], relations=[], synthesis=[], open_questions=[])
    assert validate_organization(json.dumps(data), materials)["relations"] == []


def test_successive_operations_keep_independent_snapshots_and_topics(tmp_path: Path) -> None:
    item = report(tmp_path, "one")
    other = report(tmp_path, "other", topic="other")
    first, second = run(tmp_path, [item]), run(tmp_path, [item])
    result = organize_topic(
        tmp_path,
        "other",
        [other],
        research_question="Other question?",
        provider=OfflineProvider(),
        model="other-model",
        language="en",
    )
    assert first.path != second.path and first.path.exists()
    assert load_current_knowledge(tmp_path, "memory") == second.snapshot
    assert load_current_knowledge(tmp_path, "other") == result.snapshot
    assert load_current_knowledge(tmp_path, "absent") is None


def test_title_only_sources_do_not_generate_analyzed_papers(tmp_path: Path) -> None:
    item = report(tmp_path, "one")
    path = item.run_dir / "article_draft.json"
    data = json.loads(path.read_text())
    data["sections"].append(
        {
            "metadata": {
                "kind": "new_updated_sources",
                "sources": [
                    {
                        "title": "Unopened paper",
                        "url": "https://arxiv.org/abs/2601.99999v1",
                    }
                ],
            }
        }
    )
    path.write_text(json.dumps(data))
    materials = build_knowledge_input(tmp_path, "memory", [item])
    assert len(materials.papers) == 1
    assert all("Unopened" not in p["title"] for p in materials.papers)


def test_dropped_digit_cannot_rebind_an_identical_fact(tmp_path: Path) -> None:
    reports = [report(tmp_path, str(i)) for i in range(10)]
    materials = build_knowledge_input(tmp_path, "memory", reports)
    papers = model_papers(materials)
    data = organization(papers)
    last = papers[0]["ref_ids"][9]
    feature = data["papers"][0]["features"][0]
    feature["ref_ids"] = [last]
    restored = validate_organization(json.dumps(data), materials)
    assert restored["papers"][0]["features"][0]["ref_ids"] == [materials.papers[0]["ref_ids"][9]]
    restored["synthesis"][0]["ref_ids"] = [last]
    with pytest.raises(KnowledgeError, match="unknown reference"):
        validate_organization_value(restored, materials)
    feature["ref_ids"] = [last[:-1]]
    with pytest.raises(KnowledgeError, match="reference"):
        validate_organization(json.dumps(data), materials)


def test_request_sends_all_facts_and_keeps_exact_passages_local(tmp_path: Path) -> None:
    first = report(tmp_path, "first")
    second = report(tmp_path, "second", version="v2")
    passage = {
        "source_url": "https://arxiv.org/abs/2601.01234",
        "quote": "We use a fixed budget.",
        "location": "p. 1",
    }
    claims = [
        {"text": "A fixed budget.", "evidence": [passage]},
        {"text": "Budget constraints.", "evidence": [{**passage, "location": "p. 2"}, passage]},
    ]
    change_entry(first, {"claims": claims})
    change_entry(second, {"claims": claims[:1]})
    provider = OfflineProvider()
    result = run(tmp_path, [first, second], provider)
    request = json.loads(provider.messages[1].content)
    assert "We use a fixed budget." not in provider.messages[1].content
    assert all("excerpts" not in p for p in request["papers"])
    assert result.snapshot["prompt_version"] == "topic-knowledge:17"
    saved = {r["ref_id"]: r for r in result.snapshot["inputs"]["references"]}
    restored_papers = result.snapshot["organization"]["papers"]
    for paper, restored in zip(request["papers"], restored_papers, strict=True):
        ids = restored["keywords"][0]["ref_ids"]
        expected = claims if paper["version"] == "v1" else claims[:1]
        for alias, full_id, claim in zip(paper["references"], ids, expected, strict=True):
            original = saved.pop(full_id)
            assert len(alias) < len(full_id)
            assert full_id not in provider.messages[1].content
            assert paper["paper_key"] == original["paper_key"]
            assert paper["references"][alias] == original["text"] == claim["text"]
            assert original["evidence"] == claim["evidence"]
            assert original["report_sha256"] not in provider.messages[1].content
    assert not saved


def test_large_request_is_measured_and_sent_whole_even_over_estimate(tmp_path: Path) -> None:
    text = "Existing claim" * 50_000
    item = report(tmp_path, "one", claim=text)
    provider = OfflineProvider()
    provider.reader_contexts = {"offline-model": ReaderContextBudget(4096, 512, 128)}
    result = run(tmp_path, [item], provider)
    assert provider.calls == 1
    refs = json.loads(provider.messages[1].content)["papers"][0]["references"]
    assert refs == {"r1": text}
    estimate = result.snapshot["inference_settings"]["input"]
    assert estimate["status"] == "exceeds_estimate"
    assert estimate["input_tokens_estimate"] > 0


def test_model_settings_are_recorded_without_extra_diagnostics(tmp_path: Path) -> None:
    item = report(tmp_path, "one")

    class ConfiguredOfflineProvider(OfflineProvider):
        def complete(self, messages: list[Message], *, model: str) -> ModelResponse:
            response = super().complete(messages, model=model)
            return ModelResponse(
                response.content,
                "resolved-model",
                {
                    "thinking": "enabled",
                    "reasoning_effort": "xhigh",
                    "private": "not retained",
                },
            )

    result = run(tmp_path, [item], ConfiguredOfflineProvider())
    assert result.snapshot["model"] == "resolved-model"
    assert result.snapshot["requested_model"] == "offline-model"
    settings = result.snapshot["inference_settings"]
    assert settings["thinking"] == "enabled"
    assert settings["reasoning_effort"] == "xhigh"
    assert settings["input"]["status"] == "capacity_unknown"
    assert "not retained" not in result.path.read_text()


@pytest.mark.parametrize("change", ["cancel", "source"])
def test_pointer_staging_cannot_skip_final_cancel_and_freshness_check(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    item = report(tmp_path, "one")
    first = run(tmp_path, [item])
    pointer = first.path.parent.parent / "current.json"
    before = pointer.read_bytes()
    stopped = False
    original_write = Path.write_text

    def change_after_staging(path: Path, data: str, *args, **kwargs) -> int:
        nonlocal stopped
        result = original_write(path, data, *args, **kwargs)
        if path == pointer.with_suffix(".json.tmp"):
            if change == "cancel":
                stopped = True
            else:
                change_entry(item, {"title": "Source changed while pointer was staged"})
        return result

    monkeypatch.setattr(Path, "write_text", change_after_staging)
    with pytest.raises((KnowledgeError, OperationCancelled)):
        run(tmp_path, [item], cancelled=lambda: stopped)
    assert pointer.read_bytes() == before
    assert load_current_knowledge(tmp_path, "memory") == first.snapshot
