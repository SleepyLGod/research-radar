import Foundation

extension AppConfigurationV1 {
    private static let auxiliaryTasks = ["source_gist", "anchor_repair", "topic_bootstrap"]

    public func effectiveEffort(for route: RouteRecordV1) -> String? {
        route.reasoningEffort ?? providers.first { $0.id == route.providerID }?.reasoningEffort
    }

    public var independentReaderRoutes: [RouteRecordV1] {
        guard let reader = routes.first(where: { $0.task == "deep_reading" }) else { return [] }
        return routes.filter {
            Self.auxiliaryTasks.contains($0.task) && ($0.independent == true ||
                $0.providerID != reader.providerID || $0.model != reader.model ||
                $0.reasoningEffort != reader.reasoningEffort)
        }
    }

    /// Edit one role without changing shared provider settings or borrowing another model's budget.
    public mutating func selectModel(_ option: ModelOptionV1, for task: String, effort: String? = nil) throws {
        guard ["deep_reading", "report_localization", "verifier"].contains(task),
              let old = routes.first(where: { $0.task == task }),
              providers.contains(where: { $0.id == option.providerID }) else {
            throw DurableStateValidationError.invalidValue
        }
        let retained = effectiveEffort(for: old).flatMap { option.efforts.contains($0) ? $0 : nil }
        let level = effort ?? retained ?? option.defaultEffort
        guard option.efforts.contains(level) else { throw DurableStateValidationError.invalidValue }

        let independent = independentReaderRoutes.map(\.task)
        for index in routes.indices {
            let name = routes[index].task
            if task == "deep_reading", Self.auxiliaryTasks.contains(name) {
                if independent.contains(name) {
                    routes[index].independent = true
                    continue
                }
            } else if name != task { continue }
            routes[index] = RouteRecordV1(task: name, providerID: option.providerID,
                                          model: option.model, reasoningEffort: level)
        }
    }
}
