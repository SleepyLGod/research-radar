import Foundation
import Testing
@testable import ResearchRadarCore

@Suite struct KnowledgeRelationTests {
    @Test func savedRelationsRoundTripWithoutRewritingEitherEndpointEvidence() throws {
        let data = try relationFixtureData()
        let decoded = try EngineProtocolCodec.decodeResult(data)
        let encoded = try EngineProtocolCodec.encode(decoded)
        let object = try #require(JSONSerialization.jsonObject(with: encoded) as? [String: Any])
        let knowledge = try #require(object["knowledge"] as? [String: Any])
        let graph = try #require(knowledge["graph"] as? [String: Any])
        let relations = try #require(graph["relations"] as? [[String: Any]])
        #expect(relations.compactMap { $0["reason"] as? String } == ["Memory selection.", "Evidence use."])
        #expect(decoded.knowledge?.graph?.references.map { $0.evidence[0].quote } == [
            "Original source quote A.", "Original source quote B."])
    }

    @Test(arguments: ["unknown_kind", "unknown_basis", "self", "unknown_endpoint", "unknown_ref", "one_sided", "duplicate", "count", "unknown_field"])
    func rejectsInvalidSavedRelations(change: String) throws {
        var object = try #require(JSONSerialization.jsonObject(with: relationFixtureData()) as? [String: Any])
        var knowledge = try #require(object["knowledge"] as? [String: Any])
        var graph = try #require(knowledge["graph"] as? [String: Any])
        var relations = try #require(graph["relations"] as? [[String: Any]])
        switch change {
        case "unknown_kind": relations[0]["kind"] = "proves"
        case "unknown_basis": relations[0]["basis"] = "unknown"
        case "self": relations[0]["target"] = relations[0]["source"]
        case "unknown_endpoint": relations[0]["target"] = String(repeating: "0", count: 64)
        case "unknown_ref": relations[0]["ref_ids"] = [String(repeating: "0", count: 64)]
        case "one_sided": relations[0]["ref_ids"] = [String(repeating: "7", count: 64)]
        case "duplicate":
            relations[1]["reason"] = relations[0]["reason"]
            relations[1]["source"] = relations[0]["target"]; relations[1]["target"] = relations[0]["source"]
        case "count": relations = []
        case "unknown_field": relations[0]["api_key"] = "not-a-key"
        default: Issue.record("Unknown test mutation")
        }
        graph["relations"] = relations; knowledge["graph"] = graph; object["knowledge"] = knowledge
        #expect(throws: EngineProtocolError.self) {
            _ = try EngineProtocolCodec.decodeResult(JSONSerialization.data(withJSONObject: object))
        }
    }

    @Test func oldProjectionWithoutRelationsIsOnlyValidWhenCountIsZero() throws {
        let old = try Data(contentsOf: URL(fileURLWithPath: #filePath).deletingLastPathComponent()
            .deletingLastPathComponent().appending(path: "Fixtures/Protocol/topic-knowledge-graph-result.json"))
        #expect(throws: Never.self) { _ = try EngineProtocolCodec.decodeResult(old) }
        var object = try #require(JSONSerialization.jsonObject(with: relationFixtureData()) as? [String: Any])
        var knowledge = try #require(object["knowledge"] as? [String: Any])
        var graph = try #require(knowledge["graph"] as? [String: Any])
        graph.removeValue(forKey: "relations"); knowledge["graph"] = graph; object["knowledge"] = knowledge
        #expect(throws: EngineProtocolError.self) {
            _ = try EngineProtocolCodec.decodeResult(JSONSerialization.data(withJSONObject: object))
        }
    }
}

func relationFixtureData() throws -> Data {
    let data = try Data(contentsOf: URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        .deletingLastPathComponent().appending(path: "Fixtures/Protocol/topic-knowledge-graph-result.json"))
    var object = try #require(JSONSerialization.jsonObject(with: data) as? [String: Any])
    var knowledge = try #require(object["knowledge"] as? [String: Any])
    var graph = try #require(knowledge["graph"] as? [String: Any])
    var summary = try #require(knowledge["current"] as? [String: Any])
    summary["relation_count"] = 2; knowledge["current"] = summary
    let relation: [String: Any] = [
        "source": String(repeating: "3", count: 64), "target": String(repeating: "4", count: 64),
        "kind": "shared_problem", "basis": "synthesis",
        "ref_ids": [String(repeating: "7", count: 64), String(repeating: "8", count: 64)]
    ]
    graph["relations"] = [("a", "Memory selection."), ("c", "Evidence use.")].map { id, reason in
        var edge = relation
        edge["id"] = String(repeating: id, count: 64)
        edge["reason"] = reason
        return edge
    }
    knowledge["graph"] = graph; object["knowledge"] = knowledge
    return try JSONSerialization.data(withJSONObject: object)
}
