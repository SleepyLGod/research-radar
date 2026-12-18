import Foundation

/// Present only for an independently saved study. Keys identify exact paper versions.
public struct FocusedStudyV1: Codable, Equatable, Sendable {
    public let papers: [String]
    public let provider: String
    public let model: String
    public let effort: String?

    public init(papers: [String], provider: String, model: String, effort: String? = nil) {
        self.papers = papers; self.provider = provider; self.model = model; self.effort = effort
    }

    func validate() throws {
        guard !papers.isEmpty, Set(papers).count == papers.count,
              papers.allSatisfy({ $0.wholeMatch(of: /[0-9a-f]{64}/) != nil }),
              !provider.isEmpty, !model.isEmpty, effort?.isEmpty != true
        else { throw EngineProtocolError.invalidValue }
    }
}

public struct StudySummaryV1: Codable, Equatable, Identifiable, Sendable {
    public let id: String
    public let researchQuestion: String
    public let createdAt: String
    public let model: String
    public let paperCount: Int

    private enum CodingKeys: String, CodingKey {
        case id = "snapshot_id", researchQuestion = "research_question", createdAt = "created_at"
        case model, paperCount = "paper_count"
    }
}

/// Durable-state names follow JSONCoding; wire names are translated only at the bridge boundary.
public struct OrganizationJobScopeV1: Codable, Equatable, Sendable {
    public struct Report: Codable, Equatable, Sendable {
        public let reportID: UUID
        public let reportDate: String
        public let runDirectory: String
    }
    public let topicID: String
    public let reports: [Report]
    public let researchQuestion: String
    public let language: ReportLanguageV1
    public let study: FocusedStudyV1?

    public init(payload: OrganizeTopicPayloadV1) {
        study = payload.study
        topicID = payload.topicID; researchQuestion = payload.researchQuestion; language = payload.language
        reports = payload.reports.map { .init(reportID: $0.reportID, reportDate: $0.reportDate, runDirectory: $0.runDirectory) }
    }
    public var payload: OrganizeTopicPayloadV1 {
        .init(topicID: topicID, reports: reports.map {
            .init(reportID: $0.reportID, reportDate: $0.reportDate, runDirectory: $0.runDirectory)
        }, researchQuestion: researchQuestion, language: language, study: study)
    }
}

/// Immutable input scope for an explicit organization, not a new research request.
public struct OrganizeTopicPayloadV1: Codable, Equatable, Sendable {
    public let topicID: String
    public let reports: [LedgerReportReferenceV1]
    public let researchQuestion: String
    public let language: ReportLanguageV1
    public let study: FocusedStudyV1?

    public init(topicID: String, reports: [LedgerReportReferenceV1], researchQuestion: String,
                language: ReportLanguageV1, study: FocusedStudyV1? = nil) {
        self.study = study
        self.topicID = topicID; self.reports = reports
        self.researchQuestion = researchQuestion; self.language = language
    }
    public func validate() throws {
        try study?.validate()
        guard !topicID.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
              !researchQuestion.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
              researchQuestion.count <= 10_000, !reports.isEmpty,
              Set(reports.map(\.reportID)).count == reports.count,
              reports.allSatisfy({ $0.runDirectory.hasPrefix("/") && !$0.reportDate.isEmpty })
        else { throw EngineProtocolError.invalidValue }
    }
    private enum CodingKeys: String, CodingKey {
        case topicID = "topic_id", researchQuestion = "research_question", reports, language, study
    }
}

public struct ReadTopicKnowledgePayloadV1: Codable, Equatable, Sendable {
    public let topicID: String
    public let reports: [LedgerReportReferenceV1]?
    public let studyID: String?
    public init(topicID: String, reports: [LedgerReportReferenceV1]? = nil, studyID: String? = nil) {
        self.studyID = studyID
        self.topicID = topicID; self.reports = reports
    }
    private enum CodingKeys: String, CodingKey { case topicID = "topic_id", reports, studyID = "study_id" }
}

/// Read-only projection; Python remains the source of the immutable knowledge snapshot.
public struct TopicKnowledgeV1: Codable, Equatable, Sendable {
    public let topicID: String
    public let current: KnowledgeSummaryV1?
    public let graph: KnowledgeGraphV1?
    public let coverage: KnowledgeCoverageV1?
    public let studies: [StudySummaryV1]?
    public var selectedStudy: StudySummaryV1? { studies?.first { $0.id == current?.snapshotID } }
    public init(topicID: String, current: KnowledgeSummaryV1?, graph: KnowledgeGraphV1? = nil,
                coverage: KnowledgeCoverageV1? = nil, studies: [StudySummaryV1]? = nil) {
        self.studies = studies
        self.topicID = topicID; self.current = current; self.graph = graph; self.coverage = coverage
    }
    private enum CodingKeys: String, CodingKey { case topicID = "topic_id", current, graph, coverage, studies }
    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(topicID, forKey: .topicID); try c.encode(current, forKey: .current)
        try c.encodeIfPresent(graph, forKey: .graph)
        try c.encodeIfPresent(coverage, forKey: .coverage)
        try c.encodeIfPresent(studies, forKey: .studies)
    }
}

public struct KnowledgeSummaryV1: Codable, Equatable, Sendable {
    public let snapshotID: String
    public let createdAt: String
    public let inputFingerprint: String
    public let reportIDs: [UUID]
    public let provider: String
    public let model: String
    public let paperCount: Int
    public let featureCount: Int
    public let groupCount: Int
    public let relationCount: Int

    public init(snapshotID: String, createdAt: String, inputFingerprint: String, reportIDs: [UUID],
                provider: String, model: String, paperCount: Int, featureCount: Int,
                groupCount: Int, relationCount: Int) {
        self.snapshotID = snapshotID; self.createdAt = createdAt
        self.inputFingerprint = inputFingerprint; self.reportIDs = reportIDs
        self.provider = provider; self.model = model; self.paperCount = paperCount
        self.featureCount = featureCount; self.groupCount = groupCount; self.relationCount = relationCount
    }
    private enum CodingKeys: String, CodingKey {
        case snapshotID = "snapshot_id", createdAt = "created_at", inputFingerprint = "input_fingerprint"
        case reportIDs = "report_ids", provider, model, paperCount = "paper_count"
        case featureCount = "feature_count", groupCount = "group_count", relationCount = "relation_count"
    }
    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(snapshotID, forKey: .snapshotID); try c.encode(createdAt, forKey: .createdAt)
        try c.encode(inputFingerprint, forKey: .inputFingerprint)
        try c.encode(reportIDs.map { $0.uuidString.lowercased() }, forKey: .reportIDs)
        try c.encode(provider, forKey: .provider); try c.encode(model, forKey: .model)
        try c.encode(paperCount, forKey: .paperCount); try c.encode(featureCount, forKey: .featureCount)
        try c.encode(groupCount, forKey: .groupCount); try c.encode(relationCount, forKey: .relationCount)
    }
}
