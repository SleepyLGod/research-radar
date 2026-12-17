import json

import pytest
from reader_fixtures import (
    SequenceProvider,
    _artifact,
    _claim_units_fixture,
    reading_fields,
)

from research_radar.analysis.paper_reading import (
    AreaContext,
    CriticalAssessment,
    LimitationAssessment,
    PaperReading,
    ProblemSolution,
    ReaderExplanation,
    RelatedWorkAssessment,
    model_paper_reading_with_attempts,
    paper_reading_prompt,
    parse_paper_reading,
    reading_to_claims,
    render_deep_reading_report,
    validate_paper_reading,
)
from research_radar.analysis.prompts import verifier_prompt
from research_radar.exceptions import AnalysisError
from research_radar.models import (
    Artifact,
    Claim,
    ClaimStatus,
    EvidenceAnchor,
    SourceCandidate,
    SourceType,
)


def test_model_paper_reading_retries_invalid_json_once() -> None:
    provider = SequenceProvider(
        [
            "not json",
            _claim_units_fixture(["Memory benchmark fixture."]),
        ]
    )

    result = model_paper_reading_with_attempts(_artifact(), provider, model="fake-reader")

    assert result.reading.title == "Evidence-Checked Memory Agents"
    assert [attempt.status for attempt in result.attempts] == ["failed", "succeeded"]
    assert "not valid JSON" in (result.attempts[0].error_message or "")
    assert "Repair the previous paper-reading JSON response" in provider.messages[1][-1].content
    assert "exact substring" in provider.messages[1][-1].content


def test_model_paper_reading_retries_missing_required_problem_field_once() -> None:
    provider = SequenceProvider(
        [
            _claim_unit_fixture(
                section="experiment",
                claim_kind="fact",
                text="Memory benchmark fixture.",
            ).replace('"problem": "Memory benchmark fixture.",', ""),
            _claim_units_fixture(["Memory benchmark fixture."]),
        ]
    )

    result = model_paper_reading_with_attempts(_artifact(), provider, model="fake-reader")

    assert result.reading.problem_solution.problem == "Memory benchmark fixture."
    assert result.attempts[0].status == "failed"
    assert "problem" in (result.attempts[0].error_message or "")
    assert result.attempts[1].status == "succeeded"


def test_model_paper_reading_does_not_retry_when_first_attempt_succeeds() -> None:
    provider = SequenceProvider([_claim_units_fixture(["Memory benchmark fixture."])])

    result = model_paper_reading_with_attempts(_artifact(), provider, model="fake-reader")

    assert len(result.attempts) == 1
    assert result.attempts[0].status == "succeeded"
    assert len(provider.messages) == 1


def test_model_paper_reading_reports_attempt_count_after_two_failures() -> None:
    provider = SequenceProvider(["not json", "still not json"])

    try:
        model_paper_reading_with_attempts(_artifact(), provider, model="fake-reader")
    except AnalysisError as exc:
        message = str(exc)
        assert [a["attempt_index"] for a in exc.reader_attempts] == [1, 2]
        assert not any(a["response_excerpt"] for a in exc.reader_attempts)
    else:
        raise AssertionError("Expected AnalysisError")

    assert "after 2 attempts" in message
    assert "not valid JSON" in message


def test_unsupported_critical_claim_without_anchor_is_rejected() -> None:
    anchor = EvidenceAnchor(source_url="https://example.com/thin", quote="Grounded")
    reading = PaperReading(
        title="Thin Paper",
        area_context=AreaContext(background="Background", evidence=[anchor]),
        problem_solution=ProblemSolution(
            problem="Problem",
            why_it_matters="Motivation",
            hidden_assumptions=[],
            solution="Solution",
            mechanism="Mechanism",
            evidence=[anchor],
        ),
        related_work=RelatedWorkAssessment(
            prior_work=["Prior"],
            novelty="Novelty",
            repackaging_risk="Risk",
            evidence=[anchor],
        ),
        limitations=LimitationAssessment(
            explicit_limitations=["Limitation"],
            inferred_weaknesses=[],
            evidence=[anchor],
        ),
        critical_assessment=CriticalAssessment(
            overclaiming_risk="High",
            weak_evaluations=[],
            missing_ablations=[],
            bottom_line="Unsupported critique",
            evidence=[],
        ),
        essence="Essence",
        plain_language_example="Example",
    )
    claims, findings = validate_paper_reading(reading)

    unsupported = [
        claim
        for claim in claims
        if claim.text == "Critical assessment: Unsupported critique"
        and claim.status == ClaimStatus.UNSUPPORTED
    ]

    assert unsupported
    assert any("Critical assessment" in (finding.claim_text or "") for finding in findings)


