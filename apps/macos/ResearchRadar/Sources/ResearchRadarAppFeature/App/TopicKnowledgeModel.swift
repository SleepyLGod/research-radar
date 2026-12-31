import Foundation
import Observation
import ResearchRadarCore

/// Only holds topic-scoped presentation; Python validates and persists the actual snapshot.
@MainActor @Observable final class TopicKnowledgeModel {
    private var values: [String: TopicKnowledgeV1] = [:]
    private var errors: [String: String] = [:]
    private var requests: [String: UUID] = [:]
    private var selections: [String: KnowledgeGraphSelection] = [:]
    private var loading: Set<String> = []

    func current(for topicID: String) -> KnowledgeSummaryV1? { values[topicID]?.current }
    func studies(for topicID: String) -> [StudySummaryV1] { values[topicID]?.studies ?? [] }
    func study(for topicID: String) -> StudySummaryV1? { values[topicID]?.selectedStudy }
    func eligiblePapers(for topicID: String) -> [KnowledgeCoverageV1.Paper] {
        coverage(for: topicID)?.papers.filter { $0.status != .removed } ?? []
    }
    func error(for topicID: String) -> String? { errors[topicID] }
    func graph(for topicID: String) -> KnowledgeGraphV1? { values[topicID]?.graph }
    func graphSelection(for topicID: String) -> KnowledgeGraphSelection { selections[topicID] ?? .init() }
    func isLoading(topicID: String) -> Bool { loading.contains(topicID) }
    func awaitingFirstResult(for topicID: String) -> Bool {
        values[topicID] == nil && errors[topicID] == nil
    }
    func invalidateCoverage(topicID: String) {
        guard let value = values[topicID] else { return }
        values[topicID] = .init(topicID: value.topicID, current: value.current, graph: value.graph,
                                studies: value.studies)
    }
    func coverage(for topicID: String) -> KnowledgeCoverageV1? {
        if loading.contains(topicID) || errors[topicID] != nil { return .init(status: .unknown, papers: []) }
        return values[topicID]?.coverage
    }
    func paperCoverage(topicID: String, paperID: String, version: String?) -> KnowledgeCoverageV1.Paper? {
        coverage(for: topicID)?.papers.first { $0.paperID == paperID && $0.version == version }
    }

    func accept(_ value: TopicKnowledgeV1, reopening: Bool = false) {
        requests[value.topicID] = UUID()
        let previous = values[value.topicID]
        values[value.topicID] = value
        errors[value.topicID] = nil
        loading.remove(value.topicID)
        reconcileSelection(topicID: value.topicID, previous: previous, reopening: reopening)
    }

    func load(topicID: String, fetch: (String) async throws -> TopicKnowledgeV1) async {
        let request = UUID()
        requests[topicID] = request
        loading.insert(topicID)
        defer { if requests[topicID] == request { loading.remove(topicID) } }
        do {
            let value = try await fetch(topicID)
            guard requests[topicID] == request else { return }
            guard value.topicID == topicID else { throw EngineProtocolError.invalidValue }
            accept(value, reopening: true)
        } catch {
            guard requests[topicID] == request else { return }
            errors[topicID] = "knowledge.load_failed"
        }
    }

