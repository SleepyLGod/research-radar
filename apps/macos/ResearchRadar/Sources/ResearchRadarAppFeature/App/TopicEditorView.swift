import Foundation
import ResearchRadarCore
import SwiftUI

struct ConceptGroupInput: Identifiable, Equatable {
    let id = UUID()
    var name: String
    var phrases: String
    private let originalPhrases: [String]

    init(name: String = "", phrases: [String] = []) {
        self.name = name
        self.phrases = phrases.joined(separator: "\n")
        originalPhrases = phrases
    }

    var phraseValues: [String] {
        phrases == originalPhrases.joined(separator: "\n") ? originalPhrases : TopicEditorInput.lines(phrases)
    }
}

struct TopicEditorInput: Equatable {
    var topic: TopicRecordV1
    var queries: String
    var paperQueries: String
    var exclusions: String
    var negativePhrases: String
    var conceptGroups: [ConceptGroupInput]

    init(topic: TopicRecordV1) {
        self.topic = topic
        queries = topic.queries.joined(separator: "\n")
        paperQueries = topic.paperQueries.joined(separator: "\n")
        exclusions = topic.exclusionTerms.joined(separator: "\n")
        negativePhrases = topic.negativePhrases.joined(separator: "\n")
        conceptGroups = topic.conceptGroups.keys.sorted().map {
            ConceptGroupInput(name: $0, phrases: topic.conceptGroups[$0] ?? [])
        }
    }

    func candidate() throws -> TopicRecordV1 {
        guard !hasInvalidAdvancedFields else { throw AppStoreError.invalidTopic }
        var result = topic
        result.displayName = result.displayName.trimmingCharacters(in: .whitespacesAndNewlines)
        result.researchFocus = result.researchFocus.trimmingCharacters(in: .whitespacesAndNewlines)
        result.queries = Self.lines(queries)
        result.paperQueries = Self.lines(paperQueries)
        result.exclusionTerms = Self.lines(exclusions)
        result.negativePhrases = negativePhrases == topic.negativePhrases.joined(separator: "\n")
            ? topic.negativePhrases : Self.lines(negativePhrases)
        result.conceptGroups = [:]
        for group in conceptGroups {
            result.conceptGroups[group.name] = group.phraseValues
        }
        guard !result.displayName.isEmpty, !result.researchFocus.isEmpty,
              !result.queries.isEmpty, !result.paperQueries.isEmpty else {
            throw AppStoreError.invalidTopic
        }
        return result
    }

    var hasInvalidAdvancedFields: Bool {
        var names = Set<String>()
        for group in conceptGroups {
            if group.name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                || !names.insert(group.name).inserted || group.phraseValues.isEmpty
                || group.phraseValues.contains(where: { $0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }) {
                return true
            }
        }
        return false
    }

    static func lines(_ value: String) -> [String] {
        value.components(separatedBy: .newlines).map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }.filter { !$0.isEmpty }
    }

    static func reportLanguage(for language: ResolvedAppLanguage) -> ReportLanguageV1 {
        language == .simplifiedChinese ? .chinese : .english
    }
}

struct TopicEditorView: View {
    let store: AppStore
    let localization: LocalizationStore
    let creating: Bool
    let inSheet: Bool
    @Environment(\.dismiss) private var dismiss
    @State private var savedInput: TopicEditorInput
    @State private var scheduleChanged = false
    @State private var confirmDiscard = false
    let onSaved: (String) -> Void
    @State private var input: TopicEditorInput
    @State private var advancedExpanded = false

    @State private var description = ""
    @State private var warnings: [String] = []
    @State private var showFields: Bool
    @State private var attemptedSave = false

    init(store: AppStore, localization: LocalizationStore, topic: TopicRecordV1? = nil,
         language: ReportLanguageV1? = nil, inSheet: Bool = false,
         onSaved: @escaping (String) -> Void = { _ in }) {
        self.store = store; self.localization = localization; self.onSaved = onSaved
        creating = topic == nil
        _showFields = State(initialValue: topic != nil)
        self.inSheet = inSheet
        let initial = TopicEditorInput(topic: topic ?? TopicRecordV1(
            id: UUID().uuidString.lowercased(), displayName: "", researchFocus: "",
            queries: [], paperQueries: [],
            reportLanguage: language ?? TopicEditorInput.reportLanguage(for: localization.resolvedLanguage)
        ))
        _input = State(initialValue: initial)
        _savedInput = State(initialValue: initial)
    }