def test_verifier_receives_topic_claim_and_source_anchor() -> None:
    artifact = _artifact()
    claim = Claim(
        text="The paper reframes memory evaluation around grounded answerability.",
        status=ClaimStatus.SUPPORTED,
        evidence=[EvidenceAnchor(source_url=artifact.source.url, quote=artifact.text)],
        metadata={"paper_reading": {"claim_id": "c9"}},
    )

    prompt = verifier_prompt([claim], topic_id="agent-memory", queries=["agent memory benchmark"])

    assert "MONITORED TOPIC: agent-memory" in prompt
    assert "agent memory benchmark" in prompt
    assert claim.text in prompt
    assert artifact.text in prompt
    assert artifact.source.url in prompt
    assert '"claim_id": "c9"' in prompt



def test_paper_reading_prompt_can_request_chinese_without_translating_quotes() -> None:
    prompt = paper_reading_prompt(_artifact(), language="zh")

    assert "Simplified Chinese" in prompt
    assert "program retrieves the original text" in prompt


def test_parse_model_json_into_paper_reading() -> None:
    artifact = _artifact()
    raw = """
    {
      "deep_readings": {
        "area_context": {
          "background": "Agent memory systems combine storage and retrieval.",
          "active_questions": ["How should retrieval evidence be evaluated?"],
          "common_baselines": ["Answer-only scoring"],
          "evidence": [{"quote": "Agent memory systems combine storage and retrieval."}]
        },
        "problem_solution": {
          "problem": "Memory benchmarks can reward unsupported answers.",
          "why_it_matters": "Ungrounded scores hide failures.",
          "hidden_assumptions": ["Retrieved evidence is available."],
          "solution": "Require answers to cite retrieved memory items.",
          "mechanism": "The method checks answer support against retrieved evidence.",
          "evidence": [{"quote": "Require answers to cite retrieved memory items."}]
        },
        "related_work": {
          "prior_work": ["Answer-only memory benchmarks"],
          "novelty": "It shifts evaluation from answer match to grounded answerability.",
          "repackaging_risk": "It is an evaluation lens, not a new memory architecture.",
          "evidence": [{"quote": "shifts evaluation from answer match"}]
        },
        "limitations": {
          "explicit_limitations": ["It does not test long-horizon deployment."],
          "inferred_weaknesses": ["It may depend on benchmark-specific formats."],
          "future_work": ["Future work should test deployed agents."],
          "evidence": [{"quote": "does not test long-horizon deployment"}]
        },
        "critical_assessment": {
          "overclaiming_risk": "Medium",
          "weak_evaluations": ["No deployment eval"],
          "missing_ablations": ["No retrieval-format ablation"],
          "bottom_line": "The contribution is the evaluation lens.",
          "evidence": [{"quote": "evaluation lens"}]
        },
        "plain_language_example": "A correct answer without evidence should not get full credit.",
        "essence": "The paper reframes memory quality as grounded answerability.",
        "unsupported_or_rejected_claims": ["It proves all agents are unreliable."]
      }
    }
    """

    reading = parse_paper_reading(raw, artifact)
    claims, findings = validate_paper_reading(reading)

    assert reading.problem_solution.problem.startswith("Memory benchmarks")
    assert reading.limitations.future_work == ["Future work should test deployed agents."]
    assert reading.essence.startswith("The paper reframes")
    assert any(claim.text.startswith("Problem:") for claim in claims)
    assert any("proves all agents" in (finding.claim_text or "") for finding in findings)


def test_parse_model_json_allows_prose_around_json_object() -> None:
    artifact = _artifact()
    payload = json.dumps({"deep_readings": reading_fields()})
    raw = f"Here is the structured reading:\n{payload}\nEnd."

    reading = parse_paper_reading(raw, artifact)

    assert reading.essence == "Memory benchmark fixture."


def test_area_context_background_can_fall_back_without_publishable_claims() -> None:
    artifact = _artifact()
    body = reading_fields()
    body["area_context"] = {
        "active_questions": ["How should retrieval evidence be evaluated?"],
        "common_baselines": ["Answer-only scoring"],
    }
    raw = json.dumps({"deep_readings": body})

    reading = parse_paper_reading(raw, artifact)

    assert reading.area_context.background == "unknown"


