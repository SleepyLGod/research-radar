import Foundation
import Testing
@testable import ResearchRadarAppFeature

@Suite struct AppDataLocationTests {
    @Test func developmentProbeCanUseAnExplicitTemporaryRoot() throws {
        let root = FileManager.default.temporaryDirectory.appending(path: "radar-root-probe")
        let environment = ["RESEARCH_RADAR_DEV_ROOT": root.path]
        #expect(try AppDataLocation.root(development: true, environment: environment).path == root.path)
        #expect(throws: CocoaError.self) {
            _ = try AppDataLocation.root(development: true, environment: ["RESEARCH_RADAR_DEV_ROOT": "relative"])
        }
    }

    @Test func upgradesKeepTheOriginalWorkspaceUnlessExplicitlyDeveloping() throws {
        let original = try AppDataLocation.root(development: true, environment: [:])
        #expect(original.lastPathComponent == "ResearchRadar-Dev")
        let override = ["RESEARCH_RADAR_DEV_ROOT": "/tmp/isolated"]
        #expect(try AppDataLocation.root(development: false, environment: override) == original)
        #expect(try AppDataLocation.root(environment: override) == original)
    }
}
