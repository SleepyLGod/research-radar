import ResearchRadarCore
import SwiftUI

struct ModelRouteSettingsView: View {
    let store: AppStore
    let localization: LocalizationStore
    var language: ReportLanguageV1?
    @State private var confirmFallback = false

    private var options: [ModelOptionV1] {
        (store.modelOptions ?? []).filter { option in
            store.configuration.providers.contains { $0.id == option.providerID }
        }
    }

    var body: some View {
        Section(localization.text("model.title")) {
            ForEach(store.reportRoutes(language: language), id: \.task) { route in
                row(route)
            }
            if options.isEmpty && (store.modelOptions != nil || store.modelOptionsLoadFailed) {
                HStack {
                    Text(localization.text("model.read_only")).font(.radar(12)).foregroundStyle(.secondary)
                    if store.modelOptionsLoadFailed {
                        Button { Task { await store.loadModelOptionsIfNeeded() } } label: {
                            Label(localization.text("action.refresh_storage"), systemImage: "arrow.clockwise")
                        }.disabled(store.behaviorChangesBlocked)
                    }
                }
            }
            ForEach(store.configuration.independentReaderRoutes, id: \.task) { route in
                LabeledContent(localization.text("model.custom") + " · " + localization.text("check.name.\(route.task)"),
                               value: description(route))
                    .font(.radar(12)).foregroundStyle(.secondary)
            }
            ReaderBudgetSettingsView(store: store, localization: localization, language: language)
        }
        .task { await store.loadModelOptionsIfNeeded() }
        .onChange(of: store.behaviorChangesBlocked) { _, busy in
            if !busy && store.modelOptions == nil && !store.modelOptionsLoadFailed {
                Task { await store.loadModelOptionsIfNeeded() }
            }
        }
        .confirmationDialog(localization.text("confirm.verifier_fallback"), isPresented: $confirmFallback) {
            Button(localization.text("action.use_deepseek_verifier")) {
                if let option = options.first(where: { $0.providerID == "deepseek" }) {
                    store.performAction { try store.selectModel(option, for: "verifier") }
                }
            }
        } message: { Text(localization.text("confirm.verifier_fallback_detail")) }
    }

    private func effortTitle(_ effort: String) -> String {
        let key = "effort.\(effort)"
        let title = localization.text(key)
        return title == key ? effort : title
    }

    private func description(_ route: RouteRecordV1) -> String {
        [route.providerID, route.model, store.configuration.effectiveEffort(for: route).map(effortTitle)]
            .compactMap { $0 }.joined(separator: " · ")
    }

    private func row(_ route: RouteRecordV1) -> some View {
        let label = localization.text("model.\(route.task)")
        let selected = options.first { $0.providerID == route.providerID && $0.model == route.model }
        let level = store.configuration.effectiveEffort(for: route) ?? "—"
        return HStack(spacing: language == nil ? 16 : 8) {
            Text(label).frame(width: language == nil ? SettingsRowStyle.labelWidth : 76, alignment: .leading)
            if options.isEmpty {
                Text(description(route)).foregroundStyle(.secondary)
            } else {
                Picker(label, selection: Binding(
                    get: { selected?.model ?? "" },
                    set: { model in
                        guard let option = options.first(where: { $0.model == model }) else { return }
                        if route.task == "verifier", route.providerID != "deepseek", option.providerID == "deepseek" {
                            confirmFallback = true
                        } else {
                            store.performAction { try store.selectModel(option, for: route.task) }
                        }
                    }
                )) {
                    if selected == nil { Text(localization.text("model.custom") + " · " + description(route)).tag("") }
                    ForEach(options, id: \.model) { Text($0.title).font(.radar(13)).tag($0.model) }
                }.labelsHidden().frame(maxWidth: 210, alignment: .leading)
                if let selected {
                    Picker(label + " · " + localization.text("setting.reasoning_effort"), selection: Binding(
                        get: { level },
                        set: { value in store.performAction { try store.selectModel(selected, for: route.task, effort: value) } }
                    )) {
                        if !selected.efforts.contains(level) { Text(level).tag(level) }
                        ForEach(selected.efforts, id: \.self) { Text(effortTitle($0)).font(.radar(13)).tag($0) }
                    }.labelsHidden().frame(width: 116, alignment: .trailing)
                }
            }
        }
        .pickerStyle(.menu)
        .disabled(store.behaviorChangesBlocked)
    }
}
