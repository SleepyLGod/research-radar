import ResearchRadarCore
import SwiftUI

struct SynthesisPosition {
    var offset: CGFloat = 0
    var expanded: Set<String> = []
}

/// Read the snapshot independently of graph filters and relation endpoints.
struct KnowledgeSynthesisView: View {
    let graph: KnowledgeGraphV1
    let summary: KnowledgeSummaryV1?
    let isStudy: Bool
    let localization: LocalizationStore
    let availableReferences: Set<String>
    let openEvidence: ((KnowledgeReferenceV1) -> Void)?
    @State var position: SynthesisPosition
    let remember: (SynthesisPosition) -> Void
    @State private var scroll = ScrollPosition()
    @State private var currentOffset: CGFloat = 0

    var body: some View {
        let focused = isStudy && graph.synthesis.contains { $0.role != nil }
        let basis = graph.synthesis.first?.basis
        let sameBasis = graph.synthesis.allSatisfy { $0.basis == basis }
        ScrollView {
            VStack(alignment: .leading, spacing: focused ? 16 : 24) {
                VStack(alignment: .leading, spacing: 8) {
                    if !focused {
                        Text(localization.text("graph.research_question")).font(.radar(13)).foregroundStyle(.secondary)
                        ReadingTypography.text(graph.researchQuestion, size: 21, role: .title)
                            .lineSpacing(5).textSelection(.enabled)
                    }
                    HStack(spacing: 12) {
                        if focused, sameBasis, let basis {
                            Text(localization.text("graph.basis.\(basis.rawValue)")).foregroundStyle(.tint)
                        }
                        if let summary {
                            Text("\(TopicKnowledgePresentation.localDate(summary.createdAt)) · \(summary.model)")
                                .foregroundStyle(.secondary)
                        }
                    }
                    .font(.radar(12))
                    Text(localization.text("graph.synthesis_scope"))
                        .font(.radar(13)).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                    let hasGaps = graph.papers.contains { $0.limitations?.isEmpty == false }
                    let materials = focused && hasGaps ? "study.materials_with_gaps" : "study.materials"
                    DisclosureGroup(localization.text(materials), isExpanded: expansion("materials")) {
                        ForEach(graph.papers) { paper in
                            StudyMaterialLabel(title: paper.title, version: paper.version,
                                               limitations: paper.limitations, localization: localization)
                                .frame(maxWidth: .infinity, alignment: .leading).padding(.vertical, 4)
                        }
                    }.font(.radar(13))
                }
                if focused {
                    ReadingTypography.text(graph.researchQuestion, size: 15)
                        .foregroundStyle(.secondary).lineSpacing(4).textSelection(.enabled)
                    ForEach(Array(graph.synthesis.enumerated()), id: \.offset) { index, item in
                        if index > 0 { Divider() }
                        studyStatement(item, index: index, showBasis: !sameBasis)
                    }
                } else if !graph.synthesis.isEmpty {
                    heading("graph.findings", basis: sameBasis ? basis : nil)
                    ForEach(Array(graph.synthesis.enumerated()), id: \.offset) { index, item in
                        entry(index, text: item.text, detail: item.detail, basis: sameBasis ? nil : item.basis,
                            ids: item.refIDs, section: "statement")
                    }
                }
                if !graph.openQuestions.isEmpty {
                    if focused {
                        Divider()
                        DisclosureGroup(isExpanded: expansion("questions")) {
                            VStack(alignment: .leading, spacing: 24) { questions }.padding(.top, 12)
                        } label: {
                            Text("\(localization.text("graph.open_questions")) · \(graph.openQuestions.count)")
                                .font(.radar(16, bold: true))
                        }
                    } else {
                        heading("graph.open_questions")
                        questions
                    }
                }
            }
            .frame(maxWidth: 720, alignment: .leading).padding(28).frame(maxWidth: .infinity)
        }
        .scrollPosition($scroll)
        .onScrollGeometryChange(for: Bool.self) { geometry in
            geometry.contentSize.height > 0 && geometry.containerSize.height > 0
        } action: { _, ready in
            if ready, position.offset > 0 { scroll.scrollTo(y: position.offset) }
        }
        .onScrollGeometryChange(for: CGFloat.self) { $0.contentOffset.y } action: { _, y in currentOffset = y }
        .onDisappear { remember(.init(offset: currentOffset, expanded: position.expanded)) }
    }

