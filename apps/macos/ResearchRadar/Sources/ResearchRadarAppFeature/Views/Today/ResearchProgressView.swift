import SwiftUI

struct ResearchProgressView: View {
    let progress: ResearchProgressPresentation
    let localization: LocalizationStore

    var body: some View {
        if let index = progress.steps.firstIndex(where: { $0.state == .current || $0.state == .stopping }) {
            let step = progress.steps[index]
            let position = "\(index + 1) / \(progress.steps.count)"
            HStack(spacing: 6) {
                if step.state == .stopping {
                    Text(localization.text(step.stage.localizationKey))
                }
                Text(position).monospacedDigit().fixedSize()
                    .accessibilityLabel(localization.text("label.research_progress") + ": " + position)
            }
            .font(.subheadline).foregroundStyle(.secondary)
        }
    }
}
