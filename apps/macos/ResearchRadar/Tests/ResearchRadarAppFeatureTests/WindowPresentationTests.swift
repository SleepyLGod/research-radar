import AppKit
import ResearchRadarCore
import SwiftUI
import Testing
import WebKit
@testable import ResearchRadarAppFeature

@MainActor @Suite struct WindowPresentationTests {
    @Test func openingWorkspaceCancelsPendingCompactConfirmation() async throws {
        _ = NSApplication.shared
        let coordinator = WindowCoordinator { AnyView(Text("Offline confirmation")) }
        let panel = coordinator.window
        panel.orderFront(nil)
        defer { coordinator.close() }
        let alert = NSAlert()
        alert.addButton(withTitle: "Run again")
        alert.addButton(withTitle: "Cancel")
        var response: NSApplication.ModalResponse?
        alert.beginSheetModal(for: panel) { response = $0 }
        try #require(panel.attachedSheet != nil)

        coordinator.present(mode: .full, activate: true)
        for _ in 0..<50 where response == nil {
            try await Task.sleep(for: .milliseconds(20))
        }
        #expect(response == .cancel)
        #expect(panel.attachedSheet == nil)
        #expect(coordinator.window.isVisible)
    }

    @Test(arguments: [CGFloat(0), CGFloat(30)])
    func panelWaitsForAnchorToReachScreen(initialHeight: CGFloat) async throws {
        _ = NSApplication.shared
        let screen = try #require(NSScreen.main)
        let anchorWindow = NSWindow(contentRect: NSRect(x: screen.frame.minX, y: screen.frame.minY - 50,
            width: 38, height: initialHeight), styleMask: .borderless, backing: .buffered, defer: false)
        anchorWindow.isReleasedWhenClosed = false
        let anchor = NSView(frame: NSRect(x: 0, y: 0, width: 22, height: 27))
        anchorWindow.contentView = anchor
        anchorWindow.orderFront(nil)
        let coordinator = WindowCoordinator { AnyView(Text("Offline anchor check")) }
        coordinator.attach(to: anchor)
        var visibility: [Bool] = []
        coordinator.onVisibilityChange = { visibility.append($0) }
        defer { coordinator.close(); anchorWindow.close() }

        coordinator.show()
        #expect(!coordinator.window.isVisible)
        #expect(!visibility.contains(true))
        anchorWindow.setFrame(NSRect(x: screen.frame.midX, y: screen.frame.maxY - 30,
            width: 38, height: 30), display: false)
        try await Task.sleep(for: .milliseconds(250))
        #expect(coordinator.window.isVisible)
        #expect(visibility == [true])
        let firstFrame = coordinator.window.frame
        anchorWindow.setFrameOrigin(NSPoint(x: screen.frame.maxX - 60, y: screen.frame.maxY - 30))
        try await Task.sleep(for: .milliseconds(100))
        #expect(coordinator.window.frame != firstFrame)
        #expect(screen.visibleFrame.contains(coordinator.window.frame))
        try sendEvidenceEscape(to: coordinator.window)
        #expect(!coordinator.window.isVisible && visibility.last == false)
        coordinator.toggle()
        #expect(coordinator.window.isVisible && visibility.last == true)
    }

    @Test(arguments: [false, true])
    func closingWhileAnchorIsOffscreenCancelsPendingPresentation(usingToggle: Bool) async throws {
        _ = NSApplication.shared
        let screen = try #require(NSScreen.main)
        let anchorWindow = NSWindow(contentRect: NSRect(x: screen.frame.minX, y: screen.frame.minY - 50,
            width: 38, height: 30), styleMask: .borderless, backing: .buffered, defer: false)
        anchorWindow.isReleasedWhenClosed = false
        let anchor = NSView(frame: NSRect(x: 0, y: 0, width: 22, height: 27))
        anchorWindow.contentView = anchor
        anchorWindow.orderFront(nil)
        let coordinator = WindowCoordinator { AnyView(Text("Offline cancellation check")) }
        coordinator.attach(to: anchor)
        defer { coordinator.close(); anchorWindow.close() }

        coordinator.show()
        if usingToggle { coordinator.toggle() } else { coordinator.close() }
        anchorWindow.setFrameOrigin(NSPoint(x: screen.frame.midX, y: screen.frame.maxY - 30))
        try await Task.sleep(for: .milliseconds(250))
        #expect(!coordinator.window.isVisible)
    }