def test_missing_essence_can_fall_back_without_publishable_claims() -> None:
    artifact = _artifact()
    body = reading_fields()
    del body["essence"]
    raw = json.dumps({"deep_readings": body})

    reading = parse_paper_reading(raw, artifact)
    claims, _ = validate_paper_reading(reading)

    assert reading.essence == "unknown"
    assert not any(claim.text == "Essence: unknown" for claim in claims)


def test_parse_reader_explanation_without_creating_claims() -> None:
    artifact = _artifact()
    body = reading_fields()
    body["claim_units"] = [{
        "claim_id": "c1", "section": "problem", "claim_kind": "fact",
        "text": artifact.text, "evidence": [{"quote": artifact.text}], "publishable_default": True,
    }]
    body["reader_explanation"] = {
        section: [{"text": text, "supporting_claim_ids": ["c1"]}] if text else []
        for section, text in {
            "opening_context": "This paragraph explains the benchmark setting.",
            "core_thesis": "This paragraph explains the paper's core thesis.",
            "problem_walkthrough": "This paragraph walks through the problem.",
            "solution_walkthrough": "This paragraph walks through the mechanism.",
            "experiment_interpretation": "",
            "related_work_context": "",
            "limitations_discussion": "",
            "plain_language_story": "This paragraph gives a simple grounded story.",
            "reader_takeaway": "This paragraph states the reader takeaway.",
        }.items()
    }
    raw = json.dumps({"deep_readings": body})

    reading = parse_paper_reading(raw, artifact)
    claims = reading_to_claims(reading)

    assert reading.reader_explanation.solution_walkthrough[0].text.startswith(
        "This paragraph walks through"
    )
    matching_claims = [
        claim for claim in claims if claim.text == "Problem: Memory benchmark fixture."
    ]
    assert len(matching_claims) == 1
    assert matching_claims[0].metadata["paper_reading"]["claim_id"] == "c1"
    assert not any("reader takeaway" in claim.text.lower() for claim in claims)


def test_legacy_reader_json_uses_empty_reader_explanation() -> None:
    reading = parse_paper_reading(_claim_units_fixture(["Memory benchmark fixture."]), _artifact())

    assert reading.reader_explanation == ReaderExplanation()


def test_whitespace_claim_id_uses_legacy_fallback() -> None:
    payload = json.loads(_claim_units_fixture(["Memory benchmark fixture."]))
    payload["deep_readings"]["claim_units"][0]["claim_id"] = "   "

    reading = parse_paper_reading(json.dumps(payload), _artifact())

    assert reading.claim_units[0].claim_id == "legacy-c1"


def test_reader_explanation_rejects_non_list_supporting_claim_ids() -> None:
    payload = json.loads(_claim_units_fixture(["Memory benchmark fixture."]))
    payload["deep_readings"]["reader_explanation"] = {
        "core_thesis": {
            "text": "This paragraph should not parse.",
            "supporting_claim_ids": "c1",
        }
    }

    with pytest.raises(AnalysisError, match="supporting_claim_ids must be a list"):
        parse_paper_reading(json.dumps(payload), _artifact())


def test_claim_units_convert_to_atomic_evidence_backed_claims() -> None:
    artifact = _artifact()
    body = reading_fields()
    body["claim_units"] = [
        {"section": "problem", "claim_kind": "fact", "text": artifact.text,
         "evidence": [{"quote": artifact.text}], "publishable_default": True},
        {"section": "critical_assessment", "claim_kind": "critique",
         "text": "This unmatched critique should not publish.",
         "evidence": [{"quote": "absent quote"}], "publishable_default": True},
        {"section": "related_work", "claim_kind": "novelty",
         "text": "This needs reviewer confirmation.",
         "evidence": [{"quote": artifact.text}], "publishable_default": False},
    ]
    raw = json.dumps({"deep_readings": body})

    reading = parse_paper_reading(raw, artifact)
    claims, findings = validate_paper_reading(reading, artifact)

    assert [claim.text for claim in claims] == [
        "Problem: Memory benchmark fixture.",
        "Critical assessment: This unmatched critique should not publish.",
        "Related work: This needs reviewer confirmation.",
    ]
    assert claims[0].status == ClaimStatus.SUPPORTED
    assert claims[1].status == ClaimStatus.UNSUPPORTED
    assert claims[2].status == ClaimStatus.NEEDS_REVIEW
    assert any(finding.metadata.get("kind") == "evidence_anchor_unmatched" for finding in findings)


