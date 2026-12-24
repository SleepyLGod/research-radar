import Foundation
import Observation
import ResearchRadarCore

public enum AppStoreError: Error, Equatable, Sendable {
    case invalidScheduleTime
    case legacyScheduleConflict(String)
    case busy
    case invalidTopic
    case invalidExecutable
    case confirmationRequired
    case researchConfiguration(String)
}

@MainActor
@Observable
public final class AppStore {
    public private(set) var configuration: AppConfigurationV1
    public private(set) var jobs: [JobRecordV1]
    public private(set) var schedules: [DailyScheduleV1]
    public private(set) var reports: [ReportRecordV1]
    public private(set) var runtime: AppRuntimeStateV1
    public private(set) var lastErrorCode: String?
    public private(set) var secretPresence: [String: Bool] = [:]
    @ObservationIgnored private var secretPresenceLoaded = false
    @ObservationIgnored private var failedSecretLookups: Set<String> = []
    public private(set) var modelOptions: [ModelOptionV1]?
    private(set) var modelOptionsLoadFailed = false
    public private(set) var preflight: PreflightSummaryV1?
    public private(set) var isEngineRunning = false
    public private(set) var storageUsage: StorageUsageSnapshot?
    public private(set) var legacyScheduleTopics: Set<String>
    var showingPaperLink = false
    var backgroundReading: ReportRecordV1?
    public private(set) var selectedReportID: UUID?
    public private(set) var isShuttingDown = false
    public private(set) var cancellationRequested = false
    var paperProgressByTopic: [String: PaperProgressSnapshot] = [:]
    let topicKnowledge = TopicKnowledgeModel()
    let paperLedger = PaperLedgerModel()
    @ObservationIgnored private var commandActive = false
    @ObservationIgnored private var wechatCredentialRevision = UUID()
    private(set) var selectedWeChatCover: WeChatCoverImage?
    private(set) var coverUploadReceipt: WeChatCoverResultV1?
    private(set) var coverUploadUncertain = false
    private(set) var isUploadingWeChatCover = false
    private var coverConfirmationID = UUID()
    private var uploadedCoverConfirmation: WeChatCoverConfirmation?
    @ObservationIgnored private var drainTask: Task<Void, Never>?
    private var admissionCount = 0
    @ObservationIgnored private var drainRequested = false
    @ObservationIgnored private var schedulingBlockedByConfiguration = false
    @ObservationIgnored private let executionGate = EngineExecutionGate()
    public private(set) var requiresReconciliation = false
    public private(set) var scheduleFaulted = false
    let notifications: NotificationService

    public var requiresOnboarding: Bool {
        configuration.topics.isEmpty || runtime.onboardingInProgress == true
    }

    public var onboardingPage: OnboardingStep {
        switch runtime.onboardingStep {
        case .storage, .providers: return .providers
        case .topicDescription, .topicReview: return .topicDescription
        default: return configuration.topics.isEmpty ? .topicDescription : .preflight
        }
    }

    public func setOnboardingStep(_ step: OnboardingStep) throws {
        guard requiresOnboarding else { return }
        guard [.storage, .providers, .topicDescription, .preflight].contains(step) else {
            throw DurableStateValidationError.invalidValue
        }
        guard step != .preflight || !configuration.topics.isEmpty else { throw AppStoreError.invalidTopic }
        var candidate = runtime
        candidate.onboardingInProgress = true
        candidate.onboardingStep = step
        try persistRuntime(candidate)
    }

    public func completeOnboarding() throws {
        guard !configuration.topics.isEmpty else { throw AppStoreError.invalidTopic }
        var candidate = runtime
        candidate.onboardingInProgress = false
        candidate.onboardingStep = .complete
        try persistRuntime(candidate)
    }

    public func startOnboardingResearch() async {
        guard !behaviorChangesBlocked else { lastErrorCode = "engine_busy"; return }
        guard selectedTopic?.isPaused == false else { lastErrorCode = "topic_invalid"; return }
        do {
            try validateResearchConfiguration(topicID: selectedTopic?.id)
            try completeOnboarding()
        } catch AppStoreError.researchConfiguration(let code) { lastErrorCode = code; return }
        catch { lastErrorCode = "configuration_write_failed"; return }
        await runSelectedTopicNow()
    }

    public var schedulePresentation: SchedulePresentation {
        SchedulePresentation(topic: selectedTopic, schedule: selectedTopicSchedule,
            paused: runtime.schedulesPaused, faulted: scheduleFaulted || requiresReconciliation,
            configurationError: researchConfigurationErrorCode, now: Date(), calendar: .current)
    }

    var activePaperJob: JobRecordV1? {
        jobs.first { $0.kind == .paper && [.pending, .running, .cancelling].contains($0.state) }
    }

    public var behaviorChangesBlocked: Bool {
        isShuttingDown || requiresReconciliation || isEngineRunning || admissionCount > 0 || drainTask != nil || jobs.contains {
            [.pending, .running, .cancelling].contains($0.state)
        }
    }

    public var selectedTopic: TopicRecordV1? {
        configuration.topics.first { $0.id == runtime.selectedTopicID } ?? configuration.topics.first
    }

    public var codexExecutableAvailable: Bool {
        configuration.providers.first(where: { $0.id == "codex" })?.commandPath.map(Self.isExecutable) ?? false
    }

    /// Local readiness only. Saved credentials do not imply a verified connection.
    public var researchConfigurationErrorCode: String? {
        researchConfigurationErrorCode(for: selectedTopic?.id)
    }

    private func researchTasks(for topicID: String?) -> [String] {
        researchTasks(language: configuration.topics.first { $0.id == topicID }?.reportLanguage ?? .english)
    }

    private func researchTasks(language: ReportLanguageV1) -> [String] {
        ["source_gist", "deep_reading", "anchor_repair", "verifier"]
            + (language == .chinese ? ["report_localization"] : [])
    }

    func setupProviderIDs(language: ReportLanguageV1) -> Set<String> {
        let tasks = researchTasks(language: language) + ["topic_bootstrap"]
        return Set(configuration.routes.filter { tasks.contains($0.task) }.map(\.providerID))
    }

    private func researchConfigurationErrorCode(for topicID: String?, paper: Bool = false) -> String? {
        do { try configuration.validate() } catch { return "invalid_configuration" }
        let tasks = researchTasks(for: topicID).filter { !paper || $0 != "source_gist" }
        for task in tasks {
            guard let route = configuration.routes.first(where: { $0.task == task }),
                  let provider = configuration.providers.first(where: { $0.id == route.providerID }) else {
                return "invalid_configuration"
            }
            switch provider.kind {
            case "codex_cli":
                guard let path = provider.commandPath, Self.isExecutable(path) else { return "codex_not_configured" }
            case "openai_compatible":
                guard let endpoint = provider.baseURL, let url = URL(string: endpoint),
                      ["http", "https"].contains(url.scheme), url.host != nil,
                      let name = provider.apiKeySecret, !name.isEmpty else { return "invalid_configuration" }
            case "anthropic_messages":
                guard let name = provider.apiKeySecret, !name.isEmpty else { return "invalid_configuration" }
            case "claude_code_cli":
                guard let path = provider.commandPath, Self.isExecutable(path) else { return "invalid_configuration" }
            case "local": break
            default: return "invalid_configuration"
            }
        }
        let required = researchSecretNames(for: tasks, discovery: !paper)
        if !failedSecretLookups.isDisjoint(with: required) { return "keychain_lookup_failed" }
        guard paper || secretPresenceLoaded else { return "credentials_unchecked" }
        if required.contains(where: { secretPresence[$0] != true }) { return "credentials_missing" }
        return nil
    }

