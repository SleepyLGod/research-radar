from dataclasses import replace

from research_radar.config import TopicConfig
from research_radar.discovery.relevance import score_source
from research_radar.discovery.source_centrality import score_source_centrality
from research_radar.discovery.source_selection import IMPLEMENTATION_SCAN, paper_on_topic
from research_radar.models import SourceCandidate, SourceType
from research_radar.pipeline.public_sources import select_public_report_sources

RAG = TopicConfig("rag", ["RAG evaluation"])


def test_public_sources_keep_central_rag_paper_and_omit_domain_noise() -> None:
    central = _candidate(
        "RAGChecker",
        SourceType.PAPER,
        role="benchmark_paper",
        centrality=0.72,
    )
    legal = _candidate(
        "Fine-grained Claim-level RAG Benchmark for Law",
        SourceType.PAPER,
        role="benchmark_paper",
        centrality=0.42,
        negative_signals=["domain_specific=law, legal"],
    )
    russian_news = _candidate(
        "DRAGON: Dynamic RAG Benchmark On News",
        SourceType.PAPER,
        role="benchmark_paper",
        centrality=0.42,
        negative_signals=["domain_specific=news, russian"],
    )
    food = _candidate(
        "Healthy Eating RAG",
        SourceType.PAPER,
        role="survey_or_list",
        centrality=0.32,
        negative_signals=["domain_specific=eating, food, nutrition"],
    )

    selected = select_public_report_sources(
        [legal, food, russian_news, central],
        [central],
        topic=RAG,
    )

    assert selected == [central]


def test_public_sources_keep_central_rag_paper_without_deep_selection() -> None:
    central = _candidate(
        "RAGChecker",
        SourceType.PAPER,
        role="benchmark_paper",
        centrality=0.72,
    )
    legal = _candidate(
        "Fine-grained Claim-level RAG Benchmark for Law",
        SourceType.PAPER,
        role="benchmark_paper",
        centrality=0.42,
        negative_signals=["domain_specific=law, legal"],
    )

    selected = select_public_report_sources(
        [legal, central],
        [],
        topic=RAG,
    )

    assert selected == [central]


def test_public_sources_pin_selected_deep_source_even_if_low_centrality() -> None:
    selected_source = _candidate(
        "Selected Domain Paper",
        SourceType.PAPER,
        role="benchmark_paper",
        centrality=0.30,
        negative_signals=["domain_specific=law"],
    )

    selected = select_public_report_sources(
        [selected_source],
        [selected_source],
        topic=RAG,
    )

    assert selected == [selected_source]


def test_public_sources_omit_duplicate_paper_family_from_reader_facing_list() -> None:
    topic = TopicConfig("semantic", ["LLM semantic query processing"])
    paper = _candidate("Sema: LLM-based Semantic Query Processing", SourceType.PAPER,
                       role="primary_paper")
    primary = replace(paper, url="https://arxiv.org/abs/2603.11622")
    version = replace(primary, title="Sema: Semantic Query Processing", url=primary.url + "v1")
    sources = [primary, version]
    assert select_public_report_sources(sources, [], topic=topic) == [primary]
    assert select_public_report_sources(sources, [version], topic=topic) == [version]
    other = replace(primary, url="https://arxiv.org/abs/2603.11623")
    assert select_public_report_sources([*sources, other], [primary], topic=topic) == [
        primary, other,
    ]


def test_other_papers_need_more_than_scattered_words_in_an_abstract() -> None:
    topic = TopicConfig("semantic", ["LLM semantic query processing", "semantic operators"])
    paper = _candidate("Machine-readable operator manuals", SourceType.PAPER, role="primary_paper")
    noise = score_source(replace(paper, summary="LLM assistance for processing a query"), topic)
    relevant = score_source(replace(paper, title="Sema", url="https://example.org/another",
                                    summary="LLM semantic query processing"), topic)
    assert noise.metadata["relevance"]["status"] == "relevant"
    assert select_public_report_sources([noise, relevant], [], topic=topic) == [relevant]


