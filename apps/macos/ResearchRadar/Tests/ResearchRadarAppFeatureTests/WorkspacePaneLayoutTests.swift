import AppKit
import ResearchRadarCore
import SwiftUI
import Testing
@testable import ResearchRadarAppFeature

@MainActor struct WorkspacePaneLayoutTests {
    @Test(arguments: SettingsPane.allCases, [AppLanguagePreference.english, .simplifiedChinese])
    func groupedFormsFillSpaceBelowPicker(pane: SettingsPane, language: AppLanguagePreference) async throws {
        _ = NSApplication.shared
        let root = try task3Root()
        defer { task3Trash(root) }
        let config = AppConfigurationDefaults.make(workspaceRoot: root.appending(path: "workspace"), codexExecutable: nil)
        let store = AppStore(configuration: config,
            runtime: .init(onboardingStep: .complete, updatedAt: Date()),
            appSupportRoot: root, secretStore: AdmissionSecrets())
        let localization = LocalizationStore(preference: language)
        if pane == .maintenance { store.performAction { throw AppStoreError.invalidTopic } }
        let content = WorkspaceSettingsView(store: store, localization: localization, pane: .constant(pane))
        let host = NSHostingView(rootView: content)
        host.sizingOptions = []
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 680, height: 520),
            styleMask: [.titled], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        window.contentView = host
        window.orderBack(nil)
        defer { window.orderOut(nil); window.close() }
        try await Task.sleep(for: .milliseconds(250))
        host.layoutSubtreeIfNeeded()
        if pane == .maintenance { #expect(store.lastErrorCode == "topic_invalid") }
        let scroll = try #require(reportViewDescendants(host).compactMap { $0 as? NSScrollView }
            .max(by: { $0.bounds.width < $1.bounds.width }))
        let frame = scroll.convert(scroll.bounds, to: host)
        #expect(abs(frame.minX) <= 1)
        #expect(abs(frame.maxX - host.bounds.maxX) <= 1)
        #expect(abs(host.isFlipped ? frame.maxY - host.bounds.maxY : frame.minY) <= 1)

        // The title and picker have their own rows; the form should take all additional height.
        let originalHeight = host.bounds.height
        window.setContentSize(NSSize(width: host.bounds.width, height: originalHeight + 180))
        host.layoutSubtreeIfNeeded()
        let resized = scroll.convert(scroll.bounds, to: host)
        #expect(abs(resized.height - frame.height - 180) <= 1)
        #expect(abs(host.isFlipped ? resized.maxY - host.bounds.maxY : resized.minY) <= 1)
    }
}
