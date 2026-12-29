import AppKit
import Foundation
import ResearchRadarCore
import SwiftUI
import Testing
@testable import ResearchRadarAppFeature

@MainActor @Suite struct NativeViewTests {
    @Test func captureReadingLayoutsWhenRequested() async throws {
        guard let path = ProcessInfo.processInfo.environment["RESEARCH_RADAR_READING_UI_ROOT"],
              path.hasPrefix("/") else { return }
        let output = URL(fileURLWithPath: path, isDirectory: true)
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
        let root = try task3Root(), fixture = try ReaderFixture()
        defer { task3Trash(root); task3Trash(fixture.workspaceRoot) }
        let saved = fixture.report
        let attempt = ReportRecordV1(topicID: saved.topicID, reportDate: "2026-12-12",
            runDirectory: root.path, articleDraftPath: "", reportHTMLPath: "", title: "Incomplete", summary: "",
            sourceCount: 1, deepReadCount: 0, publishableClaimCount: 0, deliveries: [], createdAt: Date(),
            researchOutcome: .init(status: .incomplete, reasons: [.discoveryFailed, .fullTextUnavailable]))
        let title = "MemGuide: Intent-Driven Memory Selection for Goal-Oriented Multi-Session LLM Agents"
        let report = ReportRecordV1(id: saved.id, topicID: saved.topicID, reportDate: saved.reportDate,
            runDirectory: saved.runDirectory, articleDraftPath: saved.articleDraftPath,
            reportHTMLPath: saved.reportHTMLPath, title: title,
            summary: "检索候选之后，按用户意图筛选记忆。The experiments distinguish retrieval from answer generation.",
            sourceCount: 12, deepReadCount: 2, publishableClaimCount: 6, deliveries: [], createdAt: saved.createdAt)
        let claims: [[String: Any]] = (1...36).map { index in
            ["text": "实验条件 \(index)：分别检查 retrieval recall 和回答表现。", "evidence": [
                ["source_url": "https://example.org/paper",
                 "quote": "For each query, the system retrieves a fixed number of candidates before applying an intent filter.",
                 "location": "Page \(index)"]]]
        }
        try paperDraft(overrides: ["title": title, "claims": claims, "reader_explanation": [
            "core_thesis": "记忆检索不是终点：取回的记录还要经过意图筛选，才能交给生成模型。",
            "problem_walkthrough": "多轮会话中，检索到的历史记录不一定适用于当前请求。Retrieval recall and answer accuracy measure different things.",
            "solution_walkthrough": "先从历史中检索 10 条候选，再按当前任务意图过滤。The generator sees only the retained memories.",
            "experiment_interpretation": "阅读表格时需要区分 top-k、宏平均（macro average）和检索召回。数字示例：42.5%（k = 3）。"
        ]]).write(to: URL(fileURLWithPath: report.articleDraftPath))
        for language in [AppLanguagePreference.english, .simplifiedChinese] {
            let localization = LocalizationStore(preference: language)
            var config = AppConfigurationDefaults.make(workspaceRoot: fixture.workspaceRoot, codexExecutable: nil)
            config.topics = [.init(id: saved.topicID, displayName: language == .english ? "Agent Memory Systems Benchmarks" : "智能体记忆与评估",
                researchFocus: "Retrieval, memory selection and evaluation", queries: ["memory"], paperQueries: ["memory"],
                reportLanguage: .chinese)]
            let browser = ReportBrowserModel()
            await browser.load(report: report, workspaceRoot: fixture.workspaceRoot)
            browser.openPaper(0)
            for dark in [false, true] {
                let suffix = "\(language.rawValue)-\(dark ? "dark" : "light").png"
                let store = AppStore(configuration: config, reportSnapshot: .init(reports: [report, attempt]),
                    runtime: .init(onboardingStep: .complete, windowMode: .full,
                        selectedTopicID: saved.topicID, updatedAt: Date()),
                    appSupportRoot: root, secretStore: ViewTestSecrets())
                try await captureWindows(store: store, localization: localization,
                    output: output, suffix: suffix, dark: dark)
                try await capture(
                    ReportBrowserView(store: store, report: report, localization: localization,
                        presentation: WindowPresentationState(), back: {}, configure: {}, browser: browser),
                    size: NSSize(width: 540, height: 520), to: output.appending(path: "reader-" + suffix), dark: dark)
                let paper = try #require(browser.selectedPaper)
                try await capture(PaperEvidenceSheet(evidence: .init(paper: paper, claimIndex: nil),
                    localization: localization).background(Color(nsColor: .windowBackgroundColor)),
                    size: NSSize(width: 500, height: 440),
                    to: output.appending(path: "evidence-" + suffix), dark: dark)
                try await capture(PaperEvidenceSheet(evidence: .init(paper: paper, claimIndex: paper.claims.count - 1),
                    localization: localization).background(Color(nsColor: .windowBackgroundColor)),
                    size: NSSize(width: 500, height: 440),
                    to: output.appending(path: "evidence-target-" + suffix), dark: dark)
                #expect(store.jobs.isEmpty)
            }
        }
    }

