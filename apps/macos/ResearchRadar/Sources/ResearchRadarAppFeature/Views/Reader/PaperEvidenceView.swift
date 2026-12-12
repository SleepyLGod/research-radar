import SwiftUI

struct PaperEvidenceSheet: View {
    let evidence: ReportBrowserModel.EvidencePresentation
    let localization: LocalizationStore
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        VStack(spacing: 0) {
            HStack(alignment: .top, spacing: 16) {
                VStack(alignment: .leading, spacing: 4) {
                    Text(localization.text("paper.claims_evidence")).font(.headline)
                        .accessibilityAddTraits(.isHeader)
                    Text(evidence.paper.title).font(.subheadline).foregroundStyle(.secondary)
                        .lineLimit(2).help(evidence.paper.title)
                }
                Spacer(minLength: 0)
                Button { dismiss() } label: {
                    Image(systemName: "xmark")
                }
                .keyboardShortcut(.cancelAction)
                .help(localization.text("action.close"))
                .accessibilityLabel(localization.text("action.close"))
                .accessibilityIdentifier("paper.close_evidence")
            }
            .padding(20)
            Divider()
            ScrollViewReader { proxy in
                ScrollView {
                    VStack(alignment: .leading, spacing: 20) {
                        ForEach(evidence.paper.claims.indices, id: \.self) { index in
                            VStack(alignment: .leading, spacing: 20) {
                                if index > evidence.paper.claims.startIndex { Divider() }
                                PaperEvidenceView(claim: evidence.paper.claims[index], localization: localization)
                                    .overlay(alignment: .leading) {
                                        if evidence.claimIndex == index {
                                            Capsule().fill(.tint).frame(width: 3)
                                                .offset(x: -10).accessibilityHidden(true)
                                        }
                                    }
                            }
                            .id(index)
                        }
                    }
                    .padding(20)
                }
                .onScrollGeometryChange(for: Bool.self) { geometry in
                    geometry.contentSize.height > 0 && geometry.containerSize.height > 0
                } action: { _, ready in
                    if ready, let index = evidence.claimIndex { proxy.scrollTo(index, anchor: .top) }
                }
            }
        }
        .frame(minWidth: 320, idealWidth: 500, maxWidth: 560, minHeight: 260, idealHeight: 440, maxHeight: 480)
    }
}

struct PaperEvidenceView: View {
    let claim: ReportContents.Claim
    let localization: LocalizationStore

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            ReadingTypography.text(claim.text, size: 15).lineSpacing(5).textSelection(.enabled)
                .fixedSize(horizontal: false, vertical: true)
            ForEach(claim.evidence.indices, id: \.self) { index in
                let evidence = claim.evidence[index]
                VStack(alignment: .leading, spacing: 8) {
                    if let location = evidence.location {
                        Text(location).font(.system(size: 12)).monospacedDigit().foregroundStyle(.secondary)
                    }
                    ReadingTypography.text(evidence.quote, size: 14).lineSpacing(5)
                        .textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                    if let url = evidence.url {
                        Link(destination: url) {
                            Label(localization.text("paper.original"), systemImage: "arrow.up.right")
                        }
                        .font(.system(size: 13)).foregroundStyle(.tint)
                    }
                }
                .padding(.leading, 12).padding(.vertical, 4)
                .frame(maxWidth: .infinity, alignment: .leading)
                .overlay(alignment: .leading) { Rectangle().fill(.quaternary).frame(width: 2) }
            }
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}
