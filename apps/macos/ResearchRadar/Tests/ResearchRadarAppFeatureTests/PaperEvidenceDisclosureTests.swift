import AppKit
import Foundation
import ResearchRadarCore
import SwiftUI
import Testing
@testable import ResearchRadarAppFeature

@MainActor struct PaperEvidenceDisclosureTests {
    @Test func tableEvidenceSurvivesResizeAndRestoresItsButton() async throws {
        _ = NSApplication.shared
        let root = try task3Root(), fixture = try ReaderFixture()
        defer { task3Trash(root); task3Trash(fixture.workspaceRoot) }
        let table: [String: Any] = ["label": "Table 3", "page": 6, "claim_indices": [1],
            "columns": ["JGA"], "rows": [["headers": ["A"], "values": ["0.64"]]]]
        let data = paperDraft(overrides: [
            "claims": [["text": "A", "evidence": [["quote": "Setup"]]],
                       ["text": "B", "evidence": [["quote": "Comparison"]]]],
            "reader_explanation": ["experiment_interpretation": "Setup\n\nComparison"],
            "reader_citations": ["experiment_interpretation": [[0], [0, 1]]],
            "reader_attachments": ["experiment_interpretation": [[:], ["tables": [table]]]]
        ])
        let report = fixture.report
        try data.write(to: URL(fileURLWithPath: report.articleDraftPath))
        let browser = ReportBrowserModel()
        await browser.load(report: report, workspaceRoot: fixture.workspaceRoot)
        browser.openPaper(0)
        let store = AppStore(configuration: AppConfigurationDefaults.make(workspaceRoot: fixture.workspaceRoot,
            codexExecutable: nil), runtime: .init(windowMode: .full, updatedAt: Date()),
            appSupportRoot: root, secretStore: AdmissionSecrets())
        let host = NSHostingView(rootView: ReportBrowserView(store: store, report: report,
            localization: LocalizationStore(preference: .simplifiedChinese), presentation: WindowPresentationState(),
            back: {}, configure: {}, browser: browser))
        host.sizingOptions = []
        let wide = NSSize(width: 1120, height: 640)
        let window = NSWindow(contentRect: .init(origin: .zero, size: wide),
                              styleMask: [.titled, .resizable], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        window.contentView = host
        window.makeKeyAndOrderFront(nil)
        defer { window.orderOut(nil); window.close() }
        try await Task.sleep(for: .milliseconds(150))
        let blocks = try #require(browser.selectedPaper?.paragraphs.first { $0.key == "experiments" }?.blocks)
        let first = try #require(blocks.first?.citation)
        let last = try #require(blocks.last?.citation)
        let comparison = try #require(blocks.last?.attachments?.tables?.first?.evidence(in: last))
        browser.revealCitation(first, from: .citation(first.number))
        try await Task.sleep(for: .milliseconds(150))
        #expect(browser.evidence?.claimIndices == [0])
        #expect(window.attachedSheet == nil)
        #expect(reportViewDescendants(host).compactMap { $0 as? NSScrollView }.count >= 2)
        browser.revealCitation(comparison, from: .comparison(last.number, 0))
        window.setContentSize(.init(width: 650, height: 640))
        try await Task.sleep(for: .milliseconds(500))
        #expect(window.attachedSheet != nil)
        #expect(browser.evidence?.claimIndices == [1])
        window.setContentSize(wide)
        try await Task.sleep(for: .milliseconds(500))
        #expect(window.attachedSheet == nil)
        #expect(browser.evidence?.claimIndices == [1])
        window.sendEvent(try evidenceKeyEvent(.keyDown, in: window, characters: "\u{1b}", keyCode: 53))
        try await Task.sleep(for: .milliseconds(150))
        #expect(browser.evidence?.id == nil)
        for type in [NSEvent.EventType.keyDown, .keyUp] {
            window.sendEvent(try evidenceKeyEvent(type, in: window, characters: " ", keyCode: 49))
        }
        try await Task.sleep(for: .milliseconds(150))
        #expect(browser.evidence?.claimIndices == [1])
    }

    @Test(arguments: [AppLanguagePreference.english, .simplifiedChinese], [false, true])
    func evidenceOpensSeparatelyAndPreservesReadingPosition(language: AppLanguagePreference, inline: Bool) async throws {
        _ = NSApplication.shared
        let root = try task3Root(), fixture = try ReaderFixture()
        defer { task3Trash(root); task3Trash(fixture.workspaceRoot) }
        let claims = (0..<36).map { index in
            ["text": "Saved claim \(index)", "evidence": [["source_url": "https://example.org/paper",
                "quote": "Original quote \(index)", "location": "Page \(index + 1)"]]] as [String: Any]
        }
        let data = paperDraft(overrides: [
            "title": String(repeating: "Intent-Driven Memory Selection for Goal-Oriented Multi-Session LLM Agents ", count: 3),
            "claims": claims, "reader_explanation": [
            "problem_walkthrough": Array(repeating: "A saved paragraph. 已有正文。", count: 30).joined(separator: "\n\n")
        ], "reader_citations": ["problem_walkthrough": Array(repeating: [2, 35], count: 30)]])
        let path = URL(fileURLWithPath: fixture.report.articleDraftPath)
        try data.write(to: path)
        let browser = ReportBrowserModel()
        await browser.load(report: fixture.report, workspaceRoot: fixture.workspaceRoot)
        browser.openPaper(0)
        let store = AppStore(configuration: AppConfigurationDefaults.make(workspaceRoot: fixture.workspaceRoot,
            codexExecutable: nil), runtime: .init(windowMode: .full, updatedAt: Date()),
            appSupportRoot: root, secretStore: AdmissionSecrets())
        let host = NSHostingView(rootView: ReportBrowserView(store: store, report: fixture.report,
            localization: LocalizationStore(preference: language), presentation: WindowPresentationState(),
            back: {}, configure: {}, browser: browser))
        host.sizingOptions = []
        let window = NSWindow(contentRect: .init(x: 0, y: 0, width: 540, height: 520),
            styleMask: [.titled], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false; window.contentView = host; window.makeKeyAndOrderFront(nil)
        defer { window.orderOut(nil); window.close() }
        for _ in 0..<50 {
            await Task.yield(); host.layoutSubtreeIfNeeded()
            if readingScrollView(host)?.documentView != nil { break }
            try await Task.sleep(for: .milliseconds(20))
        }
        #expect(browser.evidence == nil)
        let reader = try #require(readingScrollView(host))
        reader.contentView.scroll(to: NSPoint(x: 0, y: 300))
        reader.reflectScrolledClipView(reader.contentView)
        let readingOffset = reader.contentView.bounds.minY
        #expect(readingOffset > 0)
        if inline {
            let paper = try #require(browser.selectedPaper)
            let citation = try #require(paper.paragraphs.flatMap(\.blocks).compactMap(\.citation).first { $0.number == 6 })
            browser.revealCitation(citation, from: .citation(citation.number))
        } else {
            browser.revealEvidence()
        }
        for _ in 0..<50 {
            if window.attachedSheet != nil { break }
            try await Task.sleep(for: .milliseconds(20))
        }
        let sheet = try #require(window.attachedSheet)
        #expect(browser.evidence?.claimIndex == nil)
        #expect(readingScrollView(host) === reader)
        #expect(abs(reader.contentView.bounds.minY - readingOffset) < 1)
        try sendEvidenceEscape(to: sheet)
        for _ in 0..<50 {
            if window.attachedSheet == nil { break }
            try await Task.sleep(for: .milliseconds(20))
        }
        #expect(window.attachedSheet == nil)
        #expect(browser.evidence == nil)
        #expect(abs(reader.contentView.bounds.minY - readingOffset) < 1)
        host.layoutSubtreeIfNeeded()
        await Task.yield()
        // Space should activate the same evidence control, not scroll or show unrelated claims.
        for type in [NSEvent.EventType.keyDown, .keyUp] {
            window.sendEvent(try evidenceKeyEvent(type, in: window, characters: " ", keyCode: 49))
        }
        for _ in 0..<50 {
            if window.attachedSheet != nil { break }
            try await Task.sleep(for: .milliseconds(20))
        }
        let reopened = try #require(window.attachedSheet, "Space must activate the focused Evidence button.")
        #expect(browser.evidence?.citation?.number == (inline ? 6 : nil))
        if inline { #expect(browser.evidence?.claimIndices == [2, 35]) }
        #expect(abs(reader.contentView.bounds.minY - readingOffset) < 1)
        try sendEvidenceEscape(to: reopened)
        for _ in 0..<50 {
            if window.attachedSheet == nil { break }
            try await Task.sleep(for: .milliseconds(20))
        }
        #expect(window.attachedSheet == nil)
        #expect(browser.selectedPaper?.id == 0)
        #expect(browser.selectedPaper?.claims.count == 36)
        #expect(browser.selectedPaper?.claims[0].evidence[0].quote == "Original quote 0")
        #expect(try Data(contentsOf: path) == data)
    }
}

@MainActor func sendEvidenceEscape(to sheet: NSWindow) throws {
    NSApplication.shared.sendEvent(try evidenceKeyEvent(.keyDown, in: sheet, characters: "\u{1b}", keyCode: 53))
}

@MainActor private func evidenceKeyEvent(
    _ type: NSEvent.EventType, in window: NSWindow, characters: String, keyCode: UInt16
) throws -> NSEvent {
    try #require(NSEvent.keyEvent(with: type, location: .zero, modifierFlags: [],
        timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: window.windowNumber, context: nil,
        characters: characters, charactersIgnoringModifiers: characters, isARepeat: false, keyCode: keyCode))
}

@MainActor private func readingScrollView(_ host: NSView) -> NSScrollView? {
    reportViewDescendants(host).compactMap { $0 as? NSScrollView }.first
}
