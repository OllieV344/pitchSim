import AVFoundation
import CoreML
import Foundation
import Vision

final class CoreMLBallDetector: BallDetector {
    private let model: VNCoreMLModel?
    private let minimumConfidence: VNConfidence
    private let preferredLabel: String

    init(
        modelResourceName: String = "BaseballDetector",
        minimumConfidence: VNConfidence = 0.2,
        preferredLabel: String = "ball"
    ) {
        self.minimumConfidence = minimumConfidence
        self.preferredLabel = preferredLabel
        self.model = Self.loadModel(resourceName: modelResourceName)
    }

    func detect(
        sampleBuffer: CMSampleBuffer,
        joints: [String: PoseJointPoint],
        handedness: Handedness
    ) -> BallObservation? {
        _ = joints
        _ = handedness

        guard let model else {
            return nil
        }

        let request = VNCoreMLRequest(model: model)
        request.imageCropAndScaleOption = .scaleFill

        let handler = VNImageRequestHandler(cmSampleBuffer: sampleBuffer, orientation: .right, options: [:])
        do {
            try handler.perform([request])
        } catch {
            return nil
        }

        guard let observations = request.results as? [VNRecognizedObjectObservation], !observations.isEmpty else {
            return nil
        }

        var best: (obs: VNRecognizedObjectObservation, conf: VNConfidence)?
        for obs in observations {
            let top = obs.labels.first
            let conf = top?.confidence ?? 0
            if conf < minimumConfidence {
                continue
            }

            if let label = top?.identifier.lowercased(), !preferredLabel.isEmpty {
                if label.contains(preferredLabel.lowercased()) {
                    if best == nil || conf > best!.conf {
                        best = (obs, conf)
                    }
                    continue
                }
            }

            if best == nil || conf > best!.conf {
                best = (obs, conf)
            }
        }

        guard let best else {
            return nil
        }

        let box = best.obs.boundingBox
        let x = box.midX
        let y = box.midY
        return BallObservation(
            normalizedX: x,
            normalizedY: y,
            confidence: CGFloat(best.conf),
            source: "coreml_detector"
        )
    }
}

private extension CoreMLBallDetector {
    static func loadModel(resourceName: String) -> VNCoreMLModel? {
        guard let modelURL = Bundle.main.url(forResource: resourceName, withExtension: "mlmodelc") else {
            return nil
        }
        guard let mlModel = try? MLModel(contentsOf: modelURL) else {
            return nil
        }
        return try? VNCoreMLModel(for: mlModel)
    }
}
