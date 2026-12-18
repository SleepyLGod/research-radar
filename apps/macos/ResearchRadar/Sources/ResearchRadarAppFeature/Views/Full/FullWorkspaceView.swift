import AppKit
import ResearchRadarCore
import SwiftUI

enum WorkspaceSection: String, Identifiable {
    case overview, papers, reports, settings
    var id: String { rawValue }
    var symbol: String {
        switch self {
        case .overview: "house"
        case .papers: "books.vertical"
        case .reports: "newspaper"
        case .settings: "gearshape"
        }
    }
}

struct WorkspaceNavigation {
    var section: WorkspaceSection = .overview {
        didSet { if section != .reports { showingReport = false } }
    }
    private(set) var reportID: UUID?
    private(set) var previewIndex: Int?
    private(set) var returnSection: WorkspaceSection = .reports
    private(set) var ledgerEntry: PaperLedgerEntry?
    private var showingReport = false
    var isReading: Bool { section == .reports && showingReport && reportID != nil }
    var railSelection: WorkspaceSection {
        guard section == .reports else { return section }
        return isReading && returnSection == .papers ? .papers : .overview
    }

    mutating func openReport(_ id: UUID, from origin: WorkspaceSection = .reports, previewIndex: Int? = nil) {
        returnSection = origin
        section = .reports; reportID = id; showingReport = true; ledgerEntry = nil
        self.previewIndex = previewIndex
    }
    mutating func openOccurrence(_ occurrence: PaperOccurrenceV1, evidence: Bool, reading: Bool = true) {
        openReport(occurrence.reportID, from: .papers)
        ledgerEntry = .init(reportID: occurrence.reportID, paperIndex: reading ? occurrence.paperIndex : nil,
            sourceURL: occurrence.sourceURL, evidence: evidence)
    }
    mutating func openKnowledgeEvidence(_ target: KnowledgeEvidenceTarget) {
        openOccurrence(target.occurrence, evidence: true)
        ledgerEntry?.reportSHA256 = target.reference.reportSHA256
        ledgerEntry?.evidencePointer = target.reference.jsonPointer
    }
    mutating func leaveReport() {
        showingReport = false
        section = returnSection
    }
    mutating func clearReading() {
        if isReading { leaveReport() }
        reportID = nil
        previewIndex = nil
        ledgerEntry = nil
    }
    mutating func showReportList() { showingReport = false }
}

struct FullWorkspaceView: View {
    @Bindable var store: AppStore
    @Bindable var localization: LocalizationStore
    @Bindable var presentation: WindowPresentationState
    @State private var navigation = WorkspaceNavigation()
    @Environment(\.colorScheme) private var scheme
    @State private var sidebarVisible = true
    @State private var peeking = false
    @State private var restoredSelection = false
    @State private var ledger = PaperLedgerModel()

    @State private var editing: TopicEdit?

    private var topicMenu: some View {
        TopicSelectionView(store: store, localization: localization, manage: { editing = $0 })
    }

