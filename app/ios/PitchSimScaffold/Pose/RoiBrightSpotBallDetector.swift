import AVFoundation
import CoreGraphics
import Foundation

final class RoiBrightSpotBallDetector: BallDetector {
    private let roiRadius: CGFloat
    private let brightnessThreshold: Float

    init(roiRadius: CGFloat = 0.12, brightnessThreshold: Float = 225) {
        self.roiRadius = roiRadius
        self.brightnessThreshold = brightnessThreshold
    }

    func detect(
        sampleBuffer: CMSampleBuffer,
        joints: [String: PoseJointPoint],
        handedness: Handedness
    ) -> BallObservation? {
        let wristKey = handedness == .right ? "rightWrist" : "leftWrist"
        guard let wrist = joints[wristKey] else {
            return nil
        }
        guard let pixelBuffer = CMSampleBufferGetImageBuffer(sampleBuffer) else {
            return nil
        }

        CVPixelBufferLockBaseAddress(pixelBuffer, .readOnly)
        defer { CVPixelBufferUnlockBaseAddress(pixelBuffer, .readOnly) }

        guard let baseAddress = CVPixelBufferGetBaseAddress(pixelBuffer) else {
            return nil
        }

        let width = CVPixelBufferGetWidth(pixelBuffer)
        let height = CVPixelBufferGetHeight(pixelBuffer)
        let bytesPerRow = CVPixelBufferGetBytesPerRow(pixelBuffer)

        let centerX = max(0.0, min(1.0, wrist.x))
        let centerY = max(0.0, min(1.0, wrist.y))

        let minX = Int(max(0, floor((centerX - roiRadius) * CGFloat(width))))
        let maxX = Int(min(CGFloat(width - 1), ceil((centerX + roiRadius) * CGFloat(width))))
        let minY = Int(max(0, floor((1.0 - (centerY + roiRadius)) * CGFloat(height))))
        let maxY = Int(min(CGFloat(height - 1), ceil((1.0 - (centerY - roiRadius)) * CGFloat(height))))

        guard minX < maxX, minY < maxY else {
            return nil
        }

        let step = 4
        var bestBrightness: Float = 0
        var bestPoint: (x: Int, y: Int)?

        for y in stride(from: minY, through: maxY, by: step) {
            for x in stride(from: minX, through: maxX, by: step) {
                let pixelOffset = y * bytesPerRow + x * 4
                let pixel = baseAddress.advanced(by: pixelOffset).assumingMemoryBound(to: UInt8.self)

                let b = Float(pixel[0])
                let g = Float(pixel[1])
                let r = Float(pixel[2])
                let brightness = (0.114 * b) + (0.587 * g) + (0.299 * r)

                if brightness > brightnessThreshold, brightness > bestBrightness {
                    bestBrightness = brightness
                    bestPoint = (x, y)
                }
            }
        }

        guard let bestPoint else {
            return nil
        }

        let normalizedX = CGFloat(bestPoint.x) / CGFloat(width)
        let normalizedY = 1.0 - (CGFloat(bestPoint.y) / CGFloat(height))
        let normalizedBrightness = max(0.0, min(1.0, (bestBrightness - brightnessThreshold) / (255 - brightnessThreshold)))

        return BallObservation(
            normalizedX: normalizedX,
            normalizedY: normalizedY,
            confidence: max(CGFloat(0.2), CGFloat(normalizedBrightness)),
            source: "vision_roi"
        )
    }
}