    var readerBudgetRoutes: [RouteRecordV1] {
        reportRoutes(language: nil)
    }

    func reportRoutes(language: ReportLanguageV1?) -> [RouteRecordV1] {
        let roles = language == .english ? ["deep_reading", "verifier"]
            : ["deep_reading", "report_localization", "verifier"]
        return roles.compactMap { task in configuration.routes.first { $0.task == task } }
    }

    func budgetPreset(for route: RouteRecordV1) -> ReaderContextBudgetV1? {
        guard let provider = configuration.providers.first(where: { $0.id == route.providerID }) else { return nil }
        switch (provider.id, provider.kind) {
        case ("codex", "codex_cli"):
            guard provider.commandPath.map({ URL(fileURLWithPath: $0).lastPathComponent }) == "codex" else { return nil }
        case ("deepseek", "openai_compatible"):
            guard provider.baseURL == AppConfigurationDefaults.deepSeekEndpoint else { return nil }
        default: return nil
        }
        return modelOptions?.first { $0.providerID == route.providerID && $0.model == route.model }?.budgetPreset
    }

    func budgetOverride(for route: RouteRecordV1) -> ReaderContextBudgetV1? {
        configuration.providers.first { $0.id == route.providerID }?.readerContexts?[route.model]
    }

    func readerBudget(for route: RouteRecordV1) -> ReaderContextBudgetV1? {
        budgetOverride(for: route) ?? budgetPreset(for: route)
    }

    private func researchSecretNames(for tasks: [String], discovery: Bool = true) -> Set<String> {
        let used = Set(configuration.routes.filter { tasks.contains($0.task) }.map(\.providerID))
        var names = Set(configuration.providers.filter { used.contains($0.id) }.compactMap(\.apiKeySecret))
        if discovery, configuration.discovery.webSearchProvider != nil,
           let name = configuration.discovery.webSearchSecret { names.insert(name) }
        return names
    }

    private static func isExecutable(_ path: String) -> Bool {
        var directory: ObjCBool = false
        return path.hasPrefix("/") && FileManager.default.fileExists(atPath: path, isDirectory: &directory)
            && !directory.boolValue && FileManager.default.isExecutableFile(atPath: path)
    }

    private func validateResearchConfiguration(topicID: String? = nil) throws {
        refreshSecretPresence()
        if let code = researchConfigurationErrorCode(for: topicID) { throw AppStoreError.researchConfiguration(code) }
    }

    public var todayPresentation: TodayPresentation {
        TodayPresentation(topic: selectedTopic, jobs: jobs, reports: reports, schedules: schedules,
            schedulesPaused: runtime.schedulesPaused, now: Date(), calendar: .current)
    }

    public var engineStatusPresentation: EngineStatusPresentation? {
        jobs.first { [.running, .cancelling].contains($0.state) }.map {
            EngineStatusPresentation(job: $0, topics: configuration.topics)
        }
    }

    public var selectedTopicJobs: [JobRecordV1] {
        jobs.filter { $0.topicID == selectedTopic?.id }.sorted {
            if $0.createdAt != $1.createdAt { return $0.createdAt > $1.createdAt }
            return $0.id.uuidString > $1.id.uuidString
        }
    }

    public var selectedTopicReports: [ReportRecordV1] {
        reports.filter { $0.topicID == selectedTopic?.id }.sorted {
            if $0.reportDate != $1.reportDate { return $0.reportDate > $1.reportDate }
            if $0.createdAt != $1.createdAt { return $0.createdAt > $1.createdAt }
            return $0.id.uuidString > $1.id.uuidString
        }
    }

    public var selectedTopicSchedule: DailyScheduleV1? {
        schedules.first { $0.topicID == selectedTopic?.id }
    }

    func scheduleDraft(for topicID: String) -> DailyScheduleV1 {
        schedules.first { $0.topicID == topicID }
            ?? DailyScheduleV1(topicID: topicID, hour: 9, minute: 0, isEnabled: false)
    }

    public var latestReport: ReportRecordV1? { selectedTopicReports.first { !$0.isPaper } }

    public var selectedReport: ReportRecordV1? {
        selectedTopicReports.first { $0.id == selectedReportID }
    }

    /// Return only an existing regular HTML artifact contained in this app's workspace and run.
    public var selectedReportURL: URL? {
        guard let report = selectedReport else { return nil }
        let workspace = URL(fileURLWithPath: configuration.workspaceRoot).resolvingSymlinksInPath().standardizedFileURL
        let run = URL(fileURLWithPath: report.runDirectory).resolvingSymlinksInPath().standardizedFileURL
        let html = URL(fileURLWithPath: report.reportHTMLPath).resolvingSymlinksInPath().standardizedFileURL
        guard run.path.hasPrefix(workspace.path + "/"), html.path.hasPrefix(run.path + "/"),
              ["html", "htm"].contains(html.pathExtension.lowercased()),
              let values = try? html.resourceValues(forKeys: [.isRegularFileKey]),
              values.isRegularFile == true else { return nil }
        return html
    }

    public func setWindowMode(_ mode: WindowMode) throws {
        var candidate = runtime
        candidate.windowMode = mode
        try persistRuntime(candidate)
    }

    @ObservationIgnored private let persistence: AtomicJSONStore
    @ObservationIgnored private let queue: JobQueue
    @ObservationIgnored private let reportIndex: ReportIndexStore
    @ObservationIgnored private let jobsRoot: URL
    @ObservationIgnored private let coordinator: EngineJobCoordinator?
    @ObservationIgnored private let commandClient: EngineCommandClient?
    @ObservationIgnored private let secretStore: any SecretStoring
    @ObservationIgnored private let scheduleSource: ScheduleStateSource
    @ObservationIgnored private lazy var scheduleCoordinator = ScheduleCoordinator(
        queue: queue,
        timer: OneShotTimerDriver(),
        inputs: { [weak self, scheduleSource] in
            let snapshot = await scheduleSource.current()
            let enabled = await self?.enabledDeliveryChannels ?? []
            // Apply availability at timer fire, without changing the topic's saved choices.
            let effective = snapshot.schedules.map { schedule in
                var copy = schedule
                copy.deliveryChannels = schedule.deliveryChannels.filter(enabled.contains)
                return copy
            }
            return ScheduleInputs(schedules: effective, topics: snapshot.topics,
                                  reports: snapshot.reports, paused: snapshot.paused)
        },
        onJobsEnqueued: { [weak self] in await self?.executePendingJobs() },
        onFailure: { [weak self] in await self?.recordScheduleFailure() },
        onAdmissionChange: { [weak self] active in await self?.scheduleAdmissionChanged(active) }
    )
    @ObservationIgnored private let loginItemService: LoginItemService
    @ObservationIgnored private let storageService: StorageUsageService

