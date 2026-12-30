import AppKit
import ResearchRadarCore
import SwiftUI

struct ReportBrowserView: View {
    @Bindable var store: AppStore
    let report: ReportRecordV1
    let localization: LocalizationStore
    @Bindable var presentation: WindowPresentationState
    let back: () -> Void
    let configure: () -> Void
    let ledgerEntry: PaperLedgerEntry?
    let previewIndex: Int?
    let fromOverview: Bool
    @State var browser = ReportBrowserModel()
    @State private var figures = PaperFiguresModel()
    @State private var deliveryDisclosure: ReportDeliveryDisclosureState
    @FocusState private var evidenceFocus: EvidenceButton?

    private var workspace: URL { URL(fileURLWithPath: store.configuration.workspaceRoot) }
    private var visible: Bool {
        presentation.isVisible && presentation.windowMode(saved: store.runtime.windowMode) == .full
    }
    private var deliverySnapshot: ReportDeliverySnapshot {
        .init(report: report, jobs: store.jobs, settings: store.configuration.delivery, busy: store.behaviorChangesBlocked)
    }
    private var selectedFigures: [PaperFiguresModel.Figure] {
        guard visible, let paper = browser.selectedPaper else { return [] }
        return figures.images(for: paper.id)
    }

    init(store: AppStore, report: ReportRecordV1, localization: LocalizationStore,
         presentation: WindowPresentationState, back: @escaping () -> Void,
         configure: @escaping () -> Void, browser: ReportBrowserModel = ReportBrowserModel(),
         ledgerEntry: PaperLedgerEntry? = nil, previewIndex: Int? = nil, fromOverview: Bool = false) {
        self.store = store; self.report = report; self.localization = localization
        self.presentation = presentation; self.back = back; self.configure = configure
        self.ledgerEntry = ledgerEntry
        self.previewIndex = previewIndex
        self.fromOverview = fromOverview
        _browser = State(initialValue: browser)
        _deliveryDisclosure = State(initialValue: .init(snapshot: .init(report: report,
            jobs: store.jobs, settings: store.configuration.delivery, busy: store.behaviorChangesBlocked)))
    }

    var body: some View {
        GeometryReader { geometry in
            // Measure the detail column, not the window: the sidebar can be hidden or resized.
            let width = geometry.size.width
            let inspectorWidth = min(420, max(340, width * 0.34))
            let sideBySide = width - inspectorWidth >= 560
            HStack(spacing: 0) {
                readingPane
                if sideBySide, let evidence = browser.evidence {
                    Divider()
                    PaperEvidencePanel(evidence: evidence, localization: localization) {
                        browser.evidence = nil
                    }
                    .id(browser.evidenceOrigin)
                    .frame(width: inspectorWidth)
                    .background(Color(nsColor: .windowBackgroundColor))
                }
            }
            .sheet(item: Binding(
                get: { sideBySide ? nil : browser.evidence },
                set: { browser.evidence = $0 }
            ), onDismiss: restoreFocus) { evidence in
                PaperEvidenceSheet(evidence: evidence, localization: localization)
            }
            .onChange(of: browser.evidence?.id) { _, id in
                if sideBySide, id == nil { restoreFocus() }
            }
        }
        .task(id: report.id) {
            await browser.load(report: report, workspaceRoot: workspace, expectedSHA256: ledgerEntry?.reportSHA256)
            if let ledgerEntry, ledgerEntry.reportID == report.id {
                browser.openLedgerEntry(ledgerEntry)
            } else if let previewIndex, let titles = report.paperTitles {
                browser.openPreview(at: previewIndex, titles: titles)
            }
        }
        .task(id: visible ? browser.selectedPaper?.id : nil) {
            await figures.load(paper: visible ? browser.selectedPaper : nil, report: report, workspace: workspace)
        }
        .onChange(of: deliverySnapshot, initial: true) { _, snapshot in deliveryDisclosure.update(snapshot) }
    }

    private func restoreFocus() {
        if visible, browser.evidence == nil, browser.selectedPaper != nil {
            evidenceFocus = browser.evidenceOrigin
        }
    }

