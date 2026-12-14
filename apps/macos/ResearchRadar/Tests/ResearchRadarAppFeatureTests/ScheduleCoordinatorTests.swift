import Foundation
import Testing
import ResearchRadarCore
@testable import ResearchRadarAppFeature

private actor FakeTimerDriver: OneShotTimerDriving {
    private(set) var fireAt: Date?
    private(set) var replacementCount = 0
    private var action: (@Sendable () async -> Void)?
    func replace(fireAt: Date?, action: @escaping @Sendable () async -> Void) {
        self.fireAt = fireAt
        self.action = fireAt == nil ? nil : action
        replacementCount += 1
    }
    func cancel() { fireAt = nil; action = nil }
    func fire() async { await action?() }
}

private actor DueJobRecorder {
    private(set) var count = 0
    func record() { count += 1 }
}

private enum ScheduleTestError: Error { case unavailable }

private final class ScheduleFailureSwitch: @unchecked Sendable {
    var shouldFail = false
}

@Suite struct ScheduleCoordinatorTests {
    @MainActor @Test(arguments: [false, true])
    func timeEditKeepsTopicChannelsAndAdmissionUsesCurrentAvailability(emailEnabled: Bool) async throws {
        let root = try task3Root()
        defer { task3Trash(root) }
        var config = ReaderBudgetTestConfiguration.declaringBudgets(AppConfigurationDefaults.make(
            workspaceRoot: root.appending(path: "workspace"), codexExecutable: URL(fileURLWithPath: "/usr/bin/true")))
        config.topics = ["memory", "queries"].map {
            TopicRecordV1(id: $0, displayName: $0, researchFocus: $0,
                queries: [$0], paperQueries: [$0], reportLanguage: .english)
        }
        config.delivery.wechat.enabled = true
        config.delivery.email.smtpHost = "smtp.example.test"
        config.delivery.email.fromAddress = "sender@example.test"
        config.delivery.email.toAddress = "reader@example.test"
        let schedules = ScheduleSnapshotV1(schedules: [
            DailyScheduleV1(topicID: "memory", hour: 8, minute: 30, deliveryChannels: [.wechat]),
            DailyScheduleV1(topicID: "queries", hour: 0, minute: 0, deliveryChannels: [.email]),
        ])
        let editor = AppStore(configuration: config, scheduleSnapshot: schedules,
            runtime: .init(schedulesPaused: true, updatedAt: Date()), appSupportRoot: root, secretStore: AdmissionSecrets())
        config.delivery.email.enabled = true
        let email = config.delivery.email
        try editor.configureEmail(enabled: true, host: email.smtpHost, port: email.smtpPort, security: email.security,
            username: email.username, password: "", from: email.fromAddress, to: email.toAddress)
        let fresh = editor.scheduleDraft(for: "new")
        #expect(!fresh.isEnabled && fresh.deliveryChannels.isEmpty)
        let draft = editor.scheduleDraft(for: "memory")
        try editor.setDailySchedule(topicID: draft.topicID, hour: 0, minute: 0, enabled: draft.isEnabled,
                                    deliveryChannels: draft.deliveryChannels)
        await editor.shutdown()

        let saved = try AtomicJSONStore(root: root).read(ScheduleSnapshotV1.self, from: "state/schedules.json")
        #expect(saved.schedules.map(\.deliveryChannels) == [[.wechat], [.email]])
        #expect(saved.schedules[1] == schedules.schedules[1])
        let store = AppStore(configuration: config, scheduleSnapshot: saved, runtime: .init(updatedAt: Date()),
            appSupportRoot: root, secretStore: AdmissionSecrets())
        for enabled in emailEnabled ? [false, true] : [false] {
            try store.configureEmail(enabled: enabled, host: email.smtpHost, port: email.smtpPort,
                security: email.security, username: email.username, password: "", from: email.fromAddress, to: email.toAddress)
        }
        await store.startScheduling()
        #expect(store.jobs.first { $0.topicID == "memory" }?.requestedDeliveryChannels == [.wechat])
        #expect(store.jobs.first { $0.topicID == "queries" }?.requestedDeliveryChannels == (emailEnabled ? [.email] : []))
        #expect(store.schedules == saved.schedules)
        await store.enqueueRunNow(topicID: "queries", reportDate: "2020-01-01")
        let manual = try #require(store.jobs.first { $0.trigger == .runNow })
        #expect(manual.requestedDeliveryChannels == (emailEnabled ? [.wechat, .email] : [.wechat]))
        await store.shutdown()
    }