def test_complete_topic_name_must_be_supported_by_both_query_and_paper() -> None:
    topic = TopicConfig("graphs", ["efficient dynamic graph indexing"],
                        display_name="Dynamic Graph Indexing")
    paper = _candidate("Updating large networks", SourceType.PAPER, role="primary_paper")
    paper = replace(paper, summary="We study dynamic-graph indexing under updates.")
    scored = score_source(paper, topic)
    assert scored.metadata["relevance"]["status"] == "relevant"
    assert not scored.metadata["relevance"]["matched_phrases"]
    assert scored == score_source(paper, replace(topic, display_name=""))
    assert paper_on_topic(scored, topic)
    assert not paper_on_topic(scored, replace(topic, display_name=""))
    assert not paper_on_topic(scored, replace(topic, display_name="Under updates"))
    assert not paper_on_topic(scored, replace(topic, display_name="Indexing"))
    for text in ("Dynamic indexing for graph updates", "Dynamic graph indexings"):
        assert not paper_on_topic(score_source(replace(paper, summary=text), topic), topic)
    narrow = replace(scored, metadata={
        **scored.metadata, "source_centrality": {"negative_signals": ["domain_specific"]},
    })
    assert not paper_on_topic(narrow, topic)


def test_incidental_domain_in_summary_does_not_veto_a_relevant_title() -> None:
    topic = TopicConfig("memory", ["agent memory"])
    paper = SourceCandidate(
        "Agent Memory: A General-Purpose Method", "https://arxiv.org/abs/2601.12345",
        SourceType.PAPER, "arxiv",
        summary="Agent memory across tasks, including social interactions.",
    )
    focused = replace(paper, title="Agent Memory for Social Interactions")
    assert paper_on_topic(score_source_centrality(score_source(paper, topic), topic), topic)
    assert not paper_on_topic(score_source_centrality(score_source(focused, topic), topic), topic)


def test_public_sources_cap_repos_and_web_context() -> None:
    repos = [
        _candidate(f"Repo {index}", SourceType.REPOSITORY, role="implementation_repo")
        for index in range(5)
    ]
    web_sources = [
        _candidate(f"Blog {index}", SourceType.WEB, role="blog_or_web")
        for index in range(8)
    ]

    selected = select_public_report_sources(
        [*repos, *web_sources],
        [],
        topic=RAG,
    )

    selected_repos = [source for source in selected if source.source_type == SourceType.REPOSITORY]
    selected_web = [source for source in selected if source.source_type == SourceType.WEB]
    assert len(selected_repos) == 3
    assert len(selected_web) == 5


def test_public_sources_preserve_non_research_brief_behavior() -> None:
    sources = [
        _candidate("Legal RAG", SourceType.PAPER, role="benchmark_paper", centrality=0.2),
        _candidate("Repo", SourceType.REPOSITORY, role="implementation_repo"),
    ]

    selected = select_public_report_sources(
        sources,
        [],
        topic=TopicConfig("legal", ["legal RAG"], source_intent=IMPLEMENTATION_SCAN),
    )

    assert selected == sources


def _candidate(
    title: str,
    source_type: SourceType,
    *,
    role: str,
    centrality: float = 0.0,
    negative_signals: list[str] | None = None,
) -> SourceCandidate:
    candidate = SourceCandidate(
        title=title,
        url=f"https://example.com/{title.lower().replace(' ', '-')}",
        source_type=source_type,
        source_name="arxiv" if source_type == SourceType.PAPER else "web",
        summary=title,
        score=1.0,
        metadata={
            "relevance": {"status": "relevant", "score": 1.0},
            "source_role": {"role": role},
        },
    )
    return replace(
        candidate,
        metadata={
            **candidate.metadata,
            "source_centrality": {
                "score": centrality,
                "positive_signals": [],
                "negative_signals": negative_signals or [],
                "reason": "fixture centrality",
            },
        },
    )
