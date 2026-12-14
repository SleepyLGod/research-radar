import AppKit
import ResearchRadarCore
import SwiftUI

enum WorkspaceSection: String, CaseIterable, Identifiable {
    case overview, papers, reports, settings
    var id: String { rawValue }
    var symbol: String {
        switch self {
        case .overview: "sun.max"
        case .papers: "books.vertical"
        case .reports: "doc.richtext"
        case .settings: "gearshape"
        }
    }
}

struct WorkspaceNavigation {
    var section: WorkspaceSection = .overview {
        didSet { if section != .reports { showingReport = false } }
    }
    private(set) var reportID: UUID?
    private(set) var ledgerEntry: PaperLedgerEntry?
    private var showingReport = false
    var isReading: Bool { section == .reports && showingReport && reportID != nil }
    mutating func openReport(_ id: UUID) {
        section = .reports; reportID = id; showingReport = true; ledgerEntry = nil
    }
    mutating func openOccurrence(_ occurrence: PaperOccurrenceV1, evidence: Bool, reading: Bool = true) {
        openReport(occurrence.reportID)
        ledgerEntry = .init(reportID: occurrence.reportID, paperIndex: reading ? occurrence.paperIndex : nil,
            sourceURL: occurrence.sourceURL, evidence: evidence)
    }
    mutating func openKnowledgeEvidence(_ target: KnowledgeEvidenceTarget) {
        // The validated knowledge pointer ends in the claim's index within this paper.
        guard let component = target.reference.jsonPointer.split(separator: "/").last,
              let claimIndex = Int(component), claimIndex >= 0 else { return }
        openOccurrence(target.occurrence, evidence: true)
        ledgerEntry?.reportSHA256 = target.reference.reportSHA256
        ledgerEntry?.evidenceClaimIndex = claimIndex
    }
    mutating func leaveReport() {
        if ledgerEntry != nil { section = .papers } else { showReportList() }
    }
    mutating func clearReading() {
        showingReport = false
        reportID = nil
        ledgerEntry = nil
    }
    mutating func showReportList() { showingReport = false }
}

struct FullWorkspaceView: View {
    @Bindable var store: AppStore
    @Bindable var localization: LocalizationStore
    @Bindable var presentation: WindowPresentationState
    @State private var navigation = WorkspaceNavigation()
    @State private var columns: NavigationSplitViewVisibility = .all
    @State private var restoredSelection = false
    @State private var ledger = PaperLedgerModel()

    @State private var editing: TopicEdit?

    private var topicMenu: some View {
        TopicSelectionView(store: store, localization: localization, manage: { editing = $0 })
    }

    private func sectionLabel(_ section: WorkspaceSection) -> some View {
        Label(localization.text("nav.\(section.rawValue)"), systemImage: section.symbol)
            .font(.radar(13)).lineLimit(1)
    }

    var body: some View {
        NavigationSplitView(columnVisibility: $columns) {
            VStack(spacing: 0) {
                topicMenu.padding(14)
                List(WorkspaceSection.allCases.filter { $0 != .settings }, selection: $navigation.section) { section in
                    sectionLabel(section).tag(section)
                }
                Button { navigation.section = .settings } label: {
                    sectionLabel(.settings)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(8).contentShape(Rectangle())
                        .background(navigation.section == .settings ? Color.secondary.opacity(0.16) : .clear,
                                    in: RoundedRectangle(cornerRadius: 6))
                }
                .buttonStyle(.plain).padding(10)
                .accessibilityAddTraits(navigation.section == .settings ? .isSelected : [])
            }
            .navigationSplitViewColumnWidth(min: 155, ideal: 205, max: 260)
        } detail: {
            detail.background(Color(nsColor: .textBackgroundColor))
        }
        .navigationTitle(localization.text("nav.\(navigation.section.rawValue)"))
        .toolbar {
            if columns == .detailOnly {
                ToolbarItem(placement: .navigation) { topicMenu.frame(maxWidth: 210) }
            }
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
            } else { navigation.showReportList() }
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
            TodayContentView(store: store, localization: localization, compact: false, configure: {
                presentation.openSettings(.models)
            }) { report in
                store.selectReport(report.id)
                navigation.openReport(report.id)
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
                }, ledgerEntry: navigation.ledgerEntry).id(navigation.ledgerEntry?.sourceURL ?? report.id.uuidString)
        } else {
            ReportListView(store: store, localization: localization) { report in
                store.selectReport(report.id)
                navigation.openReport(report.id)
            }
        }
    }
}

struct ReportPreview: View {
    let report: ReportRecordV1
    let localization: LocalizationStore
    var featured = false

    var body: some View {
        let titles = report.previewTitles
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 10) {
                Text(report.reportDate + "  " + report.createdAt.formatted(date: .omitted, time: .shortened))
                Spacer(minLength: 0)
                Text(localization.text(report.isPaper ? "preview.paper" : "preview.daily"))
                if !report.isPaper && report.deepReadCount > 0 {
                    Text(localization.text("label.deep_reads") + " " + report.deepReadCount.formatted())
                }
                if let status = report.previewStatus {
                    Text(localization.text(status)).foregroundStyle(.primary)
                }
            }
            .font(.radar(12)).foregroundStyle(.secondary)
            ForEach(titles.indices, id: \.self) { index in
                Text(titles[index]).font(.radar(featured ? 16 : 14, bold: true))
                    .lineLimit(report.isPaper ? 2 : 1)
                    .help(titles[index])
            }
            if (report.isPaper || titles.isEmpty) && !report.summary.isEmpty {
                Text(report.summary).font(.radar(13)).foregroundStyle(.secondary).lineLimit(2)
            }
            if !report.isPaper {
                let count = report.deepReadCount
                let reads = !titles.isEmpty && count > titles.count
                    ? String(format: localization.text("preview.more"), (count - titles.count).formatted())
                        + " · "
                    : ""
                Text(reads + localization.text("label.sources") + " " + report.sourceCount.formatted())
                    .font(.radar(12)).foregroundStyle(.secondary)
            }
        }
        .multilineTextAlignment(.leading)
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

private struct ReportListView: View {
    @Bindable var store: AppStore
    let localization: LocalizationStore
    let open: (ReportRecordV1) -> Void

    private var reports: [ReportRecordV1] {
        store.selectedTopicReports
    }

    var body: some View {
        VStack(spacing: 0) {
            if reports.isEmpty {
                WorkspaceEmptyState(title: localization.text("empty.reports"), symbol: "doc.text")
            } else {
                List(reports) { report in
                    Button { open(report) } label: {
                        ReportPreview(report: report, localization: localization)
                            .padding(10).contentShape(Rectangle())
                    }.buttonStyle(.plain).modifier(ReadingHighlight())
                }.listStyle(.inset)
            }
        }.frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            .background(Color(nsColor: .textBackgroundColor))
    }
}
