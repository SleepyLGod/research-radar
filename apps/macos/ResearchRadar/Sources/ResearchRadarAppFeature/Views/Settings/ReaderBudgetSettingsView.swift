import ResearchRadarCore
import SwiftUI

struct ReaderBudgetSettingsView: View {
    let store: AppStore
    let localization: LocalizationStore

    private var models: [RouteRecordV1] {
        var seen = Set<[String]>()
        return store.readerBudgetRoutes.filter { seen.insert([$0.providerID, $0.model]).inserted }
    }

    var body: some View {
        DisclosureGroup {
            ForEach(models, id: \.task) { route in
                ReaderBudgetEditor(store: store, localization: localization, route: route)
                    .id("\(route.providerID):\(route.model):\(route.task)")
            }
            Text(localization.text("setting.reader_budget_help"))
                .font(.radar(12)).foregroundStyle(.secondary)
        } label: {
            HStack {
                Text(localization.text("setting.reader_budget"))
                if store.readerBudgetRoutes.contains(where: { route in
                    if route.task == "report_localization" && !store.configuration.topics.contains(where: { $0.reportLanguage == .chinese }) {
                        return false
                    }
                    guard let provider = store.configuration.providers.first(where: { $0.id == route.providerID })
                    else { return false }
                    return provider.kind != "local" && provider.readerContexts?[route.model] == nil
                }) {
                    Label(localization.text("status.not_configured"), systemImage: "exclamationmark.triangle")
                        .foregroundStyle(.secondary).font(.radar(12))
                }
            }
        }
    }

}

private struct ReaderBudgetEditor: View {
    let store: AppStore
    let localization: LocalizationStore
    let route: RouteRecordV1
    @State private var context = ""
    @State private var output = ""
    @State private var overhead = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            LabeledContent(route.model) {
                Text(store.readerBudgetRoutes.filter { $0.providerID == route.providerID && $0.model == route.model }
                    .map { localization.text("model.\($0.task)") }.joined(separator: " · ")).font(.radar(12))
            }
            TextField(localization.text("setting.context_window"), text: $context)
            TextField(localization.text("setting.output_reserve"), text: $output)
            TextField(localization.text("setting.overhead_reserve"), text: $overhead)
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
        }
        .disabled(store.behaviorChangesBlocked)
        .onAppear {
            if let budget = store.configuration.providers.first(where: { $0.id == route.providerID })?.readerContexts?[route.model] {
                context = String(budget.contextWindowTokens)
                output = String(budget.outputReserveTokens)
                overhead = String(budget.overheadReserveTokens)
            }
        }
    }
}
