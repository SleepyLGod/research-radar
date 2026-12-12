import AppKit
import Foundation
import ResearchRadarCore
import SwiftUI
import Testing
@testable import ResearchRadarAppFeature

@MainActor struct PaperEvidenceDisclosureTests {
    @Test(arguments: [AppLanguagePreference.english, .simplifiedChinese])
    func evidenceOpensSeparatelyAndPreservesReadingPosition(language: AppLanguagePreference) async throws {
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
            "problem_walkthrough": String(repeating: "A saved paragraph. 已有正文。\n\n", count: 80)
        ]])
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
        browser.revealEvidence()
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
        // Space should activate the restored Evidence button, not scroll the article.
        for type in [NSEvent.EventType.keyDown, .keyUp] {
            window.sendEvent(try evidenceKeyEvent(type, in: window, characters: " ", keyCode: 49))
        }
        for _ in 0..<50 {
            if window.attachedSheet != nil { break }
            try await Task.sleep(for: .milliseconds(20))
        }
        let reopened = try #require(window.attachedSheet, "Space must activate the focused Evidence button.")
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