    private var readingPane: some View {
        ScrollViewReader { proxy in
            VStack(spacing: 0) {
                navigationHeader { section in
                    if section == .paragraph("method") || (section == .figures &&
                        browser.selectedPaper?.figuresJumpToMethod(selectedFigures.map(\.content.relativePath)) == true) {
                        browser.methodExpanded = true
                    }
                    Task { @MainActor in proxy.scrollTo(section, anchor: .top) }
                }
                Divider()
                if !loadingEvidence && !report.isPaper && browser.showsDelivery {
                    ReportDeliveryView(store: store, report: report, localization: localization,
                        configure: configure, disclosure: $deliveryDisclosure)
                    Divider()
                }
                if loadingEvidence {
                    ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
                } else if browser.page == .fullReport {
                    if visible {
                        ReportReaderView(report: report, workspaceRoot: workspace, localization: localization)
                    } else { Color.clear }
                } else {
                    ScrollView {
                        VStack(alignment: .leading, spacing: 20) {
                            if let paper = browser.selectedPaper {
                                if let notice = partialNotice(for: paper) {
                                    Label(notice, systemImage: "exclamationmark.circle")
                                        .font(.radar(13)).foregroundStyle(.secondary)
                                }
                                PaperDetailView(paper: paper, figures: selectedFigures, localization: localization,
                                                focus: $evidenceFocus, showCitation: browser.revealCitation,
                                                selectedCitation: browser.evidence?.citation?.number,
                                                methodExpanded: $browser.methodExpanded)
                            } else {
                                overview
                            }
                        }
                        .frame(maxWidth: browser.selectedPaper == nil ? 760 : 700, alignment: .leading)
                        .padding(.horizontal, 20).padding(.vertical, 24)
                        .frame(maxWidth: .infinity, alignment: .top)
                    }
                    .id(browser.page)
                    .task(id: browser.evidence?.claimIndex) {
                        if browser.evidence?.claimIndex != nil, browser.evidenceOrigin != .toolbar {
                            proxy.scrollTo(browser.evidenceOrigin, anchor: .center)
                        }
                    }
                    .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { _, _ in
                        // Reflow can push the selected citation out of the reading pane.
                        if browser.evidence?.citation != nil {
                            proxy.scrollTo(browser.evidenceOrigin)
                        }
                    }
                }
            }
        }
        .background(Color(nsColor: .textBackgroundColor))
    }

    private var loadingEvidence: Bool {
        ledgerEntry?.evidencePointer != nil && browser.contents == nil && !browser.loadFailed
    }

    private func navigationHeader(jump: @escaping (PaperReadingSection.ID) -> Void) -> some View {
        let isPaper = browser.selectedPaper != nil
        let fromKnowledge = ledgerEntry?.evidencePointer != nil
        let openedPaperDirectly = report.isPaper || previewIndex != nil || ledgerEntry?.paperIndex != nil
        let exitsReport = browser.page == .overview || (isPaper && openedPaperDirectly)
        let exitKey: String
        if fromKnowledge { exitKey = "action.back" }
        else if fromOverview { exitKey = "action.back_overview" }
        else { exitKey = ledgerEntry == nil ? "action.back_reports" : "ledger.back" }
        let backTitle = localization.text(exitsReport ? exitKey : "paper.back")
        let fullReportTitle = localization.text(report.isPaper ? "paper.full_reading" : "paper.full_report")
        return HStack(spacing: 10) {
            Button {
                if exitsReport { back() }
                else if report.isPaper { browser.openPaper(0) }
                else { browser.back() }
            } label: {
                Group {
                    if isPaper { Image(systemName: "chevron.left") }
                    else { Label(backTitle, systemImage: "chevron.left") }
                }
                .frame(minWidth: 24, minHeight: 22)
                .contentShape(Rectangle())
            }
            .modifier(RadarHighlight())
            .help(backTitle).accessibilityLabel(backTitle)
            if let paper = browser.selectedPaper, let contents = browser.contents {
                PaperReadingControls(papers: contents.papers, selected: paper,
                    sections: paper.readingSections(hasAvailableFigures: !selectedFigures.isEmpty),
                    localization: localization, select: browser.openPaper, jump: jump)
                if !paper.claims.isEmpty {
                    Button { browser.revealEvidence() } label: {
                        Label(localization.text("paper.evidence"), systemImage: "text.quote").font(.radar(12))
                    }
                    .help(localization.text("paper.claims_evidence"))
                    .foregroundStyle(browser.evidence == nil ? AnyShapeStyle(.primary) : AnyShapeStyle(.tint))
                    .modifier(RadarHighlight(selected: browser.evidence != nil))
                    .accessibilityIdentifier("paper.claims_evidence")
                    .focused($evidenceFocus, equals: .toolbar)
                }
            } else {
                Spacer(minLength: 8)
                Text(report.reportDate).font(.radar(12)).monospacedDigit().foregroundStyle(.secondary)
            }
            if !loadingEvidence && browser.page != .fullReport {
                Button { browser.page = .fullReport } label: {
                    if isPaper { Image(systemName: "doc.text").frame(width: 24, height: 22).contentShape(Rectangle()) }
                    else { Label(fullReportTitle, systemImage: "doc.text") }
                }
                .modifier(RadarHighlight())
                .foregroundStyle(.secondary)
                .help(fullReportTitle).accessibilityLabel(fullReportTitle)
            }
        }
        .controlSize(.small)
        .buttonStyle(.plain)
        .padding(.horizontal, 20).padding(.vertical, 10)
    }