    private func captureWindows(store: AppStore, localization: LocalizationStore,
                                output: URL, suffix: String, dark: Bool) async throws {
        let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        defer { NSStatusBar.system.removeStatusItem(item) }
        let anchor = try #require(item.button)
        anchor.image = NSImage(systemSymbolName: "dot.radiowaves.left.and.right", accessibilityDescription: nil)
        let coordinator = WindowCoordinator {
            AnyView(ResearchRadarRootView(store: store, localization: localization))
        }
        coordinator.attach(to: anchor)
        let previous = NSApp.appearance
        defer { coordinator.close(); NSApp.appearance = previous }
        coordinator.setAppearance(dark ? .dark : .light)
        print("DISPLAY count: \(NSScreen.screens.count)")
        for mode: WindowMode in [.compact, .full] {
            try store.setWindowMode(mode)
            coordinator.present(mode: mode)
            if mode == .compact { coordinator.show() }
            try await Task.sleep(for: .milliseconds(550))
            let window = coordinator.window
            try #require(window.isVisible)
            let screen = try #require(window.screen)
            #expect(screen.visibleFrame.contains(window.frame))
            let name = (mode == .compact ? "compact-" : "overview-") + suffix
            let capture = Process()
            capture.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture")
            capture.arguments = ["-x", "-o", "-l", String(window.windowNumber), output.appending(path: name).path]
            try capture.run()
            capture.waitUntilExit()
            try #require(capture.terminationStatus == 0)
        }
    }

    @Test func capturePaperLedgerWhenRequested() async throws {
        guard let path = ProcessInfo.processInfo.environment["RESEARCH_RADAR_LEDGER_EVIDENCE_ROOT"],
              path.hasPrefix("/") else { return }
        let output = URL(fileURLWithPath: path, isDirectory: true)
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
        let root = try task3Root(); defer { task3Trash(root) }
        let fixtureURL = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
            .deletingLastPathComponent().appending(path: "Fixtures/Protocol/paper-ledger-result.json")
        let snapshot = try #require(EngineProtocolCodec.decodeResult(Data(contentsOf: fixtureURL)).paperLedger)
        let reports = snapshot.reportIDs.enumerated().map { index, id in
            ReportRecordV1(id: id, topicID: "memory", reportDate: "2026-10-\(26 + index)",
                runDirectory: root.appending(path: id.uuidString).path,
                articleDraftPath: root.appending(path: "\(id)/article_draft.json").path,
                reportHTMLPath: root.appending(path: "\(id)/wechat.html").path, title: "Offline report", summary: "",
                sourceCount: 1, deepReadCount: index == 0 ? 1 : 0, publishableClaimCount: index == 0 ? 1 : 0,
                deliveries: [], createdAt: Date())
        }
        var config = AppConfigurationDefaults.make(workspaceRoot: root, codexExecutable: nil)
        config.topics = [.init(id: "memory", displayName: "Agent memory / 智能体记忆", researchFocus: "Offline",
            queries: ["memory"], paperQueries: ["memory"], reportLanguage: .chinese)]
        let store = AppStore(configuration: config, reportSnapshot: .init(reports: reports),
            runtime: .init(windowMode: .full, selectedTopicID: "memory", updatedAt: Date()),
            appSupportRoot: root, secretStore: ViewTestSecrets())
        let model = PaperLedgerModel()
        await model.load(topicID: "memory", reports: reports.map {
            .init(reportID: $0.id, reportDate: $0.reportDate, runDirectory: $0.runDirectory)
        }) { _, _ in snapshot }
        let presentation = WindowPresentationState()
        for language in [AppLanguagePreference.english, .simplifiedChinese] {
            for dark in [false, true] {
                for history in [false, true] {
                    model.select(history ? snapshot.papers[0].id : nil)
                    try await capture(PaperLedgerView(store: store,
                        localization: LocalizationStore(preference: language), presentation: presentation,
                        model: model, open: { _, _, _ in }), size: NSSize(width: 620, height: 600),
                        to: output.appending(path: "ledger-\(language.rawValue)-\(dark ? "dark" : "light")-\(history ? "history" : "list").png"), dark: dark)
                }
            }
        }
        #expect(store.jobs.isEmpty && !store.isEngineRunning)
    }