    private var questions: some View {
        ForEach(Array(graph.openQuestions.enumerated()), id: \.offset) { index, item in
            entry(index, text: item.text, detail: item.detail, basis: nil, ids: item.refIDs, section: "question")
        }
    }

    private func studyStatement(_ item: KnowledgeStatementV1, index: Int, showBasis: Bool) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 10) {
                if let role = item.role {
                    Text(localization.text("study.role.\(role.rawValue)")).font(.radar(13, bold: true)).foregroundStyle(.tint)
                }
                if showBasis {
                    Text(localization.text("graph.basis.\(item.basis.rawValue)")).font(.radar(12)).foregroundStyle(.secondary)
                }
            }
            ReadingTypography.text(item.text, size: item.role == .answer ? 23 : 18, role: .title)
                .lineSpacing(5).textSelection(.enabled).accessibilityAddTraits(.isHeader)
            if let detail = item.detail {
                ReadingTypography.text(detail, size: 16).lineSpacing(6).textSelection(.enabled)
            }
            sources(item.refIDs, key: "statement:\(index)", compact: true)
        }
    }

    private func heading(_ key: String, basis: KnowledgeBasisV1? = nil) -> some View {
        HStack(spacing: 16) {
            Text(localization.text(key)).font(.radar(16, bold: true)).fixedSize()
            if let basis {
                Text(localization.text("graph.basis.\(basis.rawValue)")).font(.radar(12)).foregroundStyle(.secondary)
            }
            Rectangle().fill(.separator).frame(height: 1)
        }.padding(.top, 6)
    }

    private func expansion(_ key: String) -> Binding<Bool> {
        Binding(
            get: { position.expanded.contains(key) },
            set: { if $0 { position.expanded.insert(key) } else { position.expanded.remove(key) } })
    }

    private func entry(_ index: Int, text: String, detail: String?, basis: KnowledgeBasisV1?,
                       ids: [String], section: String) -> some View {
        let key = "\(section):\(index)"
        return HStack(alignment: .firstTextBaseline, spacing: 16) {
            Text(String(format: "%02d", index + 1)).font(.radar(15, bold: true)).foregroundStyle(.tint)
            VStack(alignment: .leading, spacing: 10) {
                if let basis {
                    Text(localization.text("graph.basis.\(basis.rawValue)")).foregroundStyle(.secondary).font(.radar(12))
                }
                ReadingTypography.text(text, size: 16).lineSpacing(6).textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
                if let detail {
                    DisclosureGroup(isExpanded: expansion(key)) {
                        ReadingTypography.text(detail, size: 15).lineSpacing(5).textSelection(.enabled)
                            .frame(maxWidth: .infinity, alignment: .leading).padding(.vertical, 6)
                    } label: {
                        Text(localization.text(section == "statement" ? "graph.analysis" : "graph.proposed_test"))
                            .font(.radar(13)).foregroundStyle(.tint)
                    }
                    .fixedSize(horizontal: false, vertical: true)
                }
                sources(ids, key: key)
            }
        }
    }

    private func sources(_ ids: [String], key: String, compact: Bool = false) -> some View {
        let references = graph.referencesByPaper(for: ids)
        return ForEach(graph.papers) { paper in
            if let refs = references[paper.id] {
                let expanded = expansion("\(key):\(paper.id)")
                KnowledgeReferencesView(references: refs, localization: localization,
                    label: compact && !expanded.wrappedValue ? paper.graphTitle : paper.title,
                    detail: sourceDetail(paper, refs), expansion: expanded,
                    availableReferences: availableReferences, openEvidence: openEvidence)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    private func sourceDetail(_ paper: KnowledgePaperV1, _ refs: [KnowledgeReferenceV1]) -> String {
        let pages = Set(refs.flatMap(\.evidence).compactMap(\.pageNumber))
        let labels = pages.sorted().map { String(format: localization.text("paper.page"), $0) }
        return ([paper.version].compactMap { $0 } + labels).joined(separator: " · ")
    }
}