    func setGraphMode(_ mode: KnowledgeGraphSelection.Mode, topicID: String) {
        selections[topicID, default: .init()].mode = mode
        if mode == .synthesis { selections[topicID]?.synthesisReady = false }
    }
    func rememberSynthesis(_ position: KnowledgeReadingPosition, topicID: String, snapshotID: String) {
        guard graph(for: topicID)?.snapshotID == snapshotID else { return }
        selections[topicID, default: .init()].synthesisPosition = position
    }
    func rememberDetail(_ position: KnowledgeReadingPosition, topicID: String, snapshotID: String,
                        focus: KnowledgeGraphSelection.Focus?) {
        guard graph(for: topicID)?.snapshotID == snapshotID, let focus, selections[topicID]?.focus == focus else { return }
        selections[topicID]?.detailPosition = position
    }
    func setGroupsExpanded(_ expanded: Bool, topicID: String) {
        selections[topicID, default: .init()].groupsExpanded = expanded
    }
    func selectFacet(_ id: String?, topicID: String) {
        guard graphSelection(for: topicID).facetID != id else { return }
        guard id == nil || graph(for: topicID)?.facets.contains(where: { $0.id == id }) == true else { return }
        selections[topicID, default: .init()].facetID = id
        selections[topicID]?.path.removeAll { if case .group = $0 { return true }; return false }
    }
    func reconcilePaperSelection(for topicID: String, works: KnowledgeWorks) {
        guard works.hasEditions, let path = selections[topicID]?.path, !path.isEmpty else { return }
        var resolved: [KnowledgeGraphSelection.Focus] = []
        for var focus in path {
            switch focus {
            case .paper(let id):
                focus = .paper(works.key(id))
            case .relation(let id):
                // Comparisons within one work now live in its paper detail.
                if let edge = graph(for: topicID)?.relations.first(where: { $0.id == id }),
                   works.key(edge.source) == works.key(edge.target) {
                    focus = .paper(works.key(edge.source))
                }
            case .group: break
            }
            if focus != resolved.last { resolved.append(focus) }
        }
        if resolved != path { selections[topicID]?.path = resolved }
    }
    func inspect(_ item: KnowledgeGraphSelection.Focus?, topicID: String, drillDown: Bool = false) {
        var state = graphSelection(for: topicID)
        if !drillDown { state.path = [] }
        if let item {
            if case .relation = state.focus, case .relation = item {
                // Replace only the current choice, even if it also occurs above the parent.
                state.path[state.path.count - 1] = item
            } else if let index = state.path.firstIndex(of: item) {
                state.path.removeSubrange((index + 1)...)
            } else {
                state.path.append(item)
            }
        }
        selections[topicID] = state
    }
    func goBack(topicID: String) {
        _ = selections[topicID]?.path.popLast()
    }
    func setGraphQuery(_ query: String, topicID: String) {
        selections[topicID, default: .init()].query = query
        selections[topicID]?.path = []
    }
    func setRelationCamera(_ camera: KnowledgeRelationCamera, topicID: String) {
        guard camera.zoom.isFinite, camera.offset.x.isFinite, camera.offset.y.isFinite else { return }
        selections[topicID, default: .init()].relationCamera = .init(
            zoom: min(2.5, max(0.6, camera.zoom)), offset: camera.offset)
    }
    func toggleRelationKind(_ kind: KnowledgeRelationV1.Kind, topicID: String) {
        selections[topicID]?.path = []
        if !selections[topicID, default: .init()].relationKinds.insert(kind).inserted {
            selections[topicID, default: .init()].relationKinds.remove(kind)
        }
    }
    func visibleGraph(for topicID: String, works: KnowledgeWorks = .init())
        -> (papers: [KnowledgePaperV1], relations: [KnowledgeRelationV1]) {
        let papers = visibleGraphPapers(for: topicID, works: works)
        let ids = Set(papers.map(\.id))
        let kinds = graphSelection(for: topicID).relationKinds
        let relations = works.connections(graph(for: topicID)?.relations ?? []).filter {
            kinds.contains($0.kind) && ids.contains($0.source) && ids.contains($0.target)
        }
        return (papers, relations)
    }
    func clearGraphFilters(topicID: String) {
        setGraphQuery("", topicID: topicID)
        selections[topicID]?.keywords = []
    }
    func setKeywordMatchAll(_ all: Bool, topicID: String) {
        selections[topicID, default: .init()].matchAll = all
        selections[topicID]?.path = []
    }
    func toggleKeyword(_ keyword: String, topicID: String) {
        guard graph(for: topicID)?.papers.contains(where: { $0.keywords.contains(where: { $0.label == keyword }) }) == true else { return }
        selections[topicID]?.path = []
        if selections[topicID, default: .init()].keywords.contains(keyword) {
            selections[topicID, default: .init()].keywords.remove(keyword)
        } else { selections[topicID, default: .init()].keywords.insert(keyword) }
    }
    func visibleGraphGroups(for topicID: String) -> [KnowledgeGroupV1] {
        let selection = graphSelection(for: topicID)
        return graph(for: topicID)?.groups.filter { $0.facetID == selection.facetID } ?? []
    }
    func visibleGraphPapers(for topicID: String, works: KnowledgeWorks = .init()) -> [KnowledgePaperV1] {
        let selection = graphSelection(for: topicID)
        let papers = graph(for: topicID)?.papers ?? []
        let nodes = works.representatives(papers)
        guard !selection.query.isEmpty || !selection.keywords.isEmpty else { return nodes }
        let matches = papers.filter { paper in
            let terms = Set(paper.keywords.map(\.label)), selected = selection.keywords
            let matchesKeywords = selected.isEmpty || (selection.matchAll ? selected.isSubset(of: terms) : !selected.isDisjoint(with: terms))
            let text = ([paper.title] + paper.keywords.map(\.label) + paper.features.compactMap(\.value)).joined(separator: "\n")
            return matchesKeywords && (selection.query.isEmpty || text.localizedCaseInsensitiveContains(selection.query))
        }
        let keys = Set(matches.map { works.key($0.id) })
        return nodes.filter { keys.contains($0.id) }
    }

