import Foundation

struct PoseRecordingJoint: Codable {
    let x: Double
    let y: Double
    let z: Double
    let confidence: Double

    init(x: Double, y: Double, z: Double = 0, confidence: Double) {
        self.x = x
        self.y = y
        self.z = z
        self.confidence = confidence
    }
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
    let is3D: Bool
}

enum PoseRecordingWriter {
    static func write(frames: [PoseRecordingFrame], sourceVideoURL: URL, is3D: Bool = false) throws -> URL {
        let formatter = ISO8601DateFormatter()
        let doc = PoseRecordingDocument(
            recordedAtISO8601: formatter.string(from: Date()),
            sourceVideoFilename: sourceVideoURL.lastPathComponent,
            totalFrames: frames.count,
            frames: frames,
            is3D: is3D
        )

        let outputURL = sourceVideoURL.deletingPathExtension().appendingPathExtension("pose.json")
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let data = try encoder.encode(doc)
        try data.write(to: outputURL, options: [.atomic])
        return outputURL
    }
}
