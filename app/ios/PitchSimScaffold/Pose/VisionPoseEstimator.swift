import AVFoundation
import CoreGraphics
import Foundation
import Vision

struct PoseJointPoint: Identifiable {
    let id: String
    let x: CGFloat
    let y: CGFloat
    let z: CGFloat
    let confidence: CGFloat

    init(id: String, x: CGFloat, y: CGFloat, z: CGFloat = 0, confidence: CGFloat) {
        self.id = id
        self.x = x
        self.y = y
        self.z = z
        self.confidence = confidence
    }
}

struct PoseFrame {
    let joints: [String: PoseJointPoint]
    let ballObservation: BallObservation?
    let timestampSec: Double
    let is3D: Bool

    static let empty = PoseFrame(joints: [:], ballObservation: nil, timestampSec: 0, is3D: false)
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

    /// Joint labels mapped to 2D JointName keys (14 joints).
    private static let trackedJoints2D: [(String, VNHumanBodyPoseObservation.JointName)] = [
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

    /// 3D joint raw strings as documented by Apple's VNHumanBodyPose3DObservation.
    /// These match VNHumanBodyPoseObservation.JointName raw values plus additional joints.
    /// Use snake_case strings as the RawRepresentable raw values for JointName.
    @available(iOS 17.0, *)
    private static let trackedJoints3DKeys: [(String, String)] = [
        ("root", "root"),
        ("neck", "neck"),
        ("head", "head"),
        ("spineMid", "spine_mid"),
        ("leftShoulder", "left_shoulder"),
        ("rightShoulder", "right_shoulder"),
        ("leftElbow", "left_elbow"),
        ("rightElbow", "right_elbow"),
        ("leftWrist", "left_wrist"),
        ("rightWrist", "right_wrist"),
        ("leftHand", "left_hand"),
        ("rightHand", "right_hand"),
        ("leftHip", "left_hip"),
        ("rightHip", "right_hip"),
        ("leftKnee", "left_knee"),
        ("rightKnee", "right_knee"),
        ("leftAnkle", "left_ankle"),
        ("rightAnkle", "right_ankle"),
        ("leftFoot", "left_foot"),
        ("rightFoot", "right_foot"),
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

// MARK: - 2D Pose Estimation (universal fallback)

extension VisionPoseEstimator {
    private func processFrame2D(
        sampleBuffer: CMSampleBuffer,
        timestamp: Double
    ) {
        let request = VNDetectHumanBodyPoseRequest()
        let handler = VNImageRequestHandler(
            cmSampleBuffer: sampleBuffer,
            orientation: .up,
            options: [:]
        )

        do {
            try handler.perform([request])
            guard let observation = request.results?.first else {
                publish(frame: PoseFrame(joints: [:], ballObservation: nil, timestampSec: timestamp, is3D: false))
                return
            }
            let joints = Self.extractJoints2D(from: observation)
            let handedness: Handedness = Self.inferThrowingHandedness(from: joints)
            let ball = ballDetector.detect(
                sampleBuffer: sampleBuffer,
                joints: joints,
                handedness: handedness
            )
            publish(frame: PoseFrame(joints: joints, ballObservation: ball, timestampSec: timestamp, is3D: false))
        } catch {
            publish(frame: PoseFrame(joints: [:], ballObservation: nil, timestampSec: timestamp, is3D: false))
        }
    }

    private static func extractJoints2D(from observation: VNHumanBodyPoseObservation) -> [String: PoseJointPoint] {
        var out: [String: PoseJointPoint] = [:]

        for (label, jointName) in trackedJoints2D {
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
                z: 0,
                confidence: CGFloat(point.confidence)
            )
        }

        return out
    }
}

// MARK: - 3D Pose Estimation (iOS 17+, uses cameraRelativePosition)

extension VisionPoseEstimator {
    @available(iOS 17.0, *)
    private func processFrame3D(
        sampleBuffer: CMSampleBuffer,
        timestamp: Double
    ) {
        let request = VNDetectHumanBodyPose3DRequest()
        let handler = VNImageRequestHandler(
            cmSampleBuffer: sampleBuffer,
            orientation: .up,
            options: [:]
        )

        do {
            try handler.perform([request])
            guard let observation = request.results?.first else {
                publish(frame: PoseFrame(joints: [:], ballObservation: nil, timestampSec: timestamp, is3D: false))
                return
            }
            let joints = Self.extractJoints3D(from: observation)
            let handedness: Handedness = Self.inferThrowingHandedness(from: joints)
            let ball = ballDetector.detect(
                sampleBuffer: sampleBuffer,
                joints: joints,
                handedness: handedness
            )
            let is3D = !joints.isEmpty
            publish(frame: PoseFrame(joints: joints, ballObservation: ball, timestampSec: timestamp, is3D: is3D))
        } catch {
            publish(frame: PoseFrame(joints: [:], ballObservation: nil, timestampSec: timestamp, is3D: false))
        }
    }

    /// Extract 3D joint positions from a VNHumanBodyPose3DObservation.
    ///
    /// Uses `cameraRelativePosition(_:)` which returns a `simd_float4x4`.
    /// The translation (x, y, z in meters, relative to hip root) is extracted
    /// from columns.3 of the matrix.
    @available(iOS 17.0, *)
    private static func extractJoints3D(from observation: VNHumanBodyPose3DObservation) -> [String: PoseJointPoint] {
        var out: [String: PoseJointPoint] = [:]

        for (label, rawKey) in trackedJoints3DKeys {
            // VNHumanBodyPose3DObservation.JointName wraps VNRecognizedPointKey (NS_STRING_ENUM).
            // Chain: String → VNRecognizedPointKey → JointName.
            let pointKey = VNRecognizedPointKey(rawValue: rawKey)
            let jointName = VNHumanBodyPose3DObservation.JointName(rawValue: pointKey)

            let position: simd_float4x4
            do {
                position = try observation.cameraRelativePosition(jointName)
            } catch {
                // Joint not available in this frame
                continue
            }

            // The translation is in the last column: columns.3 = (x, y, z, w)
            let col = position.columns.3
            out[label] = PoseJointPoint(
                id: label,
                x: CGFloat(col.x),
                y: CGFloat(col.y),
                z: CGFloat(col.z),
                confidence: 1.0  // VNHumanBodyPose3DObservation doesn't provide per-joint confidence
            )
        }

        return out
    }
}

// MARK: - AVCaptureVideoDataOutputSampleBufferDelegate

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

            if #available(iOS 17.0, *) {
                self.processFrame3D(sampleBuffer: sampleBuffer, timestamp: timestamp)
            } else {
                self.processFrame2D(sampleBuffer: sampleBuffer, timestamp: timestamp)
            }
        }
    }
}

// MARK: - Private helpers

private extension VisionPoseEstimator {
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
