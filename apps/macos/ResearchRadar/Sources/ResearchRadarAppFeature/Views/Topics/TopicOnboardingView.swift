import AppKit
import ResearchRadarCore
import SwiftUI

struct TopicOnboardingView: View {
    @Bindable var store: AppStore
    @Bindable var localization: LocalizationStore
    @State private var chosenLanguage: ReportLanguageV1?

    private var reportLanguage: ReportLanguageV1 {
        store.selectedTopic?.reportLanguage ?? chosenLanguage ?? TopicEditorInput.reportLanguage(for: localization.resolvedLanguage)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                Label(localization.text("onboarding.title"), systemImage: "dot.radiowaves.left.and.right")
                    .font(.radar(18, bold: true))
                Spacer()
                Text("\(stepNumber) / 3 · \(localization.text(stepTitle))")
                    .foregroundStyle(.secondary).accessibilityIdentifier("onboarding-step")
            }.padding(20)
            switch store.onboardingPage {
            case .storage, .providers:
                Form {
                    Section {
                        AppLanguagePicker(store: store, localization: localization)
                        if store.selectedTopic == nil {
                            Picker(localization.text("label.report_language"), selection: Binding(
                                get: { reportLanguage },
                                set: { chosenLanguage = $0 }
                            )) {
                                Text("中文").tag(ReportLanguageV1.chinese)
                                Text("English").tag(ReportLanguageV1.english)
                            }
                        }
                    }
                    ProviderSettingsView(store: store, localization: localization,
                        onboardingLanguage: reportLanguage)
                }.formStyle(.grouped)
            case .topicDescription, .topicReview:
                TopicEditorView(store: store, localization: localization, topic: store.selectedTopic,
                                language: reportLanguage)
            default:
                readyToStart
            }
        }
        .frame(maxWidth: 680)
        .frame(maxWidth: .infinity)
        .safeAreaInset(edge: .bottom) { navigation.padding(16).background(.bar) }
    }

    private var stepNumber: Int {
        switch store.onboardingPage {
        case .storage, .providers: 1
        case .topicDescription, .topicReview: 2
        default: 3
        }
    }

    private var stepTitle: String {
        switch store.onboardingPage {
        case .storage, .providers: "onboarding.providers"
        case .topicDescription, .topicReview: "onboarding.topic"
        default: "onboarding.ready"
        }
    }

    private var navigation: some View {
        HStack {
            if stepNumber > 1 {
                Button(localization.text("action.back"), systemImage: "chevron.left") {
                    store.performAction { try store.setOnboardingStep(stepNumber == 3 ? .topicDescription : .providers) }
                }
            }
            Spacer()
            if stepNumber == 1 {
                Button(localization.text("action.continue")) {
                    store.performAction { try store.setOnboardingStep(.topicDescription) }
                }.buttonStyle(.borderedProminent)
            } else if stepNumber == 3 {
                Button(localization.text("action.finish_setup")) {
                    store.performAction { try store.completeOnboarding() }
                }
                Button(localization.text("action.start_first_research"), systemImage: "play.fill") {
                    Task { await store.startOnboardingResearch() }
                }
                .buttonStyle(.borderedProminent)
                .disabled(store.researchConfigurationErrorCode != nil || store.selectedTopic?.isPaused != false)
            }
        }.disabled(store.behaviorChangesBlocked)
    }

    private var readyToStart: some View {
        Form {
            if let topic = store.selectedTopic {
                Section(localization.text("onboarding.topic")) {
                    LabeledContent(localization.text("label.topic_name"), value: topic.displayName)
                    LabeledContent(localization.text("label.research_focus"), value: topic.researchFocus)
                    LabeledContent(localization.text("label.report_language"), value: topic.reportLanguage == .chinese ? "中文" : "English")
                    LabeledContent(localization.text("onboarding.deep_read_count"), value: String(topic.deepReadLimit))
                }
            }
            Section(localization.text("onboarding.providers")) {
                ForEach(store.reportRoutes(language: reportLanguage), id: \.task) { route in
                    let title = store.modelOptions?.first { $0.model == route.model && $0.providerID == route.providerID }?.title
                    let effort = store.configuration.effectiveEffort(for: route)
                    LabeledContent(localization.text("model.\(route.task)"),
                        value: [title ?? route.model, effort.map { localization.text("effort.\($0)") }]
                            .compactMap { $0 }.joined(separator: " · "))
                }
                LabeledContent(localization.text("check.name.web_search"),
                    value: store.configuration.discovery.webSearchProvider ?? localization.text("status.not_configured"))
            }
            Text(localization.text("onboarding.optional_delivery")).foregroundStyle(.secondary)
            if let code = store.researchConfigurationErrorCode {
                Label(UserFacingErrorCatalog(localization: localization).message(for: code), systemImage: "exclamationmark.triangle")
                    .foregroundStyle(.orange)
            }
        }.formStyle(.grouped)
    }
}
