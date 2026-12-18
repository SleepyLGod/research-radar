import CryptoKit
import Foundation
import ResearchRadarCore
import Testing
@testable import ResearchRadarAppFeature

private struct FrozenSecrets: SecretStoring {
    func set(_ value: Data, account: String) throws { throw CocoaError(.featureUnsupported) }
    func read(account: String) throws -> Data? { nil }
    func contains(account: String) throws -> Bool { false }
    func remove(account: String) throws { throw CocoaError(.featureUnsupported) }
}

@MainActor
@Suite struct FrozenDailyWorkflowTests {
    private func fixture(schedules: ScheduleSnapshotV1 = .init()) throws -> (AppStore, URL, URL, URL) {
        let environment = ProcessInfo.processInfo.environment
        let engine = URL(fileURLWithPath: try #require(environment["RESEARCH_RADAR_OFFLINE_ENGINE"]))
        let helper = URL(fileURLWithPath: try #require(environment["RESEARCH_RADAR_OFFLINE_PDF_HELPER"]))
        try #require(engine.resolvingSymlinksInPath().lastPathComponent == "research-radar-offline-test")
        #expect(FileManager.default.isExecutableFile(atPath: engine.path))
        #expect(FileManager.default.isExecutableFile(atPath: helper.path))
        let base = environment["RESEARCH_RADAR_OFFLINE_ARTIFACTS"].map {
            URL(fileURLWithPath: $0, isDirectory: true)
        } ?? FileManager.default.temporaryDirectory
        let root = base.appending(path: "frozen-workflow-\(UUID().uuidString)", directoryHint: .isDirectory)
            .resolvingSymlinksInPath()
        try FileManager.default.createDirectory(
            at: root, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700]
        )
        var config = AppConfigurationV1(
            uiLanguage: .english, workspaceRoot: root.appending(path: "workspace").path,
            topics: [TopicRecordV1(
                id: "memory", displayName: "Agent Memory", researchFocus: "Agent memory evidence",
                queries: ["agent memory"], paperQueries: ["agent memory benchmark"],
                reportLanguage: .english, sourceLimit: 1, deepReadLimit: 1,
                modelCacheEnabled: false
            )],
            discovery: DiscoverySettingsV1(),
            delivery: DeliverySettingsV1(
                wechat: WeChatDeliverySettingsV1(
                    enabled: true, author: "Offline Fixture", thumbMediaID: "offline-thumb"
                ),
                email: EmailDeliverySettingsV1(
                    enabled: true, smtpHost: "smtp.invalid", username: "offline@example.com",
                    fromAddress: "offline@example.com", toAddress: "offline@example.com"
                )
            )
        )
        config.providers = [ProviderRecordV1(id: "offline", kind: "local", timeoutSeconds: 30)]
        config.routes = ["source_gist", "deep_reading", "anchor_repair", "report_localization", "verifier"].map {
            RouteRecordV1(task: $0, providerID: "offline", model: "local")
        }
        let runtime = AppRuntimeStateV1(
            onboardingStep: .complete, selectedTopicID: "memory", updatedAt: Date()
        )
        let persistence = AtomicJSONStore(root: root)
        try persistence.write(config, to: "config/app-config.json")
        try persistence.write(runtime, to: "state/app-state.json")
        try persistence.write(schedules, to: "state/schedules.json")
        let store = AppStore(
            configuration: config, scheduleSnapshot: schedules, runtime: runtime, appSupportRoot: root, engineURL: engine,
            pdfHelperURL: helper, runner: EngineProcessSupervisor(), secretStore: FrozenSecrets()
        )
        return (store, root, engine, helper)
    }

    @Test(.enabled(if: ProcessInfo.processInfo.environment["RESEARCH_RADAR_OFFLINE_ENGINE"] != nil))
    func frozenSinglePaperRoundTrip() async throws {
        let (store, root, engine, helper) = try fixture()
        var config = store.configuration
        config.discovery = .init(webSearchProvider: "tavily", webSearchSecret: "web_search.api_key")
        let withoutSearchKey = AppStore(configuration: config, runtime: store.runtime,
                                        appSupportRoot: root, secretStore: FrozenSecrets())
        withoutSearchKey.refreshSecretPresence()
        #expect(withoutSearchKey.researchConfigurationErrorCode == "credentials_missing")
        #expect(withoutSearchKey.paperConfigurationError(topicID: "memory") == nil)
        let url = "https://arxiv.org/abs/2401.12345v2"
        guard case .started(let id) = try await store.submitPaper(topicID: "memory", url: url) else {
            Issue.record("First submission did not start")
            return
        }
        #expect(store.activePaperJob?.id == id)
        try await waitForPaper(store)
        #expect(store.backgroundReading?.id == id && store.selectedReportID == nil)
        #expect(store.jobs.map(\.kind) == [.paper])
        #expect(store.jobs.first?.state == .succeeded, "\(store.jobs.first?.error?.code ?? "-")")
        let report = try #require(store.reports.first)
        #expect(report.id == id && report.isPaper && report.deliveries.isEmpty)
        #expect(EmailDeliveryPresentation(report: report, jobs: store.jobs,
            settings: store.configuration.delivery.email, busy: false).blockedReason == "email.no_public_report")
        #expect(WeChatDraftPresentation(report: report, jobs: store.jobs,
            settings: store.configuration.delivery.wechat, busy: false).blockedReason == "wechat.no_public_report")
        #expect(store.latestReport == nil && store.todayPresentation.latestAttemptReport == nil)
        let browser = ReportBrowserModel()
        await browser.load(report: report, workspaceRoot: root.appending(path: "workspace"))
        let paper = try #require(browser.selectedPaper)
        let citation = try #require(paper.paragraphs.first?.blocks.first?.citation)
        browser.revealCitation(citation, from: .citation(citation.number))
        #expect(browser.evidence?.claimIndices == [0])
        guard case .needsChoice(let same) = try await store.submitPaper(
            topicID: "memory", url: "https://arxiv.org/pdf/2401.12345v2.pdf"
        ) else {
            Issue.record("Duplicate started without confirmation")
            return
        }
        #expect(same.matchingReading?.reportID == id)
        if let path = ProcessInfo.processInfo.environment["RESEARCH_RADAR_PAPER_UI_ROOT"] {
            try await NativeViewTests().captureSinglePaper(store: store, root: root, ledger: same,
                browser: browser, output: URL(fileURLWithPath: path, isDirectory: true))
        }
        for suffix in ["", "v3"] {
            guard case .needsChoice(let other) = try await store.submitPaper(
                topicID: "memory", url: "https://arxiv.org/abs/2401.12345" + suffix
            ) else {
                Issue.record("Missing related version")
                return
            }
            #expect(other.matchingReading == nil && other.relatedReadings.count == 1)
        }
        #expect(store.jobs.count == 1)
        store.selectReport(id)
        #expect(store.backgroundReading == nil)
        let restarted = try AppBootstrapService(appSupportRoot: root).load(engineURL: engine, pdfHelperURL: helper)
        #expect(restarted.reports.first?.isPaper == true && restarted.jobs.first?.paperURL == same.lookup?.url)
        let due = ScheduleEvaluator().dueResearchJobs(
            schedules: [.init(topicID: "memory", hour: 0, minute: 0)], topics: store.configuration.topics,
            reports: store.reports, queuedJobs: store.jobs, now: Date(), calendar: .current)
        #expect(due.count == 1)
        await store.enqueueRunNow(topicID: "memory", reportDate: report.reportDate)
        #expect(store.jobs.contains { $0.kind == .research && $0.state == .pending })
        try await checkLocalImport(input: root.appending(path: "workspace/offline-inputs/single.pdf"))
        print("Single paper fixture: \(root.path)")
    }

    private func checkLocalImport(input: URL) async throws {
        let (store, root, _, _) = try fixture()
        let original = root.appending(path: "Private-Project-Memory.pdf")
        try FileManager.default.copyItem(at: input, to: original)
        let pdf = try LocalPaperPDF(original)
        guard case .started(let id) = try await store.submitPaper(
            topicID: "memory", url: pdf.reference, pdf: pdf
        ) else { Issue.record("Local paper did not start"); return }
        try Data("not a PDF".utf8).write(to: original)
        #expect(throws: CocoaError.self) { try LocalPaperPDF(original) }
        try await waitForPaper(store)
        let report = try #require(store.backgroundReading)
        #expect(report.id == id && report.deliveries.isEmpty && store.latestReport == nil)
        let job = try #require(store.jobs.first)
        #expect(job.paperURL == pdf.reference)
        for path in [report.articleDraftPath, report.reportHTMLPath, job.jobDirectory + "/request.json",
                     job.jobDirectory + "/events.jsonl", report.runDirectory + "/paper.md"] {
            let content = try String(contentsOfFile: path, encoding: .utf8)
            #expect(!content.contains(original.lastPathComponent))
            #expect(!content.contains("href=\"urn:sha256:"))
        }
        let renamed = try LocalPaperPDF(input)
        guard case .needsChoice(let ledger) = try await store.submitPaper(
            topicID: "memory", url: renamed.reference, pdf: renamed
        ) else { Issue.record("Renamed PDF was not recognized"); return }
        #expect(ledger.matchingReading?.reportID == id && store.jobs.count == 1)
        #expect(ledger.matchingReading?.version == nil)
        var changed = try Data(contentsOf: input)
        changed.append(0x0a)
        try changed.write(to: original)
        let changedPDF = try LocalPaperPDF(original)
        #expect(changedPDF.reference != pdf.reference)
        let browser = ReportBrowserModel()
        await browser.load(report: report, workspaceRoot: root.appending(path: "workspace"))
        let paper = try #require(browser.selectedPaper)
        #expect(paper.sourceURL == nil)
        let citation = try #require(paper.paragraphs.first?.blocks.first?.citation)
        browser.revealCitation(citation, from: .citation(citation.number))
        #expect(browser.evidence?.claimIndices == [0])
        if let path = ProcessInfo.processInfo.environment["RESEARCH_RADAR_PAPER_UI_ROOT"] {
            try await NativeViewTests().captureSinglePaper(store: store, root: root, ledger: ledger,
                browser: browser, output: URL(fileURLWithPath: path).appending(path: "local"), pdf: pdf)
        }
    }

    @Test(.enabled(if: ProcessInfo.processInfo.environment["RESEARCH_RADAR_OFFLINE_ENGINE"] != nil))
    func frozenOpenReviewPaper() async throws {
        let (store, _, _, _) = try fixture()
        store.showingPaperLink = true
        let forum = "https://openreview.net/forum?id=Abc_91"
        let pdf = "https://openreview.net/pdf?id=Abc_91"
        #expect(PaperLinkSheet.publicLink(forum + "#details") == forum)
        #expect(PaperLinkSheet.publicLink(pdf + "&token=private") == nil)
        #expect(PaperLinkSheet.publicLink("https://user:pass@example.org/p.pdf") == nil)
        guard case .started(let id) = try await store.submitPaper(topicID: "memory", url: forum) else {
            Issue.record("Missing new paper job")
            return
        }
        try await waitForPaper(store)
        #expect(store.reports.first?.id == id && store.backgroundReading == nil)
        guard case .needsChoice(let ledger) = try await store.submitPaper(topicID: "memory", url: pdf) else {
            Issue.record("Forum and PDF did not resolve to the same paper")
            return
        }
        #expect(ledger.matchingReading == nil && ledger.relatedReadings.first?.reportID == id)
        #expect(store.jobs.count == 1)
    }

    private func waitForPaper(_ store: AppStore) async throws {
        let deadline = ContinuousClock.now + .seconds(45)
        while store.behaviorChangesBlocked && ContinuousClock.now < deadline {
            try await Task.sleep(for: .milliseconds(50))
        }
    }

    @Test(.enabled(if: ProcessInfo.processInfo.environment["RESEARCH_RADAR_OFFLINE_ENGINE"] != nil))
    func frozenScheduledPipelinePersistsReportAndChannelOutcomesAcrossRestart() async throws {
        let schedule = DailyScheduleV1(topicID: "memory", hour: 0, minute: 0, deliveryChannels: [.wechat, .email])
        let (store, root, engine, helper) = try fixture(schedules: .init(schedules: [schedule]))
        let persistence = AtomicJSONStore(root: root)
        let started = Date()
        await store.startScheduling()
        await store.stopScheduling()
        let elapsed = Date().timeIntervalSince(started)
        let report = try #require(store.reports.first)
        #expect(report.deepReadCount == 1)
        #expect(report.publishableClaimCount > 0)
        #expect(report.deliveries.first { $0.channel == .wechat }?.state == .unknown)
        #expect(report.deliveries.first { $0.channel == .email }?.state == .sent)
        #expect(store.jobs.filter { $0.kind == .research }.first?.state == .succeeded)
        #expect(store.jobs.filter { $0.deliveryChannel == .wechat }.first?.state == .deliveryUnknown)
        #expect(store.jobs.filter { $0.deliveryChannel == .email }.first?.state == .succeeded)
        let draft = try Data(contentsOf: URL(fileURLWithPath: report.articleDraftPath))
        let html = try Data(contentsOf: URL(fileURLWithPath: report.reportHTMLPath))
        let value = try #require(JSONSerialization.jsonObject(with: draft) as? [String: Any])
        #expect(!(try #require(value["sections"] as? [Any])).isEmpty)
        #expect(html.count > 1_000)
        #expect(String(decoding: html, as: UTF8.self).contains("figures/"))
        let indexBefore = try persistence.read(ReportIndexV1.self, from: "state/report-index.json")
        // Durable ISO-8601 dates have second precision; compare the persisted contract.
        #expect(try JSONCoding.encode(indexBefore.reports) == JSONCoding.encode(store.reports))

        // Reload durable state via the production startup loader. No window/UI claim.
        let restarted = try AppBootstrapService(appSupportRoot: root).load(
            engineURL: engine, pdfHelperURL: helper
        )
        #expect(try JSONCoding.encode(restarted.reports) == JSONCoding.encode(store.reports))
        #expect(try JSONCoding.encode(restarted.jobs) == JSONCoding.encode(store.jobs))
        #expect(try Data(contentsOf: URL(fileURLWithPath: report.articleDraftPath)) == draft)
        #expect(try Data(contentsOf: URL(fileURLWithPath: report.reportHTMLPath)) == html)
        let evidence: [String: Any] = [
            "scope": "AppStore queue + real supervisor + frozen pipeline + startup loader; no GUI",
            "elapsed_seconds": elapsed, "app_support_root": root.path,
            "run_dir": report.runDirectory, "report_bytes": html.count,
            "report_sha256": SHA256.hash(data: html).map { String(format: "%02x", $0) }.joined(),
            "restart_index_verified": true,
        ]
        try JSONSerialization.data(withJSONObject: evidence, options: [.prettyPrinted, .sortedKeys])
            .write(to: root.appending(path: "native-verification.json"))
        print("Frozen workflow evidence: \(root.path)")
        // Retain diagnostics for the controller; no deletion and no production fixture bundle.
    }
}