def test_top_level_claim_units_are_preserved_for_model_compatibility() -> None:
    artifact = _artifact()
    raw = json.dumps({"deep_readings": reading_fields(), "claim_units": [{
        "section": "essence", "claim_kind": "essence", "text": artifact.text,
        "evidence": [{"quote": artifact.text}], "publishable_default": True,
    }]})

    reading = parse_paper_reading(raw, artifact)
    claims, _ = validate_paper_reading(reading)

    assert len(reading.claim_units) == 1
    assert claims[0].text == "Essence: Memory benchmark fixture."


def test_experiment_detail_fields_are_preserved_in_summary() -> None:
    artifact = _artifact()
    body = reading_fields()
    body["related_work"]["prior_work"] = [artifact.text]
    body["experiments"] = {
        "setup": artifact.text, "metrics_benchmarks": [artifact.text],
        "main_findings": artifact.text, "cost_robustness_findings": artifact.text,
        "known_caveats": artifact.text, "evidence": [{"quote": artifact.text}],
    }
    raw = json.dumps({"deep_readings": body})

    reading = parse_paper_reading(raw, artifact)

    assert "Setup: Memory benchmark fixture." in reading.experiment_summary
    assert "Metrics/benchmarks: Memory benchmark fixture." in reading.experiment_summary
    assert "Known caveats: Memory benchmark fixture." in reading.experiment_summary


def test_experiment_summary_object_is_preserved_in_summary() -> None:
    artifact = _artifact()
    body = reading_fields()
    body["related_work"]["prior_work"] = [artifact.text]
    body["experiments"] = {
        "summary": {"setup": artifact.text, "metrics_or_benchmarks": artifact.text,
                    "cost_or_robustness_findings": artifact.text},
        "evidence": [{"quote": artifact.text}],
    }
    raw = json.dumps({"deep_readings": body})

    reading = parse_paper_reading(raw, artifact)

    assert "{" not in reading.experiment_summary
    assert "Metrics/benchmarks: Memory benchmark fixture." in reading.experiment_summary
    assert "Cost/robustness findings: Memory benchmark fixture." in reading.experiment_summary


def test_model_dict_fields_are_normalized_for_rendering() -> None:
    artifact = _artifact()
    body = reading_fields()
    body["related_work"]["prior_work"] = [
        {"name": "MemGPT", "reported_profile": "hierarchical vector storage"}
    ]
    body["plain_language_example"] = {
        "text": "A grounded memory example.", "evidence": [{"quote": artifact.text}],
    }
    raw = json.dumps({"deep_readings": body})

    reading = parse_paper_reading(raw, artifact)

    assert reading.plain_language_example == "A grounded memory example."
    assert reading.related_work.prior_work == ["MemGPT: hierarchical vector storage"]


def test_unattributed_superlative_claim_needs_review() -> None:
    artifact = _artifact()
    raw = _claim_unit_fixture(
        section="solution",
        claim_kind="fact",
        text="The method achieves the best performance.",
    )

    reading = parse_paper_reading(raw, artifact)
    claims, _ = validate_paper_reading(reading)

    assert claims[0].status == ClaimStatus.NEEDS_REVIEW
    assert (
        claims[0].metadata["paper_reading"]["status_reason"]
        == "author-reported superlative needs attribution"
    )


def test_author_reported_superlative_claim_can_remain_publishable() -> None:
    artifact = _artifact()
    raw = _claim_unit_fixture(
        section="solution",
        claim_kind="fact",
        text="The authors report that the method achieves the best performance.",
    )

    reading = parse_paper_reading(raw, artifact)
    claims, _ = validate_paper_reading(reading)

    assert claims[0].status == ClaimStatus.SUPPORTED


@pytest.mark.parametrize("selection", ["best of five rounds", "best-of-5 runs"])
def test_reported_trial_selection_is_not_a_superiority_claim(selection: str) -> None:
    reading = parse_paper_reading(
        _claim_unit_fixture(
            section="experiment", claim_kind="fact",
            text=f"The reported result is Round 3, described as the {selection}.",
        ),
        _artifact(),
    )

    claims, _ = validate_paper_reading(reading)

    assert claims[0].is_publishable()


@pytest.mark.parametrize("assertion", [
    "The best of five methods is our system.",
    "The best of five rounds proves state-of-the-art performance.",
    "The best of five rounds proves that our system outperforms all baselines.",
])
def test_trial_selection_does_not_excuse_other_unattributed_superlatives(assertion: str) -> None:
    reading = parse_paper_reading(
        _claim_unit_fixture(section="experiment", claim_kind="fact", text=assertion),
        _artifact(),
    )

    claims, _ = validate_paper_reading(reading)

    assert claims[0].status == ClaimStatus.NEEDS_REVIEW