    @Test func capturePaperProgressWhenRequested() async throws {
        guard let path = ProcessInfo.processInfo.environment["RESEARCH_RADAR_PAPER_PROGRESS_EVIDENCE_ROOT"],
              path.hasPrefix("/") else { return }
        let output = URL(fileURLWithPath: path, isDirectory: true)
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
        for language in [AppLanguagePreference.english, .simplifiedChinese] {
            let root = try task3Root(); defer { task3Trash(root) }
            var config = AppConfigurationDefaults.make(workspaceRoot: root.appending(path: "workspace"),
                codexExecutable: URL(fileURLWithPath: "/usr/bin/true"))
            config = ReaderBudgetTestConfiguration.declaringBudgets(config)
            config.topics = [.init(id: "memory", displayName: "Agent memory", researchFocus: "智能体的长期记忆",
                queries: ["memory"], paperQueries: ["memory"], reportLanguage: .chinese)]
            let runner = CancellingPaperRunner(twoPapers: true)
            let store = AppStore(configuration: config,
                runtime: .init(selectedTopicID: "memory", updatedAt: Date()), appSupportRoot: root,
                engineURL: root.appending(path: "fixture-engine"), runner: runner,
                secretStore: AdmissionSecrets())
            let execution = Task { await store.runSelectedTopicNow() }
            for _ in 0..<200 {
                if store.selectedTopicPaperProgress.count == 2 { break }
                try await Task.sleep(for: .milliseconds(10))
            }
            let localization = LocalizationStore(preference: language)
            do {
                for compact in [false, true] {
                    for dark in [false, true] {
                        let appearance: ColorScheme = dark ? .dark : .light
                        try await capture(
                            TodayContentView(store: store, localization: localization, compact: compact, openReport: { _ in })
                                .environment(\.colorScheme, appearance)
                                .preferredColorScheme(appearance),
                            size: NSSize(width: compact ? 400 : 700, height: compact ? 480 : 660),
                            to: output.appending(path: "progress-\(language.rawValue)-\(compact ? "compact" : "full")-\(dark ? "dark" : "light").png"),
                            dark: dark
                        )
                    }
                }
            } catch {
                try await runner.finishCancellation()
                await execution.value
                throw error
            }
            #expect(store.jobs.count == 1 && store.jobs.first?.state == .running)
            #expect(store.reports.isEmpty)
            #expect(store.selectedTopicPaperProgress.count == 2)
            try await runner.finishCancellation()
            await execution.value
            await store.shutdown()
        }
    }

