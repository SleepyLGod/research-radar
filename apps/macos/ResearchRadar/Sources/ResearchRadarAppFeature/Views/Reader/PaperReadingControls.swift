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
            Picker(localization.text("paper.switch"), selection: Binding(
                get: { selected.id }, set: { select($0) }
            )) {
                ForEach(papers) { paper in Text(paper.title).lineLimit(1).tag(paper.id) }
            }
            .labelsHidden().pickerStyle(.menu)
            .frame(maxWidth: .infinity, alignment: .leading)
            .help(localization.text("paper.switch") + ": " + selected.title)
            .accessibilityLabel(localization.text("paper.switch"))
            .accessibilityIdentifier("paper.switch")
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
        .font(.system(size: 13))
    }
}
