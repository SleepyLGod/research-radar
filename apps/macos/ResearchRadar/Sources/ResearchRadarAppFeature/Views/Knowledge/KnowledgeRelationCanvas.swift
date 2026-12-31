import ResearchRadarCore
import SwiftUI

struct KnowledgeRelationCanvas: View {
    let graph: KnowledgeGraphV1
    let works: KnowledgeWorks
    let papers: [KnowledgePaperV1]
    let relations: [KnowledgeRelationV1]
    let sections: [KnowledgeClassificationLayout.Section]
    let workspaceSize: CGSize
    let showGroups: Bool
    @Binding var camera: KnowledgeRelationCamera
    let focus: KnowledgeGraphSelection.Focus?
    let localization: LocalizationStore
    let inspect: (KnowledgeGraphSelection.Focus?) -> Void
    @GestureState private var drag = CGSize.zero
    @State private var hovered: KnowledgeGraphSelection.Focus?

    private var active: KnowledgeGraphSelection.Focus? { hovered ?? focus }
    private var highlighted: Set<String> {
        switch active {
        case .paper(let id): return [id]
        case .group(let id): return Set(sections.first { $0.group?.id == id }?.papers.map(\.id) ?? [])
        case .relation(let id): return Set(relations.first { $0.id == id }?.pair ?? [])
        case nil: return []
        }
    }

    var body: some View {
        let keys = highlighted
        let neighbors: Set<String> = if case .paper = active {
            Set(relations.filter { keys.contains($0.source) || keys.contains($0.target) }.flatMap(\.pair))
        } else { [] }
        VStack(spacing: 0) {
            GeometryReader { geometry in
                let live = KnowledgeRelationCamera(zoom: camera.zoom,
                    offset: .init(x: camera.offset.x + drag.width, y: camera.offset.y + drag.height))
                let layout = KnowledgeRelationLayout(papers: papers, size: geometry.size, camera: live,
                                                     workspaceSize: workspaceSize)
                ZStack {
                    Color(nsColor: .textBackgroundColor).contentShape(Rectangle())
                        .onTapGesture { inspect(nil) }
                        .gesture(DragGesture().updating($drag) { value, state, _ in state = value.translation }
                            .onEnded { value in
                                camera.offset.x += value.translation.width; camera.offset.y += value.translation.height
                            })
                    let links = layout.links(relations, size: geometry.size) { edges in
                        (label(edges) as NSString).size(withAttributes: [.font: NSFont.monospacedSystemFont(ofSize: 12, weight: .medium)]).width
                    }
                    ForEach(links) { link in
                        wire(link, keys: keys)
                    }
                    ForEach(links) { link in
                        if let middle = link.labelPoint {
                            caption(link, keys: keys).position(middle)
                        }
                    }
                    ForEach(papers) { paper in
                        if let point = layout.positions[paper.id] {
                            node(paper, layout: layout, selected: keys.contains(paper.id))
                                .opacity(active == nil || keys.contains(paper.id) || neighbors.contains(paper.id) ? 1 : 0.48)
                                .position(point)
                        }
                    }
                }.clipped()
            }
            controls
        }.onChange(of: focus) { hovered = nil }
    }

    private var controls: some View {
        HStack(spacing: 8) {
            Text(relations.isEmpty ? localization.text("graph.no_relations") :
                String(format: localization.text(works.hasEditions ? "graph.work_counts" : "graph.relation_counts"),
                       papers.count, relations.count))
            Spacer()
            ForEach([KnowledgeBasisV1.sourceStatement, .synthesis], id: \.self) { basis in
                if relations.contains(where: { $0.basis == basis }) {
                    Path { p in p.move(to: .zero); p.addLine(to: .init(x: 18, y: 0)) }
                        .stroke(style: StrokeStyle(lineWidth: 1.5, dash: basis == .synthesis ? [4, 3] : []))
                        .frame(width: 18, height: 1)
                    Text(localization.text("graph.basis.\(basis.rawValue)")).lineLimit(1)
                }
            }
            Spacer()
            Button { camera.zoom -= 0.15 } label: { Image(systemName: "minus") }
                .help(localization.text("graph.zoom_out")).accessibilityLabel(localization.text("graph.zoom_out"))
                .disabled(camera.zoom <= 0.6)
            Text("\(Int((camera.zoom * 100).rounded()))%").font(.radar(12))
                .foregroundStyle(.secondary).frame(width: 42)
            Button { camera.zoom += 0.15 } label: { Image(systemName: "plus") }
                .help(localization.text("graph.zoom_in")).accessibilityLabel(localization.text("graph.zoom_in"))
                .disabled(camera.zoom >= 2.5)
            Button { camera = .init() } label: { Image(systemName: "viewfinder") }
                .help(localization.text("graph.fit")).accessibilityLabel(localization.text("graph.fit"))
        }.controlSize(.small).buttonStyle(.borderless).font(.radar(12))
            .foregroundStyle(.secondary).padding(.horizontal, 16).frame(height: 36)
    }

