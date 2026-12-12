import Foundation
import Observation
import ResearchRadarCore

@MainActor @Observable final class ReportBrowserModel {
    enum Page: Hashable { case overview, paper(Int), fullReport }
    struct EvidencePresentation: Identifiable {
        let paper: ReportContents.Paper
        let claimIndex: Int?
        var citation: ReportContents.Citation?
        var claimIndices: [Int] { citation?.claimIndices ?? Array(paper.claims.indices) }
        var id: Int { paper.id }
    }

    var page: Page = .overview
    private(set) var contents: ReportContents?
    private(set) var loadFailed = false
    var evidence: EvidencePresentation?
    var showsDelivery: Bool { page == .overview }

    var selectedPaper: ReportContents.Paper? {
        guard case .paper(let id) = page else { return nil }
        return contents?.papers.first { $0.id == id }
    }

    func load(report: ReportRecordV1, workspaceRoot: URL, expectedSHA256: String? = nil) async {
        let task = Task.detached(priority: .userInitiated) {
            try ReportContents.load(report: report, workspaceRoot: workspaceRoot, expectedSHA256: expectedSHA256)
        }
        do {
            let value = try await task.value
            guard !Task.isCancelled else { return }
            contents = value
            loadFailed = false
        } catch {
            guard !Task.isCancelled else { return }
            contents = nil
            loadFailed = true
        }
    }

    func openPaper(_ id: Int) {
        guard contents?.papers.contains(where: { $0.id == id }) == true else { return }
        page = .paper(id)
        evidence = nil
    }

    func openLedgerEntry(_ entry: PaperLedgerEntry) {
        guard let index = entry.paperIndex,
              let paper = contents?.papers.first(where: { $0.id == index }),
              let sourceURL = paper.sourceURL,
              sourceURL == URL(string: entry.sourceURL) else { return }
        if let claimIndex = entry.evidenceClaimIndex {
            guard entry.evidence, paper.claims.indices.contains(claimIndex) else { return }
        }
        openPaper(index)
        if entry.evidence { revealEvidence(claimIndex: entry.evidenceClaimIndex) }
    }

    func revealEvidence(claimIndex: Int? = nil) {
        guard let paper = selectedPaper, !paper.claims.isEmpty else { return }
        if let claimIndex, !paper.claims.indices.contains(claimIndex) { return }
        evidence = .init(paper: paper, claimIndex: claimIndex)
    }

    func back() { page = .overview; evidence = nil }
}
