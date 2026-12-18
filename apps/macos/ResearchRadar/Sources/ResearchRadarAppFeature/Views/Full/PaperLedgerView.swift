import AppKit
import ResearchRadarCore
import SwiftUI

struct PaperLedgerView: View {
    @Bindable var store: AppStore
    let localization: LocalizationStore
    @Bindable var presentation: WindowPresentationState
    @Bindable var model: PaperLedgerModel
    @Environment(\.colorScheme) private var scheme
    var openEvidence: ((KnowledgeEvidenceTarget) -> Void)? = nil
    let open: (PaperOccurrenceV1, Bool, Bool) -> Void
    private var knowledge: TopicKnowledgeModel { store.topicKnowledge }
    private var topicID: String { store.selectedTopic?.id ?? "" }
    private var progress: TopicKnowledgePresentation { .init(topicID: topicID, jobs: store.jobs) }
    var organizationControlsVisible: Bool { model.selectedPaper == nil || progress.isActive }
    @State private var studyScope: OrganizeTopicPayloadV1?
    @State private var creatingStudy = false

    private var references: [LedgerReportReferenceV1] {
        store.selectedTopicReports.map {
            .init(reportID: $0.id, reportDate: $0.reportDate, runDirectory: $0.runDirectory)
        }
    }
    private struct LoadKey: Equatable {
        let topic: String?
        let reports: [LedgerReportReferenceV1]
        let visible: Bool
        let organization: JobRecordV1?
    }
    private var loadKey: LoadKey {
        .init(topic: store.selectedTopic?.id, reports: references,
            visible: presentation.isVisible && presentation.windowMode(saved: store.runtime.windowMode) == .full,
            organization: store.selectedTopic.flatMap { TopicKnowledgePresentation(topicID: $0.id, jobs: store.jobs).job })
    }

    var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeading(title: localization.text("nav.papers")) {
                if organizationControlsVisible {
                    if progress.isActive {
                        Button { Task { await store.cancelActiveJob() } } label: {
                            Label(localization.text("knowledge.stop"), systemImage: "stop.fill")
                        }.disabled(store.cancellationRequested || progress.job?.state == .pending)
                    } else {
                        Button {
                            studyScope = store.selectedTopicOrganization
                            creatingStudy = true
                        } label: {
                            Label(localization.text("study.title"), systemImage: "plus")
                        }
                        .help(localization.text("study.new"))
                        .disabled(store.behaviorChangesBlocked || store.selectedTopicOrganization == nil ||
                                  knowledge.eligiblePapers(for: topicID).isEmpty)
                    }
                }
            }.controlSize(.small)
            .sheet(isPresented: $creatingStudy) {
                if let studyScope {
                    FocusedStudyView(store: store, scope: studyScope, localization: localization)
                }
            }
            TopicKnowledgeNotice(store: store, model: knowledge, localization: localization)
            Divider()
            if let key = model.errorKey {
                Label(localization.text(key), systemImage: "exclamationmark.circle")
                    .font(.radar(13)).foregroundStyle(.secondary).padding(12)
            }
            if model.snapshot?.unavailableReports.isEmpty == false {
                Label(localization.text("ledger.partial"), systemImage: "doc.badge.ellipsis")
                    .font(.radar(12)).foregroundStyle(.secondary).padding(.horizontal, 20).padding(.vertical, 8)
            }
            if model.topicID != store.selectedTopic?.id {
                if store.behaviorChangesBlocked {
                    Text(localization.text("ledger.busy")).font(.radar(13)).foregroundStyle(.secondary)
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                } else {
                    ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
                }
            } else if let topicID = store.selectedTopic?.id, knowledge.awaitingFirstResult(for: topicID),
                      model.deferredTopicID != topicID || model.snapshot == nil {
                ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
            } else if let paper = model.selectedPaper {
                paperHistory(paper)
            } else if let topicID = store.selectedTopic?.id, let graph = knowledge.graph(for: topicID) {
                knowledgeWorkspace(topicID: topicID, graph: graph)
            } else {
                paperList
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(Color(nsColor: .textBackgroundColor))
        .task(id: loadKey) { if loadKey.visible { await load() } }
        .onChange(of: store.behaviorChangesBlocked) { _, blocked in
            if !blocked, model.takeDeferredLoad(topicID: store.selectedTopic?.id, visible: loadKey.visible) {
                Task { await load() }
            }
        }
    }

