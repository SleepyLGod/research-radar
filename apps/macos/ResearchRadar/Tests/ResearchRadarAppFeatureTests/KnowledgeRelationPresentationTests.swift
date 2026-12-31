import AppKit
import CryptoKit
import Foundation
import ResearchRadarCore
import SwiftUI
import Testing
@testable import ResearchRadarAppFeature

@MainActor @Suite struct KnowledgeRelationPresentationTests {
    @Test func sameReportEditionsUseReadingOrderInLibraryAndGraph() async throws {
        let graph = try #require(semanticFixture().graph)
        let report = UUID(), first = graph.papers[0]
        let rows = graph.papers.enumerated().map { index, paper in
            let item = PaperOccurrenceV1(occurrenceID: paper.id, reportID: report,
                reportDate: "2026-10-26", version: paper.version, sourceURL: "https://example.org/\(index)",
                title: paper.title, paperIndex: index)
            return LedgerPaperV1(paperID: paper.paperID, title: paper.title,
                occurrences: [item], groupID: index == 0 ? nil : first.paperID)
        }
        let snapshot = TopicPaperLedgerV1(topicID: "memory", reportIDs: [report], papers: rows.reversed())
        let model = PaperLedgerModel()
        await model.load(topicID: "memory", reports: []) { _, _ in snapshot }
        let works = KnowledgeWorks(papers: graph.papers.reversed(), ledger: snapshot, reportOrder: [report: 0])
        #expect(model.papers.first?.latestReading(reportOrder: [report: 0])?.paperIndex == 0)
        #expect(works.representatives(graph.papers) == [first])
    }

    @Test func workProjectionKeepsVersionEvidenceAndHistoricalMatches() async throws {
        let value = try semanticFixture(), graph = try #require(value.graph)
        let model = TopicKnowledgeModel(), ledger = PaperLedgerModel()
        model.accept(value)
        let a = graph.papers[0], b = graph.papers[1]
        let rows = try graph.papers.enumerated().map { index, paper in
            let ref = try #require(graph.references.first { $0.paperKey == paper.id })
            let item = PaperOccurrenceV1(occurrenceID: paper.id, reportID: ref.reportID,
                reportDate: ref.reportDate, version: paper.version, sourceURL: ref.evidence[0].sourceURL,
                title: paper.title, paperIndex: index)
            return LedgerPaperV1(paperID: paper.paperID, title: paper.title,
                                 occurrences: [item], groupID: index == 0 ? b.paperID : nil)
        }
        let reports = rows.flatMap { $0.occurrences.map(\.reportID) }
        let snapshot = TopicPaperLedgerV1(topicID: value.topicID, reportIDs: reports, papers: rows)
        await ledger.load(topicID: value.topicID, reports: []) { _, _ in snapshot }
        let works = KnowledgeWorks(papers: graph.papers, ledger: snapshot, reportOrder: [reports[0]: 0])
        #expect(ledger.papers.count == 1)
        #expect(works.representatives(graph.papers) == [a])
        #expect(works.versions(of: a.id, in: graph) == [a, b])
        #expect(model.visibleGraph(for: value.topicID, works: works).relations.isEmpty)
        #expect(graph.relations.count == 1)
        model.toggleKeyword("conflict", topicID: value.topicID)
        #expect(model.visibleGraphPapers(for: value.topicID, works: works) == [a])
        let sections = KnowledgeClassificationLayout.sections(groups: graph.groups, papers: [a], works: works)
        #expect(sections.count == graph.groups.count && sections.allSatisfy { $0.papers == [a] })
        let ref = try #require(graph.references.first { $0.paperKey == b.id })
        let old = KnowledgeWorks(papers: [b], ledger: snapshot, reportOrder: [reports[0]: 0])
        #expect(old.representatives([b]) == [b])

        model.inspect(.paper(b.id), topicID: value.topicID)
        model.reconcilePaperSelection(for: value.topicID, works: old)
        #expect(model.graphSelection(for: value.topicID).focus == .paper(b.id))
        model.reconcilePaperSelection(for: value.topicID, works: works)
        #expect(model.graphSelection(for: value.topicID).focus == .paper(a.id))

        model.inspect(.paper(b.id), topicID: value.topicID)
        model.inspect(.group(graph.groups[0].id), topicID: value.topicID, drillDown: true)
        model.reconcilePaperSelection(for: value.topicID, works: works)
        #expect(model.graphSelection(for: value.topicID).focus == .group(graph.groups[0].id))
        model.goBack(topicID: value.topicID)
        #expect(model.graphSelection(for: value.topicID).focus == .paper(a.id))

        #expect(ledger.evidenceTarget(reference: ref, graph: graph)?.occurrence == rows[1].occurrences.first)
        let relation = KnowledgeGraphSelection.Focus.relation(graph.relations[0].id)
        model.inspect(relation, topicID: value.topicID)
        model.reconcilePaperSelection(for: value.topicID, works: .init())
        #expect(model.graphSelection(for: value.topicID).focus == relation)
        model.reconcilePaperSelection(for: value.topicID, works: works)
        #expect(model.graphSelection(for: value.topicID).focus == .paper(a.id))

        model.inspect(.group(graph.groups[0].id), topicID: value.topicID)
        model.inspect(.paper(a.id), topicID: value.topicID, drillDown: true)
        model.inspect(relation, topicID: value.topicID, drillDown: true)
        model.inspect(.paper(b.id), topicID: value.topicID, drillDown: true)
        model.reconcilePaperSelection(for: value.topicID, works: works)
        model.goBack(topicID: value.topicID)
        #expect(model.graphSelection(for: value.topicID).focus == .group(graph.groups[0].id))

        let edge = graph.relations[0].connecting(b.id, "independent")
        #expect(works.connections([edge]) == [edge.connecting(a.id, "independent")])
    }