    @Test func overlappingRefreshCannotLoseWakeupForPersistedWork() async throws {
        let root = try scheduleRoot(); defer { try? trashScheduleRoot(root) }
        let now = Date(timeIntervalSince1970: 1_800_000_000)
        let enqueueStarted = AsyncStream<Void>.makeStream()
        let releaseEnqueue = DispatchSemaphore(value: 0)
        let queue = JobQueue(store: AtomicJSONStore(root: root), jobsRoot: root.appending(path: "jobs"), clock: {
            enqueueStarted.continuation.yield(())
            #expect(releaseEnqueue.wait(timeout: .now() + 5) == .success)
            return now
        })
        let topic = TopicRecordV1(id: "memory", displayName: "Memory", researchFocus: "Memory",
            queries: ["memory"], paperQueries: ["memory"], reportLanguage: .english)
        let inputs = OverlappingScheduleInputs(snapshot: ScheduleInputs(
            schedules: [DailyScheduleV1(topicID: topic.id, hour: 0, minute: 0)],
            topics: [topic], reports: [], paused: false), releaseEnqueue: releaseEnqueue)
        let recorder = DueJobRecorder()
        let coordinator = ScheduleCoordinator(queue: queue, timer: FakeTimerDriver(),
            inputs: { await inputs.read() }, onJobsEnqueued: { await recorder.record() }, now: { now })
        let first = Task { try await coordinator.refresh() }
        var started = enqueueStarted.stream.makeAsyncIterator()
        await started.next()
        let second = Task { try await coordinator.refresh() }
        try await first.value
        try await second.value
        #expect(await queue.jobs().count == 1)
        #expect(await recorder.count == 1)
        await coordinator.stop()
    }

    @Test func validatedRecoveryArmsAnActiveCoordinatorThatNeverStarted() async throws {
        let root = try scheduleRoot(); defer { try? trashScheduleRoot(root) }
        let queue = JobQueue(store: AtomicJSONStore(root: root), jobsRoot: root.appending(path: "jobs"))
        let timer = FakeTimerDriver()
        let topic = TopicRecordV1(id: "memory", displayName: "Memory", researchFocus: "Memory",
            queries: ["memory"], paperQueries: ["memory"], reportLanguage: .english)
        let coordinator = ScheduleCoordinator(queue: queue, timer: timer, inputs: {
            ScheduleInputs(schedules: [DailyScheduleV1(topicID: "memory", hour: 9, minute: 0)],
                topics: [topic], reports: [], paused: false)
        })
        try await coordinator.recover()
        #expect(await timer.fireAt != nil)
        await coordinator.stop()
        try await coordinator.recover()
        #expect(await timer.fireAt == nil)
    }
    @Test func enqueuesOnlyTodaysDueJobAndArmsOneNextTimer() async throws {
        let root = try scheduleRoot(); defer { try? trashScheduleRoot(root) }
        let queue = JobQueue(store: AtomicJSONStore(root: root), jobsRoot: root.appending(path: "jobs"))
        let timer = FakeTimerDriver()
        var configuredCalendar = Calendar(identifier: .gregorian)
        configuredCalendar.timeZone = TimeZone(secondsFromGMT: 0)!
        let calendar = configuredCalendar
        let now = try #require(calendar.date(from: DateComponents(year: 2026, month: 8, day: 30, hour: 10)))
        let topic = TopicRecordV1(
            id: "memory", displayName: "Memory", researchFocus: "Memory",
            queries: ["memory"], paperQueries: ["agent memory"], reportLanguage: .chinese
        )
        let schedule = DailyScheduleV1(
            id: UUID(), topicID: topic.id, hour: 9, minute: 0,
            isEnabled: true, deliveryChannels: [.wechat]
        )
        let coordinator = ScheduleCoordinator(
            queue: queue, timer: timer,
            inputs: { ScheduleInputs(schedules: [schedule], topics: [topic], reports: [], paused: false) },
            now: { now }, calendar: { calendar }
        )

        try await coordinator.refresh()

        #expect(await queue.jobs().count == 1)
        #expect(await timer.replacementCount == 1)
        #expect(await timer.fireAt != nil)
    }