    private func knowledgeWorkspace(topicID: String, graph: KnowledgeGraphV1) -> some View {
        let selection = knowledge.graphSelection(for: topicID)
        let picker = Picker(localization.text("graph.view"), selection: Binding(
            get: { knowledge.graphSelection(for: topicID).mode },
            set: { knowledge.setGraphMode($0, topicID: topicID) })) {
            if graph.hasSynthesis {
                Label(localization.text("graph.synthesis"), systemImage: "text.book.closed")
                    .tag(KnowledgeGraphSelection.Mode.synthesis)
            }
            Label(localization.text("graph.explore"), systemImage: "point.3.connected.trianglepath.dotted")
                .tag(KnowledgeGraphSelection.Mode.explore)
            Label(localization.text("graph.ledger"), systemImage: "list.bullet")
                .tag(KnowledgeGraphSelection.Mode.ledger)
        }.labelsHidden()
        return VStack(spacing: 0) {
            HStack(spacing: 14) {
                ViewThatFits(in: .horizontal) {
                    picker.pickerStyle(.segmented).tint(scheme.radarFill).fixedSize()
                    picker.pickerStyle(.menu).fixedSize()
                }
                if selection.mode == .explore {
                    KnowledgeGraphControls(topicID: topicID, model: knowledge, localization: localization)
                } else { Spacer(minLength: 0) }
            }.controlSize(.small).padding(.horizontal, 24).padding(.vertical, 12)
            Divider()
            if selection.mode == .ledger {
                if selection.synthesisReady {
                    Button { knowledge.setGraphMode(.synthesis, topicID: topicID) } label: {
                        Label(localization.text("knowledge.open_synthesis"), systemImage: "text.book.closed")
                    }
                    .buttonStyle(.plain).foregroundStyle(.tint).font(.radar(13))
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, 24).padding(.vertical, 10)
                }
                paperList
            } else {
                researchScope
                KnowledgeGraphView(topicID: topicID, model: knowledge, localization: localization,
                    historyPaperIDs: Set(model.snapshot?.papers.map(\.id) ?? []),
                    openHistory: { model.select($0.paperID) },
                    availableReferences: availableReferenceIDs(graph: graph), openEvidence: { reference in
                        if let target = model.evidenceTarget(reference: reference, graph: graph) { openEvidence?(target) }
                    })
            }
        }
    }

    private var researchScope: some View {
        TopicKnowledgeView(store: store, model: knowledge, localization: localization,
            openPaper: { model.select($0) })
            .padding(.horizontal, 24).padding(.vertical, 9)
            .overlay(alignment: .bottom) { Divider() }
    }

    private var paperList: some View {
        VStack(spacing: 0) {
            // A saved study can predate the first whole-topic synthesis.
            if knowledge.graph(for: topicID) == nil,
               !knowledge.studies(for: topicID).isEmpty || store.selectedTopicOrganization != nil {
                researchScope
            }
            ledgerFilters.controlSize(.small).padding(.horizontal, 24).padding(.vertical, 12)
            paperResults
        }
    }

    private func availableReferenceIDs(graph: KnowledgeGraphV1) -> Set<String> {
        guard openEvidence != nil else { return [] }
        return Set(graph.references.filter { model.evidenceTarget(reference: $0, graph: graph) != nil }.map(\.id))
    }

    private var ledgerFilters: some View {
        HStack(spacing: 12) {
            Text("\(localization.text("ledger.all_papers")) · \(model.snapshot?.papers.count ?? 0)")
                .font(.radar(13, bold: true)).fixedSize()
            Spacer(minLength: 0)
            ViewThatFits(in: .horizontal) {
                filterPicker.pickerStyle(.segmented).tint(scheme.radarFill).fixedSize()
                filterPicker.pickerStyle(.menu).fixedSize()
            }
            TextField(localization.text("ledger.search"), text: Binding(get: { model.query }, set: { model.setQuery($0) }))
                .textFieldStyle(.roundedBorder).frame(width: 180)
            Button { Task { await load(force: true) } } label: {
                Image(systemName: "arrow.clockwise")
            }.help(localization.text("ledger.refresh"))
                .accessibilityLabel(localization.text("ledger.refresh"))
                .disabled(model.loading || store.behaviorChangesBlocked)
        }
    }

    private var filterPicker: some View {
        Picker(localization.text("ledger.filter"), selection: Binding(get: { model.filter }, set: { model.setFilter($0) })) {
            ForEach(PaperLedgerModel.Filter.allCases, id: \.self) { filter in
                Text(localization.text("ledger.filter.\(filter.rawValue)")).tag(filter)
            }
        }.labelsHidden()
    }

    private var paperResults: some View {
        Group {
            if model.loading && model.snapshot == nil {
                ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
            } else if model.papers.isEmpty {
                WorkspaceEmptyState(title: localization.text("ledger.empty"), symbol: "books.vertical",
                    clearTitle: localization.text("action.clear_filters"), clearFilters: model.query.isEmpty && model.filter == .all ? nil : {
                        model.setQuery(""); model.setFilter(.all)
                    })
            } else {
                List(model.papers) { paper in
                    Button { model.select(paper.id) } label: {
                        VStack(alignment: .leading, spacing: 8) {
                            Text(paper.title).font(.radar(15, bold: true))
                                .foregroundStyle(.primary).lineLimit(3).help(paper.title)
                            HStack {
                                Label(localization.text(paper.hasPublicReading ? "ledger.reading" : "ledger.source_only"),
                                    systemImage: paper.hasPublicReading ? "doc.text.magnifyingglass" : "link")
                                Spacer(minLength: 8)
                                Text([paper.firstIncluded, paper.lastIncluded].compactMap { $0 }
                                    .reduce(into: [String]()) { if $0.last != $1 { $0.append($1) } }.joined(separator: " – "))
                                    .monospacedDigit()
                            }.font(.radar(12)).foregroundStyle(.secondary)
                        }.padding(.vertical, 10).frame(maxWidth: .infinity, alignment: .leading)
                    }.buttonStyle(.plain)
                }.listStyle(.inset)
            }
        }
    }

    private func paperHistory(_ paper: LedgerPaperV1) -> some View {
        VStack(spacing: 0) {
            HStack {
                Button { model.select(nil) } label: { Label(localization.text("ledger.back"), systemImage: "chevron.left") }
                Spacer()
            }.padding(.horizontal, 20).padding(.vertical, 12)
            ScrollView {
                VStack(alignment: .leading, spacing: 22) {
                    Text(paper.title).font(.radar(20, bold: true)).textSelection(.enabled)
                        .fixedSize(horizontal: false, vertical: true)
                    ForEach(paper.occurrences) { occurrence in
                        VStack(alignment: .leading, spacing: 12) {
                            Divider()
                            HStack {
                                Text(occurrence.reportDate).monospacedDigit()
                                Text(occurrence.version ?? localization.text("ledger.version_unknown"))
                                Spacer()
                                Text(localization.text(occurrence.paperIndex == nil ? "ledger.source_only" : "ledger.reading"))
                            }.font(.radar(12)).foregroundStyle(.secondary)
                            if occurrence.paperIndex != nil, let topicID = store.selectedTopic?.id {
                                let status = knowledge.paperCoverage(topicID: topicID, paperID: paper.id, version: occurrence.version)?.status
                                Label(localization.text(status?.localizationKey ?? "knowledge.coverage.unknown"),
                                    systemImage: status == .included ? "checkmark.circle" : "circle.dotted")
                                    .font(.radar(12)).foregroundStyle(.secondary)
                            }
                            if occurrence.title != paper.title { Text(occurrence.title).font(.radar(14)) }
                            HStack(spacing: 16) {
                                Button(localization.text("ledger.report")) { open(occurrence, false, false) }
                                if occurrence.paperIndex != nil {
                                    Button(localization.text("paper.open")) { open(occurrence, false, true) }
                                    Button(localization.text("ledger.evidence")) { open(occurrence, true, true) }
                                }
                                if let url = ReportContents.safeURL(occurrence.sourceURL) {
                                    Link(destination: url) { Image(systemName: "arrow.up.right") }
                                        .help(localization.text("paper.original"))
                                        .accessibilityLabel(localization.text("paper.original"))
                                }
                            }.controlSize(.small)
                        }
                    }
                }.frame(maxWidth: 700, alignment: .leading).padding(20)
                    .frame(maxWidth: .infinity, alignment: .top)
            }
        }
    }

    private func load(force: Bool = false) async {
        guard let topicID = store.selectedTopic?.id else { return }
        knowledge.invalidateCoverage(topicID: topicID)
        guard !store.behaviorChangesBlocked else { model.deferLoad(for: topicID); return }
        model.deferLoad(for: nil)
        await model.load(topicID: topicID, reports: references, force: force) { topic, reports in
            try await store.readPaperLedger(topicID: topic, reports: reports)
        }
        guard store.selectedTopic?.id == topicID, loadKey.visible else { return }
        let studyID = knowledge.study(for: topicID)?.id
        await knowledge.load(topicID: topicID) { try await store.readTopicKnowledge(topicID: $0, studyID: studyID) }
    }
}
