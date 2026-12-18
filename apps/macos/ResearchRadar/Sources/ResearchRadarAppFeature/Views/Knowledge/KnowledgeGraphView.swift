import ResearchRadarCore
import SwiftUI

struct KnowledgeGraphView: View {
    let topicID: String
    let model: TopicKnowledgeModel
    let localization: LocalizationStore
    let historyPaperIDs: Set<String>
    let openHistory: (KnowledgePaperV1) -> Void
    var availableReferences: Set<String> = []
    var openEvidence: ((KnowledgeReferenceV1) -> Void)? = nil
    private var graph: KnowledgeGraphV1? { model.graph(for: topicID) }
    private var selection: KnowledgeGraphSelection { model.graphSelection(for: topicID) }

    var body: some View {
        if let graph {
            if selection.mode == .synthesis {
                KnowledgeSynthesisView(graph: graph, summary: model.current(for: topicID),
                    isStudy: model.study(for: topicID) != nil, localization: localization,
                    availableReferences: availableReferences, openEvidence: openEvidence,
                    position: selection.synthesisPosition) {
                        model.rememberSynthesis($0, topicID: topicID, snapshotID: graph.snapshotID)
                    }
                    .id(graph.snapshotID)
            } else {
                KnowledgeRelationView(topicID: topicID, model: model, graph: graph, localization: localization,
                    historyPaperIDs: historyPaperIDs, openHistory: openHistory,
                    availableReferences: availableReferences, openEvidence: openEvidence)
                    .id(graph.snapshotID)
            }
        }
    }
}

struct KnowledgeGraphControls: View {
    let topicID: String
    let model: TopicKnowledgeModel
    let localization: LocalizationStore
    private var selection: KnowledgeGraphSelection { model.graphSelection(for: topicID) }

    @State private var searching = false

    var body: some View {
        if let graph = model.graph(for: topicID) {
            HStack(spacing: 12) {
                if searching || !selection.query.isEmpty {
                    TextField(localization.text("ledger.search"), text: Binding(
                        get: { selection.query }, set: { model.setGraphQuery($0, topicID: topicID) }))
                        .textFieldStyle(.roundedBorder).frame(minWidth: 70, maxWidth: 180)
                }
                Button {
                    if searching || !selection.query.isEmpty {
                        model.setGraphQuery("", topicID: topicID)
                        searching = false
                    } else { searching = true }
                } label: {
                    Image(systemName: searching || !selection.query.isEmpty ? "xmark.circle" : "magnifyingglass")
                }.help(localization.text(searching || !selection.query.isEmpty ? "action.close" : "ledger.search"))
                .buttonStyle(.borderless)
                .accessibilityLabel(localization.text(searching || !selection.query.isEmpty ? "action.close" : "ledger.search"))
                Menu {
                    Toggle(localization.text("graph.match_all"), isOn: Binding(
                        get: { selection.matchAll }, set: { model.setKeywordMatchAll($0, topicID: topicID) }))
                    Divider()
                    ForEach(Array(Set(graph.papers.flatMap { $0.keywords.map(\.label) })).sorted(), id: \.self) { word in
                        Toggle(word, isOn: Binding(get: { selection.keywords.contains(word) },
                            set: { _ in model.toggleKeyword(word, topicID: topicID) }))
                    }
                } label: {
                    HStack(spacing: 4) {
                        Image(systemName: "tag")
                        if !selection.keywords.isEmpty { Text("\(selection.keywords.count)").monospacedDigit() }
                    }
                }.menuStyle(.borderlessButton).fixedSize()
                    .help(localization.text("graph.keywords"))
                    .accessibilityLabel(localization.text("graph.keywords"))
                Menu {
                    ForEach(KnowledgeRelationV1.Kind.allCases, id: \.self) { kind in
                        Toggle(localization.text("graph.relation_kind.\(kind.rawValue)"),
                            isOn: Binding(get: { selection.relationKinds.contains(kind) },
                                set: { _ in model.toggleRelationKind(kind, topicID: topicID) }))
                    }
                } label: {
                    HStack(spacing: 4) {
                        Image(systemName: "line.3.horizontal.decrease.circle")
                        if selection.relationKinds.count != KnowledgeRelationV1.Kind.allCases.count {
                            Text("\(selection.relationKinds.count)")
                        }
                    }
                }.menuStyle(.borderlessButton).fixedSize()
                    .help(localization.text("graph.relations"))
                    .accessibilityLabel(localization.text("graph.relations"))
            }
        }
    }
}
