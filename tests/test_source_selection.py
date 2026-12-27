from dataclasses import replace

from research_radar.config import TopicConfig
from research_radar.discovery.source_centrality import score_source_centrality
from research_radar.discovery.source_role import classify_source_role
from research_radar.discovery.source_selection import (
    IMPLEMENTATION_SCAN,
    RESEARCH_BRIEF,
    annotate_deep_selection_dedupe,
    deep_selection_family_key,
    ranked_deep_candidates,
    select_deep_candidates,
)
from research_radar.discovery.wide_scan import build_source_selection_report
from research_radar.models import SourceCandidate, SourceType


def test_research_brief_distinguishes_query_examples_from_resource_lists() -> None:
    paper = _candidate(
        "Query Processing over Dialogues",
        SourceType.PAPER,
        "Users can ask the engine to list distinct outcomes across a collection of dialogues.",
        relevance=0.8,
    )
    resource_list = _candidate(
        "A Curated List of Query Engines",
        SourceType.PAPER,
        "We compare existing query engines.",
        relevance=0.9,
    )
    survey = _candidate(
        "Query Processing: A Review",
        SourceType.PAPER,
        "This survey compares existing query engines.",
        relevance=0.9,
    )

    assert paper.metadata["source_role"]["role"] == "primary_paper"
    assert ranked_deep_candidates(
        [survey, resource_list, paper], source_intent=RESEARCH_BRIEF,
    ) == [paper]


def test_research_brief_selects_paper_over_comparable_repo() -> None:
    paper = _candidate(
        "Careful Agent Memory Paper",
        SourceType.PAPER,
        "A paper about agent memory benchmark evaluation.",
        relevance=0.7,
    )
    repo = _candidate(
        "agent-memory-benchmark",
        SourceType.REPOSITORY,
        "Benchmark implementation for agent memory.",
        relevance=0.9,
    )

    selected = select_deep_candidates([repo, paper], 1, source_intent=RESEARCH_BRIEF)

    assert selected == [paper]


def test_research_brief_selects_benchmark_paper_over_benchmark_repo() -> None:
    paper = _candidate(
        "LLM Reasoning Evaluation Benchmark",
        SourceType.PAPER,
        "A reasoning benchmark paper for evaluating LLMs.",
        relevance=0.65,
    )
    repo = _candidate(
        "reasoning-agent-benchmark",
        SourceType.REPOSITORY,
        "Benchmark code for reasoning agents.",
        relevance=0.8,
    )

    selected = select_deep_candidates([repo, paper], 1, source_intent=RESEARCH_BRIEF)

    assert selected == [paper]


def test_research_brief_does_not_fallback_to_repo_without_viable_paper() -> None:
    low_relevance_paper = _candidate(
        "Agentic Discovery for Test-Time Scaling",
        SourceType.PAPER,
        "A paper about test-time scaling.",
        relevance=0.47,
        status="needs_review",
    )
    repo = _candidate(
        "go-agent-memory",
        SourceType.REPOSITORY,
        "Agent memory implementation with persistent recall.",
        relevance=0.9,
    )

    selected = select_deep_candidates(
        [low_relevance_paper, repo],
        1,
        source_intent=RESEARCH_BRIEF,
    )

    assert selected == []


def test_implementation_scan_keeps_relevance_first_repo_selection() -> None:
    paper = _candidate(
        "Agent Memory Benchmark Paper",
        SourceType.PAPER,
        "A benchmark paper.",
        relevance=0.7,
    )
    repo = _candidate(
        "agent-memory-benchmark",
        SourceType.REPOSITORY,
        "Benchmark implementation for agent memory.",
        relevance=0.9,
    )

    selected = select_deep_candidates([paper, repo], 1, source_intent=IMPLEMENTATION_SCAN)

    assert selected == [repo]


