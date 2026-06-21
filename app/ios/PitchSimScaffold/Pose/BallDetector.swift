import AVFoundation
import CoreGraphics
import Foundation

protocol BallDetector {
    func detect(
        sampleBuffer: CMSampleBuffer,
        joints: [String: PoseJointPoint],
        handedness: Handedness
    ) -> BallObservation?
}

final class CompositeBallDetector: BallDetector {
    private let detectors: [BallDetector]

    init(detectors: [BallDetector]) {
        self.detectors = detectors
    }

    func detect(
        sampleBuffer: CMSampleBuffer,
        joints: [String: PoseJointPoint],
        handedness: Handedness
    ) -> BallObservation? {
        for detector in detectors {
            if let observation = detector.detect(sampleBuffer: sampleBuffer, joints: joints, handedness: handedness) {
                return observation
            }
        }
        return nil
    }
}
