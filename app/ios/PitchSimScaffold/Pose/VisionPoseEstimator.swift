import AVFoundation
import CoreGraphics
import Foundation
import Vision

struct PoseJointPoint: Identifiable {
    let id: String
    let x: CGFloat
    let y: CGFloat
    let confidence: CGFloat
}

struct PoseFrame {
    let joints: [String: PoseJointPoint]
    let ballObservation: BallObservation?
    let timestampSec: Double

    static let empty = PoseFrame(joints: [:], ballObservation: nil, timestampSec: 0)
}

struct BallObservation {
    let normalizedX: CGFloat
    let normalizedY: CGFloat
    let confidence: CGFloat
    let source: String
}

final class VisionPoseEstimator: NSObject, ObservableObject {
    @Published private(set) var latestPose: PoseFrame = .empty

    private let processingQueue = DispatchQueue(label: "pitchsim.vision.pose")
    private var isProcessing = false
    private var lastProcessedTimestampSec = 0.0
    private let minFrameIntervalSec = 1.0 / 20.0
    private let ballDetector: BallDetector

    private static let trackedJoints: [(String, VNHumanBodyPoseObservation.JointName)] = [
        ("root", .root),
        ("neck", .neck),
        ("leftShoulder", .leftShoulder),
        ("rightShoulder", .rightShoulder),
        ("leftElbow", .leftElbow),
        ("rightElbow", .rightElbow),
        ("leftWrist", .leftWrist),
        ("rightWrist", .rightWrist),
        ("leftHip", .leftHip),
        ("rightHip", .rightHip),
        ("leftKnee", .leftKnee),
        ("rightKnee", .rightKnee),
        ("leftAnkle", .leftAnkle),
        ("rightAnkle", .rightAnkle),
    ]

    override init() {
        self.ballDetector = CompositeBallDetector(
            detectors: [
                CoreMLBallDetector(modelResourceName: "BaseballDetector"),
                RoiBrightSpotBallDetector(),
            ]
        )
        super.init()
    }
}

extension VisionPoseEstimator: AVCaptureVideoDataOutputSampleBufferDelegate {
    func captureOutput(
        _ output: AVCaptureOutput,
        didOutput sampleBuffer: CMSampleBuffer,
        from connection: AVCaptureConnection
    ) {
        _ = output
        _ = connection

        let timestamp = CMSampleBufferGetPresentationTimeStamp(sampleBuffer).seconds

        processingQueue.async { [weak self] in
            guard let self else { return }
            if self.isProcessing {
                return
            }
            if timestamp - self.lastProcessedTimestampSec < self.minFrameIntervalSec {
                return
            }

            self.isProcessing = true
            self.lastProcessedTimestampSec = timestamp
            defer { self.isProcessing = false }

            let request = VNDetectHumanBodyPoseRequest()
            let handler = VNImageRequestHandler(
                cmSampleBuffer: sampleBuffer,
                orientation: .up,
                options: [:]
            )

            do {
                try handler.perform([request])
                guard let observation = request.results?.first else {
                    self.publish(frame: PoseFrame(joints: [:], ballObservation: nil, timestampSec: timestamp))
                    return
                }
                let joints = Self.extractJoints(from: observation)
                let handedness: Handedness = Self.inferThrowingHandedness(from: joints)
                let ball = self.ballDetector.detect(
                    sampleBuffer: sampleBuffer,
                    joints: joints,
                    handedness: handedness
                )
                self.publish(frame: PoseFrame(joints: joints, ballObservation: ball, timestampSec: timestamp))
            } catch {
                self.publish(frame: PoseFrame(joints: [:], ballObservation: nil, timestampSec: timestamp))
            }
        }
    }
}

private extension VisionPoseEstimator {
    static func extractJoints(from observation: VNHumanBodyPoseObservation) -> [String: PoseJointPoint] {
        var out: [String: PoseJointPoint] = [:]

        for (label, jointName) in trackedJoints {
            guard let point = try? observation.recognizedPoint(jointName) else {
                continue
            }
            guard point.confidence >= 0.15 else {
                continue
            }
            out[label] = PoseJointPoint(
                id: label,
                x: point.location.x,
                y: point.location.y,
                confidence: CGFloat(point.confidence)
            )
        }

        return out
    }

    func publish(frame: PoseFrame) {
        DispatchQueue.main.async {
            self.latestPose = frame
        }
    }

    static func inferThrowingHandedness(from joints: [String: PoseJointPoint]) -> Handedness {
        guard
            let left = joints["leftWrist"],
            let right = joints["rightWrist"]
        else {
            return .right
        }
        return right.confidence >= left.confidence ? .right : .left
    }
}