def test_research_brief_prefers_central_rag_paper_over_domain_application() -> None:
    topic = TopicConfig(
        id="rag-systems",
        queries=["RAG systems evaluation"],
        paper_queries=["retrieval augmented generation evaluation benchmark"],
        concept_groups={
            "agent_context": ["RAG", "retrieval augmented generation"],
            "memory_mechanism": ["retrieval pipeline", "grounded generation system"],
            "evaluation_signal": ["RAG benchmark", "RAG evaluation"],
        },
    )
    general = score_source_centrality(
        _candidate(
            "RAG Systems Evaluation Benchmark",
            SourceType.PAPER,
            "A general retrieval augmented generation evaluation benchmark for RAG systems.",
            relevance=0.72,
        ),
        topic,
    )
    legal = score_source_centrality(
        _candidate(
            "Fine-grained Claim-level RAG Benchmark for Law",
            SourceType.PAPER,
            "A legal RAG benchmark for law documents and legal retrieval tasks.",
            relevance=0.9,
        ),
        topic,
    )

    selected = select_deep_candidates([legal, general], 1, source_intent=RESEARCH_BRIEF)

    assert selected == [general]
    assert general.metadata["source_centrality"]["score"] > legal.metadata[
        "source_centrality"
    ]["score"]
    assert legal.metadata["source_centrality"]["negative_signals"]


def test_high_relevance_paper_beats_barely_viable_high_centrality_paper() -> None:
    high_relevance = _candidate(
        "Specific Agent Memory Benchmark",
        SourceType.PAPER,
        "A strongly matching paper about agent memory benchmark evaluation.",
        relevance=0.95,
        centrality=0.10,
    )
    barely_viable = _candidate(
        "Broad Memory Framework",
        SourceType.PAPER,
        "A broader framework with high centrality metadata.",
        relevance=0.61,
        centrality=1.0,
    )

    selected = select_deep_candidates(
        [barely_viable, high_relevance],
        1,
        source_intent=RESEARCH_BRIEF,
    )

    assert selected == [high_relevance]


def test_source_selection_report_order_matches_actual_selection_order() -> None:
    stronger = _candidate(
        "Grounded Agent Memory Benchmark",
        SourceType.PAPER,
        "A strongly matching paper about agent memory benchmark evaluation.",
        relevance=0.86,
        centrality=0.60,
    )
    weaker = _candidate(
        "General Memory Survey",
        SourceType.PAPER,
        "A barely viable but more central memory survey.",
        relevance=0.61,
        centrality=0.90,
    )

    selected = select_deep_candidates([weaker, stronger], 1, source_intent=RESEARCH_BRIEF)
    report = build_source_selection_report(
        [weaker, stronger],
        selected,
        eligible=ranked_deep_candidates([weaker, stronger]),
        source_intent=RESEARCH_BRIEF,
    )

    ranked_titles = [row["title"] for row in report["ranked_sources"]]
    selected_titles = [candidate.title for candidate in selected]
    assert ranked_titles[: len(selected_titles)] == selected_titles


def test_source_selection_report_marks_non_eligible_reportable_sources() -> None:
    paper = _candidate(
        "Grounded Agent Memory Benchmark",
        SourceType.PAPER,
        "A strongly matching paper about agent memory benchmark evaluation.",
        relevance=0.86,
        centrality=0.60,
    )
    repo = _candidate(
        "agent-memory-benchmark",
        SourceType.REPOSITORY,
        "Benchmark implementation for agent memory.",
        relevance=0.99,
        centrality=1.0,
    )

    selected = select_deep_candidates([repo, paper], 1, source_intent=RESEARCH_BRIEF)
    report = build_source_selection_report(
        [repo, paper],
        selected,
        eligible=ranked_deep_candidates([repo, paper]),
        source_intent=RESEARCH_BRIEF,
    )

    assert report["ranked_sources"][0]["title"] == paper.title
    repo_row = next(row for row in report["ranked_sources"] if row["title"] == repo.title)
    assert repo_row["deep_selection_eligible"] is False
    assert repo_row["selected_for_deep_reading"] is False


