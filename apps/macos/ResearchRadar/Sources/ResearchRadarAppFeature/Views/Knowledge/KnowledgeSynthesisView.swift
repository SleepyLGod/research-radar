import ResearchRadarCore
import SwiftUI

struct KnowledgeReadingPosition {
    var offset: CGFloat = 0
    var expanded: Set<String> = []

    subscript(_ key: String) -> Bool {
        get { expanded.contains(key) }
        set { if newValue { expanded.insert(key) } else { expanded.remove(key) } }
    }
}

struct KnowledgeReadingScroll<Content: View>: View {
    @Binding var position: KnowledgeReadingPosition
    let remember: (KnowledgeReadingPosition) -> Void
    @ViewBuilder let content: () -> Content
    @State private var scroll = ScrollPosition()
    @State private var currentOffset: CGFloat = 0

    var body: some View {
        ScrollView { content() }
            .scrollPosition($scroll)
            .onScrollGeometryChange(for: Bool.self) { geometry in
                geometry.contentSize.height > 0 && geometry.containerSize.height > 0
            } action: { _, ready in
                if ready, position.offset > 0 { scroll.scrollTo(y: position.offset) }
            }
            .onScrollGeometryChange(for: CGFloat.self) { $0.contentOffset.y } action: { _, y in currentOffset = y }
            .onDisappear { remember(.init(offset: currentOffset, expanded: position.expanded)) }
    }
}

struct KnowledgeDisclosureButton: View {
    let title: String
    @Binding var expanded: Bool

    var body: some View {
        Button { expanded.toggle() } label: {
            Label(title, systemImage: expanded ? "chevron.down" : "chevron.right")
        }.buttonStyle(.borderless).accessibilityAddTraits(expanded ? .isSelected : [])
    }
}

/// Read the snapshot independently of graph filters and relation endpoints.
struct KnowledgeSynthesisView: View {
    let graph: KnowledgeGraphV1
    let works: KnowledgeWorks
    let summary: KnowledgeSummaryV1?
    let isStudy: Bool
    let localization: LocalizationStore
    let canOpenEvidence: (KnowledgeReferenceV1) -> Bool
    let openEvidence: ((KnowledgeReferenceV1) -> Void)?
    @State var position: KnowledgeReadingPosition
    let remember: (KnowledgeReadingPosition) -> Void

    var body: some View {
        let focused = isStudy && graph.synthesis.contains { $0.role != nil }
        let basis = graph.synthesis.first?.basis
        let commonBasis = graph.synthesis.allSatisfy { $0.basis == basis } ? basis : nil
        KnowledgeReadingScroll(position: $position, remember: remember) {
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
                    Divider()
                    DisclosureGroup(isExpanded: $position["questions"]) {
                        VStack(alignment: .leading, spacing: 24) { questions }.padding(.top, 12)
                    } label: {
                        Text("\(localization.text("graph.open_questions")) · \(graph.openQuestions.count)")
                            .font(.radar(16, bold: true))
                    }
                }
            }
            .frame(maxWidth: 720, alignment: .leading).padding(28).frame(maxWidth: .infinity)
        }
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
            DisclosureGroup(isExpanded: $position["materials"]) {
                VStack(alignment: .leading, spacing: 8) {
                    if let summary { Text(summary.model).foregroundStyle(.secondary) }
                    Text(localization.text("graph.synthesis_scope"))
                    ForEach(works.representatives(graph.papers)) { paper in
                        let versions = works.versions(of: paper.id, in: graph)
                        StudyMaterialLabel(title: graph.paperLabel(paper, includeVersion: true),
                            limitations: paper.limitations, localization: localization)
                        ForEach(versions.filter { $0.id != paper.id }) { other in
                            StudyMaterialLabel(title: graph.paperLabel(other, includeVersion: true),
                                limitations: other.limitations, localization: localization)
                                .padding(.leading, 18)
                        }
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
            DisclosureGroup(isExpanded: $position["tests"]) {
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
            if let detail = item.detail, item.role != .finding {
                ReadingTypography.text(detail, size: 15).lineSpacing(6).textSelection(.enabled)
            }
            supportingMaterial(item.refIDs, key: "statement:\(index)", detail: item.role == .finding ? item.detail : nil,
                               label: "study.analysis")
        }
    }

    private func heading(_ key: String) -> some View {
        HStack(spacing: 16) {
            Text(localization.text(key)).font(.radar(16, bold: true)).fixedSize()
            Rectangle().fill(.separator).frame(height: 1)
        }.padding(.top, 6)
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
                supportingMaterial(ids, key: key, detail: detail,
                                   label: section == "statement" ? "graph.analysis" : "graph.proposed_test")
            }
        }
    }

    @ViewBuilder private func supportingMaterial(_ ids: [String], key: String, detail: String?, label: String) -> some View {
        let sources = graph.referencesByPaper(for: ids)
        let evidenceKey = "sources:\(key)"
        HStack(spacing: 20) {
            if detail != nil {
                KnowledgeDisclosureButton(title: localization.text(label), expanded: $position[key])
            }
            if !sources.isEmpty {
                let count = localization.workCount(Set(sources.keys.map(works.key)).count, versions: sources.count)
                KnowledgeDisclosureButton(title: "\(localization.text("paper.evidence")) · \(count)",
                                          expanded: $position[evidenceKey])
            }
        }.font(.radar(13))
        if let detail, position[key] {
            ReadingTypography.text(detail, size: 15).lineSpacing(5).textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        if position[evidenceKey] {
            ForEach(graph.papers) { paper in
                if let refs = sources[paper.id] {
                    let paperKey = "\(evidenceKey):\(paper.id)"
                    let title = Text(graph.paperLabel(paper, includeVersion: true))
                        .font(.radar(14, bold: true)).fixedSize(horizontal: false, vertical: true)
                    VStack(alignment: .leading, spacing: 6) {
                        if sources.count == 1 {
                            title.textSelection(.enabled)
                            paperReferences(refs, key: paperKey)
                        } else {
                            let count = String(format: localization.text("graph.fact_count"), refs.count)
                            DisclosureGroup(isExpanded: $position[paperKey]) {
                                paperReferences(refs, key: paperKey).padding(.top, 8)
                            } label: {
                                HStack(alignment: .firstTextBaseline) {
                                    title
                                    Spacer()
                                    Text(count).font(.radar(12)).foregroundStyle(.secondary).fixedSize()
                                }
                                .contentShape(Rectangle())
                                .onTapGesture { position[paperKey].toggle() }
                                .contextMenu {
                                    Button(localization.text("action.copy")) {
                                        NSPasteboard.general.clearContents()
                                        NSPasteboard.general.setString(paper.title, forType: .string)
                                    }
                                }
                            }
                        }
                    }.padding(.vertical, 4)
                }
            }
        }
    }

    private func paperReferences(_ refs: [KnowledgeReferenceV1], key: String) -> some View {
        KnowledgeReferencesView(references: refs, localization: localization,
            position: $position, key: key, canOpenEvidence: canOpenEvidence, openEvidence: openEvidence)
    }
}