    public init(
        configuration: AppConfigurationV1,
        queueSnapshot: JobQueueSnapshotV1 = JobQueueSnapshotV1(),
        scheduleSnapshot: ScheduleSnapshotV1 = ScheduleSnapshotV1(),
        reportSnapshot: ReportIndexV1 = ReportIndexV1(),
        runtime: AppRuntimeStateV1,
        appSupportRoot: URL,
        engineURL: URL? = nil,
        pdfHelperURL: URL? = nil,
        runner: (any EngineProcessRunning)? = nil,
        secretStore: any SecretStoring = KeychainStore(),
        loginItemService: LoginItemService = LoginItemService(),
        legacyScheduleTopics: Set<String> = [],
        notificationClient: (any ReportNotificationClient)? = nil
    ) {
        self.configuration = configuration; jobs = queueSnapshot.jobs
        schedules = scheduleSnapshot.schedules; reports = reportSnapshot.reports
        self.runtime = runtime
        notifications = NotificationService(client: notificationClient ?? SystemReportNotificationClient())
        self.legacyScheduleTopics = legacyScheduleTopics
        self.secretStore = secretStore
        self.loginItemService = loginItemService
        storageService = StorageUsageService(appSupportRoot: appSupportRoot)
        persistence = AtomicJSONStore(root: appSupportRoot)
        jobsRoot = appSupportRoot.appending(path: "jobs", directoryHint: .isDirectory)
        let durableQueue = JobQueue(snapshot: queueSnapshot, store: persistence, jobsRoot: jobsRoot)
        let durableReports = ReportIndexStore(index: reportSnapshot, store: persistence)
        let source = ScheduleStateSource(ScheduleInputs(
            schedules: scheduleSnapshot.schedules, topics: configuration.topics,
            reports: reportSnapshot.reports, paused: runtime.schedulesPaused
        ))
        queue = durableQueue; reportIndex = durableReports
        scheduleSource = source
        if let engineURL {
            let sharedRunner = runner ?? EngineProcessSupervisor()
            coordinator = EngineJobCoordinator(
                runner: sharedRunner, engineURL: engineURL,
                appSupportRoot: appSupportRoot, queue: durableQueue, reports: durableReports,
                pdfHelperURL: pdfHelperURL,
                gate: executionGate
            )
            commandClient = EngineCommandClient(
                runner: sharedRunner, engineURL: engineURL, appSupportRoot: appSupportRoot,
                gate: executionGate
            )
        } else {
            coordinator = nil
            commandClient = nil
        }
        loadSecretPresenceIfNeeded()
    }

    public func approveTopic(_ draft: TopicDraftV1) throws {
        try saveTopic(TopicRecordV1(draft: draft), creating: true)
    }

    public func readPaperLedger(topicID: String, reports: [LedgerReportReferenceV1], paperURL: String? = nil) async throws -> TopicPaperLedgerV1 {
        guard !behaviorChangesBlocked else { throw AppStoreError.busy }
        guard configuration.topics.contains(where: { $0.id == topicID }) else { throw AppStoreError.invalidTopic }
        if reports.isEmpty && paperURL == nil { return .init(topicID: topicID, reportIDs: [], papers: []) }
        guard let commandClient else {
            throw AppStoreError.invalidTopic
        }
        let saved = self.reports.filter { $0.topicID == topicID }
        guard reports.allSatisfy({ reference in saved.contains {
            $0.id == reference.reportID && $0.reportDate == reference.reportDate && $0.runDirectory == reference.runDirectory
        } }) else { throw EngineProtocolError.invalidValue }
        commandActive = true; isEngineRunning = true; cancellationRequested = false
        defer { finishCommand() }
        return try await commandClient.readPaperLedger(topicID: topicID, reports: reports, paperURL: paperURL)
    }

    private func knowledgeReports(for topicID: String) -> [ReportRecordV1] {
        let unavailable = paperLedger.unavailableReports(for: topicID)
        return reports.filter { $0.topicID == topicID && !unavailable.contains($0.id) }
    }

    public var selectedTopicOrganization: OrganizeTopicPayloadV1? {
        guard let topic = selectedTopic else { return nil }
        let scope = knowledgeReports(for: topic.id)
        guard scope.contains(where: \.isEffectiveDeepReport) else { return nil }
        return .init(topicID: topic.id, reports: scope.map {
            .init(reportID: $0.id, reportDate: $0.reportDate, runDirectory: $0.runDirectory)
        }, researchQuestion: topic.researchFocus, language: topic.reportLanguage)
    }

    func studyProviderReady(_ id: String) -> Bool {
        guard let provider = configuration.providers.first(where: { $0.id == id }) else { return false }
        if let command = provider.commandPath { return Self.isExecutable(command) }
        return provider.apiKeySecret.map { secretPresence[$0] == true } ?? false
    }

    public func organizeSelectedTopic(expectedScope: OrganizeTopicPayloadV1? = nil) async {
        guard !behaviorChangesBlocked else { lastErrorCode = "engine_busy"; return }
        guard let payload = selectedTopicOrganization else { lastErrorCode = "knowledge_no_material"; return }
        guard expectedScope == nil || expectedScope == payload else {
            lastErrorCode = "knowledge_confirmation_changed"; return
        }
        await enqueueOrganization(payload)
    }

    func startStudy(scope: OrganizeTopicPayloadV1, question: String, study: FocusedStudyV1) async {
        guard !behaviorChangesBlocked else { lastErrorCode = "engine_busy"; return }
        let papers = topicKnowledge.eligiblePapers(for: scope.topicID).filter { study.papers.contains($0.id) }
        guard selectedTopicOrganization == scope, papers.count == study.papers.count,
              studyProviderReady(study.provider) else { lastErrorCode = "knowledge_confirmation_changed"; return }
        let ids = Set(papers.flatMap(\.reportIDs))
        let reports = scope.reports.filter { ids.contains($0.reportID) }
        guard reports.count == ids.count else { lastErrorCode = "knowledge_confirmation_changed"; return }
        await enqueueOrganization(.init(topicID: scope.topicID, reports: reports,
                                        researchQuestion: question, language: scope.language, study: study))
    }

    private func enqueueOrganization(_ payload: OrganizeTopicPayloadV1) async {
        admissionCount += 1
        defer { admissionCount -= 1 }
        do {
            _ = try await queue.enqueueOrganization(payload: payload, reportDate: ReportDate.string(for: Date()))
            jobs = await queue.jobs()
            lastErrorCode = nil
            await executePendingJobs()
        } catch { lastErrorCode = "configuration_write_failed" }
    }

    public func readTopicKnowledge(topicID: String, studyID: String? = nil) async throws -> TopicKnowledgeV1 {
        guard !behaviorChangesBlocked else { throw AppStoreError.busy }
        guard configuration.topics.contains(where: { $0.id == topicID }), let commandClient else {
            throw AppStoreError.invalidTopic
        }
        commandActive = true; isEngineRunning = true; cancellationRequested = false
        defer { finishCommand() }
        let scope = knowledgeReports(for: topicID).map {
            LedgerReportReferenceV1(reportID: $0.id, reportDate: $0.reportDate, runDirectory: $0.runDirectory)
        }
        return try await commandClient.readTopicKnowledge(topicID: topicID, reports: scope, studyID: studyID)
    }