def test_split_setup_facets_can_remain_publishable() -> None:
    artifact = _artifact()
    raw = _claim_units_fixture(
        [
            "Default LLM backbone is Qwen2.5-7B-Instruct.",
            "The embedding model is all-MiniLM-L6-v2.",
            "Top-k retrieval uses k=10.",
            "Greedy decoding is used.",
        ]
    )

    reading = parse_paper_reading(raw, artifact)
    claims, _ = validate_paper_reading(reading)

    assert [claim.status for claim in claims] == [ClaimStatus.SUPPORTED] * 4


@pytest.mark.parametrize("value", ["38%", "39%"])
def test_lotus_latency_is_a_comparison_condition_not_a_second_outcome(value: str) -> None:
    from research_radar.analysis.anchor_repair import apply_anchor_resolution
    from research_radar.analysis.review import fact_is_reviewed

    # LOTUS v3, p. 9. Leave the percent vs percentage-point ambiguity unresolved.
    quote = ("We also observe that the LOTUS program outperforms the\n"
             "UQE program by 38% accuracy at an equivalent latency budget.")
    text = (f"At an equivalent latency budget, the authors report that LOTUS outperforms "
            f"the UQE program by {value} in accuracy.")
    artifact = Artifact(SourceCandidate("LOTUS v3", "https://arxiv.org/pdf/2407.11418v3",
                                       SourceType.PAPER, "fixture"), quote)
    reading = parse_paper_reading(_claim_units_fixture([text], text=quote), artifact)
    claims, _ = validate_paper_reading(reading, artifact)
    (claim,), _, _ = apply_anchor_resolution(claims, artifact)
    assert claim.is_publishable() == (value == "38%")
    assert not fact_is_reviewed(claim)


def test_method_with_unattributed_superlative_still_needs_review() -> None:
    artifact = _artifact()
    raw = _claim_unit_fixture(
        section="solution",
        claim_kind="fact",
        text=(
            "The method integrates tree-based organization and reports best "
            "performance on both benchmarks."
        ),
    )

    reading = parse_paper_reading(raw, artifact)
    claims, _ = validate_paper_reading(reading, artifact)

    assert claims[0].status == ClaimStatus.NEEDS_REVIEW
    assert claims[0].metadata["paper_reading"]["status_reason"] == (
        "author-reported superlative needs attribution"
    )


def test_same_kind_benchmark_pair_is_not_claim_linted() -> None:
    artifact = _artifact()
    raw = _claim_unit_fixture(
        section="experiment",
        claim_kind="fact",
        text="LOCOMO and LONGMEMEVAL are benchmark datasets.",
    )

    reading = parse_paper_reading(raw, artifact)
    claims, _ = validate_paper_reading(reading, artifact)

    assert claims[0].status == ClaimStatus.SUPPORTED


def test_metric_definition_is_not_result_cost_linted() -> None:
    artifact = _artifact()
    raw = _claim_unit_fixture(
        section="experiment",
        claim_kind="fact",
        text=(
            "Evaluation metrics are F1 (token-level overlap) and BLEU-1 "
            "(unigram modified precision with brevity penalty)."
        ),
    )

    reading = parse_paper_reading(raw, artifact)
    claims, _ = validate_paper_reading(reading)

    assert claims[0].status == ClaimStatus.SUPPORTED


def test_bundled_essence_claim_needs_review() -> None:
    artifact = _artifact()
    raw = _claim_unit_fixture(
        section="essence",
        claim_kind="essence",
        text=(
            "The paper proposes a framework, compares existing methods, "
            "and introduces a new method."
        ),
    )

    reading = parse_paper_reading(raw, artifact)
    claims, _ = validate_paper_reading(reading, artifact)

    assert claims[0].status == ClaimStatus.NEEDS_REVIEW
    assert claims[0].metadata["paper_reading"]["status_reason"] == (
        "essence bundles multiple claims"
    )


def test_external_replication_critique_needs_review() -> None:
    artifact = _artifact()
    raw = _claim_unit_fixture(
        section="critical_assessment",
        claim_kind="critique",
        text="The result lacks independent replication evidence.",
    )

    reading = parse_paper_reading(raw, artifact)
    claims, _ = validate_paper_reading(reading, artifact)

    assert claims[0].status == ClaimStatus.NEEDS_REVIEW
    assert claims[0].metadata["paper_reading"]["status_reason"] == (
        "claim requires external verification"
    )


