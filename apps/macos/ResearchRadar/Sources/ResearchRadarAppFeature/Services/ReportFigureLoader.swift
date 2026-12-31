import CryptoKit
import Foundation
import ImageIO
import ResearchRadarCore
import ResearchRadarPDFCore
import UniformTypeIdentifiers

/// Decode only a bounded run-local raster into a display-sized, single-frame image.
enum ReportFigureLoader {
    private struct Origin: Decodable {
        let sourceUrl: String
        let imageSha256: String
        let pdf: String
        let original: PDFPreview
    }

    private static func resource(_ path: String, policy: ReportReaderPolicy) throws -> ReportReaderPolicy.Resource {
        var url = URLComponents()
        url.scheme = ReportReaderPolicy.scheme; url.host = "run"; url.path = "/" + path
        guard let resourceURL = url.url else { throw ReportReaderPolicy.Failure.deniedResource }
        return try policy.resource(at: resourceURL)
    }

    static func thumbnailData(path: String, report: ReportRecordV1, workspace: URL) throws -> Data {
        let policy = try ReportReaderPolicy(report: report, workspaceRoot: workspace)
        let resource = try resource(path, policy: policy)
        guard ["image/png", "image/jpeg", "image/gif", "image/webp"].contains(resource.mimeType),
              let source = CGImageSourceCreateWithData(resource.data as CFData, nil),
              let thumbnail = CGImageSourceCreateThumbnailAtIndex(source, 0, [
                kCGImageSourceCreateThumbnailFromImageAlways: true,
                kCGImageSourceThumbnailMaxPixelSize: 1600,
                kCGImageSourceCreateThumbnailWithTransform: true
              ] as CFDictionary) else { throw ReportReaderPolicy.Failure.deniedResource }
        let data = NSMutableData()
        guard let destination = CGImageDestinationCreateWithData(data, UTType.png.identifier as CFString, 1, nil) else {
            throw ReportReaderPolicy.Failure.unreadableResource
        }
        CGImageDestinationAddImage(destination, thumbnail, nil)
        guard CGImageDestinationFinalize(destination) else { throw ReportReaderPolicy.Failure.unreadableResource }
        return data as Data
    }

    static func original(path: String, source: ReportContents.Source, report: ReportRecordV1,
                         workspace: URL, helper: URL = EngineLocation.bundledPDFHelper()) throws -> Data {
        let policy = try ReportReaderPolicy(report: report, workspaceRoot: workspace)
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        let origin = try decoder.decode(Origin.self, from: policy.figureOriginData(image: path))
        guard source.matches(origin.sourceUrl),
              origin.original.sha256.utf8.count == 64,
              SHA256.hash(data: try resource(path, policy: policy).data).map({ String(format: "%02x", $0) }).joined() == origin.imageSha256
        else { throw ReportReaderPolicy.Failure.deniedResource }

        // Only the opened PDF is shared with the short-lived helper, not a report-supplied path.
        let process = Process()
        let pipe = Pipe()
        process.executableURL = helper
        process.arguments = ["--preview", String(decoding: try JSONEncoder().encode(origin.original), as: UTF8.self)]
        process.environment = [:]
        process.standardInput = try policy.figurePDF(path: origin.pdf, source: source, digest: origin.original.sha256)
        process.standardOutput = pipe
        process.standardError = FileHandle.nullDevice
        try Task.checkCancellation()
        try process.run()
        let png = try pipe.fileHandleForReading.readToEnd()
        process.waitUntilExit()
        guard process.terminationStatus == 0, let png, !png.isEmpty else {
            throw ReportReaderPolicy.Failure.unreadableResource
        }
        return png
    }
}