    @Test func pausedSchedulingCreatesNoJobAndNoTimer() async throws {
        let root = try scheduleRoot(); defer { try? trashScheduleRoot(root) }
        let queue = JobQueue(store: AtomicJSONStore(root: root), jobsRoot: root.appending(path: "jobs"))
        let timer = FakeTimerDriver()
        let coordinator = ScheduleCoordinator(
            queue: queue, timer: timer,
            inputs: { ScheduleInputs(schedules: [], topics: [], reports: [], paused: true) }
        )

        try await coordinator.refresh()

        #expect(await queue.jobs().isEmpty)
        #expect(await timer.fireAt == nil)
    }

    @Test func timerRefreshNotifiesTheQueueConsumerWhenAJobBecomesDue() async throws {
        let root = try scheduleRoot(); defer { try? trashScheduleRoot(root) }
        let queue = JobQueue(store: AtomicJSONStore(root: root), jobsRoot: root.appending(path: "jobs"))
        let timer = FakeTimerDriver()
        let recorder = DueJobRecorder()
        var mutableCalendar = Calendar(identifier: .gregorian)
        mutableCalendar.timeZone = TimeZone(secondsFromGMT: 0)!
        let calendar = mutableCalendar
        let before = try #require(calendar.date(
            from: DateComponents(year: 2026, month: 8, day: 30, hour: 8, minute: 59)
        ))
        let after = try #require(calendar.date(
            from: DateComponents(year: 2026, month: 8, day: 30, hour: 9, minute: 0)
        ))
        let clock = MutableClock(before)
        let topic = TopicRecordV1(
            id: "memory", displayName: "Memory", researchFocus: "Memory",
            queries: ["memory"], paperQueries: ["agent memory"], reportLanguage: .chinese
        )
        let schedule = DailyScheduleV1(
            topicID: topic.id, hour: 9, minute: 0, isEnabled: true
        )
        let coordinator = ScheduleCoordinator(
            queue: queue,
            timer: timer,
            inputs: {
                ScheduleInputs(schedules: [schedule], topics: [topic], reports: [], paused: false)
            },
            onJobsEnqueued: { await recorder.record() },
            now: { clock.value },
            calendar: { calendar }
        )

        try await coordinator.refresh()
        clock.value = after
        await timer.fire()

        #expect(await queue.jobs().count == 1)
        #expect(await recorder.count == 1)
    }

    @Test func timerFailureStopsAndReportsImmediately() async throws {
        let root = try scheduleRoot(); defer { try? trashScheduleRoot(root) }
        let queue = JobQueue(store: AtomicJSONStore(root: root), jobsRoot: root.appending(path: "jobs"))
        let timer = FakeTimerDriver()
        let failure = ScheduleFailureSwitch()
        let recorder = DueJobRecorder()
        let now = Date(timeIntervalSince1970: 1_800_000_000)
        let topic = TopicRecordV1(
            id: "memory", displayName: "Memory", researchFocus: "Memory",
            queries: ["memory"], paperQueries: ["agent memory"], reportLanguage: .chinese
        )
        let schedule = DailyScheduleV1(
            topicID: topic.id, hour: 12, minute: 0, isEnabled: true
        )
        let coordinator = ScheduleCoordinator(
            queue: queue,
            timer: timer,
            inputs: {
                if failure.shouldFail { throw ScheduleTestError.unavailable }
                return ScheduleInputs(
                    schedules: [schedule], topics: [topic], reports: [], paused: false
                )
            },
            onFailure: { await recorder.record() },
            now: { now },
            calendar: {
                var calendar = Calendar(identifier: .gregorian)
                calendar.timeZone = TimeZone(secondsFromGMT: 0)!
                return calendar
            }
        )

        try await coordinator.refresh()
        failure.shouldFail = true
        await timer.fire()

        #expect(await timer.replacementCount == 1)
        #expect(await timer.fireAt == nil)
        #expect(await recorder.count == 1)
        failure.shouldFail = false
        try await coordinator.refresh()
        #expect(await timer.fireAt == nil)
        failure.shouldFail = true
        await #expect(throws: ScheduleTestError.self) { try await coordinator.recover() }
        #expect(await timer.fireAt == nil)
        failure.shouldFail = false
        try await coordinator.recover()
        #expect(await timer.fireAt != nil)
        await coordinator.stop()
        try await coordinator.recover()
        #expect(await timer.fireAt == nil)
    }

    @Test func stopDuringInputsAwaitPreventsEnqueueAndRearming() async throws {
        let root = try scheduleRoot(); defer { try? trashScheduleRoot(root) }
        let queue = JobQueue(store: AtomicJSONStore(root: root), jobsRoot: root.appending(path: "jobs"))
        let timer = FakeTimerDriver()
        let suspended = SuspendedScheduleInputs()
        let coordinator = ScheduleCoordinator(queue: queue, timer: timer, inputs: { await suspended.read() })
        let refresh = Task { try await coordinator.refresh() }
        await suspended.waitUntilReading()
        await coordinator.stop()
        await suspended.resume()
        try await refresh.value
        #expect(await queue.jobs().isEmpty)
        #expect(await timer.replacementCount == 0)
        try await coordinator.refresh()
        #expect(await timer.replacementCount == 0)
    }
}

