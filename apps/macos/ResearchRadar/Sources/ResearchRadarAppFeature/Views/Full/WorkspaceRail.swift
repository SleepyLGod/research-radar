import SwiftUI

struct WorkspaceRail: View {
    let store: AppStore
    let localization: LocalizationStore
    let selection: WorkspaceSection
    let navigate: (WorkspaceSection) -> Void

    static let width: CGFloat = 68

    var body: some View {
        VStack(spacing: 6) {
            PaperLinkButton(store: store, localization: localization, iconOnly: true)
                .buttonStyle(RailButtonStyle(title: localization.text("paper.link")))
            separator
            ForEach([WorkspaceSection.overview, .papers, .settings]) { section in
                if section == .settings { separator }
                let title = localization.text("nav.\(section.rawValue)")
                Button { navigate(section) } label: {
                    Label(title, systemImage: section.symbol).labelStyle(.iconOnly)
                }
                .buttonStyle(RailButtonStyle(title: title, selected: section == selection))
                .accessibilityIdentifier("nav.\(section.rawValue)")
                .accessibilityAddTraits(section == selection ? .isSelected : [])
            }
        }
        .padding(.vertical, 8)
        .frame(width: 52)
        .glassEffect(.regular, in: Capsule())
        .frame(width: Self.width)
        .padding(.top, 18)
    }

    private var separator: some View {
        Divider().frame(width: 26).padding(.vertical, 4)
    }
}

private struct RailButtonStyle: ButtonStyle {
    let title: String
    var selected = false

    func makeBody(configuration: Configuration) -> some View {
        Face(label: configuration.label, title: title, selected: selected, pressed: configuration.isPressed)
    }

    private struct Face: View {
        let label: ButtonStyleConfiguration.Label
        let title: String
        let selected: Bool
        let pressed: Bool
        @State private var hovered = false
        @State private var showTitle = false

        var body: some View {
            label
                .font(.system(size: 18, weight: .medium))
                .frame(width: 40, height: 40)
                .foregroundStyle(selected ? AnyShapeStyle(.tint) : AnyShapeStyle(Color.primary.opacity(0.75)))
                .background {
                    if selected {
                        Circle().fill(.tint).opacity(pressed ? 0.27 : hovered ? 0.21 : 0.15)
                    } else {
                        Circle().fill(.primary).opacity(pressed ? 0.14 : hovered ? 0.08 : 0)
                    }
                }
                .contentShape(Circle())
                .contentShape(.focusEffect, Circle())
                .onHover { hovered = $0 }
                .task(id: hovered) {
                    showTitle = false
                    guard hovered else { return }
                    try? await Task.sleep(for: .milliseconds(150))
                    if !Task.isCancelled { showTitle = true }
                }
                .overlay(alignment: .leading) {
                    if hovered && showTitle && !pressed {
                        Text(title).font(.radar(12)).fixedSize()
                            .padding(.horizontal, 10).padding(.vertical, 6)
                            .background(.thickMaterial, in: RoundedRectangle(cornerRadius: 7))
                            .shadow(color: .black.opacity(0.12), radius: 4, y: 1)
                            .offset(x: 57).allowsHitTesting(false)
                    }
                }
        }
    }
}

struct WorkspaceHeading<Actions: View>: View {
    let title: String
    @ViewBuilder let actions: () -> Actions

    var body: some View {
        HStack(spacing: 16) {
            Text(title).font(.radar(27, bold: true)).fixedSize()
                .accessibilityAddTraits(.isHeader)
            Spacer(minLength: 0)
            actions()
        }
        .padding(.horizontal, 24)
        .padding(.vertical, 11)
    }
}
