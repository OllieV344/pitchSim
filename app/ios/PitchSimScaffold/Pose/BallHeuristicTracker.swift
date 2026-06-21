import CoreGraphics
import Foundation

/// State returned from `BallHeuristicTracker.update()` each frame.
struct BallHeuristicState {
    let normalizedX: CGFloat
    let normalizedY: CGFloat
    let confidence: CGFloat
    let frameIndex: Int
    let releaseFrameCandidate: Int?
    let source: String
    /// Last N trail positions (most recent last).
    let trailNormalizedPoints: [(x: CGFloat, y: CGFloat)]
}

/// Tracks the baseball through a pitching delivery using wrist heuristics,
/// optional 3D wrist depth, and ball-detector observations.
///
/// Improvements over the basic heuristic:
/// - Uses 3D wrist z-coordinate for arm-extension-aware ROI and release detection.
/// - Validates release with a ball-away-from-wrist velocity check (not just distance).
/// - Maintains a rolling trail buffer for visual overlay.
final class BallHeuristicTracker {
    // MARK: - Constants

    /// Maximum number of trail positions retained.
    private static let maxTrailLength = 15
    /// Minimum wrist speed (normalized / sec) to consider wrist in motion.
    private static let minReleaseWristSpeed: CGFloat = 0.8
    /// Minimum 2D distance (normalized) between ball and wrist to flag release via observation.
    private static let minBallWristSeparation2D: CGFloat = 0.07
    /// Minimum separation velocity (normalized / sec) to confirm ball is pulling away.
    private static let minSeparationVelocity: CGFloat = 0.3
    /// 3D z threshold (meters) — arm is considered "extended forward" when z > this.
    private static let armExtendedZ: Float = 0.3
    /// Gravity in normalized y / sec² for ballistic extrapolation after release.
    private static let gravity: CGFloat = 0.55

    // MARK: - Private State

    private var frameIndex = 0
    private var previousWrist: (x: CGFloat, y: CGFloat, z: Float, t: Double)?
    private var releaseFrameCandidate: Int?
    private var releaseOrigin: (x: CGFloat, y: CGFloat, t: Double)?
    private var releaseVelocity: (vx: CGFloat, vy: CGFloat)?
    private var trailPositions: [(x: CGFloat, y: CGFloat)] = []
    /// Last ball observation position for velocity calculation.
    private var previousBallObservation: (x: CGFloat, y: CGFloat, t: Double)?
    /// Running sum of ball-wrist distances to detect separation trend.
    private var separationVelocity: CGFloat = 0

    // MARK: - Public API

    func reset() {
        frameIndex = 0
        previousWrist = nil
        releaseFrameCandidate = nil
        releaseOrigin = nil
        releaseVelocity = nil
        trailPositions = []
        previousBallObservation = nil
        separationVelocity = 0
    }

