import ResearchRadarCore
import SwiftUI

struct StudyMaterialLabel: View {
    let title: String
    let version: String?
    let limitations: [ReadingLimitationV1]?
    let localization: LocalizationStore

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text([title, version].compactMap { $0 }.joined(separator: " · "))
                .multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
            if let limitations, !limitations.isEmpty {
                Text(limitations.map { localization.text("study.gap.\($0.rawValue)") }.joined(separator: " · "))
                    .font(.radar(12)).foregroundStyle(.secondary)
            }
        }
    }
}

private extension ModelOptionV1 {
    var studyKey: [String] { [providerID, model] }
}

struct FocusedStudyView: View {
    let store: AppStore
    let scope: OrganizeTopicPayloadV1
    let localization: LocalizationStore
    @Environment(\.dismiss) private var dismiss
    @State private var question = ""
    @State private var search = ""
    @State private var selected = Set<String>()
    @State private var choice: RouteRecordV1?

    private var options: [ModelOptionV1] {
        (store.modelOptions ?? []).filter { store.studyProviderReady($0.providerID) }
    }

    private var route: RouteRecordV1? {
        if let choice { return choice }
        if let reader = store.configuration.routes.first(where: { $0.task == "deep_reading" }),
           store.studyProviderReady(reader.providerID) { return reader }
        return options.first.map { routeFor($0) }
    }

    private func routeFor(_ option: ModelOptionV1) -> RouteRecordV1 {
        .init(task: "deep_reading", providerID: option.providerID, model: option.model,
              reasoningEffort: option.defaultEffort)
    }

    var body: some View {
        let query = question.trimmingCharacters(in: .whitespacesAndNewlines)
        let papers = store.topicKnowledge.eligiblePapers(for: scope.topicID)
        let visible = papers.filter { search.isEmpty || $0.title.localizedCaseInsensitiveContains(search) }
        VStack(alignment: .leading, spacing: 16) {
            Text(localization.text("study.title")).font(.radar(18, bold: true))
            TextField(localization.text("study.question"), text: $question, axis: .vertical)
                .lineLimit(2...4).textFieldStyle(.roundedBorder)
            HStack {
                Text(localization.text("study.materials")).fontWeight(.medium)
                Spacer()
                Text("\(selected.count) / \(papers.count)").monospacedDigit().foregroundStyle(.secondary)
                TextField(localization.text("ledger.search"), text: $search)
                    .textFieldStyle(.roundedBorder).frame(width: 160)
            }
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    ForEach(visible) { paper in
                        Toggle(isOn: Binding(get: { selected.contains(paper.id) }, set: { on in
                            if on { selected.insert(paper.id) } else { selected.remove(paper.id) }
                        })) {
                            StudyMaterialLabel(title: paper.title, version: paper.version,
                                               limitations: paper.limitations, localization: localization)
                        }.toggleStyle(.checkbox)
                    }
                }.frame(maxWidth: .infinity, alignment: .leading)
            }
            .overlay {
                if visible.isEmpty {
                    Text(localization.text("graph.no_match")).foregroundStyle(.secondary)
                }
            }
            Divider()
            if let route {
                modelChoice(route)
            } else {
                Text(localization.text("study.no_model")).foregroundStyle(.secondary)
            }
            Text(localization.text("study.notice")).font(.radar(12)).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            HStack {
                Spacer()
                Button(localization.text("action.cancel")) { dismiss() }.keyboardShortcut(.cancelAction)
                Button(localization.text("study.run")) {
                    guard let route else { return }
                    let study = FocusedStudyV1(papers: papers.map(\.id).filter(selected.contains),
                                               provider: route.providerID, model: route.model,
                                               effort: store.configuration.effectiveEffort(for: route))
                    dismiss()
                    Task { await store.startStudy(scope: scope, question: query, study: study) }
                }
                .disabled(query.isEmpty || query.unicodeScalars.count > 10_000 ||
                          selected.isEmpty || route == nil || store.behaviorChangesBlocked)
                .buttonStyle(RadarButtonStyle(prominent: true))
            }.buttonStyle(RadarButtonStyle())
        }.font(.radar(13)).padding(22).frame(width: 540, height: 478)
            .task { await store.loadModelOptionsIfNeeded() }
    }

    private func modelChoice(_ route: RouteRecordV1) -> some View {
        let option = options.first { $0.providerID == route.providerID && $0.model == route.model }
        return HStack {
            Picker(localization.text("study.model"), selection: Binding(
                get: { option?.studyKey ?? [] },
                set: { value in choice = options.first { $0.studyKey == value }.map(routeFor) }
            )) {
                if option == nil { Text(route.model).tag([String]()) }
                ForEach(options, id: \.studyKey) { option in
                    Text("\(option.title) · \(option.providerID)").tag(option.studyKey)
                }
            }
            if let option {
                Picker(localization.text("setting.reasoning_effort"), selection: Binding(
                    get: { store.configuration.effectiveEffort(for: route) ?? option.defaultEffort },
                    set: { choice = routeFor(option); choice?.reasoningEffort = $0 }
                )) {
                    ForEach(option.efforts, id: \.self) { Text(localization.text("effort.\($0)")).tag($0) }
                }.labelsHidden().fixedSize()
            }
        }
    }
}
