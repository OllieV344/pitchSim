import SwiftUI

struct BallOverlayView: View {
    let normalizedPoint: CGPoint?
    let releaseFrameCandidate: Int?
    let confidence: CGFloat

    var body: some View {
        GeometryReader { geo in
            Canvas { context, size in
                guard let point = normalizedPoint else {
                    return
                }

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
