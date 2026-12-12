import CoreGraphics
import CoreText
import SwiftUI

@MainActor enum ReadingTypography {
    private static let regular = bundledFace("SleetMono-Regular")
    private static let bold = bundledFace("SleetMono-Bold")

    static func text(_ value: String, size: CGFloat, title: Bool = false) -> Text {
        Text(attributed(value, size: size, title: title))
    }

    static func attributed(_ value: String, size: CGFloat, title: Bool = false) -> AttributedString {
        var result = AttributedString(value)
        result.font = .system(size: size, weight: title ? .semibold : .regular)
        guard let face = title ? bold : regular else { return result }
        let font = Font(CTFontCreateWithGraphicsFont(face, size, nil, nil))
        // Sleet covers Basic Latin; leave CJK, Greek and other glyphs to the system.
        for match in value.matches(of: /[ -~]+/) {
            if let range = Range(match.range, in: result) {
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
