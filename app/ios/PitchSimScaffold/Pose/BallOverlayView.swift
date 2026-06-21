import SwiftUI

struct BallOverlayView: View {
    let normalizedPoint: CGPoint?
    let releaseFrameCandidate: Int?
    let confidence: CGFloat
    /// Trail of previous ball positions in normalized coordinates (0…1), most recent last.
    /// Oldest points are rendered more transparently.
    let trailNormalizedPoints: [(x: CGFloat, y: CGFloat)]

    init(
        normalizedPoint: CGPoint?,
        releaseFrameCandidate: Int?,
        confidence: CGFloat,
        trailNormalizedPoints: [(x: CGFloat, y: CGFloat)] = []
    ) {
        self.normalizedPoint = normalizedPoint
        self.releaseFrameCandidate = releaseFrameCandidate
        self.confidence = confidence
        self.trailNormalizedPoints = trailNormalizedPoints
    }

    var body: some View {
        GeometryReader { geo in
            Canvas { context, size in
                // ---- Ball trail (fading trajectory) ----
                if trailNormalizedPoints.count >= 2 {
                    let screenPoints = trailNormalizedPoints.map { pt in
                        CGPoint(
                            x: pt.x * size.width,
                            y: (1.0 - pt.y) * size.height
                        )
                    }

                    // Draw connecting lines for the trail.
                    for i in 1 ..< screenPoints.count {
                        let fraction = CGFloat(i) / CGFloat(screenPoints.count - 1)
                        let alpha = 0.1 + fraction * 0.35 // oldest = faintest
                        var path = Path()
                        path.move(to: screenPoints[i - 1])
                        path.addLine(to: screenPoints[i])
                        context.stroke(
                            path,
                            with: .color(.orange.opacity(alpha)),
                            lineWidth: 1.5
                        )
                    }

                    // Draw trail dots (fading).
                    for (i, pt) in screenPoints.enumerated() {
                        let fraction = CGFloat(i) / CGFloat(screenPoints.count - 1)
                        let alpha = 0.15 + fraction * 0.5
                        let radius: CGFloat = 2.0 + fraction * 2.0
                        let dotRect = CGRect(
                            x: pt.x - radius,
                            y: pt.y - radius,
                            width: radius * 2,
                            height: radius * 2
                        )
                        context.fill(Path(ellipseIn: dotRect), with: .color(.orange.opacity(alpha)))
                    }
                }

                // ---- Current ball position ----
                guard let point = normalizedPoint else { return }

                let center = CGPoint(
                    x: point.x * size.width,
                    y: (1.0 - point.y) * size.height
                )

                let radius: CGFloat = 6.0
                let rect = CGRect(
                    x: center.x - radius,
                    y: center.y - radius,
                    width: radius * 2,
                    height: radius * 2
                )

                context.fill(Path(ellipseIn: rect), with: .color(.orange.opacity(0.9)))

                if releaseFrameCandidate != nil {
                    let ringRect = rect.insetBy(dx: -3, dy: -3)
                    context.stroke(Path(ellipseIn: ringRect), with: .color(.red.opacity(0.9)), lineWidth: 2)
                }

                let confidenceText = Text(String(format: "ball conf %.2f", confidence))
                    .font(.system(size: 10))
                    .foregroundColor(.white)
                context.draw(confidenceText, at: CGPoint(x: center.x, y: max(12, center.y - 14)))
            }
        }
    }
}