    @Test func matchingPaperNamesUseTheirOwnVersionOrSource() throws {
        let graph = try #require(semanticFixture().graph)
        #expect(graph.paperLabel(graph.papers[1], compact: true) == "Offline paper B")
        var data = try #require(JSONSerialization.jsonObject(with: JSONEncoder().encode(graph)) as? [String: Any])
        var papers = try #require(data["papers"] as? [[String: Any]])
        for index in papers.indices { papers[index]["title"] = "Filter: A study" }
        data["papers"] = papers
        func decode() throws -> KnowledgeGraphV1 {
            try JSONDecoder().decode(KnowledgeGraphV1.self, from: JSONSerialization.data(withJSONObject: data))
        }
        let versions = try decode()
        #expect(KnowledgeWorks(papers: versions.papers).representatives(versions.papers).count == 2)
        var revisions = papers
        revisions[1]["paper_id"] = versions.papers[0].paperID
        data["papers"] = revisions
        let editions = try decode()
        let works = KnowledgeWorks(papers: editions.papers)
        #expect(works.representatives(editions.papers).count == 1)
        #expect(editions.paperLabel(editions.papers[0], compact: true, works: works) == "Filter")
        #expect(editions.paperLabel(editions.papers[1], compact: true) == "Filter · v1")
        #expect(works.versions(of: editions.papers[0].id, in: editions) == editions.papers)
        #expect(versions.papers.map { versions.paperLabel($0, compact: true) } == ["Filter · v2", "Filter · v1"])

        for index in papers.indices { papers[index]["version"] = nil }
        data["papers"] = papers
        var refs = try #require(data["references"] as? [[String: Any]])
        refs[1]["evidence"] = [["source_url": "https://example.org/paper", "quote": "Other", "location": "Abstract"]]
        data["references"] = Array(refs.reversed())
        let sources = try decode()
        #expect(sources.papers.map { sources.paperLabel($0, compact: true) } == ["Filter · arxiv.org", "Filter · example.org"])
        #expect(sources.paperLabel(sources.papers[1]) == "Filter: A study · example.org")
    }

