import ResearchRadarCore
import SwiftUI

struct TopicKnowledgeView: View {
    let store: AppStore
    let model: TopicKnowledgeModel
    let localization: LocalizationStore
    var works = KnowledgeWorks()
    var openPaper: ((String) -> Void)? = nil
    @State private var confirming = false
    @State private var confirmedScope: OrganizeTopicPayloadV1?
    @State private var showingInfo = false

    private var topicID: String { store.selectedTopic?.id ?? "" }
    private var progress: TopicKnowledgePresentation { .init(topicID: topicID, jobs: store.jobs) }
    private var route: String {
        guard let route = store.configuration.routes.first(where: { $0.task == "deep_reading" }) else { return "—" }
        return "\(route.providerID) / \(route.model)"
    }

    var body: some View {
        let study = model.study(for: topicID)
        let summary = model.current(for: topicID)
        let coverage = model.coverage(for: topicID)
        let exploring = model.graphSelection(for: topicID).mode == .explore
        let action = summary == nil ? "knowledge.organize" :
            (coverage?.needsUpdate == true ? "knowledge.update" : "knowledge.reorganize")
        HStack(spacing: 12) {
            if model.studies(for: topicID).isEmpty {
                Text(localization.text("study.all")).font(.radar(13, bold: true))
            } else {
                studyMenu
            }
            if let summary {
                let count = model.graph(for: topicID).map { works.representatives($0.papers).count } ?? summary.paperCount
                Text(localization.workCount(count, versions: summary.paperCount))
                    .foregroundStyle(.secondary).fixedSize()
                if exploring {
                    Button { showingInfo.toggle() } label: { Image(systemName: "info.circle") }
                        .buttonStyle(.borderless).help(localization.text("knowledge.title"))
                        .accessibilityLabel(localization.text("knowledge.title"))
                        .popover(isPresented: $showingInfo, arrowEdge: .bottom) { snapshotInfo(summary) }
                }
            }
            Spacer(minLength: 0)
            if exploring {
                KnowledgeGraphControls(topicID: topicID, model: model, localization: localization)
            }
            if study == nil {
                if let coverage, coverage.needsUpdate {
                    KnowledgeCoverageControl(coverage: coverage, ledger: store.paperLedger.snapshot,
                                             localization: localization, openPaper: openPaper)
                }
                if !progress.isActive {
                    Group {
                        if summary != nil && coverage?.status == .current {
                            Menu {
                                Button(localization.text(action), systemImage: "arrow.clockwise", action: confirmOrganization)
                            } label: { Image(systemName: "ellipsis.circle") }
                            .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize()
                        } else {
                            Button(action: confirmOrganization) {
                                ViewThatFits(in: .horizontal) {
                                    Label(localization.text(action), systemImage: "square.stack.3d.up").fixedSize()
                                    Image(systemName: "square.stack.3d.up")
                                }
                            }.buttonStyle(.borderless).foregroundStyle(.tint)
                        }
                    }
                    .accessibilityLabel(localization.text(action))
                    .help(localization.text(action))
                    .disabled(store.behaviorChangesBlocked || store.selectedTopicOrganization == nil)
                }
            }
        }
        .controlSize(.small).font(.radar(12))
        .confirmationDialog(localization.text("knowledge.confirm"), isPresented: $confirming, titleVisibility: .visible) {
            Button(localization.text(action)) {
                if let scope = confirmedScope { Task { await store.organizeSelectedTopic(expectedScope: scope) } }
            }
            Button(localization.text("action.cancel"), role: .cancel) {}
        } message: {
            Text(localization.text("knowledge.confirm_detail") + "\n" + route)
        }
    }

    private func confirmOrganization() {
        confirmedScope = store.selectedTopicOrganization
        confirming = true
    }

