import ResearchRadarCore
import SwiftUI

struct CompactTodayView: View {
    @Bindable var store: AppStore
    @Bindable var localization: LocalizationStore
    @Bindable var presentation: WindowPresentationState
    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Label("ResearchRadar", systemImage: "dot.radiowaves.left.and.right")
                    .font(.radar(13, bold: true))
                Spacer()
                Button { store.performAction { try store.setWindowMode(.full) } } label: {
                    Image(systemName: "arrow.up.left.and.arrow.down.right")
                        .frame(width: 28, height: 24).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .help(localization.text("action.full_workspace"))
                .accessibilityLabel(localization.text("action.full_workspace"))
            }.padding(.horizontal, 16).padding(.vertical, 8)
            Divider()
            TodayContentView(store: store, localization: localization, compact: true, configure: {
                if store.performAction({ try store.setWindowMode(.full) }) {
                    presentation.openSettings(.models)
                }
            }) { report in
                if store.performAction({ try store.setWindowMode(.full) }) {
                    store.selectReport(report.id)
                    presentation.requestedReportID = report.id
                }
            }
        }
        .background(Color(nsColor: .windowBackgroundColor))
        .overlay {
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .strokeBorder(.quaternary, lineWidth: 1)
                .allowsHitTesting(false)
        }
    }
}

struct TopicSelectionView: View {
    @Bindable var store: AppStore
    let localization: LocalizationStore
    var manage: ((TopicEdit) -> Void)?
    var body: some View {
        Menu {
            Picker(localization.text("nav.topics"), selection: Binding(
                get: { store.selectedTopic?.id ?? "" },
                set: { id in store.performAction { try store.selectTopic(id) } }
            )) {
                ForEach(store.configuration.topics) { topic in Text(topic.displayName).tag(topic.id) }
            }.pickerStyle(.inline)
            if let manage {
                Divider()
                if let topic = store.selectedTopic {
                    Button(localization.text("topic.edit"), systemImage: "pencil") {
                        manage(.edit(topic))
                    }
                }
                Button(localization.text("action.new_topic"), systemImage: "plus") {
                    manage(.create)
                }.disabled(store.behaviorChangesBlocked)
            }
        } label: {
            Text(store.selectedTopic?.displayName ?? localization.text("nav.topics"))
                .font(.radar(14, bold: true)).lineLimit(1)
        }
        .menuStyle(.borderlessButton)
        .accessibilityLabel(localization.text("nav.topics"))
        .accessibilityValue(store.selectedTopic?.displayName ?? "")
        .help(store.selectedTopic?.displayName ?? localization.text("nav.topics"))
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct TodayContentView: View {
    @Bindable var store: AppStore
    @Bindable var localization: LocalizationStore
    let compact: Bool
    var openPaper: ((ReportRecordV1, Int) -> Void)?
    var showReports: () -> Void = {}
    var configure: () -> Void = {}
    let openReport: (ReportRecordV1) -> Void
    @State private var showRunAgain = false

    private var today: TodayPresentation { store.todayPresentation }
    private var report: ReportRecordV1? { today.latestReport }
    private var hasEffectiveAttemptToday: Bool {
        today.latestAttemptReport?.reportDate == ReportDate.string(for: Date())
            && today.latestAttemptReport?.isEffectiveDeepReport == true
    }
    private var isResearchActive: Bool { today.researchProgress.isActive }
    private var configurationCode: String? { store.isEngineRunning ? nil : store.researchConfigurationErrorCode }
    var showsAttemptDetails: Bool {
        !today.prefersReportFirst || store.isEngineRunning || !today.outcomeReasonKeys.isEmpty
            || !store.selectedTopicPaperProgress.isEmpty
    }
    var showsResearchFailure: Bool { today.researchFailureTime != nil }
    var attentionCode: String? {
        today.failureCode
            ?? (today.status == .failed ? "engine_failed" : nil)
    }
    var statusKey: String {
        if showsResearchFailure { return today.statusKey }
        return store.isEngineRunning && store.engineStatusPresentation == nil ? "today.checking" : today.researchProgress.statusKey
    }

    var body: some View {
        VStack(spacing: 0) {
            if !compact {
                WorkspaceHeading(title: localization.text("nav.overview")) { actions }
            }
            contents
        }
    }

    private var contents: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: compact ? 16 : 24) {
                if compact {
                    HStack {
                        TopicSelectionView(store: store, localization: localization)
                        PaperLinkButton(store: store, localization: localization).controlSize(.small)
                    }
                }
                if store.schedulePresentation.status != .absent { scheduleLine }
                if let otherID = today.otherActiveTopicID,
                   let topic = store.configuration.topics.first(where: { $0.id == otherID }) {
                    Label(localization.text("today.other_task") + ": " + topic.displayName, systemImage: "waveform.path")
                        .font(.radar(12)).foregroundStyle(.secondary)
                }
                if !compact, report == nil, let focus = today.topic?.researchFocus, !focus.isEmpty {
                    Text(focus).font(.radar(12)).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                if let configurationCode {
                    setupNotice(configurationCode)
                        .padding(10)
                        .background(.quaternary.opacity(0.4), in: RoundedRectangle(cornerRadius: 6))
                } else if compact {
                    Divider()
                }
                if today.prefersReportFirst, let report {
                    reportSummary(report)
                    if showsAttemptDetails { Divider() }
                }
                if showsAttemptDetails { attemptDetails }
                if !today.prefersReportFirst, let report {
                    Divider()
                    reportSummary(report)
                }
                if !compact { recentReports }
            }
            .padding(.horizontal, compact ? 16 : 24)
            .padding(.top, compact ? 16 : 0)
            .padding(.bottom, 16)
            .frame(maxWidth: .infinity, alignment: .topLeading)
        }
        .background(Color(nsColor: .textBackgroundColor))
        .confirmationDialog(localization.text("confirm.run_again"), isPresented: $showRunAgain) {
            Button(localization.text("action.run_again")) {
                Task { await confirmRunAgain() }
            }
        } message: { Text(localization.text("confirm.run_again_detail")) }
    }

