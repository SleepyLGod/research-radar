import AppKit
import ResearchRadarCore
import SwiftUI

enum SettingsPane: String, CaseIterable {
    case general = "setting.general"
    case models = "setting.models"
    case delivery = "delivery.section"
    case maintenance = "setting.maintenance"
}

struct WorkspaceSettingsView: View {
    let store: AppStore
    let localization: LocalizationStore
    @Binding var pane: SettingsPane
    @Environment(\.colorScheme) private var scheme
    @State private var showClearCacheConfirmation = false

    var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeading(title: localization.text("nav.settings")) {}
            Divider()
            ViewThatFits(in: .horizontal) {
                panePicker.pickerStyle(.segmented).tint(scheme.radarFill).fixedSize()
                panePicker.pickerStyle(.menu).fixedSize()
            }
            .controlSize(.small)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 24).padding(.vertical, 12)
            Divider()
            ScrollView {
                VStack(alignment: .leading, spacing: 22) {
                    ForEach(sections: settings) { section in
                        VStack(alignment: .leading, spacing: 12) {
                            if !section.header.isEmpty {
                                section.header.font(.radar(16, bold: true))
                                Divider()
                            }
                            section.content
                        }
                    }
                }
                .frame(maxWidth: 620, alignment: .leading)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, 24)
                .padding(.vertical, 18)
            }
            .labeledContentStyle(SettingsRowStyle())
            .toggleStyle(.switch)
            .textFieldStyle(SettingsFieldStyle())
            .buttonStyle(RadarButtonStyle())
            .id(pane)
        }
        .confirmationDialog(localization.text("confirm.clear_cache"), isPresented: $showClearCacheConfirmation) {
            Button(localization.text("action.clear_cache"), role: .destructive) { store.clearModelCache() }
            Button(localization.text("action.cancel"), role: .cancel) {}
        } message: { Text(localization.text("confirm.clear_cache_detail")) }
    }

    @ViewBuilder private var settings: some View {
        switch pane {
        case .general:
            general
        case .models:
            ProviderSettingsView(store: store, localization: localization)
        case .delivery:
            DeliveryConfigurationView(store: store, localization: localization)
                .disabled(store.behaviorChangesBlocked)
        case .maintenance:
            WorkspaceDiagnosticsView(store: store, localization: localization)
            storage
        }
    }

    private var panePicker: some View {
        Picker(localization.text("nav.settings"), selection: $pane) {
            ForEach(SettingsPane.allCases, id: \.self) { item in
                Text(localization.text(item.rawValue)).font(.radar(12)).tag(item)
            }
        }.labelsHidden()
    }

    @ViewBuilder private var general: some View {
        Section(localization.text("setting.general")) {
            AppAppearancePicker(store: store, localization: localization)
                .pickerStyle(.menu)
            AppLanguagePicker(store: store, localization: localization)
            Toggle(localization.text("notification.enable"), isOn: Binding(
                get: { store.reportNotificationsEnabled },
                set: { value in Task { await store.setReportNotificationsEnabled(value) } }
            ))
            .disabled(store.notifications.isChangingPreference || store.isShuttingDown)
            .accessibilityIdentifier("notifications.enable")
            DisclosureGroup(localization.text("notification.about")) {
                Text(localization.text("notification.detail")).font(.radar(12)).foregroundStyle(.secondary)
            }
            if let issue = store.notifications.issue {
                Text(localization.text("notification.issue.\(issue.rawValue)"))
                    .font(.radar(12)).foregroundStyle(.secondary)
            }
        }
        Section(localization.text("setting.automation")) {
            Toggle(localization.text("setting.pause_schedules"), isOn: Binding(
                get: { store.runtime.schedulesPaused },
                set: { value in store.performAction { try store.setSchedulesPaused(value) } }
            ))
            .disabled(store.behaviorChangesBlocked)
            Text(localization.text("schedule.requires_app")).font(.radar(12)).foregroundStyle(.secondary)
            DisclosureGroup(localization.text("schedule.about")) {
                Text(localization.text("schedule.runtime_contract")).font(.radar(12)).foregroundStyle(.secondary)
            }
            if store.scheduleFaulted || store.requiresReconciliation {
                Button(localization.text("action.recover_schedule"), systemImage: "arrow.clockwise") {
                    Task { await store.recoverScheduling() }
                }.disabled(store.isEngineRunning || store.isShuttingDown)
            }
            Toggle(localization.text("setting.start_at_login"), isOn: Binding(
                get: { store.configuration.startAtLogin },
                set: { value in Task { await store.setStartAtLogin(value) } }
            ))
            .disabled(store.behaviorChangesBlocked)
        }
    }

    @ViewBuilder private var storage: some View {
        Section(localization.text("setting.legacy_history")) {
            Text(localization.text("setting.legacy_history_detail"))
                .font(.radar(12))
                .foregroundStyle(.secondary)
            Button(localization.text("action.import_history")) {
                let panel = NSOpenPanel()
                panel.canChooseDirectories = true
                panel.canChooseFiles = false
                panel.allowsMultipleSelection = false
                if panel.runModal() == .OK, let directory = panel.url {
                    store.importLegacySourceHistory(from: directory)
                }
            }
            .disabled(store.behaviorChangesBlocked)
        }
        Section(localization.text("setting.storage")) {
            CacheLimitView(store: store, localization: localization)
            if let usage = store.storageUsage {
                LabeledContent(
                    localization.text("label.model_cache"),
                    value: ByteCountFormatter.string(fromByteCount: Int64(usage.modelCacheBytes), countStyle: .file)
                )
                LabeledContent(
                    localization.text("label.reports"),
                    value: ByteCountFormatter.string(fromByteCount: Int64(usage.reportsBytes), countStyle: .file)
                )
                LabeledContent(
                    localization.text("label.diagnostics"),
                    value: ByteCountFormatter.string(fromByteCount: Int64(usage.jobDiagnosticsBytes), countStyle: .file)
                )
                LabeledContent(localization.text("label.total_storage"), value: ByteCountFormatter.string(fromByteCount: Int64(usage.totalBytes), countStyle: .file))
            }
            HStack {
                Button(localization.text("action.refresh_storage")) { store.refreshStorageUsage() }
                Button(localization.text("action.clear_cache"), role: .destructive) {
                    showClearCacheConfirmation = true
                }
                .disabled(store.behaviorChangesBlocked)
            }
        }
        .onAppear {
            // Opening diagnostics must not replace the error that brought the user here.
            if store.lastErrorCode == nil { store.refreshStorageUsage() }
        }
    }
}

