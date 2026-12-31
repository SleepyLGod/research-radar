import AppKit
import CryptoKit
import Foundation
import ResearchRadarCore
import SwiftUI
import Testing
@testable import ResearchRadarAppFeature

@MainActor @Suite struct KnowledgeEvidenceNavigationTests {
    @Test func sectionLocationsKeepTheirLabelButAlsoContributeAPage() {
        let location = "Section 4.2, page 7"
        #expect(location.evidencePage == 7)
        #expect(LocalizationStore(preference: .simplifiedChinese).evidenceLocation(location) == location)
        #expect("Section 4, after Table 4".evidencePage == nil)
    }

    @Test func localEvidenceRequiresTheFullPDFDigestWithoutExposingALink() async throws {
        let fixture = try ReaderFixture()
        defer { task3Trash(fixture.workspaceRoot) }
        let prefix = "urn:sha256:" + String(repeating: "a", count: 63)
        let report = fixture.report
        try paperDraft(link: prefix + "0").write(to: URL(fileURLWithPath: report.articleDraftPath))
        let browser = ReportBrowserModel()
        await browser.load(report: report, workspaceRoot: fixture.workspaceRoot)
        let pointer = "/sections/0/metadata/deep_reads/0/claims/0"
        browser.openLedgerEntry(.init(reportID: report.id, paperIndex: 0,
            sourceURL: prefix + "1", evidence: true, evidencePointer: pointer))
        #expect(browser.evidence == nil)
        browser.openLedgerEntry(.init(reportID: report.id, paperIndex: 0,
            sourceURL: prefix + "0", evidence: true, evidencePointer: pointer))
        let target = try #require(browser.evidence)
        #expect(target.claimIndex == 0)
        #expect(target.paper.sourceURL == nil)
        #expect(target.paper.claims[0].evidence[0].url == nil)
    }

    @Test(arguments: [0, 1])
    func exactClaimSurvivesPaperLocalPointerAndNavigationReset(claim: Int) async throws {
        let fixture = try ReaderFixture()
        defer { task3Trash(fixture.workspaceRoot) }
        let report = fixture.report
        let claims: [[String: Any]] = (0..<2).map { index in
            ["text": "Saved claim \(index)", "evidence": [["source_url": "https://example.org/paper",
                "quote": "Original quote \(index)", "location": "Page \(index + 1)"]]]
        }
        let data = paperDraft(overrides: [
            "claims": claims,
            "reader_explanation": ["experiment_interpretation": "Result", "solution_walkthrough": "Method"],
            "reader_citations": ["experiment_interpretation": [[0]], "solution_walkthrough": [[1]]]
        ])
        try data.write(to: URL(fileURLWithPath: report.articleDraftPath))
        let browser = ReportBrowserModel()
        await browser.load(report: report, workspaceRoot: fixture.workspaceRoot)
        let reference = try evidenceReference(report: report, data: data, claim: claim)
        let occurrence = PaperOccurrenceV1(occurrenceID: "original", reportID: report.id,
            reportDate: report.reportDate, version: "v2", sourceURL: "https://example.org/paper",
            title: "第一篇 Paper A", paperIndex: 0)
        var navigation = WorkspaceNavigation()
        navigation.openKnowledgeEvidence(.init(occurrence: occurrence, reference: reference))
        let entry = try #require(navigation.ledgerEntry)
        browser.openLedgerEntry(entry)
        #expect(browser.evidence?.paper.id == 0 && browser.evidence?.claimIndex == claim)
        #expect(browser.evidenceOrigin == .citation(claim + 1))
        #expect(browser.evidence?.citation?.number == claim + 1)
        #expect(browser.evidence?.claimIndices == [claim])
        #expect(browser.methodExpanded == (claim == 1))
        browser.methodExpanded = true
        browser.openLedgerEntry(entry)
        #expect(browser.methodExpanded)
        browser.openPaper(1)
        #expect(!browser.methodExpanded)
        #expect(browser.evidence == nil)
        browser.back()
        #expect(browser.page == .overview)
        browser.openLedgerEntry(.init(reportID: report.id, paperIndex: 0,
            sourceURL: occurrence.sourceURL, evidence: true))
        #expect(browser.evidence?.paper.id == 0 && browser.evidence?.claimIndex == nil)
    }

