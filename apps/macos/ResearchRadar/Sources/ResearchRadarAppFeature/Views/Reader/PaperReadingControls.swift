import SwiftUI

struct PaperReadingControls: View {
    let papers: [ReportContents.Paper]
    let selected: ReportContents.Paper
    let sections: [PaperReadingSection]
    let localization: LocalizationStore
    let select: (Int) -> Void
    let jump: (PaperReadingSection.ID) -> Void

    var body: some View {
        HStack(spacing: 10) {
            if papers.count > 1, let index = papers.firstIndex(where: { $0.id == selected.id }) {
                Menu {
                    Picker(localization.text("paper.switch"), selection: Binding(
                        get: { selected.id }, set: { select($0) }
                    )) {
                        ForEach(papers) { paper in Text(paper.title).tag(paper.id) }
                    }.pickerStyle(.inline)
                } label: {
                    Text("\(index + 1) / \(papers.count)").monospacedDigit()
                }
                .fixedSize()
                .help(localization.text("paper.switch") + ": " + selected.title)
                .accessibilityLabel(localization.text("paper.switch"))
                .accessibilityValue(selected.title)
                .accessibilityIdentifier("paper.switch")
            }
            Spacer(minLength: 0)
            if !sections.isEmpty {
                Menu {
                    ForEach(sections) { section in
                        Button(localization.text(section.titleKey)) { jump(section.id) }
                    }
                } label: {
                    Label(localization.text("paper.jump"), systemImage: "list.bullet")
                        .labelStyle(.iconOnly)
                }
                .fixedSize()
                .help(localization.text("paper.jump"))
                .accessibilityIdentifier("paper.jump")
            }
        }
        .font(.radar(13))
        .menuStyle(.borderlessButton)
    }
}