private struct SettingsFieldStyle: TextFieldStyle {
    func _body(configuration: TextField<Self._Label>) -> some View {
        configuration.textFieldStyle(.roundedBorder)
            .overlay { RoundedRectangle(cornerRadius: 5).strokeBorder(.quaternary).allowsHitTesting(false) }
    }
}

struct SettingsRowStyle: LabeledContentStyle {
    static let labelWidth: CGFloat = 168
    static let controlInset = labelWidth + 16

    func makeBody(configuration: Configuration) -> some View {
        HStack(spacing: 16) {
            configuration.label.frame(width: Self.labelWidth, alignment: .leading)
            configuration.content.frame(maxWidth: 400, alignment: .leading)
        }
    }
}

private struct DeliveryConfigurationView: View {
    let store: AppStore
    let localization: LocalizationStore
    @State private var editingWeChat = false
    @State private var editingEmail = false
    @State private var wechatEnabled: Bool
    @State private var author: String
    @State private var thumbMediaID: String
    @State private var appID = ""
    @State private var appSecret = ""
    @State private var emailEnabled: Bool
    @State private var smtpHost: String
    @State private var smtpPort: Int
    @State private var emailUsername: String
    @State private var emailPassword = ""
    @State private var fromAddress: String
    @State private var toAddress: String

    init(store: AppStore, localization: LocalizationStore) {
        self.store = store; self.localization = localization
        let wechat = store.configuration.delivery.wechat
        let email = store.configuration.delivery.email
        _wechatEnabled = State(initialValue: wechat.enabled); _author = State(initialValue: wechat.author)
        _thumbMediaID = State(initialValue: wechat.thumbMediaID)
        _emailEnabled = State(initialValue: email.enabled); _smtpHost = State(initialValue: email.smtpHost)
        _smtpPort = State(initialValue: email.smtpPort); _emailUsername = State(initialValue: email.username)
        _fromAddress = State(initialValue: email.fromAddress); _toAddress = State(initialValue: email.toAddress)
    }

    var body: some View {
        Text(localization.text("setting.delivery_scope")).font(.radar(12)).foregroundStyle(.secondary)
        Section(localization.text("setting.wechat")) {
            Toggle(localization.text("setting.enable_wechat"), isOn: $wechatEnabled)
            if editingWeChat || wechatEnabled || store.configuration.delivery.wechat.enabled {
                LabeledContent(localization.text("label.author")) {
                    TextField("", text: $author)
                }
                WeChatCoverView(store: store, localization: localization)
                DisclosureGroup(localization.text("cover.manual_id")) {
                    LabeledContent(localization.text("label.cover_media")) {
                        TextField("", text: $thumbMediaID)
                    }
                }
                LabeledContent(localization.text("label.wechat_app_id")) {
                    SecureField("", text: $appID)
                }
                LabeledContent(localization.text("label.wechat_app_secret")) {
                    SecureField("", text: $appSecret)
                }
                Button(localization.text("action.save_wechat")) {
                    if store.performAction({ try store.configureWeChat(
                        enabled: wechatEnabled, author: author, thumbMediaID: thumbMediaID,
                        appID: appID, appSecret: appSecret
                    ) }) { appID = ""; appSecret = ""; editingWeChat = false }
                }
                .padding(.leading, SettingsRowStyle.controlInset)
            } else {
                Button(localization.text("action.configure_channel")) { editingWeChat = true }
            }
        }
        .onChange(of: store.configuration.delivery.wechat.thumbMediaID) { _, value in thumbMediaID = value }
        Section(localization.text("setting.email")) {
            Toggle(localization.text("setting.enable_email"), isOn: $emailEnabled)
            if editingEmail || emailEnabled || store.configuration.delivery.email.enabled {
                LabeledContent(localization.text("label.smtp_host")) {
                    TextField("", text: $smtpHost)
                }
                LabeledContent(localization.text("label.smtp_port")) {
                    TextField("", value: $smtpPort, format: .number)
                }
                LabeledContent(localization.text("label.username")) {
                    TextField("", text: $emailUsername)
                }
                LabeledContent(localization.text("label.app_password")) {
                    SecureField("", text: $emailPassword)
                }
                LabeledContent(localization.text("label.from")) {
                    TextField("", text: $fromAddress)
                }
                LabeledContent(localization.text("label.to")) {
                    TextField("", text: $toAddress)
                }
                Button(localization.text("action.save_email")) {
                    if store.performAction({ try store.configureEmail(
                        enabled: emailEnabled, host: smtpHost, port: smtpPort, security: store.configuration.delivery.email.security,
                        username: emailUsername, password: emailPassword,
                        from: fromAddress, to: toAddress
                    ) }) { emailPassword = ""; editingEmail = false }
                }
                .padding(.leading, SettingsRowStyle.controlInset)
            } else {
                Button(localization.text("action.configure_channel")) { editingEmail = true }
            }
        }
    }
}
