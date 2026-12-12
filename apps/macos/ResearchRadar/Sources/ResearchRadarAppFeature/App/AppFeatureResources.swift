import Foundation

enum AppFeatureResources {
    static let bundle: Bundle = {
        #if RESEARCH_RADAR_APP_BUNDLE
        guard let resourceURL = Bundle.main.resourceURL else { return .main }
        let bundleURL = resourceURL.appending(
            path: "ResearchRadar_ResearchRadarAppFeature.bundle", directoryHint: .isDirectory
        )
        return Bundle(url: bundleURL) ?? .main
        #else
        return .module
        #endif
    }()
}
