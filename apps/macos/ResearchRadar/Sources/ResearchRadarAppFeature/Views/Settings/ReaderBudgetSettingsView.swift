import ResearchRadarCore
import SwiftUI

struct ReaderBudgetSettingsView: View {
    let store: AppStore
    let localization: LocalizationStore

    var language: ReportLanguageV1?

    private var routes: [RouteRecordV1] { store.reportRoutes(language: language) }

    private var models: [RouteRecordV1] {
        var seen = Set<[String]>()
        return routes.filter { seen.insert([$0.providerID, $0.model]).inserted }
    }

    var body: some View {
        DisclosureGroup {
            ForEach(models, id: \.task) { route in
                ReaderBudgetEditor(store: store, localization: localization, route: route, routes: routes)
                    .id("\(route.providerID):\(route.model):\(route.task)")
            }
            Text(localization.text("setting.reader_budget_help"))
                .font(.radar(12)).foregroundStyle(.secondary)
        } label: {
            HStack {
                Text(localization.text("setting.reader_budget"))
                if routes.contains(where: { route in
                    if language == nil && route.task == "report_localization" && !store.configuration.topics.contains(where: { $0.reportLanguage == .chinese }) {
                        return false
                    }
                    guard let provider = store.configuration.providers.first(where: { $0.id == route.providerID })
                    else { return false }
                    return provider.kind != "local" && store.readerBudget(for: route) == nil
                }) {
                    Label(localization.text("status.not_configured"), systemImage: "exclamationmark.triangle")
                        .foregroundStyle(.secondary).font(.radar(12))
                } else if !models.isEmpty && models.allSatisfy({ route in
                    store.budgetPreset(for: route) != nil && store.budgetOverride(for: route) == nil
                }) {
                    Text(localization.text("setting.budget_preset")).font(.radar(12)).foregroundStyle(.secondary)
                }
            }
        }
    }
}

private struct ReaderBudgetEditor: View {
    let store: AppStore
    let localization: LocalizationStore
    let route: RouteRecordV1
    let routes: [RouteRecordV1]
    @State private var context = ""
    @State private var output = ""
    @State private var overhead = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            LabeledContent(route.model) {
                Text(routes.filter { $0.providerID == route.providerID && $0.model == route.model }
                    .map { localization.text("model.\($0.task)") }.joined(separator: " · ")).font(.radar(12))
            }
            if store.budgetPreset(for: route) != nil {
                if store.budgetOverride(for: route) != nil {
                    Button(localization.text("setting.restore_budget")) {
                        store.performAction {
                            try store.setReaderContextBudget(providerID: route.providerID, model: route.model, budget: nil)
                        }
                    }
                } else {
                    Text(localization.text("setting.budget_preset")).font(.radar(12)).foregroundStyle(.secondary)
                }
            }
            LabeledContent(localization.text("setting.context_window")) {
                TextField("", text: $context)
            }
            LabeledContent(localization.text("setting.output_reserve")) {
                TextField("", text: $output)
            }
            LabeledContent(localization.text("setting.overhead_reserve")) {
                TextField("", text: $overhead)
            }
            Button(localization.text("action.save")) {
                store.performAction {
                    guard let context = Int(context), let output = Int(output), let overhead = Int(overhead) else {
                        throw AppStoreError.researchConfiguration("reader_context_invalid")
                    }
                    let budget = ReaderContextBudgetV1(contextWindowTokens: context,
                        outputReserveTokens: output, overheadReserveTokens: overhead)
                    do { try budget.validate() }
                    catch { throw AppStoreError.researchConfiguration("reader_context_invalid") }
                    try store.setReaderContextBudget(providerID: route.providerID, model: route.model, budget: budget)
                }
            }
            .padding(.leading, SettingsRowStyle.controlInset)
        }
        .disabled(store.behaviorChangesBlocked)
        .onChange(of: store.readerBudget(for: route), initial: true) { _, budget in
            context = budget.map { String($0.contextWindowTokens) } ?? ""
            output = budget.map { String($0.outputReserveTokens) } ?? ""
            overhead = budget.map { String($0.overheadReserveTokens) } ?? ""
        }
    }
}
