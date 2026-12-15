import Foundation
import ResearchRadarCore
import SwiftUI
import UniformTypeIdentifiers

struct PaperLinkButton: View {
    let store: AppStore
    let localization: LocalizationStore
    var iconOnly = false

    var body: some View {
        Button { store.showingPaperLink = true } label: {
            if iconOnly {
                Label(localization.text("paper.link"), systemImage: "doc.badge.plus").labelStyle(.iconOnly)
            } else if let job = store.activePaperJob {
                PaperRunStatus(job: job, localization: localization)
            } else {
                Label(localization.text("paper.link"), systemImage: "doc.badge.plus")
            }
        }
        .lineLimit(1)
        .disabled(store.selectedTopic == nil || (store.behaviorChangesBlocked && store.activePaperJob == nil))
        .accessibilityIdentifier(iconOnly ? "paper.link.rail" : "paper.link")
    }
}

extension TopicPaperLedgerV1 {
    var relatedReadings: [PaperOccurrenceV1] {
        papers.first { $0.paperID == lookup?.paperID }?.occurrences.filter { $0.paperIndex != nil } ?? []
    }

    var matchingReading: PaperOccurrenceV1? {
        if let url = lookup?.url, PaperReference.isLocal(url) {
            return relatedReadings.first { $0.sourceURL == url }
        }
        guard let version = lookup?.version else { return nil }
        return relatedReadings.first { $0.version == version }
    }
}

extension AppStore {
    enum PaperSubmission {
        case started(UUID)
        case needsChoice(TopicPaperLedgerV1)
    }

    func submitPaper(topicID: String, url: String, pdf: LocalPaperPDF? = nil) async throws -> PaperSubmission {
        let references = reports.filter { $0.topicID == topicID }.map {
            LedgerReportReferenceV1(reportID: $0.id, reportDate: $0.reportDate, runDirectory: $0.runDirectory)
        }
        let ledger = try await readPaperLedger(topicID: topicID, reports: references, paperURL: url)
        guard let lookup = ledger.lookup else { throw EngineProtocolError.invalidValue }
        if !ledger.relatedReadings.isEmpty || !ledger.unavailableReports.isEmpty {
            return .needsChoice(ledger)
        }
        return .started(try await enqueuePaper(topicID: topicID, lookup: lookup, pdf: pdf))
    }
}

struct PaperLinkSheet: View {
    let store: AppStore
    let localization: LocalizationStore
    let open: (ReportRecordV1, PaperOccurrenceV1?) -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var topicID: String
    @State private var link = ""
    @State private var choosing = false
    @State private var pdf: LocalPaperPDF?
    @State private var ledger: TopicPaperLedgerV1?
    @State private var busy = false
    @State private var errorCode: String?
    @State private var jobID: UUID?

    init(store: AppStore, localization: LocalizationStore, pdf: LocalPaperPDF? = nil,
         open: @escaping (ReportRecordV1, PaperOccurrenceV1?) -> Void) {
        self.store = store
        self.localization = localization
        self.open = open
        _pdf = State(initialValue: pdf)
        let active = store.activePaperJob
        _jobID = State(initialValue: active?.id)
        _topicID = State(initialValue: active?.topicID ?? store.selectedTopic?.id ?? "")
    }

