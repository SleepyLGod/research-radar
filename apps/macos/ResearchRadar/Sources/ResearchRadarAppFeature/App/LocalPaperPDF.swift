import CryptoKit
import Foundation

/// Only the content address crosses the engine boundary. Keep the selection in memory until confirmed.
struct LocalPaperPDF: Sendable {
    let name: String
    let digest: String
    private let bytes: Data
    var reference: String { "urn:sha256:" + digest }

    init(_ url: URL) throws {
        guard url.isFileURL else { throw CocoaError(.fileReadUnsupportedScheme) }
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        let limit = 64 * 1024 * 1024
        let file = try FileHandle(forReadingFrom: url)
        defer { try? file.close() }
        guard let data = try file.read(upToCount: limit + 1), data.count <= limit,
              data.starts(with: "%PDF-".utf8) else { throw CocoaError(.fileReadCorruptFile) }
        name = url.lastPathComponent
        bytes = data
        digest = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }

    func save(in workspace: String) throws {
        let folder = URL(fileURLWithPath: workspace).appending(path: "imports")
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true,
                                                attributes: [.posixPermissions: 0o700])
        guard try folder.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else {
            throw CocoaError(.fileWriteNoPermission)
        }
        try bytes.write(to: folder.appending(path: digest + ".pdf"), options: .atomic)
    }
}