    @Test func captureTableSourcesWhenRequested() async throws {
        guard let path = ProcessInfo.processInfo.environment["RESEARCH_RADAR_TABLE_DRAFT"],
              let output = ProcessInfo.processInfo.environment["RESEARCH_RADAR_TABLE_SCREENSHOT"] else { return }
        let data = try Data(contentsOf: URL(fileURLWithPath: path))
        let draft = try #require(JSONSerialization.jsonObject(with: data) as? [String: Any])
        let topic = try #require(draft["topic_id"] as? String)
        let paper = try #require(ReportContents.decode(data, topicID: topic).papers.first)
        let section = try #require(paper.paragraphs.first { $0.key == "experiments" })
        let blocks = section.blocks.filter { $0.attachments?.tableSources?.isEmpty == false }.prefix(2)
        #expect(!blocks.isEmpty)
        let excerpt = ReportContents.Paper(id: paper.id, claimsPath: paper.claimsPath, title: paper.title, summary: paper.summary,
            source: paper.source, limitations: paper.limitations,
            paragraphs: [.init(key: section.key, text: section.text, blocks: Array(blocks))],
            claims: paper.claims, figures: [])
        let view = PaperDetailView(paper: excerpt, figures: [],
            localization: LocalizationStore(preference: .simplifiedChinese),
            focus: FocusState<EvidenceButton?>().projectedValue, showCitation: { _, _ in },
            methodExpanded: .constant(false))
        let size = NSSize(width: 650, height: 560)
        try await capture(VStack(alignment: .leading) { view }.padding(24)
            .frame(width: size.width, height: size.height, alignment: .topLeading)
            .background(Color(nsColor: .textBackgroundColor)), size: size,
            to: URL(fileURLWithPath: output))
    }

    @Test func captureModelSettingsWhenRequested() async throws {
        guard let path = ProcessInfo.processInfo.environment["RESEARCH_RADAR_MODEL_UI_ROOT"],
              path.hasPrefix("/") else { return }
        let output = URL(fileURLWithPath: path, isDirectory: true)
        let runner = SettingsProbeRunner(data: try Data(contentsOf: output.appending(path: "preflight.json")))
        let root = try task3Root(); defer { task3Trash(root) }
        let executable = root.appending(path: "codex")
        try FileManager.default.copyItem(at: URL(fileURLWithPath: "/usr/bin/true"), to: executable)
        let config = AppConfigurationDefaults.make(workspaceRoot: root.appending(path: "workspace"), codexExecutable: executable)
        let store = AppStore(configuration: config, runtime: .init(updatedAt: Date()), appSupportRoot: root,
            engineURL: URL(fileURLWithPath: "/fake/engine"), runner: runner, secretStore: AdmissionSecrets())
        await store.loadModelOptionsIfNeeded()
        let options = try #require(store.modelOptions)
        #expect(options.count == 5)
        let chinese = LocalizationStore(preference: .simplifiedChinese)
        let size = NSSize(width: 800, height: 740)
        try await capture(TopicOnboardingView(store: store, localization: chinese).background(Color(nsColor: .windowBackgroundColor)),
            size: size, to: output.appending(path: "setup.png"))
        try await capture(TopicEditorView(store: store, localization: chinese).background(Color(nsColor: .windowBackgroundColor)),
            size: NSSize(width: 600, height: 540), to: output.appending(path: "create.png"))
        let topic = TopicRecordV1(id: "memory", displayName: "智能体记忆", researchFocus: "跨会话记忆的检索与评估",
            queries: ["agent memory", "long-term memory"], paperQueries: ["agent memory evaluation"], reportLanguage: .chinese)
        try store.saveTopic(topic, creating: true)
        #expect(store.researchConfigurationErrorCode == nil)
        try await capture(TopicEditorView(store: store, localization: chinese, topic: topic)
            .background(Color(nsColor: .windowBackgroundColor)), size: size, to: output.appending(path: "queries.png"))
        try await capture(TopicOnboardingView(store: store, localization: chinese).background(Color(nsColor: .windowBackgroundColor)),
            size: size, to: output.appending(path: "ready.png"))
        for (task, slug, level) in [("deep_reading", "gpt-6.2-sol", "medium"),
                                    ("report_localization", "gpt-6.3-astra", "high"),
                                    ("verifier", "gpt-6-luna", "xhigh")] {
            let option = try #require(options.first { $0.model == slug })
            try store.selectModel(option, for: task, effort: level)
        }
        for language in [AppLanguagePreference.english, .simplifiedChinese] {
            let localization = LocalizationStore(preference: language)
            try await capture(
                Form { ModelRouteSettingsView(store: store, localization: localization) }.formStyle(.grouped),
                size: NSSize(width: 480, height: 235),
                to: output.appending(path: "models-\(language.rawValue).png"), dark: language == .english
            )
        }
    }