    private func reconcileSelection(topicID: String, previous: TopicKnowledgeV1?, reopening: Bool) {
        guard let graph = graph(for: topicID) else { selections[topicID] = .init(); return }
        var state = graphSelection(for: topicID)
        if previous == nil || previous?.selectedStudy?.id != study(for: topicID)?.id {
            let keepExploring = reopening && previous?.graph != nil && state.mode == .explore
            state = .init(mode: graph.hasSynthesis && !keepExploring ? .synthesis : .explore)
        } else if previous?.graph == nil {
            // The first background organization finished while the ledger was open.
            state.mode = .ledger
        } else if state.mode == .synthesis && !graph.hasSynthesis {
            state.mode = .explore
        }
        if graph.snapshotID != previous?.graph?.snapshotID {
            state.synthesisPosition = .init()
            state.synthesisReady = previous?.graph == nil && state.mode == .ledger && graph.hasSynthesis
            state.path = []
            state.relationCamera = .init()
        }
        if !graph.facets.contains(where: { $0.id == state.facetID }) { state.facetID = graph.facets.first?.id }
        state.keywords.formIntersection(Set(graph.papers.flatMap { $0.keywords.map(\.label) }))
        selections[topicID] = state
    }
}

struct KnowledgeGraphSelection {
    enum Mode: Hashable { case synthesis, explore, ledger }
    enum Focus: Hashable { case paper(String), group(String), relation(String) }
    var path: [Focus] = [] {
        didSet { if oldValue.last != focus { detailPosition = .init() } }
    }
    var detailPosition = KnowledgeReadingPosition()
    var focus: Focus? { path.last }
    var mode = Mode.explore
    var synthesisReady = false
    var synthesisPosition = KnowledgeReadingPosition()
    var groupsExpanded = false
    var facetID: String?
    var query = ""
    var keywords: Set<String> = []
    var matchAll = false
    var relationKinds = Set(KnowledgeRelationV1.Kind.allCases)
    var relationCamera = KnowledgeRelationCamera()
}

struct TopicKnowledgePresentation {
    static func localDate(_ timestamp: String, time: Date.FormatStyle.TimeStyle = .omitted) -> String {
        guard let date = try? Date(timestamp, strategy: .iso8601) else { return timestamp }
        return date.formatted(date: .abbreviated, time: time)
    }

    let job: JobRecordV1?
    init(topicID: String, jobs: [JobRecordV1]) {
        job = jobs.filter { $0.kind == .organization && $0.topicID == topicID }.max {
            if $0.attemptCount != $1.attemptCount { return $0.attemptCount < $1.attemptCount }
            if $0.createdAt != $1.createdAt { return $0.createdAt < $1.createdAt }
            return $0.id.uuidString < $1.id.uuidString
        }
    }
    var isActive: Bool { job.map { [.pending, .running, .cancelling].contains($0.state) } ?? false }
    var statusKey: String? {
        guard let job else { return nil }
        switch job.state {
        case .pending: return "knowledge.queued"
        case .running: return "knowledge.running"
        case .cancelling: return "today.cancelling"
        case .succeeded, .partialSuccess: return "knowledge.ready"
        case .cancelled: return "knowledge.cancelled"
        case .interrupted: return "knowledge.interrupted"
        default: return "knowledge.failed"
        }
    }
}