    var body: some View {
        let toggle = localization.text(sidebarVisible ? "nav.hide_sidebar" : "nav.show_sidebar")
        ZStack(alignment: .topLeading) {
            detail
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .padding(.leading, sidebarVisible ? WorkspaceRail.width : 0)
            if sidebarVisible || peeking {
                WorkspaceRail(store: store, localization: localization, selection: navigation.railSelection) { section in
                    navigation.section = section
                    peeking = false
                }
                .transition(.move(edge: .leading).combined(with: .opacity))
            }
        }
        .background(Color(nsColor: .textBackgroundColor))
        .onContinuousHover { phase in
            guard !sidebarVisible else { return }
            // The temporary rail is an overlay: revealing it must not reflow the reader.
            let reveal: Bool
            if case let .active(point) = phase {
                reveal = point.x <= (peeking ? WorkspaceRail.width : 12)
            } else { reveal = false }
            if peeking != reveal { withAnimation(.easeOut(duration: 0.15)) { peeking = reveal } }
        }
        .onChange(of: store.showingPaperLink) { _, showing in
            if showing { peeking = false }
        }
        .tint(scheme.radarTint)
        .navigationTitle("")
        .toolbar {
            ToolbarItem(placement: .navigation) {
                Button(toggle, systemImage: "sidebar.left") {
                    peeking = false
                    sidebarVisible.toggle()
                }
                .labelStyle(.iconOnly)
                .help(toggle)
                .keyboardShortcut("s", modifiers: [.command, .control])
                .accessibilityIdentifier("workspace.sidebar")
            }
            ToolbarItem(placement: .navigation) { topicMenu.frame(maxWidth: 245) }
            if store.activePaperJob != nil {
                ToolbarItem(placement: .primaryAction) {
                    PaperLinkButton(store: store, localization: localization)
                }
            }
            ToolbarItemGroup(placement: .primaryAction) {
                Menu {
                    AppLanguagePicker(store: store, localization: localization).pickerStyle(.inline)
                } label: {
                    Label(localization.text("language.picker_label"), systemImage: "character.bubble")
                }
                .help(localization.text("language.picker_label"))
                Menu {
                    AppAppearancePicker(store: store, localization: localization).pickerStyle(.inline)
                } label: {
                    Label(localization.text("appearance.label"), systemImage: scheme == .dark ? "moon" : "sun.max")
                }
                .help(localization.text("appearance.label"))
            }
            ToolbarSpacer(.fixed, placement: .primaryAction)
            ToolbarItem(placement: .primaryAction) {
                Button {
                    if store.performAction({ try store.setWindowMode(.compact) }) {
                        presentation.notificationFallbackExpanded = false
                    }
                } label: {
                    Image(systemName: "arrow.down.right.and.arrow.up.left")
                }
                .help(localization.text("action.compact"))
                .accessibilityLabel(localization.text("action.compact"))
            }
        }
        .sheet(item: $editing) { edit in
            TopicEditorView(store: store, localization: localization, topic: edit.topic,
                            inSheet: true) { id in
                if edit.topic == nil, store.performAction({ try store.selectTopic(id) }) {
                    editing = nil
                }
            }
            .frame(width: 600, height: 600)
        }
        .onAppear {
            if let id = presentation.requestedReportID {
                navigation.openReport(id); presentation.requestedReportID = nil
            } else if let section = presentation.requestedSection {
                navigation.section = section; presentation.requestedSection = nil
            } else if !restoredSelection, let id = store.selectedReportID { navigation.openReport(id) }
            restoredSelection = true
        }
        .onChange(of: store.selectedReportID) { _, id in
            if let id {
                if navigation.reportID != id { navigation.openReport(id) }
            } else { navigation.clearReading() }
        }
        .onChange(of: store.runtime.selectedTopicID) { _, _ in
            if !store.selectedTopicReports.contains(where: { $0.id == navigation.reportID }) {
                navigation.clearReading()
            }
        }
        .onChange(of: presentation.requestedSection) { _, section in
            if let section { navigation.section = section; presentation.requestedSection = nil }
        }
        .onChange(of: presentation.requestedOccurrence, initial: true) { _, occurrence in
            if let occurrence {
                navigation.openOccurrence(occurrence, evidence: false)
                presentation.requestedOccurrence = nil
            }
        }
        .onChange(of: presentation.requestedReportID) { _, id in
            if let id { navigation.openReport(id); presentation.requestedReportID = nil }
        }
    }

    @ViewBuilder private var detail: some View {
        switch navigation.section {
        case .overview:
            TodayContentView(store: store, localization: localization, compact: false, openPaper: { report, index in
                store.selectReport(report.id)
                navigation.openReport(report.id, from: .overview, previewIndex: index)
            }, showReports: {
                navigation.showReportList()
                navigation.section = .reports
            }, configure: {
                presentation.openSettings(.models)
            }) { report in
                store.selectReport(report.id)
                navigation.openReport(report.id, from: .overview)
            }
        case .papers:
            PaperLedgerView(store: store, localization: localization, presentation: presentation, model: ledger,
                openEvidence: { target in
                    store.selectReport(target.occurrence.reportID)
                    navigation.openKnowledgeEvidence(target)
                }) {
                occurrence, evidence, reading in
                store.selectReport(occurrence.reportID)
                navigation.openOccurrence(occurrence, evidence: evidence, reading: reading)
            }
        case .reports:
            reports
        case .settings:
            WorkspaceSettingsView(store: store, localization: localization, pane: $presentation.settingsPane)
        }
    }