def test_render_deep_reading_report_supports_chinese_labels() -> None:
    anchor = EvidenceAnchor(source_url="https://example.com/paper", quote="Grounded")
    reading = PaperReading(
        title="Memory Paper",
        area_context=AreaContext(background="背景", evidence=[anchor]),
        problem_solution=ProblemSolution(
            problem="问题",
            why_it_matters="动机",
            hidden_assumptions=["假设"],
            solution="方法",
            mechanism="机制",
            evidence=[anchor],
        ),
        related_work=RelatedWorkAssessment(
            prior_work=["已有工作"],
            novelty="新意",
            repackaging_risk="风险",
            evidence=[anchor],
        ),
        limitations=LimitationAssessment(
            explicit_limitations=["局限"],
            inferred_weaknesses=["弱点"],
            evidence=[anchor],
            future_work=["未来工作"],
        ),
        critical_assessment=CriticalAssessment(
            overclaiming_risk="中等",
            weak_evaluations=["薄弱评估"],
            missing_ablations=["缺失消融"],
            bottom_line="底线判断",
            evidence=[anchor],
        ),
        essence="本质",
        plain_language_example="通俗例子",
        experiment_summary="实验",
        experiment_evidence=[anchor],
    )
    claims, _ = validate_paper_reading(reading)

    report = render_deep_reading_report([reading], claims, language="zh")

    assert "# 深度阅读报告" in report
    assert "## Memory Paper" in report
    assert "### 问题与动机" in report
    assert "### 局限与未来工作" in report
    assert "未来工作" in report


def test_parse_model_json_rejects_malformed_response() -> None:
    try:
        parse_paper_reading("not json", _artifact())
    except AnalysisError as exc:
        assert "valid JSON" in str(exc)
    else:
        raise AssertionError("Expected AnalysisError")


def test_parse_model_json_rejects_missing_anchors() -> None:
    raw = """
    {
      "deep_readings": {
        "area_context": {"background": "Background"},
        "problem_solution": {
          "problem": "Problem",
          "why_it_matters": "Motivation",
          "solution": "Solution",
          "mechanism": "Mechanism",
          "evidence": []
        },
        "related_work": {"novelty": "Novelty", "repackaging_risk": "Risk", "evidence": []},
        "limitations": {"explicit_limitations": ["Limitation"], "evidence": []},
        "critical_assessment": {
          "overclaiming_risk": "Low",
          "bottom_line": "Bottom line",
          "evidence": []
        },
        "plain_language_example": "Example",
        "essence": "Essence"
      }
    }
    """

    try:
        parse_paper_reading(raw, _artifact())
    except AnalysisError as exc:
        assert "no evidence anchors" in str(exc)
    else:
        raise AssertionError("Expected AnalysisError")


def test_validate_paper_reading_downgrades_unfound_evidence_quote() -> None:
    anchor = EvidenceAnchor(
        source_url="https://example.com/thin",
        quote="This quote is absent from the artifact.",
    )
    reading = PaperReading(
        title="Thin Paper",
        area_context=AreaContext(background="Background", evidence=[anchor]),
        problem_solution=ProblemSolution(
            problem="Problem",
            why_it_matters="Motivation",
            hidden_assumptions=[],
            solution="Solution",
            mechanism="Mechanism",
            evidence=[anchor],
        ),
        related_work=RelatedWorkAssessment(
            prior_work=["Prior"],
            novelty="Novelty",
            repackaging_risk="Risk",
            evidence=[anchor],
        ),
        limitations=LimitationAssessment(
            explicit_limitations=["Limitation"],
            inferred_weaknesses=[],
            evidence=[anchor],
        ),
        critical_assessment=CriticalAssessment(
            overclaiming_risk="Low",
            weak_evaluations=[],
            missing_ablations=[],
            bottom_line="Critique",
            evidence=[anchor],
        ),
        essence="Essence",
        plain_language_example="Example",
    )
    artifact = Artifact(
        source=SourceCandidate(
            title="Thin Paper",
            url="https://example.com/thin",
            source_type=SourceType.PAPER,
            source_name="fixture",
        ),
        text="The artifact contains different evidence.",
    )

    claims, findings = validate_paper_reading(reading, artifact)

    assert all(claim.status == ClaimStatus.UNSUPPORTED for claim in claims)
    assert any(finding.metadata.get("kind") == "evidence_anchor_unmatched" for finding in findings)