    var body: some View {
        if inSheet {
            VStack(spacing: 0) {
                HStack {
                    Text(localization.text(creating ? "action.new_topic" : "topic.edit")).font(.radar(15, bold: true))
                    Spacer()
                    Button(localization.text("action.close")) {
                        if input != savedInput || scheduleChanged || !description.isEmpty {
                            confirmDiscard = true
                        } else { dismiss() }
                    }
                    .keyboardShortcut(.cancelAction)
                    .disabled(creating && store.isEngineRunning)
                    if showFields { saveTopicButton.buttonStyle(.borderedProminent) }
                }.padding()
                form
                AppActionErrorView(store: store, localization: localization)
            }
            .interactiveDismissDisabled()
            .confirmationDialog(localization.text("topic.discard"), isPresented: $confirmDiscard, titleVisibility: .visible) {
                Button(localization.text("topic.discard_action"), role: .destructive) { dismiss() }
                Button(localization.text("action.cancel"), role: .cancel) {}
            }
        } else { form }
    }

    private var form: some View {
        Form {
            if creating { draftSection }
            if showFields { fields }
        }
        .formStyle(.grouped)
        .scrollContentBackground(.hidden)
    }

    private var draftSection: some View {
        Section(localization.text("onboarding.topic_detail")) {
            TextField(localization.text("label.research_focus"), text: $description, axis: .vertical)
                .lineLimit(2...6)
            languagePicker
            HStack {
                Button(localization.text(showFields ? "action.regenerate" : "action.generate_topic")) {
                    Task {
                        if let draft = await store.bootstrapTopic(description: description, language: input.topic.reportLanguage) {
                            input = TopicEditorInput(topic: TopicRecordV1(draft: draft))
                            warnings = draft.warnings
                            attemptedSave = false
                            showFields = true
                        }
                    }
                }
                .buttonStyle(.borderedProminent)
                .disabled(description.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                if !showFields {
                    Button(localization.text("topic.manual")) {
                        input.topic.researchFocus = description
                        showFields = true
                    }
                }
                if store.isEngineRunning { ProgressView().controlSize(.small) }
            }
            if !warnings.isEmpty {
                Text(warnings.joined(separator: "\n")).font(.radar(12)).foregroundStyle(.orange)
            }
        }
        .disabled(store.behaviorChangesBlocked)
    }

    private var languagePicker: some View {
        Picker(localization.text("label.report_language"), selection: $input.topic.reportLanguage) {
            Text("中文").tag(ReportLanguageV1.chinese)
            Text("English").tag(ReportLanguageV1.english)
        }
    }

    @ViewBuilder private var fields: some View {
        Section(localization.text("topic.basic")) {
            TextField(localization.text("label.topic_name"), text: $input.topic.displayName)
            missing(input.topic.displayName)
            TextField(localization.text("label.research_focus"), text: $input.topic.researchFocus, axis: .vertical)
            missing(input.topic.researchFocus)
            if !creating { languagePicker }
            Toggle(localization.text("setting.pause_topic"), isOn: $input.topic.isPaused)
        }
        if !creating && !store.requiresOnboarding {
            ScheduleEditorView(store: store, localization: localization, topicID: input.topic.id,
                               changed: $scheduleChanged)
                .disabled(store.behaviorChangesBlocked)
        }
        Section(localization.text("topic.review")) {
            multiline("label.search_queries", text: $input.queries)
            missing(input.queries)
            multiline("label.paper_queries", text: $input.paperQueries)
            missing(input.paperQueries)
        }
        Section {
            DisclosureGroup(localization.text("topic.advanced"), isExpanded: $advancedExpanded) {
                LabeledContent(localization.text("label.topic_id"), value: input.topic.id)
                multiline("label.exclusions", text: $input.exclusions)
                multiline("label.negative_phrases", text: $input.negativePhrases)
                VStack(alignment: .leading) {
                    Text(localization.text("label.concept_groups")).font(.radar(13, bold: true))
                    ForEach($input.conceptGroups) { $group in
                        VStack(alignment: .leading) {
                            HStack {
                                TextField(localization.text("label.group_name"), text: $group.name)
                                Button {
                                    input.conceptGroups.removeAll { $0.id == group.id }
                                } label: { Image(systemName: "minus.circle") }
                                    .help(localization.text("action.remove_group"))
                                    .accessibilityLabel(localization.text("action.remove_group"))
                            }
                            multiline("label.group_phrases", text: $group.phrases)
                        }
                    }
                    Button {
                        input.conceptGroups.append(ConceptGroupInput())
                    } label: { Label(localization.text("action.add_group"), systemImage: "plus") }
                }
            }
        }
        if !inSheet { saveTopicButton }
    }

    private var saveTopicButton: some View {
        Button(localization.text("topic.save")) {
            attemptedSave = true
            if input.hasInvalidAdvancedFields { advancedExpanded = true }
            if store.performAction({ try store.saveTopic(input.candidate(), creating: creating) }) {
                savedInput = input
                onSaved(input.topic.id)
            }
        }
        .disabled(store.behaviorChangesBlocked)
    }

    @ViewBuilder private func missing(_ value: String) -> some View {
        if attemptedSave && value.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            Text(localization.text("topic.required")).font(.radar(12)).foregroundStyle(.red)
        }
    }

