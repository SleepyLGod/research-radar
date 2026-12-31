import ResearchRadarCore
import SwiftUI

struct KnowledgeRelationView: View {
    let topicID: String
    let model: TopicKnowledgeModel
    let graph: KnowledgeGraphV1
    let works: KnowledgeWorks
    let localization: LocalizationStore
    let historyPaperIDs: Set<String>
    let openHistory: (KnowledgePaperV1) -> Void
    let availableReferences: Set<String>
    let openEvidence: ((KnowledgeReferenceV1) -> Void)?

    private var selection: KnowledgeGraphSelection { model.graphSelection(for: topicID) }
    @State private var groupsHeight: CGFloat?
    @State private var detailHeight: CGFloat?
    @GestureState private var dragHeight: CGFloat = 0

    var body: some View {
        let papers = model.visibleGraphPapers(for: topicID, works: works)
        let relations = model.visibleRelations(for: topicID, works: works)
        let sections = KnowledgeClassificationLayout.sections(groups: model.visibleGraphGroups(for: topicID), papers: papers, works: works)
        if papers.isEmpty {
            WorkspaceEmptyState(title: localization.text("graph.no_match"), symbol: "line.3.horizontal.decrease",
                clearTitle: localization.text("action.clear_filters"), clearFilters: {
                    model.clearGraphFilters(topicID: topicID)
                })
        } else {
            GeometryReader { geometry in
                let narrow = geometry.size.width < 840
                let detailBelow = narrow && selection.focus != nil
                let detail = KnowledgePaperDetailView(graph: graph, works: works, selection: selection, papers: papers,
                    relations: relations, localization: localization, historyPaperIDs: historyPaperIDs,
                    openHistory: openHistory, availableReferences: availableReferences, openEvidence: openEvidence,
                    inspect: { model.inspect($0, topicID: topicID, drillDown: true) },
                    back: { model.goBack(topicID: topicID) }, close: { model.inspect(nil, topicID: topicID) },
                    position: selection.detailPosition) {
                        model.rememberDetail($0, topicID: topicID, snapshotID: graph.snapshotID, focus: selection.focus)
                    }.id(selection.focus)
                HStack(spacing: 0) {
                    VStack(spacing: 0) {
                        KnowledgeRelationCanvas(graph: graph, works: works, papers: papers, relations: relations, sections: sections,
                            showGroups: selection.groupsExpanded && !detailBelow,
                            camera: Binding(get: { selection.relationCamera },
                                set: { model.setRelationCamera($0, topicID: topicID) }),
                            focus: selection.focus, localization: localization,
                            inspect: { model.inspect($0, topicID: topicID) })
                        if detailBelow {
                            bottomPane(height: $detailHeight, available: geometry.size.height,
                                       initial: geometry.size.height * 0.40, minimum: 150) { detail }
                        } else if !graph.facets.isEmpty {
                            let initial = min(geometry.size.height / 3, 44 + CGFloat(sections.count) * 38)
                            bottomPane(height: $groupsHeight, available: geometry.size.height,
                                       initial: initial, minimum: 80, expanded: selection.groupsExpanded) {
                                KnowledgeClassificationCanvas(graph: graph, sections: sections,
                                    selection: selection, localization: localization,
                                    selectFacet: { model.selectFacet($0, topicID: topicID) },
                                    inspect: { model.inspect($0, topicID: topicID) }, expanded: Binding(
                                        get: { selection.groupsExpanded },
                                        set: { model.setGroupsExpanded($0, topicID: topicID) }))
                            }
                        }
                    }
                    if !narrow && selection.focus != nil {
                        Divider()
                        detail.frame(width: min(416, max(310, geometry.size.width * 0.345)))
                    }
                }
            }
        }
    }

    @ViewBuilder private func bottomPane(height: Binding<CGFloat?>, available: CGFloat,
                                        initial: CGFloat, minimum: CGFloat, expanded: Bool = true,
                                        @ViewBuilder content: () -> some View) -> some View {
        if expanded {
            let maximum = max(available / 2, available - 260)
            let base = min(maximum, max(minimum, height.wrappedValue ?? initial))
            Divider()
                .overlay { Capsule().fill(.secondary).frame(width: 32, height: 3) }
                .frame(height: 9).contentShape(Rectangle())
                .pointerStyle(.rowResize)
                .gesture(DragGesture(coordinateSpace: .global)
                    .updating($dragHeight) { value, delta, _ in delta = -value.translation.height }
                    .onEnded { value in
                        height.wrappedValue = min(maximum, max(minimum, base - value.translation.height))
                    })
            content().frame(height: min(maximum, max(minimum, base + dragHeight)))
        } else {
            Divider()
            content()
        }
    }
}
