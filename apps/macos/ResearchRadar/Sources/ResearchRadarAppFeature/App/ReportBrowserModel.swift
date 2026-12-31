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

    var methodExpanded = false
    var page: Page = .overview {
        didSet {
            evidence = nil
            if page != oldValue { methodExpanded = false }
        }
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
        guard let papers = contents?.papers else { return }
        let paper: ReportContents.Paper
        var claimIndex: Int?
        if let pointer = entry.evidencePointer {
            // The ledger coalesces repeated readings of a version. Only the snapshot
            // identifies the exact deep-read section and claim in this report.
            guard entry.evidence, let slash = pointer.lastIndex(of: "/"),
                  let index = Int(pointer[pointer.index(after: slash)...]),
                  let match = papers.first(where: { $0.claimsPath == pointer[..<slash] }),
                  match.claims.indices.contains(index) else { return }
            paper = match
            claimIndex = index
        } else {
            guard let match = papers.first(where: { $0.id == entry.paperIndex }) else { return }
            paper = match
        }
        guard paper.source?.matches(entry.sourceURL) == true else { return }
        openPaper(paper.id)
        guard entry.evidence else { return }
        revealEvidence(claimIndex: claimIndex)
        guard let claimIndex else { return }
        for paragraph in paper.paragraphs {
            if let citation = paragraph.blocks.lazy.compactMap(\.citation).first(where: { $0.claimIndices.contains(claimIndex) }) {
                if paragraph.key == "method" { methodExpanded = true }
                evidenceOrigin = .citation(citation.number)
                evidence?.citation = .init(number: citation.number, claimIndices: [claimIndex])
                return
            }
        }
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
