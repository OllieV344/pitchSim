import RealityKit
import SwiftUI

/// A `UIViewRepresentable` wrapper around `ARView` for rendering RealityKit content
/// in SwiftUI on iOS 17+ (the SwiftUI `RealityView` wrapper requires iOS 18+).
///
/// Uses `.nonAR` camera mode — the skeleton is rendered from a fixed perspective
/// camera positioned 2m in front of the origin.
struct RealityKitView: UIViewRepresentable {
    let rootEntity: Entity

    func makeUIView(context: Context) -> ARView {
        let arView = ARView(
            frame: .zero,
            cameraMode: .nonAR,
            automaticallyConfigureSession: false
        )

        arView.environment.background = .color(.black)

        // Camera positioned 2m in front of the origin, looking at the skeleton.
        let camera = PerspectiveCamera()
        camera.position = [0, 0, 2]
        let cameraAnchor = AnchorEntity(world: .zero)
        cameraAnchor.addChild(camera)
        arView.scene.addAnchor(cameraAnchor)

        // Directional light so the skeleton is visible.
        let light = DirectionalLight()
        light.light.color = .white
        light.light.intensity = 2000
        light.position = [1, 3, 2]
        let lightAnchor = AnchorEntity(world: .zero)
        lightAnchor.addChild(light)
        arView.scene.addAnchor(lightAnchor)

        // Attach the skeleton entity to the scene via a world anchor.
        let anchor = AnchorEntity(world: .zero)
        anchor.addChild(rootEntity)
        arView.scene.addAnchor(anchor)

        return arView
    }

    func updateUIView(_ uiView: ARView, context: Context) {
        // Skeleton positions are updated directly on entities via SkeletonRealityRenderer.
    }
}
