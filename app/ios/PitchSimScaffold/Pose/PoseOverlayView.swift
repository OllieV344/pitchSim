import SwiftUI

struct PoseOverlayView: View {
    let frame: PoseFrame
    var minConfidence: CGFloat = 0.2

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
    ]

    var body: some View {
        GeometryReader { geo in
            Canvas { context, size in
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
                    path.move(to: point(a, in: size))
                    path.addLine(to: point(b, in: size))
                    context.stroke(path, with: .color(.green.opacity(0.8)), lineWidth: 2)
                }

                for joint in frame.joints.values where joint.confidence >= minConfidence {
                    let center = point(joint, in: size)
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
        }
    }

    private func point(_ joint: PoseJointPoint, in size: CGSize) -> CGPoint {
        CGPoint(
            x: joint.x * size.width,
            y: (1.0 - joint.y) * size.height
        )
    }
}
