import Foundation
import CoreGraphics

struct BallHeuristicState {
    let normalizedX: CGFloat
    let normalizedY: CGFloat
    let confidence: CGFloat
    let frameIndex: Int
    let releaseFrameCandidate: Int?
    let source: String
}

final class BallHeuristicTracker {
    private var frameIndex = 0
    private var previousWrist: (x: CGFloat, y: CGFloat, t: Double)?
    private var releaseFrameCandidate: Int?
    private var releaseOrigin: (x: CGFloat, y: CGFloat, t: Double)?
    private var releaseVelocity: (vx: CGFloat, vy: CGFloat)?

    private let minReleaseSpeed: CGFloat = 0.80
    private let gravity: CGFloat = 0.55

    func reset() {
        frameIndex = 0
        previousWrist = nil
        releaseFrameCandidate = nil
        releaseOrigin = nil
        releaseVelocity = nil
    }

    func update(frame: PoseFrame, throwingHandedness: Handedness) -> BallHeuristicState? {
        frameIndex += 1

        let wristKey = throwingHandedness == .right ? "rightWrist" : "leftWrist"
        guard let wrist = frame.joints[wristKey] else {
            return nil
        }

        if let previous = previousWrist {
            let dt = max(frame.timestampSec - previous.t, 1.0 / 120.0)
            let dx = wrist.x - previous.x
            let dy = wrist.y - previous.y
            let speed = sqrt(dx * dx + dy * dy) / CGFloat(dt)

            if releaseFrameCandidate == nil, frameIndex > 6, speed > minReleaseSpeed {
                releaseFrameCandidate = frameIndex
                releaseOrigin = (x: wrist.x, y: wrist.y, t: frame.timestampSec)
                releaseVelocity = (vx: dx / CGFloat(dt), vy: dy / CGFloat(dt))
            }
        }

        previousWrist = (x: wrist.x, y: wrist.y, t: frame.timestampSec)

        if let observedBall = frame.ballObservation {
            if releaseFrameCandidate == nil {
                let dx = observedBall.normalizedX - wrist.x
                let dy = observedBall.normalizedY - wrist.y
                let distance = sqrt(dx * dx + dy * dy)
                if distance > 0.07 {
                    releaseFrameCandidate = frameIndex
                    releaseOrigin = (x: observedBall.normalizedX, y: observedBall.normalizedY, t: frame.timestampSec)
                    releaseVelocity = (vx: dx * 2.0, vy: dy * 2.0)
                }
            }

            return BallHeuristicState(
                normalizedX: observedBall.normalizedX,
                normalizedY: observedBall.normalizedY,
                confidence: max(0.45, observedBall.confidence),
                frameIndex: frameIndex,
                releaseFrameCandidate: releaseFrameCandidate,
                source: observedBall.source
            )
        }

        let point: (x: CGFloat, y: CGFloat)
        if let releaseOrigin, let releaseVelocity {
            let t = CGFloat(max(frame.timestampSec - releaseOrigin.t, 0.0))
            let x = releaseOrigin.x + releaseVelocity.vx * t
            let y = releaseOrigin.y + releaseVelocity.vy * t + 0.5 * gravity * t * t
            point = (
                x: max(0.0, min(1.0, x)),
                y: max(0.0, min(1.0, y))
            )
        } else {
            point = (x: wrist.x, y: wrist.y)
        }

        return BallHeuristicState(
            normalizedX: point.x,
            normalizedY: point.y,
            confidence: releaseFrameCandidate == nil ? 0.35 : 0.55,
            frameIndex: frameIndex,
            releaseFrameCandidate: releaseFrameCandidate,
            source: "wrist_heuristic"
        )
    }
}