    private func partialNotice(for paper: ReportContents.Paper) -> String? {
        if report.isPaper {
            let partial = report.partial == true || store.jobs.first(where: { $0.id == report.id })?.state == .partialSuccess
            return partial ? report.readingSummary : nil
        }
        guard !paper.limitations.isEmpty else { return nil }
        return paper.limitations.map { localization.text("study.gap.\($0.rawValue)") }.joined(separator: " · ")
    }

    @ViewBuilder private var overview: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(ReportHeading.title(report: report, topic: store.selectedTopic))
                .font(.radar(18, bold: true)).fixedSize(horizontal: false, vertical: true)
            Text(report.readingSummary).font(.radar(13)).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
        if let contents = browser.contents {
            if !contents.papers.isEmpty {
                Text(localization.text("paper.deep_reads")).font(.radar(14, bold: true))
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 250), spacing: 12)], spacing: 12) {
                    ForEach(contents.papers) { paper in
                        Button { browser.openPaper(paper.id) } label: {
                            PaperPreviewView(paper: paper, localization: localization)
                        }
                        .buttonStyle(.plain).modifier(RadarHighlight())
                        .accessibilityLabel("\(localization.text("paper.open")): \(paper.title)")
                    }
                }
            } else {
                Text(localization.text("paper.no_deep_reads")).font(.radar(13)).foregroundStyle(.secondary)
            }
            if !contents.sources.isEmpty {
                Divider()
                VStack(alignment: .leading, spacing: 6) {
                    Text(localization.text("paper.sources")).font(.radar(14, bold: true))
                    Text(localization.text("paper.sources_note")).font(.radar(12)).foregroundStyle(.secondary)
                }
                ForEach(contents.sources.indices, id: \.self) { index in
                    let source = contents.sources[index]
                    VStack(alignment: .leading, spacing: 6) {
                        if let url = source.sourceURL {
                            Link(destination: url) {
                                Text(source.title ?? "").multilineTextAlignment(.leading)
                            }.foregroundStyle(.tint)
                        } else { Text(source.title ?? "") }
                        if let gist = source.gist, !gist.isEmpty {
                            Text(gist).font(.radar(13)).foregroundStyle(.secondary)
                        }
                    }.frame(maxWidth: .infinity, alignment: .leading)
                }
            }
        } else if browser.loadFailed {
            Label(localization.text("paper.unavailable"), systemImage: "doc.text.magnifyingglass")
                .font(.radar(13)).foregroundStyle(.secondary)
        } else {
            ProgressView().controlSize(.small)
        }
        Divider()
        DisclosureGroup(localization.text("paper.report_info")) {
            Text(report.title).font(.radar(13)).textSelection(.enabled)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading).padding(.vertical, 8)
        }.font(.radar(12)).foregroundStyle(.secondary)
    }
}

private struct PaperPreviewView: View {
    let paper: ReportContents.Paper
    let localization: LocalizationStore

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Label(localization.text("paper.deep_read"), systemImage: "doc.text.magnifyingglass")
                Spacer()
                if let version = paper.version { Text(version) }
            }.font(.radar(12)).foregroundStyle(.secondary)
            Text(paper.title).font(.radar(15, bold: true))
                .foregroundStyle(.primary).lineLimit(3).help(paper.title)
            VStack(alignment: .leading, spacing: 5) {
                Text(localization.text(paper.preview.titleKey)).font(.radar(12, bold: true))
                Text(paper.preview.text).font(.radar(14)).foregroundStyle(.primary)
                .lineLimit(3).multilineTextAlignment(.leading)
            }.foregroundStyle(.secondary)
            Spacer(minLength: 0)
            HStack {
                HStack(spacing: 4) {
                    Text("\(paper.claims.count)").monospacedDigit()
                    Text(localization.text("paper.claims"))
                }.foregroundStyle(.secondary).help(localization.text("paper.claims_hint"))
                Spacer()
                Label(localization.text("paper.open"), systemImage: "arrow.right").foregroundStyle(.tint)
            }.font(.radar(12))
        }
        .multilineTextAlignment(.leading).padding(14)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(Color(nsColor: .controlBackgroundColor), in: RoundedRectangle(cornerRadius: 6))
        .overlay(RoundedRectangle(cornerRadius: 6).stroke(.quaternary))
        .contentShape(Rectangle())
    }
}