def test_validate_paper_reading_handles_pdf_extraction_noise() -> None:
    anchor = EvidenceAnchor(
        source_url="https://example.com/paper",
        quote="The framework decomposes memory mechanisms into four stages.",
    )
    reading = PaperReading(
        title="PDF Paper",
        area_context=AreaContext(background="Background", evidence=[anchor]),
        problem_solution=ProblemSolution(
            problem="Problem",
            why_it_matters="Motivation",
            hidden_assumptions=[],
            solution="The framework decomposes memory mechanisms into four stages.",
            mechanism="Mechanism",
            evidence=[anchor],
        ),
        related_work=RelatedWorkAssessment(
            prior_work=["Prior"],
            novelty="Novelty",
            repackaging_risk="Risk",
            evidence=[anchor],
        ),
        limitations=LimitationAssessment(
            explicit_limitations=["Limitation"],
            inferred_weaknesses=[],
            evidence=[anchor],
        ),
        critical_assessment=CriticalAssessment(
            overclaiming_risk="Low",
            weak_evaluations=[],
            missing_ablations=[],
            bottom_line="Critique",
            evidence=[anchor],
        ),
        essence="Essence",
        plain_language_example="Example",
    )
    artifact = Artifact(
        source=SourceCandidate(
            title="PDF Paper",
            url="https://example.com/paper",
            source_type=SourceType.PAPER,
            source_name="fixture",
        ),
        text="The framework decom-\nposes memory mechanisms into four stages.",
    )

    claims, findings = validate_paper_reading(reading, artifact)

    assert all(claim.status == ClaimStatus.SUPPORTED for claim in claims)
    assert not any(
        finding.metadata.get("kind") == "evidence_anchor_unmatched" for finding in findings
    )


def test_empty_limitation_claim_is_not_publishable() -> None:
    anchor = EvidenceAnchor(source_url="https://example.com/paper", quote="Grounded")
    reading = PaperReading(
        title="Paper Without Explicit Limitations",
        area_context=AreaContext(background="Background", evidence=[anchor]),
        problem_solution=ProblemSolution(
            problem="Problem",
            why_it_matters="Motivation",
            hidden_assumptions=[],
            solution="Solution",
            mechanism="Mechanism",
            evidence=[anchor],
        ),
        related_work=RelatedWorkAssessment(
            prior_work=["Prior"],
            novelty="Novelty",
            repackaging_risk="Risk",
            evidence=[anchor],
        ),
        limitations=LimitationAssessment(
            explicit_limitations=[],
            inferred_weaknesses=["Weakness"],
            evidence=[anchor],
        ),
        critical_assessment=CriticalAssessment(
            overclaiming_risk="Low",
            weak_evaluations=[],
            missing_ablations=[],
            bottom_line="Critique",
            evidence=[anchor],
        ),
        essence="Essence",
        plain_language_example="Example",
    )

    claims, _ = validate_paper_reading(reading)

    assert not any(claim.text == "Limitations: " for claim in claims)


def test_parse_paper_reading_ignores_model_supplied_source_urls() -> None:
    artifact = _artifact()
    body = reading_fields()
    for section in body.values():
        if isinstance(section, dict):
            section["evidence"][0]["source_url"] = "https://evil.example"
    raw = json.dumps({"deep_readings": body})

    reading = parse_paper_reading(raw, artifact)

    assert reading.problem_solution.evidence[0].source_url == artifact.source.url
    assert reading.problem_solution.evidence[0].source_title == artifact.source.title


@pytest.mark.parametrize(
    ("inner", "outer", "expected"),
    [
        ([], ["Outer rejection"], ["Outer rejection"]),
        (["Inner rejection"], [], ["Inner rejection"]),
        (["Shared", "Inner"], ["Shared", "Outer"], ["Shared", "Inner", "Outer"]),
        (["Shared", "Shared", ""], ["Shared"], ["Shared"]),
        (None, None, []),
    ],
)
def test_rejected_records_merge_without_promoting_claims(
    inner: list[str] | None, outer: list[str] | None, expected: list[str],
) -> None:
    from research_radar.compose.draft import build_daily_draft
    from research_radar.models import dataclass_to_dict

    payload = json.loads(_claim_units_fixture(["Memory benchmark fixture."]))
    payload["deep_readings"]["unsupported_or_rejected_claims"] = inner
    payload["unsupported_or_rejected_claims"] = outer
    provider = SequenceProvider([json.dumps(payload)])
    artifact = _artifact()
    result = model_paper_reading_with_attempts(artifact, provider, model="offline")
    claims, _ = validate_paper_reading(result.reading, artifact)
    draft = build_daily_draft(
        "memory", [artifact.source], claims,
        readings=[result.reading], deep_read_sources=[artifact.source],
    )

    assert result.reading.unsupported_or_rejected_claims == expected
    assert [claim.text for claim in claims if claim.is_publishable()] == [
        "Experiment: Memory benchmark fixture."
    ]
    for rejected in expected:
        assert any(c.text == rejected and c.status == ClaimStatus.UNSUPPORTED for c in claims)
        assert rejected not in json.dumps(dataclass_to_dict(draft))
    assert len(provider.messages) == 1


