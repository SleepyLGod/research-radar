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
        let commonBasis = graph.synthesis.allSatisfy { $0.basis == basis } ? basis : nil
        ScrollView {
            VStack(alignment: .leading, spacing: focused ? 16 : 24) {
                header(commonBasis)
                if focused {
                    studyAnswers(showBasis: commonBasis == nil)
                } else if !graph.synthesis.isEmpty {
                    heading("graph.findings")
                    ForEach(Array(graph.synthesis.enumerated()), id: \.offset) { index, item in
                        entry(index, text: item.text, detail: item.detail, basis: commonBasis == nil ? item.basis : nil,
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

    private func header(_ basis: KnowledgeBasisV1?) -> some View {
        let hasGaps = graph.papers.contains { $0.limitations?.isEmpty == false }
        let metadata = [
            basis.map { localization.text("graph.basis.\($0.rawValue)") },
            localization.text("graph.unverified"),
            summary.map { TopicKnowledgePresentation.localDate($0.createdAt) },
            localization.text(hasGaps ? "study.materials_with_gaps" : "study.materials")
        ]
        return VStack(alignment: .leading, spacing: 10) {
            ReadingTypography.text(graph.researchQuestion, size: isStudy ? 15 : 21, role: isStudy ? .body : .title)
                .foregroundStyle(isStudy ? Color.secondary : Color.primary)
                .lineSpacing(4).textSelection(.enabled)
            DisclosureGroup(isExpanded: expansion("materials")) {
                VStack(alignment: .leading, spacing: 8) {
                    if let summary { Text(summary.model).foregroundStyle(.secondary) }
                    Text(localization.text("graph.synthesis_scope"))
                    ForEach(graph.papers) { paper in
                        StudyMaterialLabel(title: paper.title, version: paper.version,
                            limitations: paper.limitations, localization: localization)
                    }
                }.frame(maxWidth: .infinity, alignment: .leading).padding(.vertical, 6)
            } label: {
                Text(metadata.compactMap { $0 }.joined(separator: " · "))
                    .font(.radar(12)).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }.font(.radar(13))
        }
    }

    @ViewBuilder private func studyAnswers(showBasis: Bool) -> some View {
        // Reorder only for reading. Expansion and evidence keep the original statement index.
        let items = Array(graph.synthesis.enumerated())
        let tests = items.filter { $0.element.role == .test }
        let answers = items.filter { $0.element.role == .answer }
        let limits = items.filter { $0.element.role == .limit }
        let rest = items.filter { ![.answer, .limit, .test].contains($0.element.role) }
        ForEach(answers + limits + rest, id: \.offset) { index, item in
            if item.role != .answer && item.role != .limit { Divider() }
            studyStatement(item, index: index, showBasis: showBasis)
        }
        if !tests.isEmpty {
            Divider()
            DisclosureGroup(isExpanded: expansion("tests")) {
                VStack(alignment: .leading, spacing: 18) {
                    ForEach(tests, id: \.offset) { index, item in
                        studyStatement(item, index: index, showBasis: showBasis)
                    }
                }.padding(.vertical, 10)
            } label: {
                Text(localization.text("study.role.test")).font(.radar(16, bold: true))
            }
        }
    }

    private var questions: some View {
        ForEach(Array(graph.openQuestions.enumerated()), id: \.offset) { index, item in
            entry(index, text: item.text, detail: item.detail, basis: nil, ids: item.refIDs, section: "question")
        }
    }

    private func studyStatement(_ item: KnowledgeStatementV1, index: Int, showBasis: Bool) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 10) {
                if let role = item.role, role != .answer && role != .test {
                    Text(localization.text("study.role.\(role.rawValue)")).font(.radar(13, bold: true)).foregroundStyle(.tint)
                }
                if showBasis {
                    Text(localization.text("graph.basis.\(item.basis.rawValue)")).font(.radar(12)).foregroundStyle(.secondary)
                }
            }
            ReadingTypography.text(item.text, size: item.role == .answer ? 21 : 16, role: .title)
                .lineSpacing(5).textSelection(.enabled).accessibilityAddTraits(.isHeader)
            if let detail = item.detail {
                if item.role == .finding {
                    analysis(detail, key: "statement:\(index)", label: "study.analysis")
                } else {
                    ReadingTypography.text(detail, size: 15).lineSpacing(6).textSelection(.enabled)
                }
            }
            sources(item.refIDs, key: "statement:\(index)")
        }
    }

    private func heading(_ key: String) -> some View {
        HStack(spacing: 16) {
            Text(localization.text(key)).font(.radar(16, bold: true)).fixedSize()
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
                    analysis(detail, key: key, label: section == "statement" ? "graph.analysis" : "graph.proposed_test")
                }
                sources(ids, key: key)
            }
        }
    }

    private func analysis(_ detail: String, key: String, label: String) -> some View {
        DisclosureGroup(isExpanded: expansion(key)) {
            ReadingTypography.text(detail, size: 15).lineSpacing(5).textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading).padding(.vertical, 6)
        } label: {
            Text(localization.text(label)).font(.radar(13)).foregroundStyle(.tint)
        }
        .fixedSize(horizontal: false, vertical: true)
    }

    private func sources(_ ids: [String], key: String) -> some View {
        let references = graph.referencesByPaper(for: ids)
        return ForEach(graph.papers) { paper in
            if let refs = references[paper.id] {
                let expanded = expansion("\(key):\(paper.id)")
                KnowledgeReferencesView(references: refs, localization: localization,
                    label: !expanded.wrappedValue ? paper.graphTitle : paper.title,
                    detail: sourceDetail(paper, refs), expansion: expanded,
                    availableReferences: availableReferences, openEvidence: openEvidence)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    private func sourceDetail(_ paper: KnowledgePaperV1, _ refs: [KnowledgeReferenceV1]) -> String {
        let pages = Set(refs.flatMap(\.evidence).compactMap(\.location.evidencePage))
        let labels = pages.sorted().map { String(format: localization.text("paper.page"), $0) }
        return ([paper.version].compactMap { $0 } + labels).joined(separator: " · ")
    }
}
