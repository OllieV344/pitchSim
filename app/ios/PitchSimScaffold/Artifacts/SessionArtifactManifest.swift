import CoreGraphics
import Foundation

struct SessionArtifactManifest: Codable {
    let generatedAtISO8601: String
    let sourceVideoFilename: String
    let poseRecordingFilename: String?
    let recordedPoseFrameCount: Int
    let releaseFrameCandidate: Int?
    let ballTrackingConfidence: Double
    let ballTrackingSource: String

    enum CodingKeys: String, CodingKey {
        case generatedAtISO8601 = "generated_at"
        case sourceVideoFilename = "source_video_filename"
        case poseRecordingFilename = "pose_recording_filename"
        case recordedPoseFrameCount = "recorded_pose_frame_count"
        case releaseFrameCandidate = "release_frame_candidate"
        case ballTrackingConfidence = "ball_tracking_confidence"
        case ballTrackingSource = "ball_tracking_source"
    }
}

enum SessionArtifactManifestWriter {
    static func write(
        sourceVideoURL: URL,
        poseRecordingURL: URL?,
        recordedPoseFrameCount: Int,
        releaseFrameCandidate: Int?,
        ballTrackingConfidence: CGFloat,
        ballTrackingSource: String
    ) throws -> (manifest: SessionArtifactManifest, manifestURL: URL) {
        let formatter = ISO8601DateFormatter()
        let manifest = SessionArtifactManifest(
            generatedAtISO8601: formatter.string(from: Date()),
            sourceVideoFilename: sourceVideoURL.lastPathComponent,
            poseRecordingFilename: poseRecordingURL?.lastPathComponent,
            recordedPoseFrameCount: recordedPoseFrameCount,
            releaseFrameCandidate: releaseFrameCandidate,
            ballTrackingConfidence: Double(ballTrackingConfidence),
            ballTrackingSource: ballTrackingSource
        )

        let manifestURL = sourceVideoURL.deletingPathExtension().appendingPathExtension("manifest.json")
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let data = try encoder.encode(manifest)
        try data.write(to: manifestURL, options: [.atomic])
        return (manifest, manifestURL)
    }
}
