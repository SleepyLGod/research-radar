import ResearchRadarCore
import SwiftUI

struct KnowledgePaperDetailView: View {
    let paper: KnowledgePaperV1
    let graph: KnowledgeGraphV1
    let localization: LocalizationStore
    let back: () -> Void
    let openHistory: (() -> Void)?

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Button(action: back) { Label(localization.text("action.back"), systemImage: "chevron.left") }
                Spacer()
                Button { openHistory?() } label: {
                    Label(localization.text("graph.history"), systemImage: "clock.arrow.circlepath")
                }.disabled(openHistory == nil)
                    .help(localization.text(openHistory == nil ? "graph.history_unavailable" : "graph.history"))
            }.controlSize(.small).padding(.horizontal, 20).padding(.vertical, 12)
            Divider()
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 22) {
                    VStack(alignment: .leading, spacing: 10) {
                        Text(paper.title).font(.radar(20, bold: true))
                            .fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
                        if let version = paper.version { Text(version).font(.radar(12)).foregroundStyle(.secondary) }
                        ForEach(Array(paper.keywords.enumerated()), id: \.offset) { _, keyword in
                            KnowledgeReferencesView(references: graph.references(for: keyword.refIDs),
                                localization: localization, label: keyword.label)
                        }
                    }
                    ForEach(graph.groups.filter { $0.members.contains { $0.paperKey == paper.id } }) { group in
                        if let member = group.members.first(where: { $0.paperKey == paper.id }) {
                            VStack(alignment: .leading, spacing: 10) {
                                Divider()
                                HStack {
                                    Text(group.label).font(.radar(15, bold: true))
                                    Spacer()
                                    Text(localization.text("graph.group_interpretation")).font(.radar(12)).foregroundStyle(.secondary)
                                }
                                Text(member.reason).font(.radar(14)).lineSpacing(4).textSelection(.enabled)
                                KnowledgeReferencesView(references: graph.references(for: member.refIDs), localization: localization)
                            }
                        }
                    }
                    ForEach(Array(paper.features.enumerated()), id: \.offset) { _, feature in
                        VStack(alignment: .leading, spacing: 10) {
                            Divider()
                            HStack(alignment: .firstTextBaseline) {
                                Text(feature.name).font(.radar(15, bold: true))
                                Spacer()
                                Text(localization.text("graph.basis.\(feature.basis.rawValue)"))
                                    .font(.radar(12)).foregroundStyle(.secondary)
                            }
                            Text(feature.value ?? feature.missingReason ?? "")
                                .font(.radar(14)).lineSpacing(4).textSelection(.enabled)
                            if !feature.refIDs.isEmpty {
                                KnowledgeReferencesView(references: graph.references(for: feature.refIDs), localization: localization)
                            }
                        }
                    }
                }.frame(maxWidth: 700, alignment: .leading).padding(20).frame(maxWidth: .infinity, alignment: .top)
            }
        }
    }
}

extension KnowledgeGraphV1 {
    func references(for ids: [String]) -> [KnowledgeReferenceV1] {
        let selected = Set(ids)
        return references.filter { selected.contains($0.id) }
    }

    func referencesByPaper(for ids: [String]) -> [String: [KnowledgeReferenceV1]] {
        Dictionary(grouping: references(for: ids), by: \.paperKey)
    }
}

extension KnowledgeEvidenceV1 {
    var pageNumber: Int? {
        guard let match = location.wholeMatch(of: /page ([0-9]+)(?:; source block [^;]+)?/) else { return nil }
        return Int(match.1)
    }
}

struct KnowledgeReferencesView: View {
    let references: [KnowledgeReferenceV1]
    let localization: LocalizationStore
    var label: String?
    var detail: String?
    @State var expanded = false
    var expansion: Binding<Bool>?
    var availableReferences: Set<String> = []
    var openEvidence: ((KnowledgeReferenceV1) -> Void)? = nil

    var body: some View {
        let isExpanded = expansion ?? $expanded
        DisclosureGroup(isExpanded: isExpanded) {
            VStack(alignment: .leading, spacing: 16) {
                ForEach(references) { reference in
                    VStack(alignment: .leading, spacing: 10) {
                        Text(reference.reportDate).font(.radar(12)).foregroundStyle(.secondary)
                        Text(reference.text).font(.radar(14)).lineSpacing(4).textSelection(.enabled)
                        if let openEvidence {
                            Button { openEvidence(reference) } label: {
                                Label(localization.text("graph.open_report_evidence"), systemImage: "doc.text.magnifyingglass")
                            }.disabled(!availableReferences.contains(reference.id))
                                .help(localization.text(availableReferences.contains(reference.id)
                                    ? "graph.open_report_evidence" : "graph.history_unavailable"))
                        }
                        ForEach(Array(reference.evidence.enumerated()), id: \.offset) { _, evidence in
                            VStack(alignment: .leading, spacing: 8) {
                                Text(evidence.pageNumber.map { String(format: localization.text("paper.page"), $0) }
                                    ?? evidence.location).font(.radar(12)).foregroundStyle(.secondary)
                                Text(evidence.quote).font(.radar(14)).lineSpacing(4).textSelection(.enabled)
                                if let url = ReportContents.safeURL(evidence.sourceURL) {
                                    Link(destination: url) { Label(localization.text("paper.original"), systemImage: "arrow.up.right") }
                                        .font(.radar(13))
                                }
                            }.padding(.leading, 10)
                                .overlay(alignment: .leading) { Rectangle().fill(.secondary.opacity(0.3)).frame(width: 2) }
                        }
                    }
                }
            }.padding(.top, 10).frame(maxWidth: .infinity, alignment: .leading)
        } label: {
            if let label, let detail {
                HStack(alignment: .firstTextBaseline, spacing: 12) {
                    Text(label).lineLimit(isExpanded.wrappedValue ? nil : 1).help(label)
                    Spacer(minLength: 0)
                    Text(detail).font(.radar(12)).layoutPriority(1)
                }.foregroundStyle(.secondary)
            } else {
                Text(label ?? localization.text("graph.evidence"))
            }
        }.font(.radar(13))
    }
}