    public func bootstrapTopic(description: String, language: ReportLanguageV1) async -> TopicDraftV1? {
        guard !behaviorChangesBlocked else { lastErrorCode = "engine_busy"; return nil }
        guard let commandClient, !description.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            lastErrorCode = "topic_description_required"; return nil
        }
        commandActive = true; isEngineRunning = true; cancellationRequested = false
        defer { finishCommand() }
        do {
            let draft = try await commandClient.bootstrapTopic(description: description, language: language)
            lastErrorCode = nil
            return draft
        } catch {
            lastErrorCode = "topic_bootstrap_failed"
            return nil
        }
    }

    func loadModelOptionsIfNeeded() async {
        guard modelOptions == nil, !behaviorChangesBlocked, let commandClient else { return }
        commandActive = true; isEngineRunning = true; cancellationRequested = false
        defer { finishCommand() }
        do {
            modelOptions = try await commandClient.preflight(liveProbe: false).modelOptions ?? []
            if modelOptionsLoadFailed && lastErrorCode == "preflight_not_ready" { lastErrorCode = nil }
            modelOptionsLoadFailed = false
        } catch {
            modelOptionsLoadFailed = true
            lastErrorCode = "preflight_not_ready"
        }
    }

    func selectModel(_ option: ModelOptionV1, for task: String, effort: String? = nil) throws {
        try requireBehaviorChange()
        guard modelOptions?.contains(option) == true else { throw DurableStateValidationError.invalidValue }
        var candidate = configuration
        try candidate.selectModel(option, for: task, effort: effort)
        try persistConfiguration(candidate)
    }

    public func testConnections() async {
        guard !behaviorChangesBlocked else { lastErrorCode = "engine_busy"; return }
        guard let commandClient else { lastErrorCode = "engine_missing"; return }
        commandActive = true; isEngineRunning = true; cancellationRequested = false
        preflight = nil
        defer { refreshSecretPresence(); finishCommand() }
        do {
            preflight = try await commandClient.preflight(liveProbe: true)
            modelOptions = preflight?.modelOptions ?? []
            modelOptionsLoadFailed = false
            lastErrorCode = nil
        }
        catch { lastErrorCode = "preflight_not_ready" }
    }

    public func saveSecret(name: String, value: String) throws {
        try requireBehaviorChange()
        let trimmed = value.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { throw KeychainStoreError.invalidAccount }
        try secretStore.set(Data(trimmed.utf8), account: name)
        secretPresence[name] = true
        preflight = nil
        refreshSecretPresence()
    }

    public func refreshSecretPresence() {
        failedSecretLookups = []
        secretPresenceLoaded = true
        // Refresh metadata for all topics, but an unused credential is not a failure of this topic.
        let required = researchSecretNames(for: researchTasks(for: selectedTopic?.id))
        let names = researchSecretNames(for: configuration.routes.filter { $0.task != "topic_bootstrap" }.map(\.task))
        refreshPresence(names.union(["deepseek.api_key", "web_search.api_key"]), required: required)
        rearmRecoveredSchedules()
    }

    private func refreshPresence(_ names: Set<String>, required: Set<String>) {
        failedSecretLookups.subtract(names)
        for name in names {
            do { secretPresence[name] = try secretStore.contains(account: name) }
            catch {
                secretPresence[name] = nil
                failedSecretLookups.insert(name)
                if required.contains(name) { lastErrorCode = "keychain_lookup_failed" }
            }
        }
    }

    public func loadSecretPresenceIfNeeded() {
        if !secretPresenceLoaded { refreshSecretPresence() }
    }

    /// Detection is a suggestion; only setCodexExecutable persists a user's confirmation.
    public func detectedCodexExecutable(environmentPath: String? = ProcessInfo.processInfo.environment["PATH"],
                                        homeDirectory: URL = FileManager.default.homeDirectoryForCurrentUser) -> URL? {
        let saved = configuration.providers.first { $0.id == "codex" }?.commandPath
        if let saved, Self.isExecutable(saved) { return nil }
        return CodexExecutableResolver().resolve(savedPath: nil, environmentPath: environmentPath, homeDirectory: homeDirectory)
    }

    public func configureWeChat(
        enabled: Bool, author: String, thumbMediaID: String,
        appID: String, appSecret: String
    ) throws {
        try requireBehaviorChange()
        var candidate = configuration
        candidate.delivery.wechat.enabled = enabled
        candidate.delivery.wechat.author = author
        candidate.delivery.wechat.thumbMediaID = thumbMediaID
        try candidate.validate()
        if !appID.isEmpty || !appSecret.isEmpty { wechatCredentialRevision = UUID() }
        if !appID.isEmpty { try saveSecret(name: "wechat.app_id", value: appID) }
        if !appSecret.isEmpty { try saveSecret(name: "wechat.app_secret", value: appSecret) }
        try persistConfiguration(candidate)
    }

    public func configureEmail(
        enabled: Bool, host: String, port: Int, security: EmailSecurityV1,
        username: String, password: String, from: String, to: String
    ) throws {
        try requireBehaviorChange()
        var candidate = configuration
        candidate.delivery.email.enabled = enabled
        candidate.delivery.email.smtpHost = host
        candidate.delivery.email.smtpPort = port
        candidate.delivery.email.security = security
        candidate.delivery.email.username = username
        candidate.delivery.email.fromAddress = from
        candidate.delivery.email.toAddress = to
        try candidate.validate()
        if !password.isEmpty { try saveSecret(name: "email.smtp_password", value: password) }
        try persistConfiguration(candidate)
    }

    public func setStartAtLogin(_ enabled: Bool) async {
        do {
            try requireBehaviorChange()
            try configuration.validate()
            admissionCount += 1
            defer { admissionCount -= 1 }
            try await loginItemService.setEnabled(enabled)
            var candidate = configuration
            candidate.startAtLogin = enabled
            try persistConfiguration(candidate)
            lastErrorCode = nil
        } catch { lastErrorCode = "login_item_failed" }
    }

    public var loginItemStatus: LoginItemStatus { loginItemService.status }

    public func refreshStorageUsage() {
        do { storageUsage = try storageService.snapshot(); lastErrorCode = nil }
        catch { lastErrorCode = "storage_scan_failed" }
    }

    public func clearModelCache() {
        do { try requireBehaviorChange(); storageUsage = try storageService.clearModelCache(); lastErrorCode = nil }
        catch { lastErrorCode = "cache_cleanup_failed" }
    }

    public func importLegacySourceHistory(from legacyRoot: URL) {
        do {
            try requireBehaviorChange()
            _ = try LegacyStateMigrationService().importSourceHistory(
                from: legacyRoot,
                to: URL(fileURLWithPath: configuration.workspaceRoot)
            )
            var candidate = runtime
            candidate.legacyHistoryImportedAt = Date()
            try persistRuntime(candidate)
            lastErrorCode = nil
        } catch {
            lastErrorCode = "legacy_history_import_failed"
        }
    }

    public func setUILanguage(_ language: AppLanguagePreference) throws {
        var candidate = configuration
        candidate.uiLanguage = language
        try persistConfiguration(candidate, invalidatePreflight: false)
    }

    public func setUIAppearance(_ appearance: AppAppearancePreference) throws {
        var candidate = configuration
        candidate.uiAppearance = appearance
        try persistConfiguration(candidate, invalidatePreflight: false)
    }

    public func useDeepSeekVerifier() throws {
        try requireBehaviorChange()
        try persistConfiguration(AppConfigurationDefaults.useDeepSeekVerifier(configuration))
    }

    public func selectDeepSeekVerifierFallback() async {
        do {
            try useDeepSeekVerifier()
            lastErrorCode = nil
            await testConnections()
        } catch {
            lastErrorCode = "configuration_write_failed"
        }
    }

    func paperConfigurationError(topicID: String) -> String? {
        let tasks = researchTasks(for: topicID).filter { $0 != "source_gist" }
        let names = researchSecretNames(for: tasks, discovery: false)
        refreshPresence(names, required: names)
        return researchConfigurationErrorCode(for: topicID, paper: true)
    }

    func enqueuePaper(topicID: String, lookup: PaperLookupV1, pdf: LocalPaperPDF? = nil) async throws -> UUID {
        guard !behaviorChangesBlocked else { throw AppStoreError.busy }
        guard configuration.topics.contains(where: { $0.id == topicID }) else { throw AppStoreError.invalidTopic }
        admissionCount += 1
        defer { admissionCount -= 1 }
        if let pdf {
            guard lookup.url == pdf.reference else { throw EngineProtocolError.invalidValue }
            let workspace = configuration.workspaceRoot
            try await Task.detached { try pdf.save(in: workspace) }.value
        }
        let id = try await queue.enqueuePaper(
            topicID: topicID, reportDate: ReportDate.string(for: Date()), url: lookup.url
        )
        lastErrorCode = nil
        jobs = await queue.jobs()
        requestDrain()
        return id
    }

    public func enqueueRunNow(topicID: String, reportDate: String, forceNewAttempt: Bool = false) async {
        guard !isShuttingDown, !requiresReconciliation else { lastErrorCode = "app_stopping"; return }
        guard configuration.topics.contains(where: { $0.id == topicID && !$0.isPaused }) else {
            lastErrorCode = "topic_invalid"; return
        }
        let latestAttempt = reports.filter { !$0.isPaper && $0.topicID == topicID && $0.reportDate == reportDate }.max {
            if $0.createdAt != $1.createdAt { return $0.createdAt < $1.createdAt }
            return $0.id.uuidString < $1.id.uuidString
        }
        if !forceNewAttempt, let report = latestAttempt, report.isEffectiveDeepReport {
            selectReport(report.id)
            lastErrorCode = nil
            return
        }
        do { try validateResearchConfiguration(topicID: topicID) }
        catch AppStoreError.researchConfiguration(let code) { lastErrorCode = code; return }
        catch { lastErrorCode = "invalid_configuration"; return }
        admissionCount += 1
        defer { admissionCount -= 1 }
        do {
            _ = try await queue.enqueueResearch(
                topicID: topicID,
                reportDate: reportDate,
                trigger: .runNow
            )
            jobs = await queue.jobs(); lastErrorCode = nil
        } catch {
            lastErrorCode = "queue_write_failed"
        }
    }

    public func runNow(topicID: String, reportDate: String) async {
        await enqueueRunNow(topicID: topicID, reportDate: reportDate)
        if jobs.contains(where: { $0.state == .pending }) { await executePendingJobs() }
    }

    public func runAgain(topicID: String, reportDate: String, confirmed: Bool) async {
        guard confirmed else { lastErrorCode = "confirmation_required"; return }
        await enqueueRunNow(topicID: topicID, reportDate: reportDate, forceNewAttempt: true)
        await executePendingJobs()
    }

    public func runSelectedTopicNow() async {
        guard let topicID = runtime.selectedTopicID ?? configuration.topics.first?.id else { return }
        await runNow(topicID: topicID, reportDate: ReportDate.string(for: Date()))
    }

    public func startScheduling() async {
        guard !isShuttingDown, !requiresReconciliation, !scheduleFaulted else { return }
        admissionCount += 1
        defer { admissionCount -= 1 }
        await refreshScheduleInputs()
        do {
            try await scheduleCoordinator.refresh()
        } catch {
            await stopScheduling()
            lastErrorCode = "schedule_refresh_failed"
        }
        jobs = await queue.jobs()
    }

    public func reconcileAfterLaunch(resumePending: Bool = true) async {
        guard !isShuttingDown, !isEngineRunning else { return }
        commandActive = true; isEngineRunning = true
        do {
            guard let coordinator else {
                lastErrorCode = "engine_missing"
                commandActive = false; isEngineRunning = false
                return
            }
            try await coordinator.reconcileAfterLaunch()
            jobs = await queue.jobs()
            reports = await reportIndex.reports()
            lastErrorCode = nil
            requiresReconciliation = false
            commandActive = false; isEngineRunning = false
            if resumePending { await executePendingJobs() }
        } catch {
            requiresReconciliation = true
            commandActive = false; isEngineRunning = false
            lastErrorCode = "state_reconciliation_failed"
        }
    }

    public func stopScheduling() async {
        scheduleFaulted = true
        await scheduleCoordinator.block()
    }

    public func recoverScheduling() async {
        guard !isShuttingDown, !isEngineRunning, admissionCount == 0, drainTask == nil else { return }
        admissionCount += 1
        defer { admissionCount -= 1 }
        do {
            // Do not overwrite corrupt or externally changed state with in-memory snapshots.
            let saved = try persistence.read(AppConfigurationV1.self, from: "config/app-config.json")
            let savedSchedules = try persistence.read(ScheduleSnapshotV1.self, from: "state/schedules.json")
            let savedRuntime = try persistence.read(AppRuntimeStateV1.self, from: "state/app-state.json")
            let savedQueue = try persistence.read(JobQueueSnapshotV1.self, from: "state/queue.json")
            let savedReports = try persistence.read(ReportIndexV1.self, from: "state/report-index.json")
            let currentJobs = await queue.jobs()
            let currentReports = await reportIndex.reports()
            guard saved == configuration, savedSchedules.schedules == schedules,
                  try JSONCoding.encode(savedRuntime) == JSONCoding.encode(runtime),
                  try JSONCoding.encode(savedQueue.jobs) == JSONCoding.encode(currentJobs),
                  try JSONCoding.encode(savedReports.reports) == JSONCoding.encode(currentReports) else {
                throw DurableStateValidationError.invalidValue
            }
            if requiresReconciliation { await reconcileAfterLaunch(resumePending: false) }
            guard !requiresReconciliation, !isShuttingDown else { return }
            try validateResearchConfiguration()
            await refreshScheduleInputs()
            guard !isShuttingDown else { return }
            try await scheduleCoordinator.recover()
            guard !isShuttingDown else { return }
            scheduleFaulted = false
            lastErrorCode = nil
            jobs = await queue.jobs()
            requestDrain()
        } catch {
            await stopScheduling()
            lastErrorCode = "schedule_recovery_failed"
        }
    }

    func prepareEmailDelivery(reportID: UUID) throws -> EmailSendConfirmation {
        guard let report = reports.first(where: { $0.id == reportID }) else {
            throw EmailDeliveryActionError.blocked("email_report_missing")
        }
        let settings = configuration.delivery.email
        let presentation = EmailDeliveryPresentation(report: report, jobs: jobs,
            settings: settings, busy: behaviorChangesBlocked)
        if let code = presentation.blockedReason { throw EmailDeliveryActionError.blocked(code) }
        guard coordinator != nil else { throw EmailDeliveryActionError.blocked("engine_missing") }
        do {
            guard try secretStore.contains(account: settings.passwordSecret) else {
                throw EmailDeliveryActionError.blocked("email_password_missing")
            }
        } catch let error as EmailDeliveryActionError { throw error }
        catch { throw EmailDeliveryActionError.blocked("keychain_lookup_failed") }
        return EmailSendConfirmation(report: report, settings: settings,
            priorJobIDs: jobs.filter { $0.deliveryChannel == .email && $0.runDirectory == report.runDirectory }.map(\.id),
            previouslySent: presentation.previouslySent,
            allowResend: presentation.allowResend, acknowledgeUnknownOutcome: presentation.acknowledgeUnknownOutcome)
    }

    func sendEmail(_ confirmation: EmailSendConfirmation) async {
        do {
            guard try prepareEmailDelivery(reportID: confirmation.report.id) == confirmation else {
                throw EmailDeliveryActionError.blocked("email_confirmation_changed")
            }
            lastErrorCode = nil
            await enqueueDelivery(report: confirmation.report, channel: .email,
                allowResend: confirmation.allowResend,
                acknowledgeUnknownOutcome: confirmation.acknowledgeUnknownOutcome,
                confirmedPartialEmail: confirmation.report.canEmailPartial)
        } catch let error as EmailDeliveryActionError { lastErrorCode = error.code }
        catch { lastErrorCode = "delivery_retry_blocked" }
    }

    func showEmailDeliveryError(_ error: EmailDeliveryActionError) { lastErrorCode = error.code }

    func prepareWeChatDraft(reportID: UUID) throws -> WeChatDraftConfirmation {
        guard let report = reports.first(where: { $0.id == reportID }) else {
            throw WeChatDraftActionError.blocked("wechat_report_missing")
        }
        let settings = configuration.delivery.wechat
        let view = WeChatDraftPresentation(report: report, jobs: jobs, settings: settings, busy: behaviorChangesBlocked)
        if let code = view.blockedReason { throw WeChatDraftActionError.blocked(code) }
        guard coordinator != nil else { throw WeChatDraftActionError.blocked("engine_missing") }
        do {
            for account in [settings.appIDSecret, settings.appSecretSecret] {
                guard try secretStore.contains(account: account) else {
                    throw WeChatDraftActionError.blocked("wechat_credentials_missing")
                }
            }
        } catch let error as WeChatDraftActionError { throw error }
        catch { throw WeChatDraftActionError.blocked("keychain_lookup_failed") }
        return WeChatDraftConfirmation(report: report, settings: settings,
            priorJobIDs: jobs.filter { $0.deliveryChannel == .wechat && $0.runDirectory == report.runDirectory }.map(\.id),
            credentialRevision: wechatCredentialRevision,
            previouslyCreated: view.previouslyCreated, acknowledgeUnknownOutcome: view.acknowledgeUnknownOutcome)
    }

    func createWeChatDraft(_ confirmation: WeChatDraftConfirmation) async {
        do {
            guard try prepareWeChatDraft(reportID: confirmation.report.id) == confirmation else {
                throw WeChatDraftActionError.blocked("wechat_confirmation_changed")
            }
            lastErrorCode = nil
            await retryDelivery(report: confirmation.report, channel: .wechat,
                allowResend: confirmation.allowResend,
                acknowledgeUnknownOutcome: confirmation.acknowledgeUnknownOutcome)
        } catch let error as WeChatDraftActionError { lastErrorCode = error.code }
        catch { lastErrorCode = "delivery_retry_blocked" }
    }

    func showWeChatDraftError(_ error: WeChatDraftActionError) { lastErrorCode = error.code }

    func selectWeChatCover(_ image: WeChatCoverImage) throws {
        try requireBehaviorChange()
        selectedWeChatCover = image
        coverUploadReceipt = nil
        uploadedCoverConfirmation = nil
        coverConfirmationID = UUID()
        lastErrorCode = nil
    }

    func selectWeChatCover(from url: URL) throws {
        try requireBehaviorChange()
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        try selectWeChatCover(WeChatCoverImage.load(url))
    }

    func showWeChatCoverError(_ error: Error, fallback: String = "wechat_cover_invalid") {
        lastErrorCode = (error as? WeChatDraftActionError)?.code ?? fallback
    }

    func prepareWeChatCoverUpload() throws -> WeChatCoverConfirmation {
        try requireBehaviorChange()
        guard commandClient != nil else { throw WeChatDraftActionError.blocked("engine_missing") }
        guard let image = selectedWeChatCover else { throw WeChatDraftActionError.blocked("wechat_cover_invalid") }
        let settings = configuration.delivery.wechat
        do {
            guard try secretStore.contains(account: settings.appIDSecret),
                  try secretStore.contains(account: settings.appSecretSecret) else {
                throw WeChatDraftActionError.blocked("wechat_credentials_missing")
            }
        } catch let error as WeChatDraftActionError { throw error }
        catch { throw WeChatDraftActionError.blocked("keychain_lookup_failed") }
        return .init(image: image, settings: settings, credentialRevision: wechatCredentialRevision,
            attemptID: coverConfirmationID,
            uncertainPriorUpload: coverUploadUncertain)
    }

    func uploadWeChatCover(_ confirmation: WeChatCoverConfirmation) async {
        do {
            guard confirmation == (try prepareWeChatCoverUpload()), let commandClient else {
                throw WeChatDraftActionError.blocked("wechat_confirmation_changed")
            }
            coverConfirmationID = UUID()
            commandActive = true; isEngineRunning = true; cancellationRequested = false
            isUploadingWeChatCover = true
            defer { isUploadingWeChatCover = false; finishCommand() }
            coverUploadReceipt = nil
            do {
                coverUploadReceipt = try await commandClient.uploadWeChatCover(data: confirmation.image.data,
                    fileExtension: confirmation.image.fileExtension, sha256: confirmation.image.sha256)
                uploadedCoverConfirmation = confirmation
                coverUploadUncertain = false
            } catch {
                coverUploadUncertain = true
                lastErrorCode = "wechat_cover_unconfirmed"
                return
            }
            do { try persistUploadedWeChatCover() }
            catch { lastErrorCode = "wechat_cover_save_failed" }
        } catch let error as WeChatDraftActionError { lastErrorCode = error.code }
        catch { lastErrorCode = "engine_busy" }
    }

    func saveUploadedWeChatCover() throws {
        try requireBehaviorChange()
        guard let confirmation = uploadedCoverConfirmation,
              confirmation.credentialRevision == wechatCredentialRevision,
              confirmation.settings == configuration.delivery.wechat else {
            throw WeChatDraftActionError.blocked("wechat_confirmation_changed")
        }
        try persistUploadedWeChatCover()
    }

    private func persistUploadedWeChatCover() throws {
        guard let receipt = coverUploadReceipt else { throw WeChatDraftActionError.blocked("wechat_cover_unconfirmed") }
        var candidate = configuration
        candidate.delivery.wechat.thumbMediaID = receipt.mediaID
        try persistConfiguration(candidate)
        lastErrorCode = nil
    }

    public func retryDelivery(
        report: ReportRecordV1,
        channel: DeliveryChannel,
        allowResend: Bool,
        acknowledgeUnknownOutcome: Bool
    ) async {
        await enqueueDelivery(report: report, channel: channel, allowResend: allowResend,
            acknowledgeUnknownOutcome: acknowledgeUnknownOutcome, confirmedPartialEmail: false)
    }

    private func enqueueDelivery(
        report: ReportRecordV1, channel: DeliveryChannel, allowResend: Bool,
        acknowledgeUnknownOutcome: Bool, confirmedPartialEmail: Bool
    ) async {
        guard !isShuttingDown, !requiresReconciliation else { lastErrorCode = "app_stopping"; return }
        admissionCount += 1
        defer { admissionCount -= 1 }
        guard report.admitsDelivery(channel: channel, confirmedPartialEmail: confirmedPartialEmail)
        else { lastErrorCode = "delivery_retry_blocked"; return }
        do {
            _ = try await queue.enqueueDelivery(
                runDirectory: URL(fileURLWithPath: report.runDirectory),
                topicID: report.topicID, reportDate: report.reportDate,
                channel: channel, trigger: .retry, allowResend: allowResend,
                acknowledgeUnknownOutcome: acknowledgeUnknownOutcome,
                confirmedPartialEmail: confirmedPartialEmail
            )
            await executePendingJobs()
        } catch {
            lastErrorCode = "delivery_retry_blocked"
        }
    }

    public func cancelActiveJob() async {
        guard isEngineRunning, !cancellationRequested else { return }
        cancellationRequested = true
        if commandActive { await commandClient?.cancel() }
        else { await coordinator?.cancel() }
    }

    public func shutdown() async {
        isShuttingDown = true
        executionGate.stopAdmission()
        await scheduleCoordinator.stop()
        await cancelActiveJob()
        await drainTask?.value
    }

    public func setSchedulesPaused(_ paused: Bool) throws {
        try requireBehaviorChange()
        if !paused, schedules.contains(where: \.isEnabled) { try validateResearchConfiguration() }
        var candidate = runtime
        candidate.schedulesPaused = paused
        try persistRuntime(candidate)
        Task { await startScheduling() }
    }

    public func setDailySchedule(
        topicID: String, hour: Int, minute: Int, enabled: Bool,
        deliveryChannels: [DeliveryChannel]
    ) throws {
        try requireBehaviorChange()
        guard configuration.topics.contains(where: { $0.id == topicID }) else { throw AppStoreError.invalidTopic }
        if enabled, legacyScheduleTopics.contains(topicID) {
            throw AppStoreError.legacyScheduleConflict(topicID)
        }
        if enabled { try validateResearchConfiguration(topicID: topicID) }
        guard (0...23).contains(hour), (0...59).contains(minute) else {
            throw AppStoreError.invalidScheduleTime
        }
        let normalizedChannels = Array(Set(deliveryChannels)).sorted {
            $0.rawValue < $1.rawValue
        }
        var candidate = schedules
        if let index = candidate.firstIndex(where: { $0.topicID == topicID }) {
            candidate[index].hour = hour; candidate[index].minute = minute
            candidate[index].isEnabled = enabled
            candidate[index].deliveryChannels = normalizedChannels
        } else {
            candidate.append(DailyScheduleV1(
                topicID: topicID, hour: hour, minute: minute,
                isEnabled: enabled, deliveryChannels: normalizedChannels
            ))
        }
        let snapshot = ScheduleSnapshotV1(schedules: candidate)
        try snapshot.validate()
        try persistence.write(snapshot, to: "state/schedules.json")
        schedules = candidate
        Task { await startScheduling() }
    }

    public func saveDailySchedule(
        topicID: String, hour: Int, minute: Int, enabled: Bool,
        deliveryChannels: [DeliveryChannel]
    ) {
        do {
            try setDailySchedule(
                topicID: topicID,
                hour: hour,
                minute: minute,
                enabled: enabled,
                deliveryChannels: deliveryChannels
            )
            lastErrorCode = nil
        } catch AppStoreError.legacyScheduleConflict {
            lastErrorCode = "legacy_schedule_conflict"
        } catch AppStoreError.researchConfiguration(let code) {
            lastErrorCode = code
        } catch {
            lastErrorCode = "schedule_write_failed"
        }
    }

    private func persistConfiguration(_ candidate: AppConfigurationV1, invalidatePreflight: Bool = true) throws {
        try candidate.validate()
        try persistence.write(candidate, to: "config/app-config.json")
        configuration = candidate
        if invalidatePreflight { preflight = nil }
        rearmRecoveredSchedules()
    }

    func persistRuntime(_ value: AppRuntimeStateV1) throws {
        var candidate = value
        candidate.updatedAt = Date()
        try persistence.write(candidate, to: "state/app-state.json")
        runtime = candidate
    }

    private func requireBehaviorChange() throws {
        guard !behaviorChangesBlocked else { throw AppStoreError.busy }
    }

    @discardableResult
    public func performAction(_ action: () throws -> Void) -> Bool {
        do { try action(); lastErrorCode = nil; return true }
        catch AppStoreError.busy { lastErrorCode = "engine_busy" }
        catch AppStoreError.invalidExecutable { lastErrorCode = "codex_path_invalid" }
        catch AppStoreError.invalidTopic { lastErrorCode = "topic_invalid" }
        catch AppStoreError.researchConfiguration(let code) { lastErrorCode = code }
        catch { lastErrorCode = "configuration_write_failed" }
        return false
    }

    func showNotifiedResearchFailure(jobID: UUID) {
        guard let job = jobs.first(where: { $0.id == jobID && $0.kind == .research }),
              [.failed, .interrupted].contains(job.state) else { return }
        lastErrorCode = job.error?.code ?? "engine_failed"
    }

    public func selectTopic(_ id: String) throws {
        guard configuration.topics.contains(where: { $0.id == id }) else { throw AppStoreError.invalidTopic }
        var candidate = runtime
        candidate.selectedTopicID = id
        try persistRuntime(candidate)
        if selectedReport == nil { selectedReportID = nil }
    }

    public func selectReport(_ id: UUID?) {
        guard let id else { selectedReportID = nil; return }
        guard selectedTopicReports.contains(where: { $0.id == id }) else { return }
        selectedReportID = id
        if backgroundReading?.id == id { backgroundReading = nil }
    }

    public func setReaderContextBudget(
        providerID: String, model: String, budget: ReaderContextBudgetV1?
    ) throws {
        try requireBehaviorChange()
        try budget?.validate()
        guard let index = configuration.providers.firstIndex(where: { $0.id == providerID }),
              readerBudgetRoutes.contains(where: {
                  $0.providerID == providerID && $0.model == model
              }) else { throw AppStoreError.researchConfiguration("reader_context_invalid") }
        var candidate = configuration
        var budgets = candidate.providers[index].readerContexts ?? [:]
        budgets[model] = budget
        candidate.providers[index].readerContexts = budgets.isEmpty ? nil : budgets
        try persistConfiguration(candidate)
    }

    public func saveTopic(_ topic: TopicRecordV1, creating: Bool = false) throws {
        try requireBehaviorChange()
        var candidate = configuration
        if creating {
            guard !candidate.topics.contains(where: { $0.id == topic.id }) else { throw AppStoreError.invalidTopic }
            candidate.topics.append(topic)
        } else {
            guard let index = candidate.topics.firstIndex(where: { $0.id == topic.id }) else { throw AppStoreError.invalidTopic }
            candidate.topics[index] = topic
        }
        try candidate.validate()
        let onboarding = requiresOnboarding
        // Persist the marker first so a crash between writes cannot skip the ready page.
        if onboarding { try setOnboardingStep(.topicDescription) }
        try persistConfiguration(candidate)
        if onboarding { try setOnboardingStep(.preflight) }
        Task { await startScheduling() }
    }

    public func setCacheLimit(_ bytes: UInt64?) throws {
        try requireBehaviorChange()
        var candidate = configuration
        candidate.storage.modelCacheLimitBytes = bytes
        try persistConfiguration(candidate)
    }

    public func setCodexExecutable(_ path: String) throws {
        try requireBehaviorChange()
        var directory: ObjCBool = false
        guard path.hasPrefix("/"), FileManager.default.fileExists(atPath: path, isDirectory: &directory),
              !directory.boolValue, FileManager.default.isExecutableFile(atPath: path),
              let index = configuration.providers.firstIndex(where: { $0.id == "codex" }) else {
            throw AppStoreError.invalidExecutable
        }
        var candidate = configuration
        candidate.providers[index].commandPath = path
        try persistConfiguration(candidate)
    }

    private func finishCommand() {
        commandActive = false; isEngineRunning = false; cancellationRequested = false
        requestDrain()
    }

    private func executePendingJobs() async {
        jobs = await queue.jobs()
        requestDrain()
        await drainTask?.value
    }

    private func requestDrain() {
        guard !isShuttingDown, !requiresReconciliation, jobs.contains(where: { $0.state == .pending }) else { return }
        drainRequested = true
        guard !commandActive, drainTask == nil else { return }
        drainTask = Task { await drainQueue() }
    }

    private func drainQueue() async {
        var failed = false
        defer {
            drainTask = nil; isEngineRunning = false; cancellationRequested = false
            if drainRequested && !failed { requestDrain() }
        }
        drainRequested = false
        guard !isShuttingDown else { return }
        guard executionGate.beginDrain() else { return }
        defer { executionGate.endDrain() }
        guard let coordinator else { lastErrorCode = "engine_missing"; return }
        isEngineRunning = true
        while !isShuttingDown {
            let next = await queue.jobs().first(where: { $0.state == .pending })
            let attemptedID = next?.id
            do {
                if let next, next.kind == .research || next.kind == .paper {
                    if next.kind == .research { refreshSecretPresence() }
                    let issue = next.kind == .paper ? paperConfigurationError(topicID: next.topicID)
                        : researchConfigurationErrorCode(for: next.topicID)
                    if let code = issue {
                        try await queue.transition(jobID: next.id, to: .cancelled,
                            error: RedactedEngineErrorV1(code: code, message: "Research configuration needs attention.", retryable: false))
                        lastErrorCode = code
                        jobs = await queue.jobs()
                        continue
                    }
                }
                guard let result = try await coordinator.executeNext(
                    configuration: configuration,
                    onJobsChanged: { [weak self] snapshot in await self?.receiveJobs(snapshot) },
                    onPaperProgress: { [weak self] event in await self?.receivePaperProgress(event) },
                    onObservationFailure: { [weak self] in await self?.recordObservationFailure() }
                ) else {
                    break
                }
                if let knowledge = result.knowledge { topicKnowledge.accept(knowledge) }
            } catch let failure as EngineCommandFailure {
                lastErrorCode = failure.error.code
                jobs = await queue.jobs()
            } catch is EnginePersistenceError {
                failed = true
                requiresReconciliation = true
                lastErrorCode = "state_reconciliation_failed"
                await stopScheduling()
                break
            } catch EngineExecutionGateError.busy {
                failed = true
                lastErrorCode = "engine_busy"
                break
            } catch EngineExecutionGateError.admissionStopped {
                failed = true
                break
            } catch {
                jobs = await queue.jobs()
                guard let attemptedID,
                      let terminal = jobs.first(where: { $0.id == attemptedID }),
                      ![.pending, .running, .cancelling].contains(terminal.state) else {
                    failed = true
                    requiresReconciliation = true
                    lastErrorCode = "state_reconciliation_failed"
                    await stopScheduling()
                    break
                }
                lastErrorCode = terminal.error?.code ?? "engine_failed"
            }
            jobs = await queue.jobs()
            reports = await reportIndex.reports()
            if next?.kind == .paper, !showingPaperLink,
               let report = reports.first(where: { $0.id == attemptedID }) {
                backgroundReading = report
            }
            if let attemptedID { await notifyResearchCompletion(jobID: attemptedID) }
            cancellationRequested = false
        }
        jobs = await queue.jobs()
        reports = await reportIndex.reports()
        await refreshScheduleInputs()
    }


    private func refreshScheduleInputs() async {
        // This call already refreshes scheduling; metadata refresh must not enqueue another one.
        schedulingBlockedByConfiguration = false
        if !runtime.schedulesPaused, schedules.contains(where: \.isEnabled) {
            refreshSecretPresence()
        }
        let blocked = researchConfigurationErrorCode(for: nil)
        let eligibleTopics = configuration.topics.filter { researchConfigurationErrorCode(for: $0.id) == nil }
        if !runtime.schedulesPaused, let schedule = schedules.first(where: { schedule in
            schedule.isEnabled && !eligibleTopics.contains(where: { $0.id == schedule.topicID })
        }) {
            schedulingBlockedByConfiguration = true
            lastErrorCode = researchConfigurationErrorCode(for: schedule.topicID)
        }
        await scheduleSource.update(ScheduleInputs(
            schedules: schedules, topics: eligibleTopics,
            reports: reports, paused: runtime.schedulesPaused || blocked != nil
        ))
    }

    private func rearmRecoveredSchedules() {
        guard schedulingBlockedByConfiguration, !isShuttingDown, !requiresReconciliation,
              !runtime.schedulesPaused, schedules.contains(where: \.isEnabled),
              schedules.contains(where: { schedule in
                  schedule.isEnabled && researchConfigurationErrorCode(for: schedule.topicID) == nil
              }) else { return }
        schedulingBlockedByConfiguration = false
        Task { await startScheduling() }
    }

    private func receiveJobs(_ snapshot: [JobRecordV1]) { jobs = snapshot }

    private func recordObservationFailure() { lastErrorCode = "event_observation_failed" }

    private func recordScheduleFailure() {
        scheduleFaulted = true
        lastErrorCode = "schedule_refresh_failed"
    }

    private func scheduleAdmissionChanged(_ active: Bool) {
        admissionCount += active ? 1 : -1
    }

    private var enabledDeliveryChannels: [DeliveryChannel] {
        var channels: [DeliveryChannel] = []
        if configuration.delivery.wechat.enabled { channels.append(.wechat) }
        if configuration.delivery.email.enabled { channels.append(.email) }
        return channels
    }
}