def test_deep_selection_dedupes_arxiv_semantic_and_doi_family() -> None:
    arxiv = _candidate(
        "Memory in the LLM Era",
        SourceType.PAPER,
        "A paper about agent memory benchmark evaluation.",
        relevance=0.9,
        url="https://arxiv.org/abs/2604.01707v1",
        canonical_id="2604.01707v1",
    )
    semantic = _candidate(
        "Memory in the LLM Era",
        SourceType.PAPER,
        "A paper about agent memory benchmark evaluation.",
        relevance=0.85,
        url="https://www.semanticscholar.org/paper/example",
        canonical_id="ArXiv:2604.01707",
    )
    doi = _candidate(
        "Memory in the LLM Era",
        SourceType.PAPER,
        "A paper about agent memory benchmark evaluation.",
        relevance=0.84,
        url="https://doi.org/10.48550/arXiv.2604.01707",
        canonical_id="DOI:10.48550/arXiv.2604.01707",
    )

    selected = select_deep_candidates(
        [semantic, doi, arxiv],
        3,
        source_intent=RESEARCH_BRIEF,
    )
    annotated = annotate_deep_selection_dedupe(
        ranked_deep_candidates([semantic, doi, arxiv]),
    )

    assert selected == [arxiv]
    assert deep_selection_family_key(arxiv) == "arxiv:2604.01707"
    dedupe_by_url = {
        source.url: source.metadata["deep_selection_dedupe"] for source in annotated
    }
    assert dedupe_by_url[arxiv.url]["status"] == "primary"
    assert dedupe_by_url[semantic.url]["status"] == "duplicate"
    assert dedupe_by_url[semantic.url]["deduped_as_url"] == arxiv.url
    assert dedupe_by_url[doi.url]["status"] == "duplicate"


def test_title_bridge_cannot_collapse_two_distinct_preprints() -> None:
    mirror = _candidate(
        "Memory in the LLM Era", SourceType.PAPER, "An agent memory benchmark.",
        relevance=0.9, url="https://doi.org/10.1234/example",
    )
    first = replace(mirror, url="https://arxiv.org/abs/2604.01707v1")
    other = replace(mirror, url="https://arxiv.org/abs/2604.01708v1")
    pdf = replace(other, url="https://arxiv.org/pdf/2604.01708v1.pdf")
    catalog = replace(mirror, url="https://example.org/paper/abc", canonical_id="CorpusId:abc")
    copy = replace(catalog, url="https://example.org/pdf/abc")
    sources = [mirror, first, catalog, other, pdf, copy]
    assert select_deep_candidates([*sources, mirror], 4) == [mirror, other]
    annotated = annotate_deep_selection_dedupe(sources)
    assert annotated[1].metadata["deep_selection_dedupe"]["deduped_as_url"] == mirror.url
    assert annotated[4].metadata["deep_selection_dedupe"]["deduped_as_url"] == other.url
    assert annotated[5].metadata["deep_selection_dedupe"]["deduped_as_url"] == mirror.url


def test_research_brief_penalizes_language_specific_rag_benchmark() -> None:
    topic = TopicConfig(
        id="rag-systems",
        queries=["RAG systems evaluation"],
        paper_queries=["retrieval augmented generation evaluation benchmark"],
        concept_groups={
            "agent_context": ["RAG", "retrieval augmented generation"],
            "memory_mechanism": ["retrieval pipeline", "grounded generation system"],
            "evaluation_signal": ["RAG benchmark", "RAG evaluation"],
        },
    )
    general = score_source_centrality(
        _candidate(
            "RAGChecker: A Fine-grained Framework for Diagnosing RAG",
            SourceType.PAPER,
            "A general framework with metrics for retrieval augmented generation evaluation.",
            relevance=0.8,
        ),
        topic,
    )
    russian_news = score_source_centrality(
        _candidate(
            "DRAGON: Dynamic RAG Benchmark On News",
            SourceType.PAPER,
            "A RAG benchmark focused on Russian news corpora and Russian language.",
            relevance=1.0,
        ),
        topic,
    )

    selected = select_deep_candidates(
        [russian_news, general],
        1,
        source_intent=RESEARCH_BRIEF,
    )

    assert selected == [general]
    assert russian_news.metadata["source_centrality"]["negative_signals"]


def test_domain_specific_rag_is_not_penalized_for_legal_topic() -> None:
    topic = TopicConfig(
        id="legal-rag",
        queries=["legal RAG systems"],
        paper_queries=["legal retrieval augmented generation benchmark"],
        concept_groups={
            "agent_context": ["legal RAG", "retrieval augmented generation"],
            "memory_mechanism": ["legal retrieval"],
            "evaluation_signal": ["benchmark"],
        },
    )

    legal = score_source_centrality(
        _candidate(
            "Fine-grained Claim-level RAG Benchmark for Law",
            SourceType.PAPER,
            "A legal RAG benchmark for law documents and legal retrieval tasks.",
            relevance=0.9,
        ),
        topic,
    )

    assert legal.metadata["source_centrality"]["score"] > 0.3
    assert legal.metadata["source_centrality"]["negative_signals"] == []


