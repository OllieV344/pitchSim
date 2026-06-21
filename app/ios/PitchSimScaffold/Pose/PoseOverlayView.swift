import SwiftUI

struct PoseOverlayView: View {
    let frame: PoseFrame
    var minConfidence: CGFloat = 0.2

    /// Pixels per meter for 3D pose projection.
    private static let pixelsPerMeter: CGFloat = 150
    /// Base line width for skeleton segments.
    private static let baseLineWidth: CGFloat = 3
    /// Depth offset to avoid division by zero; larger values compress depth effect.
    private static let depthOffset: CGFloat = 2.0

    private static let segments: [(String, String)] = [
        ("leftShoulder", "rightShoulder"),
        ("leftShoulder", "leftElbow"),
        ("leftElbow", "leftWrist"),
        ("rightShoulder", "rightElbow"),
        ("rightElbow", "rightWrist"),
        ("leftShoulder", "leftHip"),
        ("rightShoulder", "rightHip"),
        ("leftHip", "rightHip"),
        ("leftHip", "leftKnee"),
        ("leftKnee", "leftAnkle"),
        ("rightHip", "rightKnee"),
        ("rightKnee", "rightAnkle"),
        ("neck", "head"),
        ("neck", "spineMid"),
        ("spineMid", "root"),
        ("leftWrist", "leftHand"),
        ("rightWrist", "rightHand"),
        ("leftAnkle", "leftFoot"),
        ("rightAnkle", "rightFoot"),
    ]

    var body: some View {
        GeometryReader { geo in
            Canvas { context, size in
                if frame.is3D {
                    draw3DSkeleton(context: context, size: size)
                } else {
                    draw2DSkeleton(context: context, size: size)
                }
            }
        }
    }

    // MARK: - 2D rendering (legacy fallback)

    private func draw2DSkeleton(context: GraphicsContext, size: CGSize) {
        for (aName, bName) in Self.segments {
            guard
                let a = frame.joints[aName],
                let b = frame.joints[bName],
                a.confidence >= minConfidence,
                b.confidence >= minConfidence
            else {
                continue
            }

            var path = Path()
            path.move(to: point2D(a, in: size))
            path.addLine(to: point2D(b, in: size))
            context.stroke(path, with: .color(.green.opacity(0.8)), lineWidth: 2)
        }

        for joint in frame.joints.values where joint.confidence >= minConfidence {
            let center = point2D(joint, in: size)
            let radius: CGFloat = 3.5
            let rect = CGRect(
                x: center.x - radius,
                y: center.y - radius,
                width: radius * 2,
                height: radius * 2
            )
            context.fill(Path(ellipseIn: rect), with: .color(.yellow))
        }
    }

    private func point2D(_ joint: PoseJointPoint, in size: CGSize) -> CGPoint {
        CGPoint(
            x: joint.x * size.width,
            y: (1.0 - joint.y) * size.height
        )
    }

    // MARK: - 3D rendering

    private func draw3DSkeleton(context: GraphicsContext, size: CGSize) {
        let centerX = size.width / 2
        let centerY = size.height / 2

        // Draw segments sorted by average depth (farthest first) for painter's algorithm
        let sortedSegments = Self.segments.compactMap { (aName, bName) -> SegmentDraw? in
            guard
                let a = frame.joints[aName],
                let b = frame.joints[bName],
                a.confidence >= minConfidence,
                b.confidence >= minConfidence
            else {
                return nil
            }
            let avgZ = (a.z + b.z) / 2.0
            return SegmentDraw(a: a, b: b, avgZ: avgZ)
        }
        .sorted { $0.avgZ > $1.avgZ } // farthest first

        for seg in sortedSegments {
            let from = project3D(seg.a, centerX: centerX, centerY: centerY)
            let to = project3D(seg.b, centerX: centerX, centerY: centerY)

            // Depth-based line width: closer (smaller z) = thicker
            let depthFactor = Self.depthOffset / (seg.avgZ + Self.depthOffset)
            let lineWidth = max(1.0, Self.baseLineWidth * depthFactor)

            var path = Path()
            path.move(to: from)
            path.addLine(to: to)
            context.stroke(path, with: .color(.green.opacity(0.8)), lineWidth: lineWidth)
        }

        // Joint dots, sorted by z (closest on top)
        let sortedJoints = frame.joints.values
            .filter { $0.confidence >= minConfidence }
            .sorted { $0.z < $1.z } // closest first

        for joint in sortedJoints {
            let center = project3D(joint, centerX: centerX, centerY: centerY)
            let depthFactor = Self.depthOffset / (joint.z + Self.depthOffset)
            let radius = max(2.0, 4.0 * depthFactor)
            let rect = CGRect(
                x: center.x - radius,
                y: center.y - radius,
                width: radius * 2,
                height: radius * 2
            )
            context.fill(Path(ellipseIn: rect), with: .color(.yellow))
        }
    }

    /// Project a 3D joint (meters, relative to hip root) to 2D screen coordinates.
    private func project3D(_ joint: PoseJointPoint, centerX: CGFloat, centerY: CGFloat) -> CGPoint {
        // Simple orthographic-like projection with depth-based scale
        let depthFactor = Self.depthOffset / (joint.z + Self.depthOffset)
        let scale = Self.pixelsPerMeter * depthFactor
        return CGPoint(
            x: centerX + joint.x * scale,
            y: centerY - joint.y * scale // flip Y so up is positive
        )
    }

    // MARK: - 2D rendering (used when is3D is false or as point projection)

    /// Draw a single joint dot at the projected position.
    /// Used externally by BallOverlayView for coordinate alignment.
    static func projectedPoint(for joint: PoseJointPoint, in size: CGSize, is3D: Bool) -> CGPoint {
        if is3D {
            let centerX = size.width / 2
            let centerY = size.height / 2
            let depthFactor = depthOffset / (joint.z + depthOffset)
            let scale = pixelsPerMeter * depthFactor
            return CGPoint(
                x: centerX + joint.x * scale,
                y: centerY - joint.y * scale
            )
        } else {
            return CGPoint(
                x: joint.x * size.width,
                y: (1.0 - joint.y) * size.height
            )
        }
    }
}

/// Helper for depth-sorted segment rendering.
private struct SegmentDraw {
    let a: PoseJointPoint
    let b: PoseJointPoint
    let avgZ: CGFloat
}