private actor OverlappingScheduleInputs {
    let snapshot: ScheduleInputs
    let releaseEnqueue: DispatchSemaphore
    private var reads = 0
    init(snapshot: ScheduleInputs, releaseEnqueue: DispatchSemaphore) {
        self.snapshot = snapshot; self.releaseEnqueue = releaseEnqueue
    }
    func read() -> ScheduleInputs {
        reads += 1
        if reads == 2 { releaseEnqueue.signal() }
        return snapshot
    }
}

private actor SuspendedScheduleInputs {
    private var continuation: CheckedContinuation<ScheduleInputs, Never>?
    private var reader: CheckedContinuation<Void, Never>?
    func read() async -> ScheduleInputs {
        await withCheckedContinuation { continuation in
            self.continuation = continuation
            reader?.resume(); reader = nil
        }
    }
    func waitUntilReading() async {
        if continuation != nil { return }
        await withCheckedContinuation { reader = $0 }
    }
    func resume() {
        let topic = TopicRecordV1(id: "memory", displayName: "Memory", researchFocus: "Memory", queries: ["memory"], paperQueries: ["memory"], reportLanguage: .english)
        continuation?.resume(returning: ScheduleInputs(schedules: [DailyScheduleV1(topicID: "memory", hour: 0, minute: 0)], topics: [topic], reports: [], paused: false))
        continuation = nil
    }
}

private final class MutableClock: @unchecked Sendable {
    var value: Date
    init(_ value: Date) { self.value = value }
}

private func scheduleRoot() throws -> URL {
    let url = FileManager.default.temporaryDirectory.appending(path: "schedule-coordinator-\(UUID().uuidString)")
    try FileManager.default.createDirectory(at: url, withIntermediateDirectories: false); return url
}
private func trashScheduleRoot(_ url: URL) throws {
    guard FileManager.default.fileExists(atPath: url.path) else { return }
    let process = Process(); process.executableURL = URL(fileURLWithPath: "/usr/bin/trash")
    process.arguments = [url.path]; try process.run(); process.waitUntilExit()
    guard process.terminationStatus == 0 else { throw CocoaError(.fileWriteUnknown) }
}