    @ViewBuilder private var recentReports: some View {
        let recent = store.selectedTopicReports.filter { $0.id != report?.id }.prefix(3)
        if !recent.isEmpty {
            VStack(alignment: .leading, spacing: 0) {
                HStack {
                    Text(localization.text("preview.recent")).font(.radar(16, bold: true))
                    Spacer()
                    Button(localization.text("preview.view_all"), action: showReports)
                        .buttonStyle(.plain).foregroundStyle(.tint)
                }.padding(.bottom, 10)
                ForEach(recent) { item in
                    Divider()
                    ReportRow(report: item, localization: localization, open: openReport)
                }
            }
        }
    }

    private func setupNotice(_ code: String) -> some View {
        let message = UserFacingErrorCatalog(localization: localization).message(for: code)
        return HStack(alignment: .firstTextBaseline, spacing: 10) {
            DisclosureGroup {
                Text(message).font(.radar(12)).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true).padding(.top, 4)
            } label: {
                Text(localization.text(code == "codex_not_configured" ? "today.codex_setup" : "today.setup"))
                    .font(.radar(13, bold: true))
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            Button(action: configure) {
                Label(localization.text("nav.settings"), systemImage: "gearshape")
            }
            .buttonStyle(.plain).font(.radar(12)).foregroundStyle(.tint).fixedSize()
        }
    }