def test_unwrapped_legacy_rejections_are_not_duplicated() -> None:
    payload = json.loads(_claim_units_fixture(["Memory benchmark fixture."]))["deep_readings"]
    payload["unsupported_or_rejected_claims"] = ["Rejected", "Rejected"]

    reading = parse_paper_reading(json.dumps(payload), _artifact())

    assert reading.unsupported_or_rejected_claims == ["Rejected"]


def test_legacy_global_evidence_index_remains_readable() -> None:
    payload = json.loads(_claim_units_fixture(["Memory benchmark fixture."]))
    for key in ("problem_solution", "related_work", "limitations", "critical_assessment"):
        payload["deep_readings"][key].pop("evidence")
    payload["evidence_index"] = [{"quote": "Memory benchmark fixture.", "location": "page 1"}]

    reading = parse_paper_reading(json.dumps(payload), _artifact())

    assert reading.problem_solution.evidence[0].location == "page 1"
    assert reading.critical_assessment.evidence[0].quote == "Memory benchmark fixture."


def test_concise_reading_preserves_experiment_conditions_and_support_ids() -> None:
    from research_radar.analysis.explanation_policy import public_explanation

    payload = json.loads(_claim_units_fixture(["Memory benchmark fixture."]))
    deep = payload["deep_readings"]
    deep["claim_units"][0]["claim_id"] = "c1"
    deep["experiments"] = {
        "summary": "2 conversations, 304 QA; Round 3, best of 5; not a full benchmark run.",
        "evidence": [{"quote": "Memory benchmark fixture."}],
    }
    deep["reader_explanation"] = {
        "solution_walkthrough": [{"text": "A concise mechanism.", "supporting_claim_ids": ["c1"]}],
        "experiment_interpretation": [],
    }

    reading = parse_paper_reading(json.dumps(payload), _artifact())
    claims, _ = validate_paper_reading(reading, _artifact())
    prose, _ = public_explanation(reading.reader_explanation, claims)

    assert reading.experiment_summary == deep["experiments"]["summary"]
    assert reading.reader_explanation.solution_walkthrough[0].text == "A concise mechanism."
    assert prose["solution_walkthrough"] == ""
    assert "Memory benchmark fixture." in prose["experiment_interpretation"]
    assert reading.reader_explanation.experiment_interpretation == []
    assert reading.claim_units[0].claim_id == "c1"


def test_scalar_note_fields_are_preserved_without_splitting_or_promoting() -> None:
    payload = json.loads(_claim_units_fixture(["Memory benchmark fixture."]))
    deep = payload["deep_readings"]
    deep["limitations"].update({
        "explicit_limitations": "Only 2 of 10 conversations; best of 5 rounds.",
        "inferred_weaknesses": "Not evidence of full-benchmark performance.",
        "future_work": "Evaluate the complete benchmark.",
    })
    deep["critical_assessment"].update({
        "weak_evaluations": "304 questions, with an LLM judge.",
        "missing_ablations": "No per-channel contribution breakdown.",
    })
    reading = parse_paper_reading(json.dumps(payload), _artifact())
    claims, _ = validate_paper_reading(reading, _artifact())

    assert reading.limitations.explicit_limitations == [deep["limitations"]["explicit_limitations"]]
    assert reading.limitations.inferred_weaknesses == [deep["limitations"]["inferred_weaknesses"]]
    assert reading.limitations.future_work == [deep["limitations"]["future_work"]]
    assert reading.critical_assessment.weak_evaluations == [
        deep["critical_assessment"]["weak_evaluations"]
    ]
    assert reading.critical_assessment.missing_ablations == [
        deep["critical_assessment"]["missing_ablations"]
    ]
    assert [c.text for c in claims if c.is_publishable()] == [
        "Experiment: Memory benchmark fixture."
    ]


def _claim_unit_fixture(*, section: str, claim_kind: str, text: str) -> str:
    return _claim_units_fixture([text], section=section, claim_kind=claim_kind)