    private func node(_ paper: KnowledgePaperV1, layout: KnowledgeRelationLayout, selected: Bool) -> some View {
        let small = layout.compact
        var badges = sections.filter { $0.group != nil && $0.papers.contains { $0.id == paper.id } }
        if case .group(let id) = focus, let index = badges.firstIndex(where: { $0.group?.id == id }), index > 1 {
            let badge = badges.remove(at: index)
            badges.insert(badge, at: 0)
        }
        let show = showGroups && (layout.showsBadges || selected)
        return Button { inspect(.paper(paper.id)) } label: {
            Image(systemName: "doc.text").font(.system(size: small ? 12 : 17, weight: .medium))
                .foregroundStyle(selected ? AnyShapeStyle(.tint) : AnyShapeStyle(.primary))
                .frame(width: small ? 24 : 38, height: small ? 24 : 38)
                .background(Color(nsColor: .textBackgroundColor), in: Circle())
                .overlay(Circle().fill(.tint.opacity(selected ? 0.10 : 0)))
                .overlay(Circle().stroke(selected ? AnyShapeStyle(.tint) : AnyShapeStyle(.secondary.opacity(0.5)),
                                         lineWidth: selected ? 2 : 1))
                .overlay(alignment: .top) {
                    if show && !badges.isEmpty {
                        HStack(spacing: 2) {
                            ForEach(badges.prefix(2)) { KnowledgeGroupBadge(number: $0.number) }
                            if badges.count > 2 { Text("+\(badges.count - 2)").font(.radar(12)).foregroundStyle(.secondary) }
                        }.fixedSize().background(Color(nsColor: .textBackgroundColor))
                            .offset(y: small ? -17 : -19)
                    }
                }
                .overlay(alignment: .bottom) {
                    Text(graph.paperLabel(paper, compact: true, works: works)).font(.radar(small ? 12 : 13, bold: true))
                        .lineLimit(layout.titleLines).minimumScaleFactor(0.9)
                        .truncationMode(.middle).multilineTextAlignment(.center)
                        .background(Color(nsColor: .textBackgroundColor))
                        .frame(width: layout.nodeWidth).fixedSize()
                        .alignmentGuide(.bottom) { $0[.top] - (small ? 1 : 5) }
                }
        }.buttonStyle(.plain).help(graph.paperLabel(paper, works: works)).accessibilityLabel(graph.paperLabel(paper, works: works))
            .accessibilityValue(badges.compactMap { $0.group?.label }.joined(separator: ", "))
            .onHover { hovering(.paper(paper.id), $0) }
    }

    private func hovering(_ item: KnowledgeGraphSelection.Focus, _ entered: Bool) {
        if entered { hovered = item }
        else if hovered == item { hovered = nil }
    }

    private func label(_ edges: [KnowledgeRelationV1]) -> String {
        edges.count == 1 ? localization.text("graph.relation_kind.\(edges[0].kind.rawValue)") :
            String(format: localization.text("graph.relation_total"), edges.count)
    }

    private func highlighted(_ link: KnowledgeRelationLayout.Link, keys: Set<String>) -> Bool {
        let edge = link.edges[0]
        switch active {
        case .paper(let id): return edge.source == id || edge.target == id
        case .group: return keys.contains(edge.source) && keys.contains(edge.target)
        case .relation(let id): return link.edges.contains { $0.id == id }
        case nil: return false
        }
    }

    private func wire(_ link: KnowledgeRelationLayout.Link, keys: Set<String>) -> some View {
        let edge = link.edges.first { focus == .relation($0.id) } ?? link.edges[0]
        let bright = highlighted(link, keys: keys)
        let path = Path { p in p.move(to: link.a); p.addQuadCurve(to: link.b, control: link.control) }
        let label = label(link.edges)
        let titles = edge.pair.compactMap { key in papers.first { $0.id == key } }.map { graph.paperLabel($0, works: works) }
        let action = { inspect(.relation(edge.id)) }
        return ZStack {
            path.stroke(bright ? AnyShapeStyle(.tint) : AnyShapeStyle(.primary.opacity(active == nil ? 0.24 : 0.09)),
                style: StrokeStyle(lineWidth: bright ? 2 : 1.2, dash: edge.basis == .synthesis ? [5, 4] : []))
            Button(action: action) {
                path.stroke(.clear, lineWidth: 16).contentShape(path.strokedPath(.init(lineWidth: 16)))
            }.buttonStyle(.plain).help(edge.reason)
                .accessibilityLabel((titles + [label]).joined(separator: " · "))
                .accessibilityValue(edge.reason)
        }
    }

    @ViewBuilder private func caption(_ link: KnowledgeRelationLayout.Link, keys: Set<String>) -> some View {
        let bright = highlighted(link, keys: keys)
        if active == nil || bright {
            let edge = link.edges.first { focus == .relation($0.id) } ?? link.edges[0]
            Button { inspect(.relation(edge.id)) } label: {
                Text(label(link.edges)).font(.radar(12, bold: bright)).lineLimit(1)
                    .padding(.horizontal, 9).frame(height: 24)
                    .background(Color(nsColor: .textBackgroundColor), in: Capsule())
                    .overlay(Capsule().stroke(bright ? AnyShapeStyle(.tint) : AnyShapeStyle(.secondary.opacity(0.35))))
            }.buttonStyle(.plain).fixedSize().help(edge.reason)
                .onHover { hovering(.relation(edge.id), $0) }
        }
    }
}
