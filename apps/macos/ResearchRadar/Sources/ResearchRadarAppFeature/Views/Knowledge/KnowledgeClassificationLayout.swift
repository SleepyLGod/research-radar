import ResearchRadarCore

enum KnowledgeClassificationLayout {
    struct Section: Identifiable {
        let number: Int
        let group: KnowledgeGroupV1?
        let papers: [KnowledgePaperV1]
        var id: String { group.map { "group:" + $0.id } ?? "unclassified" }
    }

    static func sections(groups: [KnowledgeGroupV1], papers: [KnowledgePaperV1], works: KnowledgeWorks = .init()) -> [Section] {
        var sections = groups.enumerated().compactMap { index, group -> Section? in
            let keys = Set(group.members.map { works.key($0.paperKey) })
            let members = papers.filter { keys.contains($0.id) }
            return members.isEmpty ? nil : Section(number: index + 1, group: group, papers: members)
        }
        let grouped = Set(sections.flatMap { $0.papers.map(\.id) })
        let unclassified = papers.filter { !grouped.contains($0.id) }
        if !unclassified.isEmpty { sections.append(.init(number: 0, group: nil, papers: unclassified)) }
        return sections
    }
}
