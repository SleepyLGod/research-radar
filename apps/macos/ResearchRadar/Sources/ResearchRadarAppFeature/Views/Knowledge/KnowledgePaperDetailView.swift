import ResearchRadarCore
import SwiftUI

struct KnowledgePaperDetailView: View {
    let graph: KnowledgeGraphV1
    let works: KnowledgeWorks
    let selection: KnowledgeGraphSelection
    let papers: [KnowledgePaperV1]
    let relations: [KnowledgeRelationV1]
    let localization: LocalizationStore
    let historyPaperIDs: Set<String>
    let openHistory: (KnowledgePaperV1) -> Void
    let canOpenEvidence: (KnowledgeReferenceV1) -> Bool
    let openEvidence: ((KnowledgeReferenceV1) -> Void)?
    let inspect: (KnowledgeGraphSelection.Focus) -> Void
    let back: () -> Void
    let close: () -> Void

    @State var position: KnowledgeReadingPosition
    let remember: (KnowledgeReadingPosition) -> Void

    private var heading: String {
        switch selection.focus {
        case .relation(let id):
            if let edge = relations.first(where: { $0.id == id }) {
                return names(edge)
            }
            return localization.text("graph.relation_details")
        case .group: return localization.text("graph.group_interpretation")
        default: return localization.text("graph.papers")
        }
    }

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                if selection.path.count > 1 {
                    Button(action: back) { Image(systemName: "chevron.left") }
                        .accessibilityLabel(localization.text("action.back"))
                }
                Text(heading).lineLimit(2).help(heading).foregroundStyle(.secondary)
                Spacer()
                Button(action: close) { Image(systemName: "xmark") }
                    .help(localization.text("action.close")).accessibilityLabel(localization.text("action.close"))
            }.font(.radar(12)).buttonStyle(.borderless).padding(12)
            Divider()
            KnowledgeReadingScroll(position: $position, remember: remember) {
                VStack(alignment: .leading, spacing: 14) {
                    switch selection.focus {
                    case .paper(let id):
                        if let paper = papers.first(where: { $0.id == id }) { paperDetail(paper) }
                    case .group(let id):
                        if let group = graph.groups.first(where: { $0.id == id }) { groupDetail(group) }
                    case .relation(let id):
                        if let edge = relations.first(where: { $0.id == id }) { relationDetail(edge) }
                    case nil: EmptyView()
                    }
                }.font(.radar(14)).padding(16).frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }

    private func evidence(_ refs: [KnowledgeReferenceV1], key: String, label: String? = nil) -> some View {
        DisclosureGroup(isExpanded: $position[key]) {
            KnowledgeReferencesView(references: refs, localization: localization,
                position: $position, key: key, canOpenEvidence: canOpenEvidence, openEvidence: openEvidence)
                .padding(.top, 8)
        } label: {
            Text(label ?? localization.text("graph.evidence")).font(.radar(13))
        }
    }

    private func paperLink(_ paper: KnowledgePaperV1, compact: Bool = false) -> some View {
        Button { inspect(.paper(works.key(paper.id))) } label: {
            HStack(alignment: .top) {
                Text(graph.paperLabel(paper, compact: compact, includeVersion: compact, works: compact ? .init() : works))
                    .font(.radar(14, bold: true)).multilineTextAlignment(.leading)
                    .fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 4)
                Image(systemName: "chevron.right")
            }
        }.buttonStyle(.plain).foregroundStyle(.tint).help(graph.paperLabel(paper))
    }

    private func kind(_ edge: KnowledgeRelationV1) -> String {
        localization.text("graph.relation_kind.\(edge.kind.rawValue)")
    }

    private func names(_ edge: KnowledgeRelationV1, excluding paper: String? = nil) -> String {
        papers.filter { $0.id != paper && ($0.id == edge.source || $0.id == edge.target) }
            .map { graph.paperLabel($0, compact: true, works: works) }.joined(separator: " ↔ ")
    }

    @ViewBuilder private func links(_ edges: [KnowledgeRelationV1], excluding paper: String? = nil) -> some View {
        let pairs = Dictionary(grouping: edges, by: \.pair)
        ForEach(edges) { edge in
            if let pair = pairs[edge.pair], pair.first?.id == edge.id {
                Button { inspect(.relation(edge.id)) } label: {
                    HStack {
                        Text(names(edge, excluding: paper)).font(.radar(14, bold: true)).foregroundStyle(.tint)
                        Spacer(minLength: 4)
                        Text(pair.count == 1 ? kind(edge) : String(format: localization.text("graph.relation_total"), pair.count))
                            .font(.radar(12)).foregroundStyle(.secondary)
                        Image(systemName: "chevron.right").font(.caption).foregroundStyle(.secondary)
                    }.multilineTextAlignment(.leading).contentShape(Rectangle())
                }.buttonStyle(.plain)
            }
        }
    }

    private func relationChoices(_ choices: [KnowledgeRelationV1], selectedID: String) -> some View {
        ForEach(choices) { choice in
            let selected = choice.id == selectedID
            Button { inspect(.relation(choice.id)) } label: {
                HStack(alignment: .firstTextBaseline) {
                    Image(systemName: selected ? "checkmark.circle.fill" : "circle")
                    VStack(alignment: .leading, spacing: 3) {
                        Text(kind(choice)).font(.radar(14, bold: selected))
                        if choices.contains(where: { $0.kind == choice.kind && $0.id != choice.id }) {
                            Text(choice.reason).font(.radar(12)).lineLimit(1)
                        }
                    }
                }.padding(.vertical, 5).contentShape(Rectangle())
            }.buttonStyle(.plain).foregroundStyle(selected ? AnyShapeStyle(.tint) : AnyShapeStyle(.primary))
                .accessibilityAddTraits(selected ? .isSelected : []).help(choice.reason)
        }
    }

    @ViewBuilder private func relationDetail(_ edge: KnowledgeRelationV1) -> some View {
        let choices = relations.filter { $0.pair == edge.pair }
        if choices.count > 1 {
            ViewThatFits(in: .horizontal) {
                HStack(spacing: 16) { relationChoices(choices, selectedID: edge.id) }
                VStack(alignment: .leading, spacing: 2) { relationChoices(choices, selectedID: edge.id) }
            }
        }
        relationExplanation(edge, showKind: choices.count == 1)
        let refs = graph.referencesByPaper(for: edge.refIDs)
        ForEach(graph.papers) { paper in
            if let sources = refs[paper.id] {
                Divider()
                VStack(alignment: .leading, spacing: 6) {
                    paperLink(paper, compact: true)
                    evidence(sources, key: paper.id,
                        label: String(format: localization.text("graph.excerpts"), sources.flatMap(\.evidence).count))
                }
            }
        }
    }

    @ViewBuilder private func relationExplanation(_ edge: KnowledgeRelationV1, showKind: Bool) -> some View {
        if showKind { Text(kind(edge)).font(.radar(17, bold: true)) }
        Text(localization.text("graph.basis.\(edge.basis.rawValue)")).font(.radar(12)).foregroundStyle(.secondary)
        Text(edge.reason).lineSpacing(4).textSelection(.enabled)
    }

    @ViewBuilder private func groupDetail(_ group: KnowledgeGroupV1) -> some View {
        Text(group.label).font(.radar(17, bold: true))
        let ids = Set(group.members.map { works.key($0.paperKey) })
        let edges = relations.filter { ids.contains($0.source) && ids.contains($0.target) }
        Text(localization.text("graph.within_group")).font(.radar(12)).foregroundStyle(.secondary)
        if edges.isEmpty { Text(localization.text("graph.no_relations")).foregroundStyle(.secondary) }
        links(edges)
        ForEach(papers.filter { ids.contains($0.id) }) { paper in
            Divider()
            paperLink(paper)
            ForEach(group.members.filter { works.key($0.paperKey) == paper.id }, id: \.paperKey) { member in
                if works.versions(of: paper.id, in: graph).count > 1,
                   let source = graph.papers.first(where: { $0.id == member.paperKey }) {
                    Text(graph.paperLabel(source, compact: true, includeVersion: true)).font(.radar(12)).foregroundStyle(.secondary)
                }
                groupReason(member, key: member.paperKey)
            }
        }
    }

    @ViewBuilder private func paperDetail(_ paper: KnowledgePaperV1) -> some View {
        let versions = works.versions(of: paper.id, in: graph)
        Text(graph.paperLabel(paper, includeVersion: versions.count == 1, works: works))
            .font(.radar(17, bold: true)).textSelection(.enabled)
        HStack {
            Spacer()
            Button { openHistory(paper) } label: {
                Label(localization.text("graph.history"), systemImage: "clock.arrow.circlepath")
            }.disabled(!historyPaperIDs.contains(paper.paperID))
                .help(localization.text(historyPaperIDs.contains(paper.paperID) ? "graph.history" : "graph.history_unavailable"))
        }.font(.radar(12)).controlSize(.small)
        links(relations.filter { $0.source == paper.id || $0.target == paper.id }, excluding: paper.id)
        let comparisons = graph.relations.filter { works.key($0.source) == paper.id && works.key($0.target) == paper.id }
        if !comparisons.isEmpty {
            DisclosureGroup(localization.text("graph.versions"), isExpanded: $position["versions"]) {
                ForEach(comparisons) { edge in
                    relationExplanation(edge, showKind: true)
                    let refs = graph.referencesByPaper(for: edge.refIDs)
                    ForEach(graph.papers) { source in
                        if let items = refs[source.id] {
                            evidence(items, key: edge.id + source.id, label: graph.paperLabel(source, compact: true, includeVersion: true))
                        }
                    }
                }
            }
        }
        ForEach(versions) { version in
            if versions.count > 1 {
                Divider()
                Text(graph.paperLabel(version, includeVersion: true)).font(.radar(14, bold: true))
            }
            versionFacts(version)
        }
    }

    @ViewBuilder private func versionFacts(_ paper: KnowledgePaperV1) -> some View {
        ForEach(graph.groups) { group in
            if let member = group.members.first(where: { $0.paperKey == paper.id }) {
                Divider()
                if let facet = graph.facets.first(where: { $0.id == group.facetID }) {
                    Text(localization.text("graph.group_interpretation") + " · " + facet.label)
                        .font(.radar(12)).foregroundStyle(.secondary)
                }
                Text(group.label).font(.radar(14, bold: true))
                groupReason(member, key: group.id + paper.id)
            }
        }
        if !paper.keywords.isEmpty {
            Divider()
            DisclosureGroup(localization.text("graph.keywords") + " · \(paper.keywords.count)", isExpanded: $position["keywords:" + paper.id]) {
                ForEach(Array(paper.keywords.enumerated()), id: \.offset) { index, keyword in
                    evidence(graph.references(for: keyword.refIDs), key: "keyword:\(paper.id):\(index)", label: keyword.label).padding(.top, 6)
                }
            }
        }
        if !paper.features.isEmpty {
            Divider()
            DisclosureGroup(localization.text("graph.features") + " · \(paper.features.count)", isExpanded: $position["features:" + paper.id]) {
                ForEach(Array(paper.features.enumerated()), id: \.offset) { index, feature in
                    VStack(alignment: .leading, spacing: 6) {
                        Text(feature.name).font(.radar(14, bold: true))
                        Text(localization.text("graph.basis.\(feature.basis.rawValue)")).font(.radar(12)).foregroundStyle(.secondary)
                        Text(feature.value ?? feature.missingReason ?? "").lineSpacing(4).textSelection(.enabled)
                        if !feature.refIDs.isEmpty {
                            evidence(graph.references(for: feature.refIDs), key: "feature:\(paper.id):\(index)")
                        }
                    }.frame(maxWidth: .infinity, alignment: .leading).padding(.top, 12)
                }
            }
        }
    }

    private func groupReason(_ member: KnowledgeMembershipV1, key: String) -> some View {
        DisclosureGroup(localization.text("graph.group_reason"), isExpanded: $position["reason:\(key)"]) {
            Text(member.reason).lineSpacing(4).textSelection(.enabled).padding(.vertical, 6)
            evidence(graph.references(for: member.refIDs), key: "membership:\(key)")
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

extension String {
    var evidencePage: Int? {
        guard let match = wholeMatch(of: /(?:[^,;\n]+, )?page ([0-9]+)(?:; source block [^;]+)?/) else { return nil }
        return Int(match.1)
    }
}

struct KnowledgeReferencesView: View {
    let references: [KnowledgeReferenceV1]
    let localization: LocalizationStore
    @Binding var position: KnowledgeReadingPosition
    let key: String
    let canOpenEvidence: (KnowledgeReferenceV1) -> Bool
    let openEvidence: ((KnowledgeReferenceV1) -> Void)?

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            ForEach(Array(references.enumerated()), id: \.element.id) { index, reference in
                VStack(alignment: .leading, spacing: 6) {
                    if index == 0 || references[index - 1].reportID != reference.reportID {
                        Text(reference.reportDate).font(.radar(12)).foregroundStyle(.secondary)
                    }
                    Text(reference.text).font(.radar(14)).lineSpacing(4).textSelection(.enabled)
                        .fixedSize(horizontal: false, vertical: true)
                    let quoteKey = "\(key):\(reference.id)"
                    HStack(spacing: 16) {
                        if !reference.evidence.isEmpty {
                            KnowledgeDisclosureButton(title: excerptLabel(reference), expanded: $position[quoteKey])
                                .accessibilityIdentifier("knowledge.excerpt")
                        }
                        if let openEvidence {
                            let available = canOpenEvidence(reference)
                            Button { openEvidence(reference) } label: {
                                Label(localization.text("graph.open_report_evidence"), systemImage: "doc.text.magnifyingglass")
                            }.disabled(!available)
                                .help(localization.text(available
                                    ? "graph.open_report_evidence" : "graph.history_unavailable"))
                        }
                    }.font(.radar(12)).buttonStyle(.borderless)
                    if position[quoteKey] {
                        ForEach(Array(reference.evidence.enumerated()), id: \.offset) { _, evidence in
                            VStack(alignment: .leading, spacing: 8) {
                                Text(localization.evidenceLocation(evidence.location))
                                    .font(.radar(12)).foregroundStyle(.secondary).help(evidence.location)
                                ReadingTypography.text(evidence.quote, size: 14, role: .quote)
                                    .lineSpacing(4).textSelection(.enabled)
                                if let url = ReportContents.safeURL(evidence.sourceURL) {
                                    Link(destination: url) { Label(localization.text("paper.original"), systemImage: "arrow.up.right") }
                                        .font(.radar(13))
                                }
                            }.padding(.leading, 10)
                                .overlay(alignment: .leading) { Rectangle().fill(.secondary.opacity(0.3)).frame(width: 2) }
                        }
                    }
                }
            }
        }.frame(maxWidth: .infinity, alignment: .leading)
    }

    private func excerptLabel(_ reference: KnowledgeReferenceV1) -> String {
        if reference.evidence.count == 1, let page = reference.evidence.first?.location.evidencePage {
            return String(format: localization.text("graph.excerpt_page"), page)
        }
        return String(format: localization.text("graph.excerpts"), reference.evidence.count)
    }
}