    @Test func reportPreviewsDoNotPreloadReaderInsideRetainedWorkspace() async throws {
        _ = NSApplication.shared
        let root = try task3Root()
        let fixture = try ReaderFixture()
        defer { task3Trash(root); task3Trash(fixture.workspaceRoot) }
        var config = AppConfigurationDefaults.make(workspaceRoot: fixture.workspaceRoot, codexExecutable: nil)
        config.topics = [.init(id: "reader", displayName: "Reader", researchFocus: "Offline",
            queries: ["offline"], paperQueries: ["offline"], reportLanguage: .english)]
        let report = fixture.report
        let store = AppStore(configuration: config, reportSnapshot: .init(reports: [report]),
            runtime: .init(onboardingStep: .complete, windowMode: .full,
                selectedTopicID: "reader", updatedAt: Date()),
            appSupportRoot: root, secretStore: AdmissionSecrets())
        store.selectReport(report.id)
        let host = NSHostingView(rootView: ResearchRadarRootView(store: store,
            localization: LocalizationStore(preference: .english)))
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 900, height: 660),
            styleMask: [.titled], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        window.contentView = host
        window.orderBack(nil)
        defer { window.orderOut(nil); window.close() }
        func descendants(_ view: NSView) -> [NSView] {
            [view] + view.subviews.flatMap { descendants($0) }
        }
        try await Task.sleep(for: .milliseconds(200))
        #expect(!descendants(host).contains(where: { $0 is WKWebView }))

