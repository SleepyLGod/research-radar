import Foundation
import ResearchRadarCore

struct KnowledgeRelationCamera: Equatable {
    var zoom: CGFloat = 1
    var offset: CGPoint = .zero
}

extension KnowledgePaperV1 {
    fileprivate var graphTitle: String {
        guard let prefix = title.split(separator: ":").first, (4...40).contains(prefix.count) else { return title }
        return String(prefix)
    }
}

extension KnowledgeGraphV1 {
    func paperLabel(_ paper: KnowledgePaperV1, compact: Bool = false, includeVersion: Bool = false,
                    works: KnowledgeWorks = .init()) -> String {
        let title = compact ? paper.graphTitle : paper.title
        let short = paper.graphTitle
        let versions = papers.filter { works.key($0.id) == $0.id && $0.graphTitle == short }.map(\.version)
        return paperLabelText(title, version: paper.version, matchingVersions: versions,
            includeVersion: includeVersion,
            sourceURL: references.first { $0.paperKey == paper.id }?.evidence.first?.sourceURL)
    }
}

extension KnowledgeRelationV1 {
    var pair: [String] { [source, target].sorted() }
}

/// Layout depends only on paper identity and space, never on the selected facet or relation.
struct KnowledgeRelationLayout {
    let positions: [String: CGPoint]
    let nodeWidth: CGFloat
    let compact: Bool
    let showsBadges: Bool
    let titleLines: Int
    private let pitch: CGSize

    init(papers: [KnowledgePaperV1], size: CGSize, camera: KnowledgeRelationCamera, workspaceSize: CGSize? = nil) {
        let papers = papers.sorted { $0.id < $1.id }
        let center = CGPoint(x: size.width / 2, y: size.height / 2 - 8)
        let rx = max(0, (size.width - 172) / 2), ry = max(0, (size.height - 132) / 2)
        let ring = papers.indices.map { i -> CGPoint in
            if papers.count == 1 { return .zero }
            if papers.count == 2 { return CGPoint(x: i == 0 ? -rx : rx, y: 0) }
            let angle = CGFloat(i) * 2 * .pi / CGFloat(papers.count) - .pi / 2
            return CGPoint(x: cos(angle) * rx, y: sin(angle) * ry)
        }
        // On a shallow canvas even opposite points on the ellipse can overlap.
        let fits = ring.indices.allSatisfy { i in
            ring[..<i].allSatisfy { other in
                abs(ring[i].x - other.x) >= 148 || abs(ring[i].y - other.y) >= 108
            }
        }
        let count = CGFloat(max(1, papers.count))
        // Opening an inspector changes the pitch, not which papers share a row.
        let space = workspaceSize ?? size
        let columns = min(count, max(1, (count * space.width / max(1, space.height) / 1.65).squareRoot().rounded()))
        let rows = (count / columns).rounded(.up)
        let pitch = CGSize(width: size.width / columns, height: size.height / rows)
        self.pitch = pitch
        let useRing = fits || papers.count <= 2
        let height = (useRing ? 118 : pitch.height) * camera.zoom
        compact = height < 104
        showsBadges = height >= 84
        titleLines = height >= 76 ? 2 : 1
        nodeWidth = min(146, max(48, (useRing ? 150 : pitch.width) * camera.zoom - 6))
        positions = Dictionary(uniqueKeysWithValues: papers.enumerated().map { index, paper in
            let row = (CGFloat(index) / columns).rounded(.down)
            let col = CGFloat(index) - row * columns
            let grid = CGPoint(x: (col + 0.5 - min(columns, count - row * columns) / 2) * pitch.width,
                               y: (row + 0.5 - rows / 2) * pitch.height)
            let point = useRing ? ring[index] : grid
            return (paper.id, CGPoint(x: center.x + point.x * camera.zoom + camera.offset.x,
                                      y: center.y + point.y * camera.zoom + camera.offset.y))
        })
    }

    struct Link: Identifiable {
        let edges: [KnowledgeRelationV1]
        let a, b, control: CGPoint
        let labelPoint: CGPoint?
        var id: String { edges[0].id }
    }

    /// Reserve node and title space before placing labels. Every path remains selectable.
    func links(_ relations: [KnowledgeRelationV1], size: CGSize, labelWidth: ([KnowledgeRelationV1]) -> CGFloat) -> [Link] {
        var occupied = positions.values.map {
            CGRect(x: $0.x - nodeWidth / 2, y: $0.y - (compact ? 30 : 40), width: nodeWidth, height: compact ? 76 : 100)
        }
        let pairs = Dictionary(grouping: relations, by: \.pair)
        var result: [Link] = []
        for pair in pairs.keys.sorted(by: { $0.lexicographicallyPrecedes($1) }) {
            guard let edges = pairs[pair], let a = positions[pair[0]], let b = positions[pair[1]] else { continue }
            let lanes = Dictionary(grouping: edges, by: \.basis)
            for basis in [KnowledgeBasisV1.sourceStatement, .synthesis] {
                guard let lane = lanes[basis] else { continue }
                var bend: CGFloat = lanes.count == 1 ? 0 : (basis == .synthesis ? 36 : -36)
                if bend == 0 && positions.values.contains(where: { p in
                    (p.x == a.x && p.x == b.x && (p.y - a.y) * (p.y - b.y) < 0)
                        || (p.y == a.y && p.y == b.y && (p.x - a.x) * (p.x - b.x) < 0)
                }) {
                    bend = a.x == b.x ? min(86, pitch.width * 0.8) : -min(72, pitch.height * 0.8)
                }
                let c = Self.controlPoint(from: a, to: b, lane: bend)
                let width = labelWidth(lane) + 28
                var anchor: CGPoint?
                for t: CGFloat in [0.5, 0.33, 0.67] {
                    let u = 1 - t
                    let p = CGPoint(x: u*u*a.x + 2*u*t*c.x + t*t*b.x, y: u*u*a.y + 2*u*t*c.y + t*t*b.y)
                    let rect = CGRect(x: p.x - width / 2, y: p.y - 15, width: width, height: 30)
                    if CGRect(origin: .zero, size: size).contains(rect) && !occupied.contains(where: { $0.intersects(rect) }) {
                        anchor = p
                        occupied.append(rect)
                        break
                    }
                }
                result.append(Link(edges: lane, a: a, b: b, control: c, labelPoint: anchor))
            }
        }
        return result
    }

    static func controlPoint(from a: CGPoint, to b: CGPoint, lane: CGFloat) -> CGPoint {
        let length = max(1, hypot(b.x - a.x, b.y - a.y))
        // Undirected lane normals must not flip when the saved endpoint order changes.
        let direction: CGFloat = a.x < b.x || (a.x == b.x && a.y <= b.y) ? 1 : -1
        return .init(x: (a.x + b.x) / 2 - (b.y - a.y) / length * lane * direction,
                     y: (a.y + b.y) / 2 + (b.x - a.x) / length * lane * direction)
    }
}
