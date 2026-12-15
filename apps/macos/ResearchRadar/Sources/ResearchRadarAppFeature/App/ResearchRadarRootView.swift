import AppKit
import ResearchRadarCore
import SwiftUI

public struct ResearchRadarRootView: View {
    @Bindable private var store: AppStore
    @Bindable private var localization: LocalizationStore
    @Bindable private var presentation: WindowPresentationState
    @State private var paperTarget: (ReportRecordV1, PaperOccurrenceV1?)?
    @State private var workspaceOpened = false
    @Environment(\.colorScheme) private var scheme

    public init(store: AppStore, localization: LocalizationStore, presentation: WindowPresentationState = WindowPresentationState()) {
        self.store = store
        self.localization = localization
        self.presentation = presentation
    }

    public var body: some View {
        let mode = presentation.windowMode(saved: store.runtime.windowMode)
        Group {
            if store.requiresOnboarding {
                TopicOnboardingView(store: store, localization: localization)
            } else {
                ZStack {
                    // Keep editable view state while compact or dismissed, but release its reader.
                    if workspaceOpened || mode == .full {
                        RetainedWorkspaceView(store: store, localization: localization,
                            presentation: presentation, isVisible: mode == .full)
                    }
                    if mode == .compact {
                        CompactTodayView(store: store, localization: localization, presentation: presentation)
                    }
                }
            }
        }
        .sheet(isPresented: $store.showingPaperLink, onDismiss: openPaper) {
            PaperLinkSheet(store: store, localization: localization) { paperTarget = ($0, $1) }
        }
        .safeAreaInset(edge: .bottom) {
            if let report = store.backgroundReading, store.lastErrorCode == nil {
                HStack(spacing: 10) {
                    Image(systemName: "checkmark.circle").foregroundStyle(.tint)
                    Text(localization.text("paper.ready")).fixedSize()
                    Text(report.title).foregroundStyle(.secondary).lineLimit(1)
                    Spacer(minLength: 0)
                    Button(localization.text("paper.open")) { openReport(report) }
                    Button(localization.text("action.close"), systemImage: "xmark") {
                        store.backgroundReading = nil
                    }.labelStyle(.iconOnly).buttonStyle(.plain)
                }
                .font(.radar(12)).padding(12).background(.bar)
            } else if store.lastErrorCode != nil {
                AppActionErrorView(store: store, localization: localization)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.horizontal, 16)
            }
        }
        .font(.radar(13))
        .tint(scheme.radarTint)
        .controlSize(.regular)
        .preferredColorScheme(store.configuration.uiAppearance.colorScheme)
        .clipped()
        .onAppear { if mode == .full { workspaceOpened = true } }
        .onChange(of: mode) { _, mode in
            if mode == .full { workspaceOpened = true }
        }
    }

    private func openPaper() {
        guard let (report, occurrence) = paperTarget else { return }
        paperTarget = nil
        openReport(report, occurrence: occurrence)
    }

    private func openReport(_ report: ReportRecordV1, occurrence: PaperOccurrenceV1? = nil) {
        store.performAction {
            if store.selectedTopic?.id != report.topicID { try store.selectTopic(report.topicID) }
            if store.runtime.windowMode != .full { try store.setWindowMode(.full) }
            store.selectReport(report.id)
            if let occurrence { presentation.requestedOccurrence = occurrence }
            else { presentation.requestedReportID = report.id }
        }
    }
}

private struct RetainedWorkspaceView: NSViewRepresentable {
    let store: AppStore
    let localization: LocalizationStore
    let presentation: WindowPresentationState
    let isVisible: Bool

    func makeNSView(context: Context) -> NSView {
        let host = NSHostingView(rootView:
            FullWorkspaceView(store: store, localization: localization, presentation: presentation)
                .font(context.environment.font)
                .controlSize(context.environment.controlSize)
        )
        host.sizingOptions = []
        host.autoresizingMask = [.width, .height]
        let container = NSView()
        container.addSubview(host)
        return container
    }

    func updateNSView(_ container: NSView, context: Context) {
        // The hosted view observes its long-lived stores without replacing its root.
        // Opacity and hit testing do not remove native lists from the key-view loop.
        container.isHidden = !isVisible
    }
}