    @Test func repeatedReadingUsesTheReferencedSectionNotTheFirstLedgerOccurrence() async throws {
        let fixture = try ReaderFixture()
        defer { task3Trash(fixture.workspaceRoot) }
        let report = fixture.report, url = "https://example.org/paper"
        let sections = ["Different claim", "Saved claim 0"].map { text in
            ["metadata": ["kind": "deep_reads", "deep_reads": [
                ["title": "Paper", "source": ["url": url, "version": "v2"],
                 "claims": [["text": text, "evidence": [["source_url": url, "quote": "Original quote 0", "location": "Page 1"]]]]]
            ]] as [String: Any]]
        }
        let data = try JSONSerialization.data(withJSONObject: ["topic_id": report.topicID, "sections": sections])
        try data.write(to: URL(fileURLWithPath: report.articleDraftPath))
        let reference = try evidenceReference(report: report, data: data, claim: 0, section: 1)
        let occurrence = PaperOccurrenceV1(occurrenceID: "first", reportID: report.id,
            reportDate: report.reportDate, version: "v2", sourceURL: url, title: "Paper", paperIndex: 0)
        var navigation = WorkspaceNavigation()
        navigation.openKnowledgeEvidence(.init(occurrence: occurrence, reference: reference))
        let browser = ReportBrowserModel()
        await browser.load(report: report, workspaceRoot: fixture.workspaceRoot, expectedSHA256: reference.reportSHA256)
        browser.openLedgerEntry(try #require(navigation.ledgerEntry))
        #expect(browser.evidence?.paper.claims.first?.text == reference.text)
    }

    @Test(arguments: ["/sections/1/metadata/deep_reads/0/claims/0", "/sections/0/metadata/deep_reads/0/claims/1"])
    func invalidPointerDoesNotFallBackToTheWrongEvidence(pointer: String) async throws {
        let fixture = try ReaderFixture()
        defer { task3Trash(fixture.workspaceRoot) }
        let report = fixture.report
        try paperDraft().write(to: URL(fileURLWithPath: report.articleDraftPath))
        let browser = ReportBrowserModel()
        await browser.load(report: report, workspaceRoot: fixture.workspaceRoot)
        browser.openLedgerEntry(.init(reportID: report.id, paperIndex: 0,
            sourceURL: "https://example.org/paper", evidence: true, evidencePointer: pointer))
        #expect(browser.page == .overview && browser.evidence == nil)
    }

    @Test(arguments: [false, true], [false, true])
    func lateReferenceLandsOnItsClaimNotTheEvidenceSection(preloaded: Bool, withFigure: Bool) async throws {
        try await checkLastClaim(preloaded: preloaded, withFigure: withFigure, wide: false)
    }

    @Test func lateReferenceLandsOnItsClaimInTheSidePanel() async throws {
        try await checkLastClaim(preloaded: false, withFigure: true, wide: true)
    }

    private func checkLastClaim(preloaded: Bool, withFigure: Bool, wide: Bool) async throws {
        _ = NSApplication.shared
        let root = try task3Root(), fixture = try ReaderFixture()
        defer { task3Trash(root); task3Trash(fixture.workspaceRoot) }
        let report = fixture.report
        let claims = (0..<36).map { index in
            ["text": "Saved claim \(index)", "evidence": [["source_url": "https://example.org/paper",
                "quote": "Original quote \(index)", "location": "Page \(index + 1)"]]] as [String: Any]
        }
        let data = paperDraft(overrides: ["claims": claims,
            "reader_explanation": ["problem_walkthrough": String(repeating: "Saved explanation. 已有正文。\n\n", count: 60)],
            "figures": withFigure ? [["relative_path": "figures/pixel.png", "caption": "Existing offline figure"]] : []])
        try data.write(to: URL(fileURLWithPath: report.articleDraftPath))
        let reference = try evidenceReference(report: report, data: data, claim: 35)
        let occurrence = PaperOccurrenceV1(occurrenceID: "saved-occurrence", reportID: report.id,
            reportDate: report.reportDate, version: "v2", sourceURL: "https://example.org/paper",
            title: "第一篇 Paper A", paperIndex: 0)
        var navigation = WorkspaceNavigation()
        navigation.openKnowledgeEvidence(.init(occurrence: occurrence, reference: reference))
        let entry = try #require(navigation.ledgerEntry)
        let store = AppStore(configuration: AppConfigurationDefaults.make(workspaceRoot: fixture.workspaceRoot,
            codexExecutable: nil), runtime: .init(windowMode: .full, updatedAt: Date()),
            appSupportRoot: root, secretStore: AdmissionSecrets())
        let browser = ReportBrowserModel()
        if preloaded { await browser.load(report: report, workspaceRoot: fixture.workspaceRoot) }
        let screen = try #require(NSScreen.main)
        let anchorWindow = NSWindow(contentRect: .init(x: screen.frame.midX, y: screen.frame.maxY - 30, width: 22, height: 30),
            styleMask: .borderless, backing: .buffered, defer: false)
        anchorWindow.isReleasedWhenClosed = false
        let anchor = NSView(frame: .init(x: 0, y: 0, width: 22, height: 30))
        anchorWindow.contentView = anchor
        anchorWindow.orderFront(nil)
        let coordinator = WindowCoordinator {
            AnyView(ReportBrowserView(store: store, report: report,
                localization: LocalizationStore(preference: .simplifiedChinese), presentation: WindowPresentationState(),
                back: {}, configure: {}, browser: browser, ledgerEntry: entry))
        }
        coordinator.attach(to: anchor)
        coordinator.present(mode: .full)
        coordinator.window.setContentSize(.init(width: wide ? 1120 : 720, height: 660))
        coordinator.show()
        defer { coordinator.close(); anchorWindow.close() }
        let window = coordinator.window
        let host = coordinator.contentView
        var reachedTarget = false
        for _ in 0..<100 {
            await Task.yield(); host.layoutSubtreeIfNeeded()
            if let panel = wide ? host : window.attachedSheet?.contentView,
               let scroll = reportViewDescendants(panel).compactMap({ $0 as? NSScrollView }).last,
               let document = scroll.documentView {
                let visibleBottom = scroll.contentView.bounds.maxY
                reachedTarget = document.bounds.height > 1000 && abs(visibleBottom - document.bounds.height) <= 1
                if reachedTarget { break }
            }
            try await Task.sleep(for: .milliseconds(20))
        }
        // The last claim is several viewports below the section header: moving is not enough.
        #expect(browser.selectedPaper?.id == 0)
        #expect((window.attachedSheet == nil) == wide)
        #expect(reachedTarget, "The evidence view must scroll to the last claim, not just enter the list.")
        #expect(browser.evidence?.claimIndex == 35)
        let reader = try #require(reportViewDescendants(host).compactMap { $0 as? NSScrollView }.first)
        #expect(abs(reader.contentView.bounds.minY) < 1)
        if !preloaded && !withFigure {
            try sendEvidenceEscape(to: try #require(window.attachedSheet))
        } else {
            browser.evidence = nil
        }
        for _ in 0..<50 {
            if window.attachedSheet == nil { break }
            try await Task.sleep(for: .milliseconds(20))
        }
        #expect(window.attachedSheet == nil)
        #expect(browser.evidence == nil)
        #expect(coordinator.window.isVisible)
        #expect(try Data(contentsOf: URL(fileURLWithPath: report.articleDraftPath)) == data)
    }
}

private func evidenceReference(report: ReportRecordV1, data: Data, claim: Int, section: Int = 0) throws -> KnowledgeReferenceV1 {
    let value: [String: Any] = [
        "ref_id": String(repeating: "a", count: 64), "paper_key": String(repeating: "b", count: 64),
        "report_id": report.id.uuidString.lowercased(), "report_date": report.reportDate,
        "report_sha256": SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined(),
        "json_pointer": "/sections/\(section)/metadata/deep_reads/0/claims/\(claim)", "text": "Saved claim \(claim)",
        "evidence": [["source_url": "https://example.org/paper", "quote": "Original quote \(claim)", "location": "Page \(claim + 1)"]]
    ]
    return try JSONDecoder().decode(KnowledgeReferenceV1.self, from: JSONSerialization.data(withJSONObject: value))
}
