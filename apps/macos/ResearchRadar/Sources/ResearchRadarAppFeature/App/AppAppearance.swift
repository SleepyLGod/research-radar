import AppKit
import ResearchRadarCore
import SwiftUI

extension AppAppearancePreference {
    var colorScheme: ColorScheme? {
        switch self {
        case .system: nil
        case .light: .light
        case .dark: .dark
        }
    }

    var appKitAppearance: NSAppearance? {
        switch self {
        case .system: nil
        case .light: NSAppearance(named: .aqua)
        case .dark: NSAppearance(named: .darkAqua)
        }
    }
}

struct AppAppearancePicker: View {
    let store: AppStore
    let localization: LocalizationStore

    var body: some View {
        Picker(localization.text("appearance.label"), selection: Binding(
            get: { store.configuration.uiAppearance },
            set: { value in store.performAction { try store.setUIAppearance(value) } }
        )) {
            ForEach(AppAppearancePreference.allCases, id: \.self) { appearance in
                Text(localization.text("appearance.\(appearance.rawValue)")).font(.radar(12)).tag(appearance)
            }
        }
    }
}

extension ColorScheme {
    var radarTint: Color {
        self == .dark ? Color(red: 0.44, green: 0.79, blue: 0.71)
                      : Color(red: 0.14, green: 0.39, blue: 0.36)
    }

    // Filled controls need more contrast against their white labels.
    var radarFill: Color {
        self == .dark ? Color(red: 0.16, green: 0.43, blue: 0.39) : radarTint
    }
}

struct RadarHighlight: ViewModifier {
    var selected = false
    var hover: Color?
    @Environment(\.colorScheme) private var scheme
    @Environment(\.isEnabled) private var enabled
    @State private var hovered = false

    func body(content: Content) -> some View {
        content
            .overlay {
                RoundedRectangle(cornerRadius: 6)
                    .fill(selected ? scheme.radarTint.opacity(0.16)
                          : (hover ?? scheme.radarTint).opacity(enabled && hovered ? 0.08 : 0))
                    .allowsHitTesting(false)
            }
            .onHover { hovered = $0 }
    }
}

struct RadarButtonStyle: ButtonStyle {
    @Environment(\.colorScheme) private var scheme
    @Environment(\.isEnabled) private var enabled
    var prominent = false

    func makeBody(configuration: Configuration) -> some View {
        let color: Color = configuration.role == .destructive ? .red : prominent ? .white : .primary
        configuration.label
            .font(.radar(13, bold: prominent))
            .foregroundStyle(color)
            .padding(.horizontal, 11)
            .frame(minHeight: 26)
            .background(prominent ? scheme.radarFill : Color.primary.opacity(scheme == .dark ? 0.08 : 0.06),
                        in: RoundedRectangle(cornerRadius: 6))
            .overlay {
                if scheme == .dark {
                    RoundedRectangle(cornerRadius: 6).strokeBorder(.white.opacity(0.08), lineWidth: 0.5)
                }
            }
            .modifier(RadarHighlight(hover: prominent ? .white : .primary))
            .contentShape(Rectangle())
            .opacity(!enabled ? 0.45 : configuration.isPressed ? 0.7 : 1)
    }
}