    @Test func relationInspectionAndPaperReturnKeepCameraAndTopicSelection() throws {
        let model = TopicKnowledgeModel(), value = try semanticFixture()
        let graph = try #require(value.graph), edge = try #require(graph.relations.first)
        model.accept(value)
        model.setRelationCamera(.init(zoom: 1.3, offset: .init(x: 24, y: -12)), topicID: "memory")
        model.inspect(.relation(edge.id), topicID: "memory")
        model.inspect(.paper(graph.papers[0].id), topicID: "memory", drillDown: true)
        model.goBack(topicID: "memory")
        #expect(model.graphSelection(for: "memory").focus == .relation(edge.id))
        #expect(model.graphSelection(for: "memory").relationCamera.zoom == 1.3)
        #expect(model.graphSelection(for: "memory").relationCamera.offset == .init(x: 24, y: -12))
        #expect(model.graphSelection(for: "other").focus == nil)
        model.accept(value)
        #expect(model.graphSelection(for: "memory").focus == .relation(edge.id))
        let references = graph.referencesByPaper(for: edge.refIDs)
        #expect(references[edge.source]?.map(\.text) == ["The method selects useful memories."])
        #expect(references[edge.target]?.map(\.text) == ["The protocol evaluates conflicts."])
    }

    @Test func reportReturnRestoresOnlyTheSameDetailInTheSameSnapshot() throws {
        let model = TopicKnowledgeModel(), value = try semanticFixture()
        let graph = try #require(value.graph), edge = try #require(graph.relations.first)
        let focus = KnowledgeGraphSelection.Focus.relation(edge.id)
        model.accept(value)
        model.inspect(focus, topicID: value.topicID)
        var position = KnowledgeReadingPosition(offset: 240)
        position[edge.source] = true
        model.rememberDetail(position, topicID: value.topicID, snapshotID: graph.snapshotID, focus: focus)
        model.accept(value, reopening: true)
        let restored = model.graphSelection(for: value.topicID)
        #expect(restored.detailPosition.offset == 240)
        #expect(restored.detailPosition[edge.source])
        #expect(restored.synthesisPosition.expanded.isEmpty)

        model.inspect(.paper(edge.source), topicID: value.topicID)
        model.rememberDetail(position, topicID: value.topicID, snapshotID: graph.snapshotID, focus: focus)
        #expect(model.graphSelection(for: value.topicID).detailPosition.expanded.isEmpty)
        model.inspect(focus, topicID: value.topicID)
        model.rememberDetail(position, topicID: value.topicID, snapshotID: "previous", focus: focus)
        #expect(model.graphSelection(for: value.topicID).detailPosition.offset == 0)
    }

    @Test func relationFilteringDoesNotInventEdgesOrRemoveIsolatedPapers() throws {
        let model = TopicKnowledgeModel(), value = try semanticFixture()
        model.accept(value)
        model.toggleRelationKind(.sharedProblem, topicID: "memory")
        let isolated = model.visibleGraph(for: "memory")
        #expect(isolated.relations.isEmpty)
        #expect(isolated.papers.count == 2)
        model.toggleRelationKind(.sharedProblem, topicID: "memory")
        #expect(model.visibleGraph(for: "memory").relations.count == 1)
        let group = try #require(value.graph?.groups[1])
        model.inspect(.group(group.id), topicID: "memory")
        model.inspect(.paper(group.members[0].paperKey), topicID: "memory", drillDown: true)
        model.selectFacet(group.facetID, topicID: "memory")
        model.goBack(topicID: "memory")
        #expect(model.graphSelection(for: "memory").focus == .group(group.id))
        let all = model.visibleGraph(for: "memory")
        #expect(all.papers.count == 2)
        #expect(all.relations.count == 1)
        model.setGraphQuery("paper B", topicID: "memory")
        let filtered = model.visibleGraph(for: "memory")
        #expect(filtered.relations.isEmpty)
        #expect(filtered.papers.count == 1)
    }

