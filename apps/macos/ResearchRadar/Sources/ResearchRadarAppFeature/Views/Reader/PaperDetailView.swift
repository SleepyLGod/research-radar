import AppKit
import ResearchRadarCore
import SwiftUI

struct ReadingHighlight: ViewModifier {
    var selected = false
    @State private var hovered = false

    func body(content: Content) -> some View {
        content
            .overlay {
                RoundedRectangle(cornerRadius: 6)
                    .fill(.tint.opacity(selected ? 0.16 : hovered ? 0.08 : 0))
                    .allowsHitTesting(false)
            }
            .onHover { hovered = $0 }
    }
}

struct PaperDetailView: View {
    let paper: ReportContents.Paper
    let figures: [PaperFiguresModel.Figure]
    let localization: LocalizationStore
    let focus: FocusState<EvidenceButton?>.Binding
    let showCitation: (ReportContents.Citation, EvidenceButton) -> Void

    var selectedCitation: Int?

    var body: some View {
        let inline = Set(paper.paragraphs.flatMap(\.blocks).flatMap { $0.attachments?.figures ?? [] })
        let hasCitations = paper.paragraphs.contains { $0.blocks.contains { $0.citation != nil } }
        let gallery = figures.filter { !inline.contains($0.content.relativePath) }
        VStack(alignment: .leading, spacing: 12) {
            ReadingTypography.text(paper.title, size: 22, title: true).lineSpacing(3)
                .fixedSize(horizontal: false, vertical: true)
            HStack(spacing: 12) {
                if let version = paper.version {
                    Text(version).monospacedDigit().foregroundStyle(.secondary)
                }
                if let url = paper.sourceURL {
                    Link(destination: url) { Label(localization.text("paper.original"), systemImage: "arrow.up.right") }
                        .foregroundStyle(.tint)
                }
            }
            .font(.radar(13))
        }.padding(.bottom, 8)
        ForEach(paper.paragraphs, id: \.key) { paragraph in
            VStack(alignment: .leading, spacing: 10) {
                Text(localization.text("paper.\(paragraph.key)")).font(.radar(16, bold: true))
                    .accessibilityAddTraits(.isHeader)
                ForEach(paragraph.blocks.indices, id: \.self) { index in
                    let block = paragraph.blocks[index]
                    let row = HStack(alignment: .firstTextBaseline, spacing: 8) {
                        ReadingTypography.text(block.text, size: 15).lineSpacing(6).textSelection(.enabled)
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        if let citation = block.citation {
                            let label = "\(localization.text("paper.evidence")) \(citation.number)"
                            let origin = EvidenceButton.citation(citation.number)
                            Button { showCitation(citation, origin) } label: {
                                Text("[\(citation.number)]").font(.radar(12))
                                    .frame(minWidth: 42, minHeight: 22).contentShape(Rectangle())
                            }
                            .buttonStyle(.plain).foregroundStyle(.tint)
                            .modifier(ReadingHighlight(selected: selectedCitation == citation.number))
                            .focused(focus, equals: origin)
                            .help(label).accessibilityLabel(label)
                            .accessibilityIdentifier("paper.citation.\(citation.number)")
                        } else if hasCitations {
                            Color.clear.frame(width: 42, height: 1)
                        }
                    }
                    if let citation = block.citation {
                        row.id(EvidenceButton.citation(citation.number))
                    } else {
                        row
                    }
                    if let tables = block.attachments?.tables, let citation = block.citation {
                        ForEach(tables.indices, id: \.self) { i in
                            if let source = tables[i].evidence(in: citation) {
                                let origin = EvidenceButton.comparison(citation.number, i)
                                PaperComparisonView(table: tables[i], localization: localization, focus: focus, origin: origin) {
                                    showCitation(source, origin)
                                }
                                .id(origin)
                            }
                        }
                    }
                    if let sources = block.attachments?.tableSources, !sources.isEmpty {
                        Text(sources.joined(separator: " / "))
                            .font(.radar(12)).foregroundStyle(.secondary).textSelection(.enabled)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    ForEach(figures.filter { block.attachments?.figures?.contains($0.content.relativePath) == true }) { figure in
                        if gallery.isEmpty && figure.id == figures.first?.id {
                            PaperFigureView(figure: figure, localization: localization)
                                .id(PaperReadingSection.ID.figures)
                        } else {
                            PaperFigureView(figure: figure, localization: localization)
                        }
                    }
                }
            }.id(PaperReadingSection.ID.paragraph(paragraph.key))
        }
        if !gallery.isEmpty {
            Text(localization.text("paper.figures")).font(.radar(16, bold: true))
                .id(PaperReadingSection.ID.figures)
            ForEach(gallery) { figure in
                PaperFigureView(figure: figure, localization: localization)
            }
        }
    }
}

private struct PaperFigureView: View {
    let figure: PaperFiguresModel.Figure
    let localization: LocalizationStore

    @State private var expanded = false

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Button { expanded = true } label: {
                Image(nsImage: figure.image).resizable().scaledToFit()
                    .accessibilityLabel(figure.content.displayCaption)
            }
            .buttonStyle(.plain)
            .help(localization.text("paper.expand_figure"))
            .sheet(isPresented: $expanded) {
                VStack(alignment: .trailing) {
                    Button { expanded = false } label: { Image(systemName: "xmark") }
                        .accessibilityLabel(localization.text("action.close"))
                        .keyboardShortcut(.cancelAction)
                    ScrollView([.horizontal, .vertical]) {
                        Image(nsImage: figure.image).resizable().scaledToFit()
                            .frame(width: max(figure.image.size.width, 1050))
                            .accessibilityLabel(figure.content.displayCaption)
                    }
                    Text(figure.content.displayCaption).font(.radar(13)).lineLimit(3)
                }
                .padding().frame(minWidth: 420, idealWidth: 780, minHeight: 300, idealHeight: 480)
            }
            Text(figure.content.displayCaption).font(.radar(13)).textSelection(.enabled)
            if let explanation = figure.content.explanation, !explanation.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                Text(explanation).font(.radar(14)).lineSpacing(5).textSelection(.enabled)
            }
            if let original = figure.content.originalCaption {
                DisclosureGroup(localization.text("paper.original_caption")) {
                    Text(original).font(.radar(13)).textSelection(.enabled)
                }
            }
            if let attribution = figure.content.attribution {
                Text(attribution).font(.radar(12)).foregroundStyle(.secondary)
            }
        }
    }
}
