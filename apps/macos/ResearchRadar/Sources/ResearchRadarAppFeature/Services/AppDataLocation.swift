import Foundation

/// All published builds share the original workspace. Only development can redirect it.
public enum AppDataLocation {
    public static func root(
        bundle: Bundle = .main,
        environment: [String: String] = ProcessInfo.processInfo.environment
    ) throws -> URL {
        let development = bundle.object(forInfoDictionaryKey: "ResearchRadarDevelopmentBuild") as? Bool
        return try root(development: development == true, environment: environment)
    }

    static func root(development: Bool, environment: [String: String]) throws -> URL {
        if development, let path = environment["RESEARCH_RADAR_DEV_ROOT"] {
            guard path.hasPrefix("/"), path != "/" else {
                throw CocoaError(.fileReadInvalidFileName)
            }
            return URL(fileURLWithPath: path, isDirectory: true).standardizedFileURL
        }
        let base = try FileManager.default.url(
            for: .applicationSupportDirectory, in: .userDomainMask,
            appropriateFor: nil, create: false
        )
        return base.appending(path: "ResearchRadar-Dev", directoryHint: .isDirectory)
    }
}