        try store.setWindowMode(.compact)
        try await Task.sleep(for: .milliseconds(200))
        #expect(!descendants(host).contains(where: { $0 is WKWebView }))
        #expect(store.selectedReportID == report.id)
        #expect(try Data(contentsOf: fixture.root.appending(path: "wechat.html")) == Data(fixture.html.utf8))
    }

    @Test func compactModeRemovesHiddenSidebarFromKeyboardNavigation() async throws {
        _ = NSApplication.shared
        let root = try task3Root()
        defer { task3Trash(root) }
        let store = task3Store(root: root)
        try store.setWindowMode(.full)
        let presentation = WindowPresentationState()
        let host = NSHostingView(rootView: ResearchRadarRootView(store: store,
            localization: LocalizationStore(preference: .english), presentation: presentation))
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 900, height: 660),
            styleMask: [.titled], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        window.contentView = host
        window.orderBack(nil)
        defer { window.orderOut(nil); window.close() }
        func descendants(_ view: NSView) -> [NSView] {
            [view] + view.subviews.flatMap { descendants($0) }
        }
        try await Task.sleep(for: .milliseconds(250))
        host.layoutSubtreeIfNeeded()
        let sidebar = try #require(descendants(host).compactMap { $0 as? NSOutlineView }.first)
        #expect(sidebar.canBecomeKeyView)

        try store.setWindowMode(.compact)
        try await Task.sleep(for: .milliseconds(250))
        host.layoutSubtreeIfNeeded()
        #expect(!sidebar.canBecomeKeyView)

        try store.setWindowMode(.full)
        try await Task.sleep(for: .milliseconds(250))
        host.layoutSubtreeIfNeeded()
        #expect(descendants(host).contains { $0 === sidebar })
        #expect(sidebar.canBecomeKeyView)
    }

    @Test func presentingSettingsAndChangingLanguageOrModeNeverReadsSecrets() async throws {
        _ = NSApplication.shared
        let root = try task3Root()
        defer { task3Trash(root) }
        var config = AppConfigurationDefaults.make(workspaceRoot: root.appending(path: "workspace"), codexExecutable: nil)
        config.topics = [TopicRecordV1(id: "memory", displayName: "Memory", researchFocus: "Recall",
            queries: ["memory"], paperQueries: ["memory"], reportLanguage: .english)]
        // This dependency records a test failure on every value read, not on metadata queries.
        let store = AppStore(configuration: config, runtime: .init(updatedAt: Date()),
            appSupportRoot: root, secretStore: AdmissionSecrets())
        let localization = LocalizationStore(preference: .english)
        let presentation = WindowPresentationState()
        let host = NSHostingView(rootView: ResearchRadarRootView(
            store: store, localization: localization, presentation: presentation))
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 900, height: 660),
            styleMask: [.titled], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        window.contentView = host
        window.orderBack(nil)
        defer { window.orderOut(nil); window.close() }
        for language: AppLanguagePreference in [.english, .simplifiedChinese] {
            try store.setUILanguage(language)
            localization.preference = language
            for mode: WindowMode in [.full, .compact, .full] {
                try store.setWindowMode(mode)
                presentation.requestedSection = .settings
                presentation.isVisible = true
                try await Task.sleep(for: .milliseconds(150))
                host.layoutSubtreeIfNeeded()
                presentation.isVisible = false
            }
        }
    }

    @Test func productionRootKeepsContentAndRemembersWorkspaceAfterModeTransitions() async throws {
        _ = NSApplication.shared
        let root = try task3Root()
        defer { task3Trash(root) }
        let store = task3Store(root: root)
        try store.setWindowMode(.full)
        let localization = LocalizationStore(preference: .english)
        let presentation = WindowPresentationState()
        let coordinator = WindowCoordinator {
            AnyView(ResearchRadarRootView(store: store, localization: localization, presentation: presentation))
        }
        let originalHost = coordinator.contentView
        let panel = coordinator.window
        presentation.requestedSection = .reports
        let screen = try #require(NSScreen.main)
        let owner = NSWindow(contentRect: NSRect(x: screen.frame.maxX - 90, y: screen.frame.maxY - 25,
            width: 25, height: 25), styleMask: .borderless, backing: .buffered, defer: false)
        owner.isReleasedWhenClosed = false
        owner.orderFront(nil)
        coordinator.attach(to: try #require(owner.contentView))
        defer { coordinator.close(); owner.close() }

        coordinator.present(mode: .full)
        coordinator.show()
        let workspace = coordinator.window
        #expect(workspace !== panel && workspace.isVisible && !panel.isVisible)
        #expect(workspace.styleMask.contains(.resizable))
        #expect(screen.visibleFrame.contains(workspace.frame))
        workspace.setContentSize(NSSize(width: 760, height: 490))
        workspace.setFrameOrigin(NSPoint(x: screen.visibleFrame.minX + 20, y: screen.visibleFrame.minY + 20))
        let resized = workspace.frame
        for mode: WindowMode in [.compact, .full, .compact, .full] {
            try store.setWindowMode(mode)
            coordinator.present(mode: mode)
            try await Task.sleep(for: .milliseconds(100))
            originalHost.layoutSubtreeIfNeeded()
            #expect(coordinator.contentView === originalHost)
            #expect(coordinator.window.contentView === originalHost)
            #expect(panel.isVisible == (mode == .compact))
            #expect(workspace.isVisible == (mode == .full))
            #expect(screen.visibleFrame.contains(coordinator.window.frame))
            if mode == .full {
                #expect(workspace.frame == resized)
                let sidebar = try #require(reportViewDescendants(originalHost).compactMap { $0 as? NSOutlineView }.first)
                #expect(sidebar.selectedRow == WorkspaceSection.allCases.firstIndex(of: .reports))
            } else {
                #expect(panel.frame.size == NSSize(width: 400, height: 480))
            }
        }
        coordinator.close()
        coordinator.show()
        #expect(coordinator.window.frame == resized)
    }

    @Test func notificationCanOpenWorkspaceWithoutShowingTheHiddenPanel() {
        _ = NSApplication.shared
        let coordinator = WindowCoordinator { AnyView(Text("Offline notification")) }
        defer { coordinator.close() }
        let panel = coordinator.window
        var shown: [NSWindow] = []
        coordinator.onVisibilityChange = { [weak coordinator] visible in
            if visible, let coordinator { shown.append(coordinator.window) }
        }
        coordinator.present(mode: .full, activate: true)
        coordinator.present(mode: .full)
        #expect(shown == [coordinator.window])
        #expect(!panel.isVisible && panel !== coordinator.window)
        coordinator.close()
        coordinator.present(mode: .full, activate: true)
        #expect(coordinator.window.isVisible)
    }

    @Test func panelAndWorkspaceStayWithinDifferentVisibleFrames() {
        let previous = NSRect(x: 120, y: 60, width: 900, height: 680)
        for screen in [NSRect(x: -1440, y: -100, width: 1440, height: 840),
                       NSRect(x: 40, y: 920, width: 820, height: 550)] {
            let anchor = NSRect(x: screen.maxX - 24, y: screen.maxY, width: 24, height: 22)
            let panel = WindowCoordinator.panelFrame(anchor: anchor, visible: screen)
            #expect(screen.contains(panel))
            #expect(panel.maxX == screen.maxX - 8 && panel.maxY == screen.maxY - 6)
            #expect(screen.contains(WindowCoordinator.fitted(previous, in: screen)))
        }
    }

    @Test(.enabled(if: NSScreen.screens.count > 1))
    func movingWorkspaceThenCollapsingAndReopeningStaysOnSameDisplay() async throws {
        _ = NSApplication.shared
        let first = try #require(NSScreen.main)
        let other = try #require(NSScreen.screens.first { $0 != first })
        let owner = NSWindow(contentRect: NSRect(x: first.frame.midX, y: first.frame.maxY - 25,
            width: 25, height: 25), styleMask: .borderless, backing: .buffered, defer: false)
        owner.isReleasedWhenClosed = false
        owner.orderFront(nil)
        let coordinator = WindowCoordinator { AnyView(Text("Offline display test")) }
        coordinator.attach(to: try #require(owner.contentView))
        defer { coordinator.close(); owner.close() }
        coordinator.show()
        #expect(coordinator.window.screen == first)
        coordinator.present(mode: .full)
        for display in [other, first] {
            let bounds = display.visibleFrame
            let moved = NSRect(x: bounds.minX + 24, y: bounds.minY + 24, width: 760, height: 538)
            coordinator.window.setFrame(moved, display: true)
            try await Task.sleep(for: .milliseconds(150))
            #expect(coordinator.window.screen == display)
            coordinator.present(mode: .compact)
            try await Task.sleep(for: .milliseconds(150))
            #expect(coordinator.window.screen == display && bounds.contains(coordinator.window.frame))
            owner.setFrameOrigin(NSPoint(x: owner.frame.minX + 10, y: owner.frame.minY))
            try await Task.sleep(for: .milliseconds(100))
            #expect(coordinator.window.screen == display)
            coordinator.present(mode: .full)
            try await Task.sleep(for: .milliseconds(150))
            #expect(coordinator.window.screen == display && coordinator.window.frame == moved)
            coordinator.close()
            coordinator.toggle()
            #expect(coordinator.window.screen == display && coordinator.window.frame == moved)
        }
    }

    @Test func closingWindowReleasesVisibilityWithoutDestroyingContent() {
        let coordinator = WindowCoordinator { AnyView(Text("ResearchRadar")) }
        var visible = true
        coordinator.onVisibilityChange = { visible = $0 }
        let content = coordinator.contentView
        coordinator.close()
        #expect(!visible)
        #expect(coordinator.contentView === content)
    }
}
