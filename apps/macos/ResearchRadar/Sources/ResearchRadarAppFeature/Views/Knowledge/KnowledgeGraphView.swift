import ResearchRadarCore
import SwiftUI

struct KnowledgeGraphView: View {
    let topicID: String
    let model: TopicKnowledgeModel
    let localization: LocalizationStore
    var works = KnowledgeWorks()
    let historyPaperIDs: Set<String>
    let openHistory: (KnowledgePaperV1) -> Void
    var canOpenEvidence: (KnowledgeReferenceV1) -> Bool = { _ in false }
    var openEvidence: ((KnowledgeReferenceV1) -> Void)? = nil
    private var graph: KnowledgeGraphV1? { model.graph(for: topicID) }
    private var selection: KnowledgeGraphSelection { model.graphSelection(for: topicID) }

    var body: some View {
        if let graph {
            if selection.mode == .synthesis {
                KnowledgeSynthesisView(graph: graph, works: works, summary: model.current(for: topicID),
                    isStudy: model.study(for: topicID) != nil, localization: localization,
                    canOpenEvidence: canOpenEvidence, openEvidence: openEvidence,
                    position: selection.synthesisPosition) {
                        model.rememberSynthesis($0, topicID: topicID, snapshotID: graph.snapshotID)
                    }
                    .id(graph.snapshotID)
            } else {
                KnowledgeRelationView(topicID: topicID, model: model, graph: graph, works: works, localization: localization,
                    historyPaperIDs: historyPaperIDs, openHistory: openHistory,
                    canOpenEvidence: canOpenEvidence, openEvidence: openEvidence)
                    .onChange(of: works, initial: true) {
                        model.reconcilePaperSelection(for: topicID, works: works)
                    }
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
                    Menu(localization.text("graph.keywords")) {
                        Toggle(localization.text("graph.match_all"), isOn: Binding(
                            get: { selection.matchAll }, set: { model.setKeywordMatchAll($0, topicID: topicID) }))
                        Divider()
                        ForEach(Array(Set(graph.papers.flatMap { $0.keywords.map(\.label) })).sorted(), id: \.self) { word in
                            Toggle(word, isOn: Binding(get: { selection.keywords.contains(word) },
                                set: { _ in model.toggleKeyword(word, topicID: topicID) }))
                        }
                    }
                    Divider()
                    ForEach(KnowledgeRelationV1.Kind.allCases, id: \.self) { kind in
                        Toggle(localization.text("graph.relation_kind.\(kind.rawValue)"),
                            isOn: Binding(get: { selection.relationKinds.contains(kind) },
                                set: { _ in model.toggleRelationKind(kind, topicID: topicID) }))
                    }
                } label: {
                    HStack(spacing: 4) {
                        Image(systemName: selection.keywords.isEmpty ? "line.3.horizontal.decrease.circle" : "line.3.horizontal.decrease.circle.fill")
                        if selection.relationKinds.count != KnowledgeRelationV1.Kind.allCases.count {
                            Text("\(selection.relationKinds.count)")
                        }
                    }
                }.menuStyle(.borderlessButton).fixedSize()
                    .help(localization.text("graph.filters"))
                    .accessibilityLabel(localization.text("graph.filters"))
            }
        }
    }
}