def test_domain_synonyms_do_not_penalize_requested_domain_topics() -> None:
    cases = [
        (
            "financial-rag",
            "financial RAG systems",
            "Finance RAG Benchmark",
            "A finance retrieval augmented generation benchmark for financial reports.",
        ),
        (
            "healthcare-rag",
            "healthcare RAG systems",
            "Medical RAG Benchmark",
            "A medical retrieval augmented generation benchmark for clinical records.",
        ),
        (
            "commerce-rag",
            "commerce RAG systems",
            "E-commerce RAG Benchmark",
            "A retail retrieval augmented generation benchmark for e-commerce catalogs.",
        ),
    ]
    for topic_id, query, title, summary in cases:
        topic = TopicConfig(
            id=topic_id,
            queries=[query],
            paper_queries=[f"{query} benchmark"],
            concept_groups={
                "agent_context": ["RAG", "retrieval augmented generation"],
                "memory_mechanism": ["retrieval"],
                "evaluation_signal": ["benchmark"],
            },
        )

        scored = score_source_centrality(
            _candidate(title, SourceType.PAPER, summary, relevance=0.9),
            topic,
        )

        assert scored.metadata["source_centrality"]["negative_signals"] == []


def test_negative_concept_aliases_do_not_exempt_domain_penalty() -> None:
    topic = TopicConfig(
        id="rag-systems",
        queries=["RAG systems evaluation"],
        paper_queries=["retrieval augmented generation benchmark"],
        concept_groups={
            "agent_context": ["RAG", "retrieval augmented generation"],
            "evaluation_signal": ["benchmark"],
            "negative_application_noise": ["finance"],
        },
    )

    scored = score_source_centrality(
        _candidate(
            "Finance RAG Benchmark",
            SourceType.PAPER,
            "A finance retrieval augmented generation benchmark for financial reports.",
            relevance=0.9,
        ),
        topic,
    )

    assert scored.metadata["source_centrality"]["negative_signals"]


def test_source_centrality_metadata_is_attached() -> None:
    topic = TopicConfig(
        id="agent-memory",
        queries=["agent memory"],
        paper_queries=["agent memory benchmark"],
        concept_groups={
            "agent_context": ["agent memory"],
            "memory_mechanism": ["long-term memory"],
            "evaluation_signal": ["benchmark"],
        },
    )

    scored = score_source_centrality(
        _candidate(
            "Agent Memory Benchmark",
            SourceType.PAPER,
            "A benchmark paper about long-term memory for agents.",
            relevance=0.8,
        ),
        topic,
    )

    centrality = scored.metadata["source_centrality"]
    assert centrality["score"] > 0
    assert centrality["positive_signals"]
    assert "reason" in centrality


def test_source_centrality_normalizes_source_name_for_canonical_signal() -> None:
    topic = TopicConfig(
        id="agent-memory",
        queries=["agent memory"],
        paper_queries=[],
    )
    source = _candidate(
        "Agent Memory Paper",
        SourceType.PAPER,
        "A paper about agent memory.",
        relevance=0.8,
    )
    source = replace(source, source_name="ArXiv", url="https://example.com/paper")

    scored = score_source_centrality(source, topic)

    assert "canonical_paper_source=arxiv" in scored.metadata["source_centrality"][
        "positive_signals"
    ]


def _candidate(
    title: str,
    source_type: SourceType,
    summary: str,
    *,
    relevance: float,
    status: str = "relevant",
    centrality: float | None = None,
    url: str | None = None,
    canonical_id: str | None = None,
) -> SourceCandidate:
    candidate = classify_source_role(
        SourceCandidate(
            title=title,
            url=url or f"https://example.com/{title.lower().replace(' ', '-')}",
            canonical_id=canonical_id,
            source_type=source_type,
            source_name="arxiv" if source_type == SourceType.PAPER else "github",
            summary=summary,
        )
    )
    metadata = {
        **candidate.metadata,
        "relevance": {"status": status, "score": relevance},
    }
    if centrality is not None:
        metadata["source_centrality"] = {
            "score": centrality,
            "positive_signals": ["fixture"],
            "negative_signals": [],
            "reason": "fixture centrality",
        }
    return replace(
        candidate,
        metadata=metadata,
    )
