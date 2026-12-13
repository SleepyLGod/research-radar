import SwiftUI

struct PaperComparisonView: View {
    let table: ReportContents.Comparison
    let localization: LocalizationStore
    let focus: FocusState<EvidenceButton?>.Binding
    let origin: EvidenceButton
    let showEvidence: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                let page = String(format: localization.text("paper.page"), table.page)
                Text("\(localization.text("paper.excerpt")) · \(table.label) · \(page)")
                    .font(.radar(13, bold: true))
                Spacer()
                Button(action: showEvidence) {
                    Label(localization.text("paper.evidence"), systemImage: "text.quote")
                }
                .controlSize(.small)
                .focused(focus, equals: origin)
            }
            ViewThatFits(in: .horizontal) {
                grid
                ScrollView(.horizontal) { grid }
            }
        }
        .padding(14)
        .background(.quaternary.opacity(0.36), in: RoundedRectangle(cornerRadius: 6))
    }

    private var grid: some View {
        Grid(alignment: .trailing, horizontalSpacing: 26, verticalSpacing: 7) {
            GridRow {
                Text(localization.text("paper.source_row"))
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .gridColumnAlignment(.leading)
                ForEach(table.columns.indices, id: \.self) { Text(table.columns[$0]) }
            }
            .font(.radar(12, bold: true)).foregroundStyle(.secondary)
            ForEach(table.rows.indices, id: \.self) { index in
                let row = table.rows[index]
                Divider().gridCellUnsizedAxes(.horizontal)
                GridRow {
                    Text(row.headers.joined(separator: " / "))
                    ForEach(row.values.indices, id: \.self) { Text(row.values[$0]) }
                }
            }
        }
        .font(.radar(13)).monospacedDigit().textSelection(.enabled)
    }
}