    @Test func captureBilingualNativeLayoutsWhenRequested() async throws {
        guard let path = ProcessInfo.processInfo.environment["RESEARCH_RADAR_UI_EVIDENCE_ROOT"],
              !path.isEmpty else { return }
        #expect(path.hasPrefix("/"))
        guard path.hasPrefix("/") else { throw CocoaError(.fileWriteInvalidFileName) }
        let output = URL(fileURLWithPath: path, isDirectory: true)
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
        for language in [AppLanguagePreference.english, .simplifiedChinese] {
            let chinese = language == .simplifiedChinese
            let root = try task3Root()
            defer { task3Trash(root) }
            var config = AppConfigurationDefaults.make(workspaceRoot: root, codexExecutable: nil)
            config.uiLanguage = language
            let topic = TopicRecordV1(
                id: "agent-memory", displayName: chinese ? "智能体记忆" : "Agent memory",
                researchFocus: chinese ? "检索、记忆维护与评估" : "Retrieval, memory maintenance and evaluation",
                queries: ["agent memory", "memory maintenance"], paperQueries: ["agent memory evaluation"],
                exclusionTerms: ["advertisement"], conceptGroups: ["Memory": ["agent memory", "long-term recall"]],
                negativePhrases: ["sponsored content"], reportLanguage: chinese ? .chinese : .english
            )
            config.topics = [topic]
            let store = AppStore(configuration: config, runtime: AppRuntimeStateV1(updatedAt: Date()),
                appSupportRoot: root, secretStore: ViewTestSecrets())
            let localization = LocalizationStore(preference: language)
            try await capture(
                TopicEditorView(store: store, localization: localization, topic: topic)
                    .background(Color(nsColor: .windowBackgroundColor)),
                size: NSSize(width: 760, height: 1100),
                to: output.appending(path: "topic-\(language.rawValue).png"), dark: !chinese
            )
            for pane in SettingsPane.allCases {
                try await capture(
                    WorkspaceSettingsView(store: store, localization: localization, pane: .constant(pane))
                        .background(Color(nsColor: .windowBackgroundColor)),
                    size: NSSize(width: 760, height: 720),
                    to: output.appending(path: "\(pane.rawValue)-\(language.rawValue).png"), dark: !chinese
                )
            }
            store.performAction { throw AppStoreError.invalidTopic }
            try await capture(
                AppActionErrorView(store: store, localization: localization).padding(24),
                size: NSSize(width: 760, height: 220),
                to: output.appending(path: "error-\(language.rawValue).png")
            )
            #expect(store.configuration == config)
            #expect(store.jobs.isEmpty)
        }
    }

    func captureSinglePaper(store: AppStore, root: URL, ledger: TopicPaperLedgerV1,
                            browser: ReportBrowserModel, output: URL, pdf: LocalPaperPDF? = nil) async throws {
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
        let report = try #require(store.reports.first)
        let model = PaperLedgerModel()
        await model.load(topicID: report.topicID, reports: [.init(reportID: report.id,
            reportDate: report.reportDate, runDirectory: report.runDirectory)]) { _, _ in ledger }
        var job = try #require(store.jobs.first)
        let events = try EngineProtocolCodec.decodeEvents(
            Data(contentsOf: URL(fileURLWithPath: job.jobDirectory).appending(path: "events.jsonl")))
        job.state = .running
        job.stage = try #require(events.first { $0.stage == .deepReading }?.stage)
        let running = AppStore(configuration: store.configuration, queueSnapshot: .init(jobs: [job]),
            runtime: store.runtime, appSupportRoot: root, secretStore: ViewTestSecrets())
        let presentation = WindowPresentationState()
        let citation = try #require(browser.evidence?.citation)
        for dark in [false, true] {
            let l = LocalizationStore(preference: dark ? .english : .simplifiedChinese)
            let suffix = dark ? "-en.png" : "-zh.png"
            func render<V: View>(_ view: V, _ name: String, _ w: CGFloat, _ h: CGFloat) async throws {
                try await capture(view.background(Color(nsColor: .windowBackgroundColor)),
                    size: NSSize(width: w, height: h), to: output.appending(path: name + suffix), dark: dark)
            }
            try await render(CompactTodayView(store: store, localization: l, presentation: presentation),
                             "today", 400, 480)
            try await render(PaperLinkSheet(store: store, localization: l) { _, _ in }, "link", 380, 282)
            if let pdf {
                try await render(PaperLinkSheet(store: store, localization: l, pdf: pdf) { _, _ in }, "selected", 380, 268)
            }
            try await render(CompactTodayView(store: running, localization: l, presentation: presentation),
                             "background", 400, 480)
            try await render(ResearchRadarRootView(store: store, localization: l, presentation: presentation),
                             "ready", 400, 480)
            try await render(PaperLinkSheet(store: running, localization: l) { _, _ in }, "progress", 380, 208)
            try await render(PaperLedgerView(store: store, localization: l, presentation: presentation,
                                              model: model, open: { _, _, _ in }), "ledger", 640, 440)
            let reader = ReportBrowserView(store: store, report: report, localization: l,
                presentation: presentation, back: {}, configure: {}, browser: browser)
            browser.evidence = nil
            try await render(reader, "reader", 540, 420)
            try await capture(reader, size: NSSize(width: 1080, height: 460),
                              to: output.appending(path: "evidence" + suffix), dark: dark) {
                browser.revealCitation(citation, from: .citation(citation.number))
            }
            #expect(browser.evidence?.claimIndices == [0])
        }
    }

