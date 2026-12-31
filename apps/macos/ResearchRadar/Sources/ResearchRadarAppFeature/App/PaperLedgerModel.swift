import Foundation
import Observation
import ResearchRadarCore

/// Only the displayed name is ambiguous. Selection and navigation still use IDs.
func paperLabelText(_ base: String, version: String?, matchingVersions: [String?],
                    includeVersion: Bool = true, sourceURL: @autoclosure () -> String?) -> String {
    let ambiguous = matchingVersions.filter { $0 == version }.count > 1
    let host = ambiguous ? ReportContents.safeURL(sourceURL())?.host : nil
    return [base, includeVersion || matchingVersions.count > 1 ? version : nil, host]
        .compactMap { $0 }.joined(separator: " · ")
}

extension KnowledgeCoverageV1.Paper {
    func label(_ base: String, among papers: [Self], ledger: TopicPaperLedgerV1?) -> String {
        let versions = papers.filter { $0.title == title }.map(\.version)
        return paperLabelText(base, version: version, matchingVersions: versions,
            sourceURL: ledger?.papers.first { $0.id == paperID }?.occurrences.first {
                $0.paperIndex != nil && $0.version == version && reportIDs.contains($0.reportID)
            }?.sourceURL)
    }
}

struct LedgerRow: Identifiable {
    let paper: LedgerPaperV1
    let reading: PaperOccurrenceV1?
    var id: String { paper.id }
    var source: PaperOccurrenceV1? { reading ?? paper.occurrences.first }
    var title: String { source?.displayTitle ?? paper.title }
}

extension PaperOccurrenceV1 {
    var displayTitle: String {
        title == "[SOURCE_URL]" ? ReportContents.safeURL(sourceURL)?.host ?? title : title
    }
}

extension LedgerPaperV1 {
    // Repeated listings are report links, not additional readings or editions.
    func history(reportOrder: [UUID: Int]) -> [[PaperOccurrenceV1]] {
        struct Listing: Hashable {
            let url: String
            let version: String?
        }
        let ordered = occurrences.sorted {
            reportOrder[$0.reportID, default: .max] < reportOrder[$1.reportID, default: .max]
        }
        let readings = ordered.filter { $0.paperIndex != nil }.map { [$0] }
        let listings = ordered.filter { $0.paperIndex == nil }
        var groups = Dictionary(grouping: listings) { Listing(url: $0.sourceURL, version: $0.version) }
        return readings + listings.compactMap { groups.removeValue(forKey: Listing(url: $0.sourceURL, version: $0.version)) }
    }

    // The same report can contain two editions. Use its reading order, not the graph's order.
    fileprivate func preferredReading(_ reportOrder: [UUID: Int], matching: (PaperOccurrenceV1) -> Bool)
        -> (rank: (Int, Int), item: PaperOccurrenceV1)? {
        occurrences.compactMap { item -> ((Int, Int), PaperOccurrenceV1)? in
            guard let index = item.paperIndex, matching(item), let order = reportOrder[item.reportID] else { return nil }
            return ((order, index), item)
        }.min { $0.0 < $1.0 }
    }

    func latestReading(reportOrder: [UUID: Int]) -> PaperOccurrenceV1? {
        preferredReading(reportOrder) { _ in true }?.item
    }
}

/// A work changes where we draw a node, never where we open a citation.
struct KnowledgeWorks: Equatable {
    private var main: [String: String] = [:]
    var hasEditions: Bool { !main.isEmpty }

    init(papers: [KnowledgePaperV1] = [], ledger: TopicPaperLedgerV1? = nil, reportOrder: [UUID: Int] = [:]) {
        let rows = Dictionary(uniqueKeysWithValues: (ledger?.papers ?? []).map { ($0.id, $0) })
        let groups = Dictionary(grouping: papers) { rows[$0.paperID]?.groupID ?? $0.paperID }
        for versions in groups.values where versions.count > 1 {
            // A focused study or old snapshot may not contain today's preferred edition.
            let preferred = versions.compactMap { paper -> ((Int, Int), KnowledgePaperV1)? in
                let reading = rows[paper.paperID]?.preferredReading(reportOrder) { $0.version == paper.version }
                return reading.map { ($0.rank, paper) }
            }.min { $0.0 < $1.0 }?.1 ?? versions[0]
            for paper in versions { main[paper.id] = preferred.id }
        }
    }

    func key(_ id: String) -> String { main[id] ?? id }

    func representatives(_ papers: [KnowledgePaperV1]) -> [KnowledgePaperV1] {
        papers.filter { key($0.id) == $0.id }
    }

    func versions(of id: String, in graph: KnowledgeGraphV1) -> [KnowledgePaperV1] {
        graph.papers.filter { key($0.id) == key(id) }
    }

    func connections(_ edges: [KnowledgeRelationV1]) -> [KnowledgeRelationV1] {
        guard hasEditions else { return edges }
        return edges.compactMap { edge in
            let source = key(edge.source), target = key(edge.target)
            guard source != target else { return nil }
            return edge.connecting(source, target)
        }
    }
}

struct PaperLedgerEntry: Equatable {
    let reportID: UUID
    let paperIndex: Int?
    let sourceURL: String
    let evidence: Bool
    var reportSHA256: String? = nil
    var evidencePointer: String? = nil
}

