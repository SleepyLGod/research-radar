import SwiftUI

struct PaperComparisonView: View {
    let table: ReportContents.Comparison
    let localization: LocalizationStore
    let showEvidence: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("\(localization.text("paper.excerpt")) · \(table.label) · p. \(table.page)")
                    .font(.radar(13, bold: true))
                Spacer()
                Button(action: showEvidence) {
                    Label(localization.text("paper.evidence"), systemImage: "text.quote")
                }
                .controlSize(.small)
            }
            ViewThatFits(in: .horizontal) {
                grid
                ScrollView(.horizontal) { grid }
            }
        }
        .padding(.vertical, 8)
    }

    private var grid: some View {
        Grid(alignment: .trailing, horizontalSpacing: 26, verticalSpacing: 7) {
            GridRow {
                Text(localization.text("paper.source_row"))
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .gridColumnAlignment(.leading)
                ForEach(table.columns, id: \.self) { Text($0) }
            }
            .foregroundStyle(.secondary)
            ForEach(table.rows.indices, id: \.self) { index in
                let row = table.rows[index]
                Divider().gridCellUnsizedAxes(.horizontal)
                GridRow {
                    Text(row.headers.joined(separator: " / "))
                    ForEach(row.values.indices, id: \.self) { Text(row.values[$0]) }
                }
            }
        }
        .font(.radar(13)).textSelection(.enabled).padding(.bottom, 5)
    }
}
