import Foundation
import CryptoKit
import ResearchRadarCore

/// A read-only projection of the already-filtered public draft, not raw reader output.
struct ReportContents: Sendable {
    struct Source: Decodable, Sendable {
        let title: String?
        let gist: String?
        let version: String?
        private let url: String?
        var sourceURL: URL? { ReportContents.safeURL(url) }

        func matches(_ reference: String) -> Bool {
            // A local PDF has a stable identity, but no external link.
            if PaperReference.isLocal(reference) { return url == reference }
            guard let sourceURL else { return false }
            return sourceURL == URL(string: reference)
        }
    }

    struct Evidence: Decodable, Sendable {
        let quote: String
        let location: String?
        private let sourceUrl: String?
        var url: URL? { ReportContents.safeURL(sourceUrl) }
    }

    struct Claim: Decodable, Sendable {
        let text: String
        let evidence: [Evidence]
    }

    struct Figure: Decodable, Sendable {
        let relativePath: String
        let caption: String
        let localizedCaption: String?
        let explanation: String?
        let attribution: String?
        let renderable: Bool?
        private let originalPath: String?

        var displayCaption: String { ReportContents.nonempty(localizedCaption) ?? caption }
        var originalCaption: String? {
            guard let localized = ReportContents.nonempty(localizedCaption),
                  let original = ReportContents.nonempty(caption), localized != original else { return nil }
            return caption
        }
        var isPublicFigure: Bool {
            // Match the existing public renderers' exclusion of legacy page screenshots.
            renderable != false &&
                (originalPath ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
                    .range(of: #"^page\s+\d+$"#, options: [.regularExpression, .caseInsensitive]) == nil &&
                relativePath.range(of: #"(?:^|/)\d{2}-page-\d+\.png$"#, options: .regularExpression) == nil
        }
    }

    struct Citation: Sendable {
        let number: Int
        let claimIndices: [Int]
    }

    struct Comparison: Decodable, Sendable, Hashable {
        struct Row: Decodable, Sendable, Hashable {
            let headers: [String]
            let values: [String]
        }
        let label: String
        let page: Int
        let columns: [String]
        let rows: [Row]
        let claimIndices: [Int]

        // Older excerpts folded multiplier columns into the row label. Shorten
        // only unambiguous labels; never synthesize a metric or a cell.
        var rowLabels: [String] {
            let originals = rows.map { $0.headers.joined(separator: " / ") }
            let labels = originals.map { $0.replacing(/(?: \d+(?:\.\d+)?×)+$/, with: "") }
            guard zip(originals, labels).allSatisfy({ $0 != $1 && !$1.isEmpty }),
                  Set(labels).count == rows.count else { return originals }
            return labels
        }

        func evidence(in paragraph: Citation) -> Citation? {
            guard !claimIndices.isEmpty, claimIndices.allSatisfy(paragraph.claimIndices.contains)
            else { return nil }
            return Citation(number: paragraph.number, claimIndices: claimIndices)
        }
    }

    struct Attachments: Decodable, Sendable {
        var tables: [Comparison]?
        let tableSources: [String]?
        let figures: [String]?
    }

    struct Paragraph: Sendable {
        struct Block: Sendable {
            let text: String
            let citation: Citation?
            var attachments: Attachments?
        }

        let key: String
        let text: String
        let blocks: [Block]
    }

    struct Paper: Identifiable, Sendable {
        let id: Int
        let claimsPath: String
        let title: String
        let summary: String
        let source: Source?
        let limitations: [ReadingLimitationV1]
        var sourceURL: URL? { source?.sourceURL }
        var version: String? { source?.version }
        let paragraphs: [Paragraph]
        let claims: [Claim]
        let figures: [Figure]
    }

    let papers: [Paper]
    let sources: [Source]

    struct FigureSupplement: Decodable {
        let sourceUrl: String
        let figures: [Figure]
    }

    static func load(report: ReportRecordV1, workspaceRoot: URL, expectedSHA256: String? = nil) throws -> Self {
        let policy = try ReportReaderPolicy(report: report, workspaceRoot: workspaceRoot)
        let data = try policy.articleDraftData()
        let digest = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
        if let expectedSHA256, digest != expectedSHA256 {
            throw ReportReaderPolicy.Failure.invalidReport
        }
        let partialDaily = !report.isPaper && report.partial == true
        return try decode(data, topicID: report.topicID, gaps: partialDaily ? dailyGaps(policy) : [:],
                          figureIndex: try? policy.figureIndexData(draftHash: digest))
    }

    // Keep the same public categories as knowledge inputs, never raw review messages.
    private static func dailyGaps(_ policy: ReportReaderPolicy) -> [String: [ReadingLimitationV1]]? {
        guard let gaps = try? JSONDecoder().decode([String: [String: [String]]].self,
                                                   from: policy.publicationGapData()),
              !gaps.isEmpty else { return nil }
        return gaps.mapValues { detail in
            let fields = detail.filter { !$0.value.isEmpty }
            var limits: [ReadingLimitationV1] = []
            if fields["missing_result_ids"] != nil || fields["invalid_result_bindings"] != nil { limits.append(.comparison) }
            if fields["unscoped_evaluation_claim_ids"] != nil { limits.append(.evaluation) }
            if fields["method_flow"] != nil { limits.append(.method) }
            if fields["uncovered_claim_ids"] != nil || fields["final_prose_sections"] != nil { limits.append(.explanation) }
            return limits.isEmpty ? [.partialReport] : limits
        }
    }

    static func decode(_ data: Data, topicID: String, gaps: [String: [ReadingLimitationV1]]? = [:],
                       figureIndex: Data? = nil) throws -> Self {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        let draft = try decoder.decode(Draft.self, from: data)
        let supplements = figureIndex.flatMap { try? decoder.decode([String: FigureSupplement].self, from: $0) }
        guard draft.topicId == topicID else { throw ReportReaderPolicy.Failure.invalidReport }
        let entries = draft.sections.enumerated().filter { $0.element.metadata?.kind == "deep_reads" }
            .flatMap { section, item in
                (item.metadata?.deepReads ?? []).enumerated().map { offset, entry in
                    ("/sections/\(section)/metadata/deep_reads/\(offset)/claims", entry)
                }
            }
        let papers = entries.enumerated().compactMap { index, reading -> Paper? in
            let (claimsPath, entry) = reading
            guard !entry.title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                  !entry.claims.isEmpty, entry.claims.allSatisfy({ !$0.text.isEmpty }) else { return nil }
            let explanation = (entry.readerExplanation ?? [:]).compactMapValues(nonempty)
            let values: [(String, String?, String?)] = [
                ("thesis", "core_thesis", nonempty(entry.essence)),
                ("context", "opening_context", nil),
                ("experiments", "experiment_interpretation", entry.experiments?.summary),
                ("limitations", "limitations_discussion", entry.limitations?.explicitLimitations?.joined(separator: "\n\n")),
                ("problem", "problem_walkthrough", entry.problem?.core),
                ("why_it_matters", nil, entry.problem?.whyItMatters),
                ("assumptions", nil, listText(entry.problem?.hiddenAssumptions)),
                ("method", "solution_walkthrough", entry.solution?.core),
                ("mechanism", nil, entry.solution?.mechanism),
                ("related", "related_work_context", entry.relatedWork?.novelty),
                ("prior_work", nil, listText(entry.relatedWork?.priorWork)),
                ("repackaging_risk", nil, entry.relatedWork?.repackagingRisk),
                ("inferred_weaknesses", nil, listText(entry.limitations?.inferredWeaknesses)),
                ("future_work", nil, listText(entry.limitations?.futureWork)),
                ("assessment", nil, explanation["reader_takeaway"] == nil ? nil : entry.criticalAssessment?.bottomLine),
                ("overclaiming_risk", nil, entry.criticalAssessment?.overclaimingRisk),
                ("weak_evaluations", nil, listText(entry.criticalAssessment?.weakEvaluations)),
                ("missing_ablations", nil, listText(entry.criticalAssessment?.missingAblations)),
                ("example", "plain_language_story", entry.plainLanguageExample),
                ("takeaway", "reader_takeaway", entry.criticalAssessment?.bottomLine)
            ]
            var seen = Set<String>()
            var number = 0
            let paragraphs = values.compactMap { key, field, fallback -> Paragraph? in
                let prose = field.flatMap { explanation[$0] }
                guard let text = prose ?? nonempty(fallback), seen.insert(text).inserted else { return nil }
                let parts = text.components(separatedBy: "\n\n")
                guard let field, prose != nil, let refs = entry.readerCitations?[field],
                      parts.count == refs.count else {
                    return Paragraph(key: key, text: text, blocks: [.init(text: text, citation: nil)])
                }
                let attachments = entry.readerAttachments?[field]
                var shown = Set<Comparison>()
                let blocks = parts.indices.map { index -> Paragraph.Block in
                    let part = parts[index], indices = refs[index]
                    guard !indices.isEmpty, Set(indices).count == indices.count,
                          indices.allSatisfy({ entry.claims.indices.contains($0) && !entry.claims[$0].evidence.isEmpty })
                    else { return .init(text: part, citation: nil) }
                    number += 1
                    let citation = Citation(number: number, claimIndices: indices)
                    var exhibits = attachments?.count == parts.count ? attachments?[index] : nil
                    if let tables = exhibits?.tables {
                        exhibits?.tables = tables.filter { $0.evidence(in: citation) != nil && shown.insert($0).inserted }
                    }
                    return .init(text: part, citation: citation, attachments: exhibits)
                }
                return Paragraph(key: key, text: text, blocks: blocks)
            }
            // Backfilled originals are illustrations, never new paragraph citations.
            var figures = entry.figures ?? []
            if figures.isEmpty, let supplement = supplements?[claimsPath],
               entry.source?.matches(supplement.sourceUrl) == true {
                figures = supplement.figures.filter { $0.explanation == nil && $0.localizedCaption == nil }
            }
            return Paper(id: index, claimsPath: claimsPath, title: entry.title,
                summary: explanation["core_thesis"] ?? nonempty(entry.essence) ?? entry.claims[0].text,
                source: entry.source, limitations: gaps.map { details in
                    details.first { entry.source?.matches($0.key) == true }?.value ?? []
                } ?? [.partialReport],
                paragraphs: paragraphs, claims: entry.claims,
                figures: figures.filter(\.isPublicFigure))
        }
        let sources = draft.sections.filter { $0.metadata?.kind == "new_updated_sources" }
            .flatMap { $0.metadata?.sources ?? [] }.filter { !($0.title ?? "").isEmpty }
        return Self(papers: papers, sources: sources)
    }

    static func safeURL(_ text: String?) -> URL? {
        guard let text, let url = URL(string: text), ["http", "https"].contains(url.scheme?.lowercased() ?? ""),
              let host = url.host, !host.isEmpty, url.user == nil, url.password == nil else { return nil }
        return url
    }

    private static func nonempty(_ text: String?) -> String? {
        guard let text = text?.trimmingCharacters(in: .whitespacesAndNewlines), !text.isEmpty else { return nil }
        return text
    }

    private static func listText(_ values: [String]?) -> String? {
        let items = (values ?? []).compactMap(nonempty)
        return items.isEmpty ? nil : items.joined(separator: "\n\n")
    }

    private struct Draft: Decodable {
        let topicId: String
        let sections: [Section]
    }
    private struct Section: Decodable { let metadata: Metadata? }
    private struct Metadata: Decodable {
        let kind: String?
        let deepReads: [Entry]?
        let sources: [Source]?
    }
    private struct Fields: Decodable {
        let core: String?
        let whyItMatters: String?
        let hiddenAssumptions: [String]?
        let mechanism: String?
        let summary: String?
        let novelty: String?
        let priorWork: [String]?
        let repackagingRisk: String?
        let explicitLimitations: [String]?
        let inferredWeaknesses: [String]?
        let futureWork: [String]?
        let bottomLine: String?
        let overclaimingRisk: String?
        let weakEvaluations: [String]?
        let missingAblations: [String]?
    }
    private struct Entry: Decodable {
        let title: String
        let source: Source?
        let essence: String?
        let readerExplanation: [String: String]?
        let readerCitations: [String: [[Int]]]?
        let readerAttachments: [String: [Attachments]]?
        let problem: Fields?
        let solution: Fields?
        let experiments: Fields?
        let relatedWork: Fields?
        let limitations: Fields?
        let criticalAssessment: Fields?
        let plainLanguageExample: String?
        let claims: [Claim]
        let figures: [Figure]?
    }
}