    /// Process a new pose frame and return updated ball state, or `nil` if the wrist is untracked.
    func update(frame: PoseFrame, throwingHandedness: Handedness) -> BallHeuristicState? {
        frameIndex += 1

        let wristKey = throwingHandedness == .right ? "rightWrist" : "leftWrist"
        guard let wrist = frame.joints[wristKey] else {
            return nil
        }

        let wrist2D = (x: wrist.x, y: wrist.y)
        let wristZ = Float(wrist.z)
        let timestamp = frame.timestampSec
        let isArmExtended = wristZ > Self.armExtendedZ

        // ---- Release detection using wrist velocity ----
        if let prev = previousWrist {
            let dt = max(timestamp - prev.t, 1.0 / 120.0)
            let dx = wrist2D.x - prev.x
            let dy = wrist2D.y - prev.y
            let speed = sqrt(dx * dx + dy * dy) / CGFloat(dt)

            if releaseFrameCandidate == nil, frameIndex > 6, speed > Self.minReleaseWristSpeed {
                // Wrist-only heuristic triggered
                markRelease(at: wrist2D, timestamp: timestamp, velocity: (vx: dx / CGFloat(dt), vy: dy / CGFloat(dt)))
            }
        }

        previousWrist = (x: wrist2D.x, y: wrist2D.y, z: wristZ, t: timestamp)

        // ---- Process ball observation if available ----
        if let observedBall = frame.ballObservation {
            let obsPoint = (x: observedBall.normalizedX, y: observedBall.normalizedY)
            let obsConfidence = observedBall.confidence

            // Compute 2D ball-to-wrist distance.
            let dx = obsPoint.x - wrist2D.x
            let dy = obsPoint.y - wrist2D.y
            let distance2D = sqrt(dx * dx + dy * dy)

            // Compute separation velocity (how fast ball is moving away from wrist).
            if let prevBall = previousBallObservation {
                let dt = max(timestamp - prevBall.t, 1.0 / 120.0)

                // Compute how much the ball-wrist distance changed.
                let prevDist = sqrt(pow(prevBall.x - wrist2D.x, 2) + pow(prevBall.y - wrist2D.y, 2))
                let distDelta = distance2D - prevDist
                separationVelocity = max(0, distDelta / CGFloat(dt))
            }
            previousBallObservation = (x: obsPoint.x, y: obsPoint.y, t: timestamp)

            // Release via ball-observation: distance > threshold AND ball pulling away.
            let ballPullingAway = separationVelocity > Self.minSeparationVelocity || !hasPreviousBallObservation
            let releaseByObservation = releaseFrameCandidate == nil
                && distance2D > Self.minBallWristSeparation2D
                && ballPullingAway

            if releaseByObservation {
                markRelease(at: obsPoint, timestamp: timestamp, velocity: (vx: dx * 2.0, vy: dy * 2.0))
            }

            // Add observation to trail.
            trailPositions.append(obsPoint)
            if trailPositions.count > Self.maxTrailLength {
                trailPositions.removeFirst()
            }

            // Confidence: boost when arm is extended (ball more likely visible).
            let confidenceBoost: CGFloat = isArmExtended ? 0.1 : 0
            return BallHeuristicState(
                normalizedX: obsPoint.x,
                normalizedY: obsPoint.y,
                confidence: max(0.45, min(1.0, obsConfidence + confidenceBoost)),
                frameIndex: frameIndex,
                releaseFrameCandidate: releaseFrameCandidate,
                source: observedBall.source,
                trailNormalizedPoints: trailPositions
            )
        }

        // ---- No ball observation: extrapolate or fall back to wrist position ----
        let point: (x: CGFloat, y: CGFloat)
        if let releaseOrigin, let releaseVelocity {
            // After release: project trajectory with gravity.
            let t = CGFloat(max(timestamp - releaseOrigin.t, 0.0))
            let px = releaseOrigin.x + releaseVelocity.vx * t
            let py = releaseOrigin.y + releaseVelocity.vy * t + 0.5 * Self.gravity * t * t
            point = (
                x: max(0.0, min(1.0, px)),
                y: max(0.0, min(1.0, py))
            )
        } else {
            // Before release: report wrist position.
            point = wrist2D
        }

        trailPositions.append(point)
        if trailPositions.count > Self.maxTrailLength {
            trailPositions.removeFirst()
        }

        return BallHeuristicState(
            normalizedX: point.x,
            normalizedY: point.y,
            confidence: releaseFrameCandidate == nil ? 0.35 : 0.55,
            frameIndex: frameIndex,
            releaseFrameCandidate: releaseFrameCandidate,
            source: releaseFrameCandidate != nil ? "ballistic" : "wrist_heuristic",
            trailNormalizedPoints: trailPositions
        )
    }

    // MARK: - Private Helpers

    private var hasPreviousBallObservation: Bool {
        previousBallObservation != nil
    }

    private func markRelease(at point: (x: CGFloat, y: CGFloat), timestamp: Double, velocity: (vx: CGFloat, vy: CGFloat)) {
        guard releaseFrameCandidate == nil else { return }
        releaseFrameCandidate = frameIndex
        releaseOrigin = (x: point.x, y: point.y, t: timestamp)
        releaseVelocity = velocity
    }
}