    // These are rendered view snapshots, not input-event or end-to-end tests.
    private func capture<Content: View>(_ content: Content, size: NSSize, to url: URL, dark: Bool = false,
                                        afterLoad: (() -> Void)? = nil) async throws {
        _ = NSApplication.shared
        let bounds = NSRect(origin: .zero, size: size)
        let hosting = NSHostingView(rootView: content.environment(\.colorScheme, dark ? .dark : .light))
        let window = NSWindow(contentRect: bounds, styleMask: [.titled], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        window.appearance = NSAppearance(named: dark ? .darkAqua : .aqua)
        window.contentView = hosting
        window.setContentSize(size)
        window.orderBack(nil)
        defer { window.orderOut(nil); window.close() }
        await Task.yield()
        try await Task.sleep(for: .milliseconds(100))
        if let afterLoad {
            afterLoad()
            try await Task.sleep(for: .milliseconds(100))
        }
        hosting.layoutSubtreeIfNeeded()
        window.displayIfNeeded()
        let bitmap = try #require(hosting.bitmapImageRepForCachingDisplay(in: hosting.bounds))
        hosting.cacheDisplay(in: hosting.bounds, to: bitmap)
        #expect(bitmap.pixelsWide > 0 && bitmap.pixelsHigh > 0)
        let png = try #require(bitmap.representation(using: .png, properties: [:]))
        #expect(!png.isEmpty)
        try png.write(to: url, options: .atomic)
    }

    @Test func topicEditorAndSettingsLayOutWithFakeServices() {
        let root = FileManager.default.temporaryDirectory.appending(path: "view-test-unused")
        var config = AppConfigurationDefaults.make(workspaceRoot: root, codexExecutable: nil)
        let topic = TopicRecordV1(id: "memory", displayName: "Agent memory", researchFocus: "Retrieval and maintenance", queries: ["agent memory"], paperQueries: ["agent memory evaluation"], reportLanguage: .english)
        config.topics = [topic]
        let store = AppStore(configuration: config, runtime: AppRuntimeStateV1(updatedAt: Date()), appSupportRoot: root, secretStore: ViewTestSecrets())
        let localization = LocalizationStore(preference: .english)
        let editor = NSHostingView(rootView: TopicEditorView(store: store, localization: localization, topic: topic))
        editor.frame = NSRect(x: 0, y: 0, width: 620, height: 700)
        editor.layoutSubtreeIfNeeded()
        #expect(editor.fittingSize.width > 0)
        let providers = NSHostingView(rootView: ProviderSettingsView(store: store, localization: localization))
        providers.frame = NSRect(x: 0, y: 0, width: 680, height: 500)
        providers.layoutSubtreeIfNeeded()
        #expect(providers.fittingSize.height > 0)
        #expect(store.configuration == config)
    }
}

private struct ViewTestSecrets: SecretStoring {
    func set(_ value: Data, account: String) throws {}
    func read(account: String) throws -> Data? { nil }
    func contains(account: String) throws -> Bool { false }
    func remove(account: String) throws {}
}