    private func multiline(_ key: String, text: Binding<String>) -> some View {
        VStack(alignment: .leading) {
            Text(localization.text(key))
            TextEditor(text: text).frame(minHeight: 64, maxHeight: 100)
                .font(.radar(13)).border(.separator)
                .accessibilityLabel(localization.text(key))
        }
    }
}

private struct ScheduleEditorView: View {
    let store: AppStore
    let localization: LocalizationStore
    @State private var draft: DailyScheduleV1
    @Binding var changed: Bool
    @State private var saved: DailyScheduleV1

    init(store: AppStore, localization: LocalizationStore, topicID: String, changed: Binding<Bool>) {
        self.store = store
        self.localization = localization
        let schedule = store.scheduleDraft(for: topicID)
        _draft = State(initialValue: schedule)
        _saved = State(initialValue: schedule)
        _changed = changed
    }

    private var time: Binding<Date> {
        Binding(get: {
            Calendar.current.date(from: DateComponents(hour: draft.hour, minute: draft.minute)) ?? Date()
        }, set: { value in
            draft.hour = Calendar.current.component(.hour, from: value)
            draft.minute = Calendar.current.component(.minute, from: value)
        })
    }

    var body: some View {
        Section(localization.text("setting.schedule")) {
            Text(localization.text(store.schedulePresentation.localizationKey))
                .font(.radar(12)).foregroundStyle(.secondary)
            if let next = store.schedulePresentation.nextRun {
                Text(next, format: .dateTime.month().day().hour().minute())
            }
            if store.legacyScheduleTopics.contains(draft.topicID) {
                Label(
                    localization.text("warning.legacy_schedule"),
                    systemImage: "exclamationmark.triangle.fill"
                )
                .foregroundStyle(.orange)
            }
            Toggle(localization.text("setting.enable_schedule"), isOn: $draft.isEnabled)
            if draft.isEnabled {
                DatePicker(localization.text("label.daily_time"), selection: time, displayedComponents: .hourAndMinute)
                channel(.wechat, "setting.wechat", available: store.configuration.delivery.wechat.enabled)
                channel(.email, "setting.email", available: store.configuration.delivery.email.enabled)
            }
            if draft.isEnabled || draft != saved {
                Button(localization.text("action.save_schedule")) {
                    store.saveDailySchedule(
                        topicID: draft.topicID, hour: draft.hour, minute: draft.minute,
                        enabled: draft.isEnabled, deliveryChannels: draft.deliveryChannels
                    )
                    if store.lastErrorCode == nil { saved = draft; changed = false }
                }
            }
        }
        .onChange(of: draft) { _, value in changed = value != saved }
    }

    private func channel(_ channel: DeliveryChannel, _ key: String, available: Bool) -> some View {
        let selected = Binding(
            get: { draft.deliveryChannels.contains(channel) },
            set: { value in
                draft.deliveryChannels.removeAll { $0 == channel }
                if value { draft.deliveryChannels.append(channel) }
            }
        )
        return Toggle(isOn: selected) {
            Text(localization.text(key))
            if !available { Text(localization.text("schedule.channel_off")) }
        }
        .disabled(!available && !selected.wrappedValue)
    }
}

enum TopicEdit: Identifiable {
    case create
    case edit(TopicRecordV1)

    var topic: TopicRecordV1? {
        if case .edit(let topic) = self { return topic }
        return nil
    }

    var id: String? { topic?.id }
}
