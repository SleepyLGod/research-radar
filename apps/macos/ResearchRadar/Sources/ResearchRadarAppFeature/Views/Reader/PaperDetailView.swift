import AppKit
import ResearchRadarCore
import SwiftUI

struct PaperDetailView: View {
    let paper: ReportContents.Paper
    let figures: [PaperFiguresModel.Figure]
    let localization: LocalizationStore

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            ReadingTypography.text(paper.title, size: 22, title: true).lineSpacing(3)
                .fixedSize(horizontal: false, vertical: true)
            HStack(spacing: 12) {
                if let version = paper.version {
                    Text(version).monospacedDigit().foregroundStyle(.secondary)
                }
                if let url = paper.sourceURL {
                    Link(destination: url) { Label(localization.text("paper.original"), systemImage: "arrow.up.right") }
                }
            }
            .font(.system(size: 13))
        }.padding(.bottom, 8)
        ForEach(paper.paragraphs, id: \.key) { paragraph in
            VStack(alignment: .leading, spacing: 10) {
                Text(localization.text("paper.\(paragraph.key)")).font(.system(size: 16, weight: .semibold))
                    .accessibilityAddTraits(.isHeader)
                ReadingTypography.text(paragraph.text, size: 15).lineSpacing(6).textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
            }.id(PaperReadingSection.ID.paragraph(paragraph.key))
        }
        if !figures.isEmpty {
            Text(localization.text("paper.figures")).font(.system(size: 16, weight: .semibold))
                .id(PaperReadingSection.ID.figures)
            ForEach(figures) { figure in
                PaperFigureView(figure: figure, localization: localization)
            }
        }
    }
}

private struct PaperFigureView: View {
    let figure: PaperFiguresModel.Figure
    let localization: LocalizationStore

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Image(nsImage: figure.image).resizable().scaledToFit().accessibilityLabel(figure.content.displayCaption)
            Text(figure.content.displayCaption).font(.system(size: 13)).textSelection(.enabled)
            if let explanation = figure.content.explanation, !explanation.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                Text(explanation).font(.system(size: 14)).lineSpacing(5).textSelection(.enabled)
            }
            if let original = figure.content.originalCaption {
                DisclosureGroup(localization.text("paper.original_caption")) {
                    Text(original).font(.system(size: 13)).textSelection(.enabled)
                }
            }
            if let attribution = figure.content.attribution {
                Text(attribution).font(.system(size: 12)).foregroundStyle(.secondary)
            }
        }
    }
}
