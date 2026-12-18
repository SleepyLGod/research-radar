import CoreGraphics
import CoreText
import SwiftUI

@MainActor enum ReadingTypography {
    static let regular = bundledFace("SleetMono-Regular")
    static let bold = bundledFace("SleetMono-Bold")

    enum Role { case body, title, quote }

    static func text(_ value: String, size: CGFloat, role: Role = .body) -> Text {
        Text(attributed(value, size: size, role: role))
    }

    static func attributed(_ value: String, size: CGFloat, role: Role = .body) -> AttributedString {
        var result = AttributedString(value)
        result.font = .system(size: size, weight: role == .title ? .semibold : .regular)
        let font: Font = role == .quote ? .system(size: size, design: .serif) : .radar(size, bold: role == .title)
        // Keep a Latin word in one face: Sleet has curly apostrophes but not accented letters.
        for match in value.matches(of: /\p{Latin}+(?:’\p{Latin}+)*|[ -~&&\P{Latin}]+/) {
            if role == .quote || match.output.allSatisfy({ $0.isASCII || $0 == "’" }),
               let range = Range(match.range, in: result) {
                result[range].font = font
            }
        }
        return result
    }

    private static func bundledFace(_ name: String) -> CGFont? {
        guard let url = AppFeatureResources.bundle.url(forResource: name, withExtension: "ttf"),
              let provider = CGDataProvider(url: url as CFURL) else { return nil }
        return CGFont(provider)
    }
}

extension Font {
    /// Core Text falls back to system glyphs outside Sleet's Latin repertoire.
    @MainActor static func radar(_ size: CGFloat = 13, bold: Bool = false) -> Font {
        guard let face = bold ? ReadingTypography.bold : ReadingTypography.regular else {
            return .system(size: size, weight: bold ? .semibold : .regular)
        }
        return Font(CTFontCreateWithGraphicsFont(face, size, nil, nil))
    }
}