    @Test func nativeLayoutComesFromPaperIDsAndViewportNotDemoCoordinates() throws {
        let graph = try #require(semanticFixture().graph)
        let camera = KnowledgeRelationCamera()
        let first = KnowledgeRelationLayout(papers: graph.papers, size: .init(width: 640, height: 400), camera: camera)
        let reversed = KnowledgeRelationLayout(papers: Array(graph.papers.reversed()), size: .init(width: 640, height: 400), camera: camera)
        #expect(first.positions == reversed.positions)
        #expect(first.positions.count == 2)
        #expect(Set(first.positions.values.map(\.y)).count == 1)
        let shifted = KnowledgeRelationLayout(papers: graph.papers, size: .init(width: 640, height: 400),
            camera: .init(zoom: 1, offset: .init(x: 30, y: -10)))
        for paper in graph.papers {
            let point = try #require(first.positions[paper.id]), moved = try #require(shifted.positions[paper.id])
            #expect(moved.x == point.x + 30 && moved.y == point.y - 10)
        }
    }

    @Test func inspectorResizesGridWithoutReorderingPapers() throws {
        let papers = try (0..<22).map { id in
            let data = try JSONSerialization.data(withJSONObject: [
                "paper_key": "\(id)", "paper_id": "\(id)", "title": "Paper \(id)", "features": [], "keywords": []
            ])
            return try JSONDecoder().decode(KnowledgePaperV1.self, from: data)
        }
        for (workspace, reduced) in [(CGSize(width: 1172, height: 590), CGSize(width: 767, height: 480)),
                                     (CGSize(width: 760, height: 590), CGSize(width: 760, height: 320))] {
            let full = CGSize(width: workspace.width, height: 480)
            func grid(_ size: CGSize) -> [String: CGPoint] {
                KnowledgeRelationLayout(papers: papers, size: size, camera: .init(), workspaceSize: workspace)
                    .positions.mapValues { CGPoint(x: $0.x / size.width, y: ($0.y + 8) / size.height) }
            }
            let before = grid(full), after = grid(reduced)
            for (key, point) in before {
                let other = try #require(after[key])
                #expect(abs(point.x - other.x) < 0.001 && abs(point.y - other.y) < 0.001)
            }
        }
    }

    @Test func parallelRelationsShareALabelButNotAcrossEvidenceBases() throws {
        let graph = try #require(semanticFixture().graph), edge = try #require(graph.relations.first)
        func reversed(_ id: String, _ basis: String) throws -> KnowledgeRelationV1 {
            let data = try JSONSerialization.data(withJSONObject: [
                "id": id, "source": edge.target, "target": edge.source, "kind": "shared_evaluation",
                "basis": basis, "reason": "Offline fixture", "ref_ids": edge.refIDs])
            return try JSONDecoder().decode(KnowledgeRelationV1.self, from: data)
        }
        let inferred = try reversed("second", "synthesis")
        let stated = try reversed("third", "source_statement")
        let model = TopicKnowledgeModel()
        model.inspect(.relation(inferred.id), topicID: "memory")
        model.inspect(.paper(edge.source), topicID: "memory", drillDown: true)
        model.inspect(.relation(edge.id), topicID: "memory", drillDown: true)
        model.inspect(.relation(inferred.id), topicID: "memory", drillDown: true)
        #expect(model.graphSelection(for: "memory").focus == .relation(inferred.id))
        model.goBack(topicID: "memory")
        #expect(model.graphSelection(for: "memory").focus == .paper(edge.source))
        let size = CGSize(width: 640, height: 400)
        let layout = KnowledgeRelationLayout(papers: graph.papers, size: size, camera: .init())
        let links = layout.links([edge, inferred, stated], size: size) { _ in 80 }
        #expect(links.count == 2)
        #expect(links.contains { $0.edges == [edge, inferred] })
        #expect(links.contains { $0.edges == [stated] })
        #expect(Set(links.compactMap(\.labelPoint)).count == 2)
    }

