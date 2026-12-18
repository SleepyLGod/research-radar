import Foundation
import ResearchRadarCore
import Testing
@testable import ResearchRadarAppFeature

private actor FakeDailyWorkflowRunner: EngineProcessRunning {
    let failingChannel: DeliveryChannel?

    init(failingChannel: DeliveryChannel? = nil) {
        self.failingChannel = failingChannel
    }

    func run(
        executable: URL,
        arguments: [String],
        eventsURL: URL
    ) async throws -> EngineProcessOutcome {
        let requestIndex = try #require(arguments.firstIndex(of: "--request"))
        let resultIndex = try #require(arguments.firstIndex(of: "--result"))
        let request = try EngineProtocolCodec.decodeRequest(
            Data(contentsOf: URL(fileURLWithPath: arguments[requestIndex + 1]))
        )
        if case .preflight = request.payload {
            let data = Data(#"""
                {"ready":true,"checks":[],"model_options":[
                  {"provider_id":"deepseek","model":"deepseek-flash","title":"Flash","efforts":["high"],
                   "default_effort":"high","budget_preset":{"contextWindowTokens":200000,
                   "outputReserveTokens":10000,"overheadReserveTokens":5000}}
                ]}
                """#.utf8)
            return try await SettingsProbeRunner(data: data).run(
                executable: executable, arguments: arguments, eventsURL: eventsURL)
        }
        if case .bootstrapTopic(let input) = request.payload {
            let draft = TopicDraftV1(id: input.description, displayName: input.description,
                researchFocus: input.description, queries: [input.description], paperQueries: ["benchmark"],
                webQueries: ["web"], reportLanguage: input.language)
            let result = EngineResultV1(requestID: request.requestID, command: .bootstrapTopic,
                status: .succeeded, completedAt: Date(), topicDraft: draft)
            try EngineProtocolCodec.encode(result).write(to: URL(fileURLWithPath: arguments[resultIndex + 1]))
            return EngineProcessOutcome(exitCode: 0, startedProcessGroup: nil, standardOutput: Data(), standardError: Data())
        }
        if case .retryDelivery(let payload) = request.payload {
            if payload.channel == failingChannel {
                return EngineProcessOutcome(
                    exitCode: 1,
                    startedProcessGroup: nil,
                    standardOutput: Data(),
                    standardError: Data("fixture failure".utf8)
                )
            }
            let delivery = DeliveryResultV1(
                runDirectory: payload.runDirectory,
                channel: payload.channel,
                status: payload.channel == .wechat ? .created : .sent,
                completedAt: Date(timeIntervalSince1970: 1_800_000_001)
            )
            let result = EngineResultV1(
                requestID: request.requestID,
                command: .retryDelivery,
                status: .succeeded,
                completedAt: Date(timeIntervalSince1970: 1_800_000_001),
                delivery: delivery
            )
            try EngineProtocolCodec.encode(result).write(
                to: URL(fileURLWithPath: arguments[resultIndex + 1])
            )
            return EngineProcessOutcome(
                exitCode: 0,
                startedProcessGroup: nil,
                standardOutput: Data(),
                standardError: Data()
            )
        }

        guard case .runDaily(let payload) = request.payload else {
            throw EngineProtocolError.commandPayloadMismatch
        }
        let appRoot = URL(fileURLWithPath: request.appSupportRoot)
        let run = appRoot.appending(
            path: "workspace/runs/\(payload.reportDate)-\(request.requestID.uuidString.lowercased())-\(payload.topicID)",
            directoryHint: .isDirectory
        )
        try FileManager.default.createDirectory(
            at: run,
            withIntermediateDirectories: true,
            attributes: [.posixPermissions: 0o700]
        )
        let draft = run.appending(path: "article_draft.json")
        let html = run.appending(path: "wechat.html")
        var article = try #require(JSONSerialization.jsonObject(with: paperDraft(
            overrides: ["reader_citations": ["core_thesis": [[0]]]])) as? [String: Any])
        article["schema_version"] = 1
        article["topic_id"] = payload.topicID
        article["title"] = "Fixture report"
        try JSONSerialization.data(withJSONObject: article).write(to: draft)
        try Data("<html><body>Fixture report</body></html>".utf8).write(to: html)
        let result = EngineResultV1(
            requestID: request.requestID,
            command: .runDaily,
            status: .succeeded,
            completedAt: Date(timeIntervalSince1970: 1_800_000_000),
            report: EngineReportSummaryV1(
                runDirectory: run.path,
                reportDate: payload.reportDate,
                articleDraftPath: draft.path,
                reportHTMLPath: html.path,
                title: "Fixture report",
                summary: "One verified fixture report.",
                sourceCount: 3,
                deepReadCount: 1,
                publishableClaimCount: 4
            )
        )
        try EngineProtocolCodec.encode(result).write(
            to: URL(fileURLWithPath: arguments[resultIndex + 1])
        )
        return EngineProcessOutcome(
            exitCode: 0,
            startedProcessGroup: nil,
            standardOutput: Data(),
            standardError: Data()
        )
    }

    func cancel() async {}
}

@MainActor
@Suite struct FakeDailyWorkflowTests {
    @Test func firstRunAndSecondTopicShareTheReviewedDraftPath() async throws {
        let root = try fakeWorkflowRoot()
        defer { try? trashFakeWorkflowRoot(root) }
        let workspace = root.appending(path: "workspace")
        let config = AppConfigurationDefaults.make(workspaceRoot: workspace, codexExecutable: nil)
        let store = AppStore(configuration: config, runtime: .init(updatedAt: Date()), appSupportRoot: root,
            engineURL: URL(fileURLWithPath: "/fixture/engine"),
            runner: FakeDailyWorkflowRunner(), secretStore: AdmissionSecrets())
        #expect(store.onboardingPage == .providers)
        await store.loadModelOptionsIfNeeded()
        try store.useDeepSeekVerifier()
        let route = try #require(store.readerBudgetRoutes.first)
        let preset = try #require(store.readerBudget(for: route))
        var manual = preset
        manual.contextWindowTokens -= 1000
        try store.setReaderContextBudget(providerID: route.providerID, model: route.model, budget: manual)
        #expect(store.readerBudget(for: route) == manual)
        try store.setReaderContextBudget(providerID: route.providerID, model: route.model, budget: nil)
        #expect(store.readerBudget(for: route) == preset)
        try store.setOnboardingStep(.topicDescription)
        for (id, language) in [("memory", ReportLanguageV1.chinese), ("query", .english)] {
            let generated = await store.bootstrapTopic(description: id, language: language)
            var input = TopicEditorInput(topic: TopicRecordV1(draft: try #require(generated)))
            #expect(!store.configuration.topics.contains { $0.id == id })
            input.paperQueries = "  "
            #expect(throws: AppStoreError.invalidTopic) { try input.candidate() }
            input.paperQueries = "\(id) evaluation"
            try store.saveTopic(input.candidate(), creating: true)
            let saved = try #require(store.configuration.topics.last)
            #expect(saved.paperQueries == ["\(id) evaluation"])
            #expect(saved.webQueries == ["web"])
            #expect(saved.reportLanguage == language)
            if id == "query" { break }
            #expect(store.jobs.isEmpty && store.onboardingPage == .preflight)
            #expect(store.researchConfigurationErrorCode == nil)
            #expect(store.configuration.providers.allSatisfy { $0.readerContexts == nil })
            await store.startOnboardingResearch()
            let report = try #require(store.reports.first)
            let browser = ReportBrowserModel()
            await browser.load(report: report, workspaceRoot: workspace)
            browser.openPaper(0)
            let citation = try #require(browser.selectedPaper?.paragraphs.first?.blocks.first?.citation)
            browser.revealCitation(citation, from: .citation(citation.number))
            #expect(browser.evidence?.claimIndices == [0])
            #expect(browser.evidence?.paper.claims.first?.evidence.first?.quote == "Original evidence 42%")
            browser.evidence = nil
            #expect(browser.page == .paper(0))
        }
        #expect(!store.requiresOnboarding)
        #expect(store.configuration.topics.map(\.id) == ["memory", "query"])
        #expect(store.reports.map(\.topicID) == ["memory"])
        await store.shutdown()
    }

    @Test func runNowPersistsARealReportShapeThatSurvivesAppRestart() async throws {
        let root = try fakeWorkflowRoot()
        defer { try? trashFakeWorkflowRoot(root) }
        var configuration = AppConfigurationDefaults.make(
            workspaceRoot: root.appending(path: "workspace"),
            codexExecutable: URL(fileURLWithPath: "/usr/bin/true")
        )
        configuration = ReaderBudgetTestConfiguration.declaringBudgets(configuration)
        configuration.topics = [TopicRecordV1(
            id: "memory",
            displayName: "Agent Memory",
            researchFocus: "Long-term memory for agents",
            queries: ["agent memory"],
            paperQueries: ["agent memory benchmark"],
            reportLanguage: .chinese
        )]
        let persistence = AtomicJSONStore(root: root)
        try persistence.write(configuration, to: "config/app-config.json")
        let runtime = AppRuntimeStateV1(
            onboardingStep: .complete,
            selectedTopicID: "memory",
            updatedAt: Date(timeIntervalSince1970: 1_800_000_000)
        )
        try persistence.write(runtime, to: "state/app-state.json")
        let store = AppStore(
            configuration: configuration,
            runtime: runtime,
            appSupportRoot: root,
            engineURL: URL(fileURLWithPath: "/fixture/engine"),
            runner: FakeDailyWorkflowRunner(), secretStore: AdmissionSecrets()
        )

        await store.runNow(topicID: "memory", reportDate: "2026-08-30")

        let report = try #require(store.reports.first)
        #expect(report.title == "Fixture report")
        #expect(FileManager.default.fileExists(atPath: report.articleDraftPath))
        #expect(FileManager.default.fileExists(atPath: report.reportHTMLPath))
        let restarted = try AppBootstrapService(appSupportRoot: root).load(
            engineURL: URL(fileURLWithPath: "/fixture/engine")
        )
        #expect(restarted.reports.map(\.title) == ["Fixture report"])
        #expect(restarted.jobs.first?.state == .succeeded)
    }

    @Test func onlyScheduledResearchDeliversAndOneUnconfirmedChannelDoesNotBlockAnother() async throws {
        let root = try fakeWorkflowRoot()
        defer { try? trashFakeWorkflowRoot(root) }
        var configuration = AppConfigurationDefaults.make(
            workspaceRoot: root.appending(path: "workspace"),
            codexExecutable: URL(fileURLWithPath: "/usr/bin/true")
        )
        configuration = ReaderBudgetTestConfiguration.declaringBudgets(configuration)
        configuration.topics = [TopicRecordV1(
            id: "memory",
            displayName: "Agent Memory",
            researchFocus: "Long-term memory for agents",
            queries: ["agent memory"],
            paperQueries: ["agent memory benchmark"],
            reportLanguage: .chinese
        )]
        configuration.delivery.wechat.enabled = true
        configuration.delivery.email.enabled = true
        configuration.delivery.email.smtpHost = "smtp.invalid"
        configuration.delivery.email.fromAddress = "from@example.invalid"
        configuration.delivery.email.toAddress = "to@example.invalid"
        let persistence = AtomicJSONStore(root: root)
        try persistence.write(configuration, to: "config/app-config.json")
        let runtime = AppRuntimeStateV1(
            onboardingStep: .complete,
            selectedTopicID: "memory",
            updatedAt: Date(timeIntervalSince1970: 1_800_000_000)
        )
        let store = AppStore(
            configuration: configuration,
            scheduleSnapshot: .init(schedules: [
                .init(topicID: "memory", hour: 0, minute: 0, deliveryChannels: [.wechat, .email])
            ]),
            runtime: runtime,
            appSupportRoot: root,
            engineURL: URL(fileURLWithPath: "/fixture/engine"),
            runner: FakeDailyWorkflowRunner(failingChannel: .wechat), secretStore: AdmissionSecrets()
        )

        await store.runNow(topicID: "memory", reportDate: "2026-08-30")
        #expect(store.reports.first?.canDeliver == true)
        #expect(store.jobs.allSatisfy { $0.kind == .research })
        await store.startScheduling()
        await store.stopScheduling()

        let deliveryJobs = store.jobs.filter { $0.kind == .delivery }
        #expect(deliveryJobs.first { $0.deliveryChannel == .wechat }?.state == .deliveryUnknown)
        #expect(deliveryJobs.first { $0.deliveryChannel == .email }?.state == .succeeded)
        let report = try #require(store.reports.first { $0.reportDate != "2026-08-30" })
        #expect(report.deliveries.first { $0.channel == .wechat }?.state == .unknown)
        #expect(report.deliveries.first { $0.channel == .email }?.state == .sent)
    }
}

private func fakeWorkflowRoot() throws -> URL {
    let root = FileManager.default.temporaryDirectory.appending(
        path: "fake-daily-workflow-\(UUID().uuidString)",
        directoryHint: .isDirectory
    )
    try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
    return root
}

private func trashFakeWorkflowRoot(_ root: URL) throws {
    guard FileManager.default.fileExists(atPath: root.path) else { return }
    let process = Process()
    process.executableURL = URL(fileURLWithPath: "/usr/bin/trash")
    process.arguments = [root.path]
    try process.run()
    process.waitUntilExit()
    guard process.terminationStatus == 0 else { throw CocoaError(.fileWriteUnknown) }
}