    private var studyMenu: some View {
        let studies = model.studies(for: topicID)
        let current = model.study(for: topicID)
        let title = current?.researchQuestion ?? localization.text(
            model.current(for: topicID) == nil ? "study.saved" : "study.all")
        let showQuestion = current != nil && model.graphSelection(for: topicID).mode == .explore
        let label = current != nil && !showQuestion ? localization.text("study.title") : title
        return Menu {
            Picker(localization.text("study.scope"), selection: Binding(
                get: { current?.id },
                set: { [topicID] id in
                    guard id != current?.id else { return }
                    Task {
                        await model.load(topicID: topicID) {
                            try await store.readTopicKnowledge(topicID: $0, studyID: id)
                        }
                    }
                }
            )) {
                Text(localization.text("study.all")).tag(String?.none)
                ForEach(studies) { item in
                    let date = TopicKnowledgePresentation.localDate(item.createdAt, time: .shortened)
                    Text("\(date) · \(localization.paperCount(item.paperCount)) · \(item.researchQuestion)")
                        .tag(Optional(item.id))
                }
            }.pickerStyle(.inline)
        } label: {
            Text(label).font(.radar(13, bold: true)).lineLimit(1).truncationMode(.tail)
        }
        .menuStyle(.borderlessButton)
        .frame(maxWidth: showQuestion ? 320 : nil, alignment: .leading)
        .fixedSize(horizontal: !showQuestion, vertical: true)
        .disabled(store.behaviorChangesBlocked || model.isLoading(topicID: topicID))
        .help(title)
    }

    private func snapshotInfo(_ summary: KnowledgeSummaryV1) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(localization.text("knowledge.title")).font(.radar(14, bold: true))
            HStack(spacing: 12) {
                count(summary.groupCount, "knowledge.groups")
                count(model.graph(for: topicID).map { works.connections($0.relations).count } ?? summary.relationCount, "knowledge.relations")
            }
            Text(TopicKnowledgePresentation.localDate(summary.createdAt)).monospacedDigit().foregroundStyle(.secondary)
            if model.study(for: topicID) == nil, model.coverage(for: topicID)?.status == .current {
                Text(localization.text("knowledge.coverage.current")).foregroundStyle(.secondary)
            }
            if let graph = model.graph(for: topicID) {
                let selected = model.graphSelection(for: topicID).facetID
                if let facet = graph.facets.first(where: { $0.id == selected }) {
                    Divider()
                    Text(facet.label).fontWeight(.medium)
                    Text(facet.description).fixedSize(horizontal: false, vertical: true)
                }
            }
            Divider()
            Text(localization.text("graph.interpretation_help")).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }.font(.radar(13)).padding(18).frame(width: 310, alignment: .leading)
    }

    private func count(_ value: Int, _ key: String) -> some View {
        Text("\(value) \(localization.text(key))").monospacedDigit()
    }
}

/// Exceptional states stay visible; quiet snapshot metadata lives in the information popover.
struct TopicKnowledgeNotice: View {
    let store: AppStore
    let model: TopicKnowledgeModel
    let localization: LocalizationStore
    private var topicID: String { store.selectedTopic?.id ?? "" }
    private var progress: TopicKnowledgePresentation { .init(topicID: topicID, jobs: store.jobs) }

    var body: some View {
        let status = progress.statusKey.flatMap { $0 == "knowledge.ready" ? nil : $0 }
        let errorCode = progress.isActive ? nil : progress.job?.error?.code
        let unknown = model.study(for: topicID) == nil && model.graphSelection(for: topicID).mode != .ledger
            && model.coverage(for: topicID)?.status == .unknown && !progress.isActive && !model.isLoading(topicID: topicID)
        if status != nil || errorCode != nil || model.error(for: topicID) != nil || unknown {
            VStack(alignment: .leading, spacing: 6) {
                if progress.isActive, let study = progress.job?.organization?.study {
                    Text("\(localization.text(store.cancellationRequested ? "today.cancelling" : "study.running")) · \(localization.paperCount(study.papers.count)) · \(study.model)")
                } else if let status {
                    Text(localization.text(store.cancellationRequested && progress.isActive ? "today.cancelling" : status))
                }
                if let errorCode {
                    Text(UserFacingErrorCatalog(localization: localization).message(for: errorCode)).foregroundStyle(.secondary)
                }
                if let key = model.error(for: topicID) { Text(localization.text(key)).foregroundStyle(.secondary) }
                else if unknown { Text(localization.text("knowledge.coverage.unknown")).foregroundStyle(.secondary) }
            }.font(.radar(12)).frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, 20).padding(.bottom, 10)
        }
    }
}
