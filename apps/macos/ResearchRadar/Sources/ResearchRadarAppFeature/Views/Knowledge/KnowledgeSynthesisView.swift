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
    let localization: LocalizationStore
    let availableReferences: Set<String>
    let openEvidence: ((KnowledgeReferenceV1) -> Void)?
    @State var position: SynthesisPosition
    let remember: (SynthesisPosition) -> Void
    @State private var scroll = ScrollPosition()
    @State private var currentOffset: CGFloat = 0

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                VStack(alignment: .leading, spacing: 8) {
                    Text(localization.text("graph.research_question")).font(.radar(13)).foregroundStyle(.secondary)
                    ReadingTypography.text(graph.researchQuestion, size: 21, title: true)
                        .lineSpacing(5).textSelection(.enabled)
                    if let summary {
                        Text("\(summary.paperCount) \(localization.text("knowledge.papers")) · \(summary.createdAt.prefix(10)) · \(summary.model)")
                            .font(.radar(12)).foregroundStyle(.secondary)
                    }
                    Text(localization.text("graph.synthesis_scope"))
                        .font(.radar(13)).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
                if !graph.synthesis.isEmpty {
                    let basis = graph.synthesis.first?.basis
                    let sameBasis = graph.synthesis.allSatisfy { $0.basis == basis }
                    heading("graph.findings", basis: sameBasis ? basis : nil)
                    ForEach(Array(graph.synthesis.enumerated()), id: \.offset) { index, item in
                        entry(index, text: item.text, detail: item.detail, basis: sameBasis ? nil : item.basis,
                            ids: item.refIDs, section: "statement")
                    }
                }
                if !graph.openQuestions.isEmpty {
                    heading("graph.open_questions")
                    ForEach(Array(graph.openQuestions.enumerated()), id: \.offset) { index, item in
                        entry(index, text: item.text, detail: item.detail, basis: nil, ids: item.refIDs, section: "question")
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
        let references = graph.referencesByPaper(for: ids)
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
                ForEach(graph.papers) { paper in
                    if let refs = references[paper.id] {
                        KnowledgeReferencesView(references: refs, localization: localization,
                            label: paper.title, detail: sourceDetail(paper, refs),
                            expansion: expansion("\(key):\(paper.id)"),
                            availableReferences: availableReferences, openEvidence: openEvidence)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
        }
    }

    private func sourceDetail(_ paper: KnowledgePaperV1, _ refs: [KnowledgeReferenceV1]) -> String {
        let pages = Set(refs.flatMap(\.evidence).compactMap(\.pageNumber))
        let labels = pages.sorted().map { String(format: localization.text("paper.page"), $0) }
        return ([paper.version].compactMap { $0 } + labels).joined(separator: " · ")
    }
}