    @Test func exactReferenceMapsToItsReportAndVersionNotAnotherOccurrence() async throws {
        let graph = try #require(semanticFixture().graph), paper = graph.papers[0], ref = graph.references[0]
        let ledger = PaperLedgerModel()
        let occurrence = PaperOccurrenceV1(occurrenceID: "offline-occurrence", reportID: ref.reportID,
            reportDate: ref.reportDate, version: paper.version, sourceURL: ref.evidence[0].sourceURL,
            title: paper.title, paperIndex: 0)
        let snapshot = TopicPaperLedgerV1(topicID: "memory", reportIDs: [ref.reportID],
            papers: [.init(paperID: paper.paperID, title: paper.title, occurrences: [occurrence])])
        await ledger.load(topicID: "memory", reports: []) { _, _ in snapshot }
        let target = try #require(ledger.evidenceTarget(reference: ref, graph: graph))
        #expect(target.occurrence == occurrence)
        var navigation = WorkspaceNavigation()
        navigation.openKnowledgeEvidence(target)
        #expect(navigation.ledgerEntry?.reportSHA256 == ref.reportSHA256)
        #expect(navigation.ledgerEntry?.paperIndex == 0)
        navigation.leaveReport()
        #expect(navigation.section == .papers)
        #expect(ledger.evidenceTarget(reference: graph.references[1], graph: graph) == nil)
    }

    @Test func reportJumpRejectsChangedArtifactButNormalReportReadingStillWorks() async throws {
        let fixture = try ReaderFixture()
        defer { task3Trash(fixture.workspaceRoot) }
        let data = paperDraft()
        try data.write(to: URL(fileURLWithPath: fixture.report.articleDraftPath))
        let digest = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
        let browser = ReportBrowserModel()
        await browser.load(report: fixture.report, workspaceRoot: fixture.workspaceRoot, expectedSHA256: digest)
        #expect(browser.contents?.papers.count == 2)
        try (data + Data("\n".utf8)).write(to: URL(fileURLWithPath: fixture.report.articleDraftPath))
        await browser.load(report: fixture.report, workspaceRoot: fixture.workspaceRoot, expectedSHA256: digest)
        #expect(browser.loadFailed && browser.contents == nil)
        await browser.load(report: fixture.report, workspaceRoot: fixture.workspaceRoot)
        #expect(!browser.loadFailed && browser.contents?.papers.count == 2)
    }

    @Test func reportNavigationUsesLedgerIndexAcrossSeveralDeepReadSections() async throws {
        let graph = try #require(semanticFixture().graph), paper = graph.papers[0], ref = graph.references[0]
        let ledger = PaperLedgerModel()
        // The JSON pointer is local to a section; the report reader uses a flattened index.
        let occurrence = PaperOccurrenceV1(occurrenceID: "later-section", reportID: ref.reportID,
            reportDate: ref.reportDate, version: paper.version, sourceURL: ref.evidence[0].sourceURL,
            title: paper.title, paperIndex: 3)
        await ledger.load(topicID: "memory", reports: []) { _, _ in
            .init(topicID: "memory", reportIDs: [ref.reportID], papers: [
                .init(paperID: paper.paperID, title: paper.title, occurrences: [occurrence])])
        }
        #expect(ledger.evidenceTarget(reference: ref, graph: graph)?.occurrence.paperIndex == 3)
    }

