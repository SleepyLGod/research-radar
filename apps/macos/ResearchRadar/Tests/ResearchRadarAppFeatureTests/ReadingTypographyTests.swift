import CoreGraphics
import Foundation
import SwiftUI
import Testing
@testable import ResearchRadarAppFeature

@MainActor struct ReadingTypographyTests {
    @Test func bundledFacesLoadWithTheirLicense() throws {
        for face in ["SleetMono-Regular", "SleetMono-Bold"] {
            let url = try #require(AppFeatureResources.bundle.url(forResource: face, withExtension: "ttf"))
            let provider = try #require(CGDataProvider(url: url as CFURL))
            let font = try #require(CGFont(provider))
            #expect(font.postScriptName as String? == face)
        }
        #expect(AppFeatureResources.bundle.url(forResource: "SleetMono-LICENSE", withExtension: "txt") != nil)
    }

    @Test func mixedTextKeepsWholeWordsAndChineseQuotes() {
        let text = ReadingTypography.attributed("“Schölkopf”和naïve的model’s", size: 15)
        #expect(text.runs.map { String(text[$0.range].characters) } == ["“Schölkopf”和naïve的", "model’s"])
        #expect(text.runs.last?.font == .radar(15))
    }

    @Test func latinAndNumericRunsUseTheBundledFontAndContentIsUnchanged() throws {
        let original = "实验 Top-k 42.5%（α = 3）"
        let text = ReadingTypography.attributed(original, size: 15)
        #expect(String(text.characters) == original)
        try #require(text.runs.map { String(text[$0.range].characters) } == ["实验", " Top-k 42.5%", "（α", " = 3", "）"])
        let fonts = text.runs.map(\.font)
        let system = Font.system(size: 15, weight: .regular)
        #expect(fonts == [system, fonts[1], system, fonts[1], system])
        #expect(fonts[1] == .radar(15) && fonts[1] != system)
        let title = ReadingTypography.attributed("MemGuide", size: 15, role: .title)
        #expect(title.runs.first?.font != fonts[1])
        #expect(title.runs.first?.font == .radar(15, bold: true))
        #expect(title.runs.first?.font != .system(size: 15, weight: .semibold))
    }

    @Test func sourceQuoteKeepsOriginalTextAndChineseFallback() {
        let original = "原文：Schölkopf’s model\nTop-k 42.5%"
        let quote = ReadingTypography.attributed(original, size: 14, role: .quote)
        #expect(String(quote.characters) == original)
        let body = ReadingTypography.attributed(original, size: 14)
        let serif = Font.system(size: 14, design: .serif)
        #expect(quote.runs.map(\.font) == [body.runs.first?.font, serif, body.runs.first?.font, serif])
    }
}