    private var job: JobRecordV1? { store.jobs.first { $0.id == jobID } }
    private var topic: TopicRecordV1? { store.configuration.topics.first { $0.id == topicID } }
    private var reports: [ReportRecordV1] { store.reports.filter { $0.topicID == topicID } }
    private var active: Bool { jobID != nil && store.activePaperJob?.id == jobID }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Label(localization.text("paper.link"), systemImage: "doc.text.magnifyingglass")
                .font(.radar(16, bold: true))
            if let job {
                if let topic { Text(topic.displayName).font(.radar(13, bold: true)) }
                Text(job.paperLabel).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
                PaperRunStatus(job: job, localization: localization)
            } else {
                if let pdf {
                    HStack {
                        Label(pdf.name, systemImage: "doc.richtext").lineLimit(1).truncationMode(.middle)
                        Spacer()
                        Button(localization.text("action.close"), systemImage: "xmark.circle.fill") {
                            self.pdf = nil
                        }.labelStyle(.iconOnly).buttonStyle(.plain).foregroundStyle(.secondary)
                    }
                } else {
                    VStack(spacing: 10) {
                        TextField(localization.text("paper.placeholder"), text: $link)
                            .textFieldStyle(.roundedBorder).controlSize(.large)
                        Button { choosing = true } label: {
                            Label(localization.text("paper.choose_pdf"), systemImage: "folder")
                                .frame(maxWidth: .infinity, minHeight: 32)
                        }
                        .buttonStyle(RadarButtonStyle())
                    }
                }
                HStack {
                    Text(localization.text("onboarding.topic"))
                    Spacer()
                    Picker(localization.text("onboarding.topic"), selection: $topicID) {
                        ForEach(store.configuration.topics) { Text($0.displayName).font(.radar(13)).tag($0.id) }
                    }
                    .labelsHidden().controlSize(.large)
                }
                if let ledger {
                    if let reading = ledger.matchingReading {
                        Text(reading.title).font(.radar(13, bold: true))
                        Text(reading.reportDate + (reading.version.map { " · " + $0 } ?? "")).foregroundStyle(.secondary)
                    } else if let related = ledger.relatedReadings.first {
                        Text(localization.text(ledger.lookup?.version == nil ? "paper.unspecified" : "paper.other_version"))
                        Button {
                            show(related)
                        } label: {
                            Text(related.title + (related.version.map { " · " + $0 } ?? ""))
                                .multilineTextAlignment(.leading)
                                .lineLimit(2)
                        }
                        .buttonStyle(.link)
                    }
                    if !ledger.unavailableReports.isEmpty {
                        Text(localization.text("ledger.partial")).foregroundStyle(.secondary)
                    }
                }
                if let topic {
                    Text(localization.text(topic.reportLanguage == .chinese ? "language.zh-Hans" : "language.en")
                         + " · " + localization.text(pdf == nil ? "paper.local" : "paper.import_note"))
                        .font(.radar(12)).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
            }
            if let code = job?.error?.code ?? errorCode {
                Label(code == "paper_file_invalid" ? localization.text("error.paper_file_invalid")
                      : UserFacingErrorCatalog(localization: localization).message(for: code),
                      systemImage: "exclamationmark.circle").fixedSize(horizontal: false, vertical: true)
            }
            HStack {
                if busy { ProgressView().controlSize(.small) }
                Spacer()
                if active {
                    Button(localization.text("paper.stop"), role: .destructive) {
                        Task { await store.cancelActiveJob() }
                    }
                    .disabled(job?.state != .running || store.cancellationRequested)
                    Button(localization.text("paper.background")) { dismiss() }
                        .keyboardShortcut(.cancelAction)
                } else {
                    Button(localization.text("action.close")) { dismiss() }.keyboardShortcut(.cancelAction)
                    if job == nil {
                        if let match = ledger?.matchingReading {
                            Button(localization.text("paper.reread")) { submit() }
                            Button(localization.text("paper.open_existing")) { show(match) }
                                .buttonStyle(RadarButtonStyle(prominent: true))
                                .keyboardShortcut(.defaultAction)
                        } else {
                            Button(localization.text("paper.start")) { submit() }
                                .buttonStyle(RadarButtonStyle(prominent: true))
                                .keyboardShortcut(.defaultAction).disabled(link.isEmpty && pdf == nil)
                        }
                    }
                }
            }
            .buttonStyle(RadarButtonStyle())
        }
        .font(.radar(13)).padding(22).frame(width: 420, alignment: .leading)
        .disabled(busy).interactiveDismissDisabled(busy)
        .fileImporter(isPresented: $choosing, allowedContentTypes: [.pdf]) { result in
            busy = true
            Task {
                defer { busy = false }
                do {
                    let url = try result.get()
                    pdf = try await Task.detached { try LocalPaperPDF(url) }.value
                    link = ""
                } catch { errorCode = "paper_file_invalid" }
            }
        }
        .onChange(of: pdf?.digest) { ledger = nil; errorCode = nil }
        .onChange(of: link) { ledger = nil; errorCode = nil }
        .onChange(of: topicID) { ledger = nil; errorCode = nil }
        .onChange(of: reports.first { $0.id == jobID }) { _, report in
            if let report, store.showingPaperLink { open(report, nil); dismiss() }
        }
    }

    // Only an OpenReview paper ID may enter the persisted request as a query.
    static func publicLink(_ input: String) -> String? {
        guard var parts = URLComponents(string: input.trimmingCharacters(in: .whitespacesAndNewlines)),
              ["http", "https"].contains(parts.scheme?.lowercased()), let host = parts.host?.lowercased(),
              parts.user == nil, parts.password == nil else { return nil }
        if let query = parts.percentEncodedQuery {
            guard ["openreview.net", "www.openreview.net"].contains(host),
                  ["/forum", "/pdf"].contains(parts.path),
                  query.wholeMatch(of: /id=[A-Za-z0-9_-]+/) != nil else { return nil }
        }
        parts.fragment = nil
        return parts.string
    }

    private func submit() {
        guard let url = pdf?.reference ?? Self.publicLink(link) else { errorCode = "paper_url_invalid"; return }
        busy = true
        errorCode = nil
        Task {
            defer { busy = false }
            do {
                if let lookup = ledger?.lookup {
                    jobID = try await store.enqueuePaper(topicID: topicID, lookup: lookup, pdf: pdf)
                    return
                }
                switch try await store.submitPaper(topicID: topicID, url: url, pdf: pdf) {
                case .started(let id): jobID = id
                case .needsChoice(let existing): ledger = existing
                }
            } catch let failure as EngineCommandFailure { errorCode = failure.error.code }
            catch is CocoaError { errorCode = "paper_file_invalid" }
            catch { errorCode = "engine_failed" }
        }
    }

    private func show(_ occurrence: PaperOccurrenceV1) {
        guard let report = reports.first(where: { $0.id == occurrence.reportID }) else { return }
        open(report, occurrence)
        dismiss()
    }
}

extension JobRecordV1 {
    var paperLabel: String {
        guard let paperURL else { return "" }
        return PaperReference.isLocal(paperURL) ? "PDF · " + paperURL.dropFirst("urn:sha256:".count).prefix(12) : paperURL
    }
}

struct PaperRunStatus: View {
    let job: JobRecordV1
    let localization: LocalizationStore

    private var key: String {
        if job.state != .running { return "today." + TodayStatus(state: job.state).rawValue }
        switch job.stage {
        case .acquisition: return "paper.fetch"
        case .localization: return "paper.write"
        case .anchorRepair: return "paper.anchors"
        default: return job.stage.flatMap(PublicResearchStage.init(engineStage:))?.localizationKey ?? "today.checking"
        }
    }

    var body: some View {
        HStack {
            if [.pending, .running, .cancelling].contains(job.state) { ProgressView().controlSize(.small) }
            Text(localization.text(key))
        }
    }
}
