import Foundation
import Observation
import ResearchRadarCore

enum EvidenceButton: Hashable {
    case toolbar
    case citation(Int)
    case comparison(Int, Int)
}

@MainActor @Observable final class ReportBrowserModel {
    enum Page: Hashable { case overview, paper(Int), fullReport }
    struct EvidencePresentation: Identifiable {
        let paper: ReportContents.Paper
        let claimIndex: Int?
        var citation: ReportContents.Citation?
        var claimIndices: [Int] { citation?.claimIndices ?? Array(paper.claims.indices) }
        var id: Int { paper.id }
    }

    var page: Page = .overview {
        didSet { evidence = nil }
    }
    private(set) var contents: ReportContents?
    private(set) var loadFailed = false
    var evidence: EvidencePresentation?
    private(set) var evidenceOrigin: EvidenceButton = .toolbar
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
            if report.isPaper { openPaper(0) }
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
    }

    func openPreview(at index: Int, titles: [String]) {
        // The summary omits untitled entries. Only use its position after validating the full directory.
        guard let papers = contents?.papers, papers.indices.contains(index),
              papers.map({ $0.title.trimmingCharacters(in: .whitespacesAndNewlines) }) == titles
        else { return }
        openPaper(papers[index].id)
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

    func revealCitation(_ citation: ReportContents.Citation, from origin: EvidenceButton) {
        guard let paper = selectedPaper else { return }
        evidenceOrigin = origin
        evidence = .init(paper: paper, claimIndex: nil, citation: citation)
    }

    func revealEvidence(claimIndex: Int? = nil) {
        guard let paper = selectedPaper, !paper.claims.isEmpty else { return }
        if let claimIndex, !paper.claims.indices.contains(claimIndex) { return }
        evidenceOrigin = .toolbar
        evidence = .init(paper: paper, claimIndex: claimIndex)
    }

    func back() { page = .overview }
}