    @ViewBuilder private var reports: some View {
        if navigation.isReading,
           let report = store.reports.first(where: { $0.id == navigation.reportID && $0.topicID == store.selectedTopic?.id }) {
            ReportBrowserView(store: store, report: report, localization: localization,
                presentation: presentation, back: { navigation.leaveReport() }, configure: {
                    presentation.openSettings(.models)
                }, ledgerEntry: navigation.ledgerEntry, previewIndex: navigation.previewIndex,
                fromOverview: navigation.returnSection == .overview)
                .id(navigation.ledgerEntry?.sourceURL ?? report.id.uuidString)
        } else {
            ReportListView(store: store, localization: localization, back: { navigation.section = .overview }) { report in
                store.selectReport(report.id)
                navigation.openReport(report.id)
            }
        }
    }
}

struct ReportPreview: View {
    let report: ReportRecordV1
    let localization: LocalizationStore
    var showsKind = true
    var openPaper: ((ReportRecordV1, Int) -> Void)?
    private var featured: Bool { openPaper != nil }

    private var metadata: String {
        var parts = [report.reportDate + "  " + report.createdAt.formatted(date: .omitted, time: .shortened)]
        if showsKind { parts.append(localization.text(report.isPaper ? "preview.paper" : "preview.daily")) }
        if !report.isPaper {
            if report.deepReadCount > 0 {
                parts.append(localization.text("label.deep_reads") + "\u{00A0}" + report.deepReadCount.formatted())
            }
            parts.append(localization.text("label.sources") + "\u{00A0}" + report.sourceCount.formatted())
        }
        return parts.joined(separator: " · ")
    }

    var body: some View {
        let titles = featured && !report.isPaper && report.isEffectiveDeepReport
            ? report.paperTitles ?? [] : report.previewTitles
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(metadata).foregroundStyle(.secondary)
                if let status = report.previewStatus {
                    Text(localization.text(status)).fontWeight(.medium)
                }
            }
            .font(.radar(12))
            ForEach(titles.indices, id: \.self) { index in
                let row = HStack(alignment: .firstTextBaseline, spacing: 14) {
                    if featured && !report.isPaper {
                        Text(String(format: "%02d", index + 1)).font(.radar(13)).foregroundStyle(.secondary)
                    }
                    Text(titles[index]).font(.radar(featured ? 17 : 14, bold: true))
                        .lineLimit(featured ? nil : report.isPaper ? 2 : 1)
                        .help(titles[index])
                }
                .padding(.vertical, featured ? 6 : 0)
                if let openPaper {
                    Button { openPaper(report, index) } label: {
                        row.frame(maxWidth: .infinity, alignment: .leading).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain).modifier(RadarHighlight())
                    .accessibilityLabel("\(localization.text("paper.open")): \(titles[index])")
                } else {
                    row
                }
            }
            if (report.isPaper || titles.isEmpty) && !report.summary.isEmpty {
                Text(report.summary).font(.radar(13)).foregroundStyle(.secondary).lineLimit(2)
            }
            if !report.isPaper && !titles.isEmpty && report.deepReadCount > titles.count {
                Text(String(format: localization.text("preview.more"), (report.deepReadCount - titles.count).formatted()))
                    .font(.radar(12)).foregroundStyle(.secondary)
            }
        }
        .multilineTextAlignment(.leading)
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct ReportRow: View {
    let report: ReportRecordV1
    let localization: LocalizationStore
    let open: (ReportRecordV1) -> Void

    var body: some View {
        Button { open(report) } label: {
            ReportPreview(report: report, localization: localization)
                .padding(.vertical, 12).contentShape(Rectangle())
        }.buttonStyle(.plain).modifier(RadarHighlight())
    }
}

private struct ReportListView: View {
    @Bindable var store: AppStore
    let localization: LocalizationStore
    let back: () -> Void
    let open: (ReportRecordV1) -> Void

    private var reports: [ReportRecordV1] {
        store.selectedTopicReports
    }

    var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeading(title: localization.text("nav.reports")) {
                Button(localization.text("nav.overview"), systemImage: "chevron.left", action: back)
                    .buttonStyle(.plain).foregroundStyle(.tint)
            }
            if reports.isEmpty {
                WorkspaceEmptyState(title: localization.text("empty.reports"), symbol: "doc.text")
            } else {
                List(reports) { report in
                    ReportRow(report: report, localization: localization, open: open)
                        .listRowInsets(EdgeInsets(top: 0, leading: 16, bottom: 0, trailing: 16))
                }.listStyle(.plain)
            }
        }.frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            .background(Color(nsColor: .textBackgroundColor))
    }
}
