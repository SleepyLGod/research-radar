import ResearchRadarCore
import SwiftUI

struct KnowledgeGroupBadge: View {
    let number: Int
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let colors: [Color] = scheme == .dark
            ? [.blue.mix(with: .white, by: 0.44), .orange, .purple.mix(with: .white, by: 0.45), .pink.mix(with: .white, by: 0.4)]
            : [.blue.mix(with: .black, by: 0.25), .orange.mix(with: .black, by: 0.4),
               .purple.mix(with: .black, by: 0.25), .pink.mix(with: .black, by: 0.25)]
        let color = colors[(number - 1) % colors.count]
        Text(String(format: "%02d", number)).font(.radar(12, bold: true))
            .foregroundStyle(color).padding(.horizontal, 5).frame(minHeight: 20)
            .background(color.opacity(0.12), in: .rect(cornerRadius: 5))
    }
}

/// A facet changes the key to the map, not its papers or their positions.
struct KnowledgeClassificationCanvas: View {
    let graph: KnowledgeGraphV1
    let sections: [KnowledgeClassificationLayout.Section]
    let selection: KnowledgeGraphSelection
    let localization: LocalizationStore
    let selectFacet: (String) -> Void
    let inspect: (KnowledgeGraphSelection.Focus) -> Void
    @Binding var expanded: Bool

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Text(localization.text("graph.facet")).foregroundStyle(.secondary)
                Menu {
                    ForEach(graph.facets) { facet in
                        Button(facet.label) { selectFacet(facet.id) }
                    }
                } label: {
                    Text(graph.facets.first { $0.id == selection.facetID }?.label ?? "").lineLimit(1)
                }.menuStyle(.borderlessButton).foregroundStyle(.tint)
                    .help(graph.facets.first { $0.id == selection.facetID }?.description ?? "")
                Spacer(minLength: 6)
                Button { expanded.toggle() } label: {
                    Image(systemName: expanded ? "chevron.down" : "chevron.up").frame(width: 24, height: 24)
                }.buttonStyle(.plain).accessibilityLabel(localization.text("graph.groups"))
            }.font(.radar(13, bold: true)).padding(.vertical, 6)
            if expanded {
                ScrollView {
                    VStack(alignment: .leading, spacing: 2) {
                        ForEach(sections) { section in
                            if let group = section.group {
                                Button { inspect(.group(group.id)) } label: {
                                    HStack(spacing: 10) {
                                        KnowledgeGroupBadge(number: section.number)
                                        Text(group.label).lineLimit(2).multilineTextAlignment(.leading)
                                        Spacer()
                                        Text("\(section.papers.count)").monospacedDigit().foregroundStyle(.secondary)
                                        Image(systemName: "chevron.right").foregroundStyle(.secondary)
                                    }.padding(6).contentShape(Rectangle())
                                        .background(.tint.opacity(selection.focus == .group(group.id) ? 0.10 : 0),
                                                    in: .rect(cornerRadius: 6))
                                }.buttonStyle(.plain).help(group.label)
                            } else {
                                Text(localization.text("graph.unclassified")).foregroundStyle(.secondary).padding(.top, 6)
                                ForEach(section.papers) { paper in
                                    Button(graph.paperLabel(paper)) { inspect(.paper(paper.id)) }
                                        .lineLimit(2).multilineTextAlignment(.leading)
                                        .buttonStyle(.plain).foregroundStyle(.tint).help(graph.paperLabel(paper))
                                }
                            }
                        }
                    }.frame(maxWidth: .infinity, alignment: .leading)
                }.scrollBounceBehavior(.basedOnSize).id(selection.facetID)
            }
        }.font(.radar(13)).padding(.horizontal, 18)
    }
}