    private var attemptDetails: some View {
        VStack(alignment: .leading, spacing: 10) {
            if !today.researchProgress.hasAttempt, let job = store.activePaperJob {
                Label(job.paperLabel, systemImage: "doc.text").lineLimit(1).truncationMode(.middle)
                    .font(.radar(12)).foregroundStyle(.secondary)
            } else if showsResearchFailure {
                researchFailure
            } else {
                if !isResearchActive && (!today.outcomeReasonKeys.isEmpty || today.automaticDeliveryExplanationKey != nil) {
                    DisclosureGroup {
                        VStack(alignment: .leading, spacing: 6) {
                            ForEach(Array(today.outcomeReasonKeys.enumerated()), id: \.offset) { _, key in
                                Text(localization.text(key))
                            }
                            if let key = today.automaticDeliveryExplanationKey { Text(localization.text(key)) }
                        }
                        .font(.radar(12)).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true).padding(.top, 4)
                    } label: { statusLine }
                } else if configurationCode == nil || today.researchProgress.hasAttempt || store.isEngineRunning {
                    statusLine
                }
                if let key = today.researchProgress.detailKey {
                    Text(localization.text(key)).font(.radar(13)).foregroundStyle(.secondary)
                }
            }
            if compact { actions }
            PaperProgressView(rows: store.selectedTopicPaperProgress, compact: compact, localization: localization)
        }
    }

    private var researchFailure: some View {
        VStack(alignment: .leading, spacing: 8) {
            statusLine
            if let time = today.researchFailureTime {
                Text(time, format: .dateTime.year().month().day().hour().minute())
                    .font(.radar(12)).foregroundStyle(.secondary)
            }
            if let stageKey = today.researchFailureStageKey {
                Label(localization.text(stageKey), systemImage: "exclamationmark.circle")
                    .font(.radar(13))
            }
            if let code = today.failureCode, !(today.status == .cancelled && code == "cancelled") {
                Text(UserFacingErrorCatalog(localization: localization).message(for: code))
                    .font(.radar(13)).fixedSize(horizontal: false, vertical: true)
            }
            Button { showRunAgain = true } label: {
                Label(localization.text("action.retry_research"), systemImage: "arrow.clockwise")
            }
            .buttonStyle(RadarButtonStyle(prominent: true))
            .disabled(store.behaviorChangesBlocked || configurationCode != nil || store.selectedTopic?.isPaused == true)
        }
    }

    @ViewBuilder private var scheduleLine: some View {
        if let next = store.schedulePresentation.nextRun {
            HStack(spacing: 5) {
                Image(systemName: "clock")
                Text(localization.text("label.next_run"))
                Text(next, format: .dateTime.month().day().hour().minute())
            }.font(.radar(12)).foregroundStyle(.secondary)
        } else {
            Text(localization.text(store.schedulePresentation.localizationKey))
                .font(.radar(12)).foregroundStyle(.secondary)
        }
    }

    private var statusLine: some View {
        HStack(spacing: 8) {
            Label(localization.text(statusKey), systemImage: isResearchActive ? "waveform.path" : attentionCode != nil || today.status == .incomplete ? "exclamationmark.circle" : report != nil ? "doc.text" : "sparkle.magnifyingglass")
                .font(.radar(compact ? 13 : 15, bold: true)).fixedSize(horizontal: false, vertical: true)
            ResearchProgressView(progress: today.researchProgress, localization: localization)
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.updatesFrequently)
        .help(today.status == .cancelling ? localization.text("progress.stopping") : "")
    }

    private var actions: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 12) { actionButtons }
            VStack(alignment: .leading, spacing: 12) { actionButtons }
        }
    }

    @ViewBuilder private var actionButtons: some View {
        if store.isEngineRunning || store.activePaperJob != nil {
            if store.activePaperJob == nil {
                Button { Task { await store.cancelActiveJob() } } label: {
                    Label(localization.text(today.otherActiveTopicID == nil ? "action.cancel" : "action.cancel_active"), systemImage: "stop")
                }.disabled(store.cancellationRequested).buttonStyle(RadarButtonStyle())
            }
            if today.canQueueResearch {
                Button { runNow() } label: {
                    Label(localization.text("action.queue_run"), systemImage: "text.badge.plus")
                }.disabled(store.isShuttingDown || store.requiresReconciliation || store.selectedTopic?.isPaused == true)
                    .buttonStyle(RadarButtonStyle())
            }
        } else if showsResearchFailure {
            // Retry is above the retained report and always uses the confirmed runAgain flow.
        } else if configurationCode == nil {
            if !hasEffectiveAttemptToday {
                Button { runNow() } label: {
                    Label(localization.text("action.run_now"), systemImage: "play.fill")
                }.disabled(store.isShuttingDown || store.requiresReconciliation || store.selectedTopic?.isPaused == true)
                    .buttonStyle(RadarButtonStyle())
            }
            if hasEffectiveAttemptToday, !compact {
                Button(localization.text("action.run_again"), systemImage: "arrow.clockwise") {
                    showRunAgain = true
                }
                .buttonStyle(RadarButtonStyle())
                .disabled(store.behaviorChangesBlocked || store.selectedTopic?.isPaused == true)
            }
        }
    }

    private func reportSummary(_ report: ReportRecordV1) -> some View {
        VStack(alignment: .leading, spacing: compact ? 10 : 12) {
            if compact {
                Text(localization.text(today.reportSectionKey)).font(.radar(12)).foregroundStyle(.secondary)
            } else {
                HStack(alignment: .firstTextBaseline) {
                    Text(localization.text(today.reportSectionKey)).font(.radar(19, bold: true))
                    Spacer()
                    Button(localization.text("preview.issue")) { openReport(report) }
                        .buttonStyle(.plain).foregroundStyle(.tint)
                        .accessibilityIdentifier("today.read_report")
                }
            }
            ReportPreview(report: report, localization: localization, showsKind: false, openPaper: openPaper)
            if compact {
                if showsAttemptDetails { readReportButton(report) }
                else {
                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: 12) { readReportButton(report); actionButtons }
                        VStack(alignment: .leading, spacing: 8) { readReportButton(report); actionButtons }
                    }
                }
            }
            if !report.deliveries.isEmpty {
                Divider()
                if let key = today.deliveryHistoryKey {
                    Text(localization.text(key)).font(.radar(12, bold: true)).foregroundStyle(.secondary)
                }
                DeliveryStatusView(deliveries: report.deliveries, localization: localization)
            }
        }
    }

    private func readReportButton(_ report: ReportRecordV1) -> some View {
        Button { openReport(report) } label: {
            Label(localization.text("action.open_report"), systemImage: "book")
                .font(.radar(13, bold: true))
        }
        .buttonStyle(RadarButtonStyle(prominent: !showsResearchFailure))
        .accessibilityIdentifier("today.read_report")
    }

    private func runNow() {
        Task {
            let existingID = hasEffectiveAttemptToday ? report?.id : nil
            await store.runSelectedTopicNow()
            if let existingID, let selected = store.selectedReport, selected.id == existingID {
                openReport(selected)
            }
        }
    }

    func confirmRunAgain() async {
        guard let topic = store.selectedTopic else { return }
        await store.runAgain(topicID: topic.id, reportDate: ReportDate.string(for: Date()), confirmed: true)
    }
}

struct DeliveryStatusView: View {
    let deliveries: [DeliveryRecordV1]
    let localization: LocalizationStore
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            ForEach(deliveries, id: \.channel) { delivery in
                HStack(alignment: .top, spacing: 10) {
                    Label(localization.text(delivery.channel == .wechat ? "setting.wechat" : "setting.email"), systemImage: delivery.channel == .wechat ? "bubble.left.and.text.bubble.right" : "envelope")
                    Spacer(minLength: 8)
                    Text(localization.text("delivery.\(delivery.state.rawValue)"))
                        .multilineTextAlignment(.trailing)
                }.font(.radar(12)).foregroundStyle(.secondary).accessibilityElement(children: .combine)
                if delivery.state == .unknown {
                    Text(localization.text("delivery.unknown_detail")).font(.radar(12)).foregroundStyle(.secondary)
                }
            }
        }
    }
}
