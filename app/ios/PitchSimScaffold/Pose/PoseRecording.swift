import Foundation

struct PoseRecordingJoint: Codable {
    let x: Double
    let y: Double
    let confidence: Double
}

struct PoseRecordingFrame: Codable {
    let timestampSec: Double
    let joints: [String: PoseRecordingJoint]
}

struct PoseRecordingDocument: Codable {
    let recordedAtISO8601: String
    let sourceVideoFilename: String
    let totalFrames: Int
    let frames: [PoseRecordingFrame]
}

enum PoseRecordingWriter {
    static func write(frames: [PoseRecordingFrame], sourceVideoURL: URL) throws -> URL {
        let formatter = ISO8601DateFormatter()
        let doc = PoseRecordingDocument(
            recordedAtISO8601: formatter.string(from: Date()),
            sourceVideoFilename: sourceVideoURL.lastPathComponent,
            totalFrames: frames.count,
            frames: frames
        )

        let outputURL = sourceVideoURL.deletingPathExtension().appendingPathExtension("pose.json")
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let data = try encoder.encode(doc)
        try data.write(to: outputURL, options: [.atomic])
        return outputURL
    }
}
