import Foundation
import ResearchRadarCore

/// Display labels never replace immutable report or delivery metadata.
enum ReportHeading {
    static func title(report: ReportRecordV1, topic: TopicRecordV1?) -> String {
        guard !report.isPaper, let topic, topic.id == report.topicID else { return report.title }
        let name = topic.displayName.trimmingCharacters(in: .whitespacesAndNewlines)
        return name.isEmpty ? report.title : name
    }
}

extension ReportRecordV1 {
    var previewTitles: [String] {
        if isPaper { return [title] }
        return isEffectiveDeepReport ? Array((paperTitles ?? []).prefix(2)) : []
    }

    var previewStatus: String? {
        switch researchOutcome?.status {
        case .noNewContent: "preview.noNew"
        case .incomplete: "preview.incomplete"
        default: partial == true ? "preview.partial" : nil
        }
    }
}

struct PaperReadingSection: Identifiable {
    enum ID: Hashable { case paragraph(String), figures }
    let id: ID

    var titleKey: String {
        switch id {
        case .paragraph(let key): "paper.\(key)"
        case .figures: "paper.figures"
        }
    }
}

struct PaperPreviewSummary {
    let titleKey: String
    let text: String
}

extension ReportContents.Paper {
    var inlineFigureSections: [String: String] {
        var sections: [String: String] = [:]
        for paragraph in paragraphs {
            for path in paragraph.blocks.flatMap({ $0.attachments?.figures ?? [] }) {
                sections[path] = paragraph.key
            }
        }
        return sections
    }

    func figuresJumpToMethod(_ paths: [String]) -> Bool {
        // The gallery is the destination unless every loaded figure is inline.
        guard let first = paths.first else { return false }
        let sections = inlineFigureSections
        return sections[first] == "method" && paths.allSatisfy { sections[$0] != nil }
    }

    var preview: PaperPreviewSummary {
        for key in ["problem", "thesis"] {
            if let paragraph = paragraphs.first(where: { $0.key == key && !$0.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }) {
                return .init(titleKey: "paper.\(key)", text: paragraph.text)
            }
        }
        return .init(titleKey: "paper.preview_summary", text: summary)
    }

    func readingSections(hasAvailableFigures: Bool = false) -> [PaperReadingSection] {
        var sections = paragraphs.map { PaperReadingSection(id: .paragraph($0.key)) }
        if hasAvailableFigures && !figures.isEmpty { sections.append(.init(id: .figures)) }
        return sections
    }
}