    @Test func nativeGraphEdgeSelectionAndStateReturn() async throws {
        _ = NSApplication.shared
        let value: TopicKnowledgeV1
        let environment = ProcessInfo.processInfo.environment
        if let root = environment["RESEARCH_RADAR_RELATION_QA_OUTPUT"] {
            let wire = URL(fileURLWithPath: root).appending(path: "knowledge-wire.json")
            value = try #require(EngineProtocolCodec.decodeResult(Data(contentsOf: wire)).knowledge)
        } else { value = try semanticFixture() }
        let graph = try #require(value.graph), edge = try #require(graph.relations.first)
        let model = TopicKnowledgeModel(); model.accept(value)
        model.setGraphMode(.explore, topicID: value.topicID)
        var openedReferences: [String] = []
        for language in [AppLanguagePreference.simplifiedChinese, .english] {
            for dark in [false, true] {
                model.inspect(nil, topicID: value.topicID)
                let localization = LocalizationStore(preference: language)
                var checkedReferences = Set<String>()
                let host = NSHostingView(rootView: KnowledgeGraphView(topicID: value.topicID, model: model,
                    localization: localization, historyPaperIDs: [], openHistory: { _ in },
                    canOpenEvidence: { checkedReferences.insert($0.id); return true },
                    openEvidence: { openedReferences.append($0.id) }))
                host.sizingOptions = []
                let window = NSWindow(contentRect: .init(x: 0, y: 0, width: 720, height: 540),
                    styleMask: [.titled], backing: .buffered, defer: false)
                window.isReleasedWhenClosed = false; window.contentView = host
                window.appearance = NSAppearance(named: dark ? .darkAqua : .aqua); window.orderBack(nil)
                defer { window.orderOut(nil); window.close() }
                await Task.yield(); try await Task.sleep(for: .milliseconds(120)); host.layoutSubtreeIfNeeded()
                #expect(checkedReferences.isEmpty)
                if let root = environment["RESEARCH_RADAR_RELATION_QA_OUTPUT"] {
                    try captureRelationView(host, to: URL(fileURLWithPath: root).appending(path: "graph-\(language.rawValue)-\(dark ? "dark" : "light").png"))
                }
                let kind = localization.text("graph.relation_kind.\(edge.kind.rawValue)")
                let titles = [edge.source, edge.target].compactMap { key in graph.papers.first { $0.id == key }?.title }
                let label = (titles + [kind]).joined(separator: " · ")
                if let root = environment["RESEARCH_RADAR_RELATION_QA_OUTPUT"] {
                    let labels = relationAccessibility(host).map {
                        [$0.accessibilityLabel(), $0.accessibilityTitle(), $0.accessibilityValue() as? String]
                            .compactMap { $0 }.joined(separator: " | ")
                    }
                    try labels.joined(separator: "\n").write(toFile: root + "/accessibility.txt", atomically: true, encoding: .utf8)
                }
                let button = relationAccessibility(host).first {
                    [$0.accessibilityLabel(), $0.accessibilityTitle()].contains(label)
                }
                if let button { #expect(button.accessibilityPerformPress()) }
                else {
                    // Some hosted windows expose no accessibility labels in this environment.
                    // Probe only the graph's center line; never click external links in the inspector.
                    window.makeKeyAndOrderFront(nil)
                    for y in stride(from: 180.0, through: 290.0, by: 5) {
                        nativeRelationClick(host: host, window: window, point: .init(x: 360, y: y))
                        await Task.yield(); try await Task.sleep(for: .milliseconds(20))
                        if model.graphSelection(for: value.topicID).focus != nil { break }
                    }
                }
                try await Task.sleep(for: .milliseconds(120)); host.layoutSubtreeIfNeeded()
                guard case .relation(let selectedID) = model.graphSelection(for: value.topicID).focus else {
                    Issue.record("Selecting a visible edge must open its sources")
                    return
                }
                let selected = try #require(graph.relations.first { $0.id == selectedID })
                let labels = relationAccessibility(host).flatMap {
                    [$0.accessibilityLabel(), $0.accessibilityTitle(), $0.accessibilityValue() as? String].compactMap { $0 }
                }.joined(separator: "\n")
                #expect(Set(graph.referencesByPaper(for: selected.refIDs).keys) == [selected.source, selected.target])
                let refs = graph.references(for: selected.refIDs)
                for ref in refs {
                    #expect(!labels.contains(ref.evidence[0].quote))
                }
                let disclosures = relationAccessibility(host).filter { $0.accessibilityRole() == .disclosureTriangle }
                for disclosure in disclosures {
                    #expect(disclosure.accessibilityPerformPress())
                }
                if !disclosures.isEmpty {
                    try await Task.sleep(for: .milliseconds(250))
                    #expect(checkedReferences == Set(selected.refIDs))
                    let expanded = relationAccessibility(host).flatMap {
                        [$0.accessibilityLabel(), $0.accessibilityTitle(), $0.accessibilityValue() as? String].compactMap { $0 }
                    }.joined(separator: "\n")
                    for ref in refs {
                        #expect(expanded.contains(ref.text))
                        #expect(!expanded.contains(ref.evidence[0].quote))
                    }
                    let excerpts = relationAccessibility(host).filter { $0.accessibilityIdentifier() == "knowledge.excerpt" }
                    #expect(excerpts.count == refs.count)
                    for excerpt in excerpts { #expect(excerpt.accessibilityPerformPress()) }
                    try await Task.sleep(for: .milliseconds(250))
                    let quotes = relationAccessibility(host).compactMap { $0.accessibilityValue() as? String }
                        .joined(separator: "\n")
                    for ref in refs {
                        #expect(quotes.contains(ref.evidence[0].quote))
                    }
                }
                if let root = environment["RESEARCH_RADAR_RELATION_QA_OUTPUT"] {
                    try captureRelationView(host, to: URL(fileURLWithPath: root).appending(path: "evidence-\(language.rawValue)-\(dark ? "dark" : "light").png"))
                }
                let referenceButton = relationAccessibility(host).first {
                    [$0.accessibilityLabel(), $0.accessibilityTitle()].contains(localization.text("graph.open_report_evidence"))
                }
                if let referenceButton {
                    #expect(referenceButton.accessibilityPerformPress())
                    #expect(!openedReferences.isEmpty)
                } else {
                    print("Manual pending: evidence-button input; hosted accessibility labels unavailable.")
                }
                let camera = KnowledgeRelationCamera(zoom: 1.15, offset: .init(x: 15, y: -8))
                model.setRelationCamera(camera, topicID: value.topicID)
                model.inspect(.paper(graph.papers[0].id), topicID: value.topicID, drillDown: true)
                model.goBack(topicID: value.topicID)
                #expect(model.graphSelection(for: value.topicID).relationCamera == camera)
                model.setRelationCamera(.init(), topicID: value.topicID)
            }
        }
    }
}

@MainActor private func nativeRelationClick(host: NSView, window: NSWindow, point: CGPoint) {
    let local = CGPoint(x: point.x, y: host.isFlipped ? point.y : host.bounds.height - point.y)
    let location = host.convert(local, to: nil)
    for type in [NSEvent.EventType.leftMouseDown, .leftMouseUp] {
        if let event = NSEvent.mouseEvent(with: type, location: location, modifierFlags: [],
            timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: window.windowNumber,
            context: nil, eventNumber: 0, clickCount: 1, pressure: 1) { window.sendEvent(event) }
    }
}

@MainActor private func relationAccessibility(_ root: NSView) -> [any NSAccessibilityProtocol] {
    var seen = Set<ObjectIdentifier>(), result: [any NSAccessibilityProtocol] = []
    func visit(_ value: Any) {
        guard let node = value as? any NSAccessibilityProtocol,
              seen.insert(ObjectIdentifier(node as AnyObject)).inserted else { return }
        result.append(node)
        for child in (node.accessibilityChildren() ?? []) + (node.accessibilityVisibleChildren() ?? []) { visit(child) }
        if let view = value as? NSView { for child in view.subviews { visit(child) } }
    }
    visit(root); return result
}

@MainActor private func captureRelationView(_ host: NSView, to url: URL) throws {
    let bitmap = try #require(host.bitmapImageRepForCachingDisplay(in: host.bounds))
    host.cacheDisplay(in: host.bounds, to: bitmap)
    try #require(bitmap.representation(using: .png, properties: [:])).write(to: url, options: .atomic)
}

private func semanticFixture() throws -> TopicKnowledgeV1 {
    let url = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
        .appending(path: "Fixtures/Protocol/topic-knowledge-graph-result.json")
    var object = try #require(JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any])
    var knowledge = try #require(object["knowledge"] as? [String: Any])
    var graph = try #require(knowledge["graph"] as? [String: Any])
    var summary = try #require(knowledge["current"] as? [String: Any])
    summary["relation_count"] = 1; knowledge["current"] = summary
    graph["relations"] = [["id": String(repeating: "a", count: 64),
        "source": String(repeating: "3", count: 64), "target": String(repeating: "4", count: 64),
        "kind": "shared_problem", "basis": "synthesis", "reason": "Offline relation fixture.",
        "ref_ids": [String(repeating: "7", count: 64), String(repeating: "8", count: 64)]]]
    knowledge["graph"] = graph; object["knowledge"] = knowledge
    return try #require(EngineProtocolCodec.decodeResult(JSONSerialization.data(withJSONObject: object)).knowledge)
}