struct KnowledgeEvidenceTarget {
    let occurrence: PaperOccurrenceV1
    let reference: KnowledgeReferenceV1
}

/// Keeps only presentation state; Python alone assigns paper and occurrence identity.
@MainActor @Observable final class PaperLedgerModel {
    enum Filter: String, CaseIterable { case all, publicReading, sourceOnly }
    private struct TopicState {
        var reports: [LedgerReportReferenceV1] = []
        var snapshot: TopicPaperLedgerV1?
        var query = ""
        var filter = Filter.all
        var selectedID: String?
    }
    private var topics: [String: TopicState] = [:]
    private var generation = UUID()
    private var topicRequests: [String: UUID] = [:]
    private var pending: [String: (id: UUID, reports: [LedgerReportReferenceV1])] = [:]
    private(set) var deferredTopicID: String?
    private(set) var topicID: String?
    private(set) var loading = false
    private(set) var errorKey: String?
    var snapshot: TopicPaperLedgerV1? { topicID.flatMap { topics[$0]?.snapshot } }
    func unavailableReports(for topicID: String) -> Set<UUID> {
        Set(topics[topicID]?.snapshot?.unavailableReports ?? [])
    }
    var query: String { topicID.flatMap { topics[$0]?.query } ?? "" }
    var filter: Filter { topicID.flatMap { topics[$0]?.filter } ?? .all }
    // Group before filtering. Evidence and manual paper lookup still use the original snapshot.
    private var library: [LedgerPaperV1] {
        guard let papers = snapshot?.papers else { return [] }
        var groups = Dictionary(grouping: papers) { $0.groupID ?? $0.id }
        return papers.compactMap { paper in
            let id = paper.groupID ?? paper.id
            guard let members = groups.removeValue(forKey: id) else { return nil }
            guard members.count > 1 else { return paper }
            let history = members.flatMap(\.occurrences).sorted { $0.reportDate > $1.reportDate }
            return LedgerPaperV1(paperID: id, title: history.first { $0.paperIndex != nil }?.title ?? paper.title,
                                 occurrences: history)
        }
    }
    var selectedPaper: LedgerPaperV1? {
        guard let topicID, let id = topics[topicID]?.selectedID else { return nil }
        let primary = snapshot?.papers.first { $0.id == id }?.groupID ?? id
        return library.first { $0.id == primary }
    }
    func paperID(for occurrence: PaperOccurrenceV1) -> String? {
        snapshot?.papers.first { $0.occurrences.contains(occurrence) }?.id
    }
    var papers: [LedgerPaperV1] {
        library.filter { paper in
            (filter == .all || (filter == .publicReading ? paper.hasPublicReading : !paper.hasPublicReading))
            && (query.isEmpty || paper.occurrences.contains { $0.displayTitle.localizedCaseInsensitiveContains(query) })
        }
    }
    func deferLoad(for topicID: String?) { deferredTopicID = topicID }
    func takeDeferredLoad(topicID: String?, visible: Bool) -> Bool {
        guard visible, let topicID, deferredTopicID == topicID else { return false }
        deferredTopicID = nil
        return true
    }
    func select(_ id: String?) { if let topicID { topics[topicID, default: .init()].selectedID = id } }
    func setQuery(_ value: String) { if let topicID { topics[topicID, default: .init()].query = value } }
    func setFilter(_ value: Filter) { if let topicID { topics[topicID, default: .init()].filter = value } }

    func evidenceTarget(reference: KnowledgeReferenceV1, graph: KnowledgeGraphV1) -> KnowledgeEvidenceTarget? {
        guard let paper = graph.papers.first(where: { $0.id == reference.paperKey }),
              let occurrence = snapshot?.papers.first(where: { $0.id == paper.paperID })?.occurrences.first(where: { occurrence in
                  occurrence.reportID == reference.reportID && occurrence.version == paper.version && occurrence.paperIndex != nil
              }) else { return nil }
        return .init(occurrence: occurrence, reference: reference)
    }

    func load(topicID: String, reports: [LedgerReportReferenceV1], force: Bool = false,
              fetch: (String, [LedgerReportReferenceV1]) async throws -> TopicPaperLedgerV1) async {
        let request = UUID()
        generation = request; self.topicID = topicID; errorKey = nil; loading = false
        let references = reports.sorted { $0.reportID.uuidString < $1.reportID.uuidString }
        if let active = pending[topicID], active.reports == references {
            generation = active.id; loading = true
            return
        }
        if !force, topics[topicID]?.snapshot != nil, topics[topicID]?.reports == references {
            topicRequests[topicID] = request
            return
        }
        topicRequests[topicID] = request
        pending[topicID] = (request, references)
        loading = true
        defer {
            if pending[topicID]?.id == request { pending[topicID] = nil }
            if generation == request { loading = false }
        }
        do {
            let value = try await fetch(topicID, references)
            guard topicRequests[topicID] == request else { return }
            guard value.topicID == topicID else { throw EngineProtocolError.invalidValue }
            topics[topicID, default: .init()].snapshot = value
            topics[topicID, default: .init()].reports = references
        } catch {
            guard generation == request else { return }
            errorKey = (error as? AppStoreError) == .busy ? "ledger.busy" : "ledger.load_failed"
        }
    }
}
