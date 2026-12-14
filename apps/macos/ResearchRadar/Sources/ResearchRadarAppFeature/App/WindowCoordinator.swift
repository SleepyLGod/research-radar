import AppKit
import SwiftUI
import ResearchRadarCore
import Observation

@MainActor @Observable
public final class WindowPresentationState {
    public var isVisible = true
    var requestedSection: WorkspaceSection?
    var settingsPane: SettingsPane = .general
    var requestedReportID: UUID?
    var requestedOccurrence: PaperOccurrenceV1?
    var notificationFallbackExpanded = false
    public init() {}

    func windowMode(saved: WindowMode) -> WindowMode { notificationFallbackExpanded ? .full : saved }

    func openReportNotification(jobID: UUID, store: AppStore) {
        var reportID: UUID?
        let saved = store.performAction { reportID = try store.openReportNotification(jobID: jobID) }
        if saved { store.showNotifiedResearchFailure(jobID: jobID) }
        notificationFallbackExpanded = !saved
        if saved, let reportID {
            requestedReportID = reportID
            requestedSection = .reports
        } else {
            openSettings(.maintenance)
        }
    }

    func openSettings(_ pane: SettingsPane) {
        requestedReportID = nil
        settingsPane = pane
        requestedSection = .settings
    }
}

private final class QuickPanel: NSPanel {
    override var canBecomeKey: Bool { true }
    override func cancelOperation(_ sender: Any?) { close() }
}

@MainActor
public final class WindowCoordinator: NSObject, NSWindowDelegate {
    public let contentView: NSView
    private let panel: QuickPanel
    private let workspace: NSWindow
    private weak var anchor: NSView?
    private var pending = false
    private var hasWorkspaceFrame = false
    private var mode: WindowMode = .compact
    public var window: NSWindow { mode == .compact ? panel : workspace }
    public var onVisibilityChange: ((Bool) -> Void)?

