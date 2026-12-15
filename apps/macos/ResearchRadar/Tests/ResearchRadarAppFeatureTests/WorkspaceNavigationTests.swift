import AppKit
import ResearchRadarCore
import SwiftUI
import Testing
@testable import ResearchRadarAppFeature

@MainActor @Suite struct WorkspaceNavigationTests {
    @Test func returningFromHomeDoesNotChangeSubsequentReportListNavigation() {
        var navigation = WorkspaceNavigation()
        let id = UUID()
        navigation.openReport(id, from: .overview, previewIndex: 1)
        navigation.leaveReport()
        #expect(navigation.section == .overview)
        #expect(!navigation.isReading)
        navigation.openReport(id)
        navigation.leaveReport()
        #expect(navigation.section == .reports)
        #expect(navigation.previewIndex == nil)
        #expect(!navigation.isReading)
    }

    @Test func changingTopicLeavesTheOldReportButKeepsTheSection() {
        var navigation = WorkspaceNavigation()
        navigation.openReport(UUID())
        navigation.clearReading()
        #expect(!navigation.isReading)
        #expect(navigation.reportID == nil)
        #expect(navigation.section == .reports)
        navigation.section = .papers
        navigation.clearReading()
        #expect(navigation.section == .papers)
    }

    @Test func navigationBackKeepsReportSelection() {
        var navigation = WorkspaceNavigation()
        let id = UUID()
        navigation.openReport(id, previewIndex: 1)
        #expect(navigation.previewIndex == 1)
        #expect(navigation.section == .reports)
        #expect(navigation.reportID == id)
        navigation.showReportList()
        #expect(!navigation.isReading)
        #expect(navigation.reportID == id)
        navigation.openReport(id)
        #expect(navigation.previewIndex == nil)
        #expect(navigation.isReading)
    }

    @Test func changingSectionCannotLeaveReaderVisible() {
        var navigation = WorkspaceNavigation()
        navigation.openReport(UUID())
        navigation.section = .settings
        #expect(!navigation.isReading)
        #expect(navigation.reportID != nil)
    }
}