    public init(frameName: String? = nil, content: () -> AnyView) {
        let hosting = NSHostingView(rootView: content())
        hosting.sizingOptions = []
        hosting.wantsLayer = true
        contentView = hosting
        panel = QuickPanel(contentRect: NSRect(x: 0, y: 0, width: 400, height: 480),
                           styleMask: .borderless, backing: .buffered, defer: false)
        workspace = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 900, height: 660),
            styleMask: [.titled, .closable, .resizable, .miniaturizable], backing: .buffered, defer: false)
        super.init()
        for surface in [panel, workspace] {
            surface.isReleasedWhenClosed = false
            surface.delegate = self
            surface.title = "ResearchRadar"
        }
        panel.isOpaque = false
        panel.backgroundColor = .clear
        panel.hasShadow = true
        panel.level = .floating
        panel.hidesOnDeactivate = false
        panel.collectionBehavior = [.moveToActiveSpace, .fullScreenAuxiliary]
        workspace.contentMinSize = NSSize(width: 720, height: 480)
        if let frameName {
            hasWorkspaceFrame = workspace.setFrameUsingName(frameName)
            workspace.setFrameAutosaveName(frameName)
        }
        installContent()
        let center = NotificationCenter.default
        center.addObserver(self, selector: #selector(screenChanged),
            name: NSApplication.didChangeScreenParametersNotification, object: nil)
        center.addObserver(self, selector: #selector(deactivated),
            name: NSApplication.didResignActiveNotification, object: nil)
    }

    private func installContent() {
        contentView.layer?.cornerRadius = mode == .compact ? 16 : 0
        contentView.layer?.cornerCurve = .continuous
        contentView.layer?.masksToBounds = mode == .compact
        window.contentView = contentView
        contentView.frame = window.contentLayoutRect
    }

    public func attach(to anchor: NSView) {
        if self.anchor === anchor { return }
        self.anchor = anchor
        guard let owner = anchor.window else { return }
        for name in [NSWindow.didMoveNotification, NSWindow.didResizeNotification,
                     NSWindow.didChangeScreenNotification] {
            NotificationCenter.default.addObserver(self, selector: #selector(anchorChanged),
                name: name, object: owner)
        }
    }

    public func setAppearance(_ preference: AppAppearancePreference) {
        let appearance = preference.appKitAppearance
        NSApplication.shared.appearance = appearance
        panel.appearance = appearance
        workspace.appearance = appearance
        contentView.appearance = appearance
    }

    // Use screen coordinates throughout, including displays left of or above the primary.
    static func fitted(_ rect: NSRect, in visible: NSRect) -> NSRect {
        let width = min(rect.width, visible.width), height = min(rect.height, visible.height)
        return NSRect(x: min(max(rect.minX, visible.minX), visible.maxX - width),
                      y: min(max(rect.minY, visible.minY), visible.maxY - height),
                      width: width, height: height)
    }

    static func panelFrame(anchor: NSRect, visible: NSRect) -> NSRect {
        let bounds = visible.insetBy(dx: 8, dy: 6)
        return fitted(NSRect(x: anchor.midX - 200, y: min(anchor.minY - 6, bounds.maxY) - 480,
                             width: 400, height: 480), in: bounds)
    }

    private func positionPanel(on preferred: NSScreen? = nil) -> Bool {
        guard let anchor, let owner = anchor.window, let screen = preferred ?? owner.screen else { return false }
        let rect: NSRect
        if preferred != nil && owner.screen != screen {
            // Collapsing a workspace dragged to a different display must not switch displays.
            rect = NSRect(x: screen.visibleFrame.maxX, y: screen.visibleFrame.maxY, width: 0, height: 0)
        } else {
            guard !owner.frame.isEmpty, owner.frame.intersects(screen.frame) else { return false }
            rect = owner.convertToScreen(anchor.convert(anchor.bounds, to: nil))
        }
        panel.setFrame(Self.panelFrame(anchor: rect, visible: screen.visibleFrame), display: true)
        return true
    }

    private func positionWorkspace(on preferred: NSScreen? = nil) {
        let savedScreen = hasWorkspaceFrame ? workspace.screen : nil
        guard let screen = preferred ?? savedScreen ?? anchor?.window?.screen ?? NSScreen.main else { return }
        let bounds = screen.visibleFrame
        var frame = workspace.frame
        if savedScreen != screen || !frame.intersects(bounds) {
            frame.origin = NSPoint(x: bounds.midX - frame.width / 2, y: bounds.midY - frame.height / 2)
        }
        workspace.setFrame(Self.fitted(frame, in: bounds), display: true)
        hasWorkspaceFrame = true
    }

    @objc private func anchorChanged() {
        if pending { show() }
        else if panel.isVisible { _ = positionPanel(on: panel.screen) }
    }

    @objc private func screenChanged() {
        if workspace.isVisible { positionWorkspace() }
        else { anchorChanged() }
    }

    @objc private func deactivated() {
        if panel.isVisible && panel.attachedSheet == nil { close() }
    }

    public func show(on screen: NSScreen? = nil) {
        if mode == .compact {
            pending = !positionPanel(on: screen)
            guard !pending else { return }
        } else {
            positionWorkspace(on: screen)
        }
        NSApp.activate()
        if window.isMiniaturized { window.deminiaturize(nil) }
        window.makeKeyAndOrderFront(nil)
        if mode == .compact { panel.makeFirstResponder(nil) }
        onVisibilityChange?(true)
    }

    public func toggle() {
        if pending || (window.isVisible && !window.isMiniaturized && (mode == .compact || window.isKeyWindow)) {
            close()
        } else { show() }
    }

    public func close() {
        pending = false
        window.orderOut(nil)
        onVisibilityChange?(false)
    }

    public func windowWillClose(_ notification: Notification) {
        if notification.object as? NSWindow === window { onVisibilityChange?(false) }
    }

    public func present(mode: WindowMode, activate: Bool = false) {
        guard self.mode != mode else {
            if activate { show() }
            return
        }
        let showing = activate || window.isVisible || pending
        let screen = window.isVisible ? window.screen : nil
        pending = false
        // The compact view is removed on expansion, so its confirmation cannot be resumed.
        if self.mode == .compact, let sheet = panel.attachedSheet {
            panel.endSheet(sheet, returnCode: .cancel)
        }
        window.orderOut(nil)
        window.contentView = nil
        self.mode = mode
        installContent()
        if showing { show(on: screen) }
    }
}
