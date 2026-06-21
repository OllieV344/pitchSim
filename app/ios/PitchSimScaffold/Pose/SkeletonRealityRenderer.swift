import Foundation
import PitchSimKinematics
import RealityKit
import UIKit

@MainActor
final class SkeletonRealityRenderer {
    let rootEntity: Entity
    let skeletonModel: SkeletonModel

    private var jointEntities: [String: ModelEntity] = [:]
    private var segmentEntities: [String: ModelEntity] = [:]

    private static let jointRadius: Float = 0.025
    private static let segmentRadius: Float = 0.02

    init(skeletonModel: SkeletonModel) {
        self.skeletonModel = skeletonModel
        rootEntity = Entity()
        rootEntity.name = "SkeletonRoot"
        buildJoints()
        buildSegments()
    }

    func update(from joints: [String: PoseJointPoint]) {
        guard !joints.isEmpty else { return }

        var simdJoints: [String: simd_float3] = [:]
        simdJoints.reserveCapacity(joints.count)
        for (key, pt) in joints {
            simdJoints[key] = SIMD3<Float>(Float(pt.x), Float(pt.y), Float(pt.z))
        }

        skeletonModel.update(with: simdJoints)

        for (name, entity) in segmentEntities {
            if let t = skeletonModel.segmentTransforms[name], allFinite(t) {
                entity.transform = .init(matrix: t)
                entity.isEnabled = true
            } else {
                entity.isEnabled = false
            }
        }

        for (name, entity) in jointEntities {
            if let pos = simdJoints[name] {
                entity.position = pos
                entity.isEnabled = true
            } else {
                entity.isEnabled = false
            }
        }
    }

    func updateColors(with jointAngles: [String: Float]) {
        for (segmentName, entity) in segmentEntities {
            guard let angle = angleForSegment(segmentName, jointAngles: jointAngles) else { continue }
            let color = Self.colorForAngleMagnitude(angle)
            entity.model?.materials = [SimpleMaterial(color: color, isMetallic: false)]
        }
    }

    private static func colorForAngleMagnitude(_ angleDeg: Float) -> UIColor {
        switch angleDeg {
        case 0..<30:
            return .green
        case 30..<60:
            return .yellow
        default:
            return .red
        }
    }

    private func angleForSegment(_ segmentName: String, jointAngles: [String: Float]) -> Float? {
        switch segmentName {
        case "R Upper Arm", "R Forearm":
            return jointAngles["right_elbow_angle"]
        case "R Thigh", "R Shank":
            return jointAngles["right_knee_angle"]
        case "L Upper Arm", "L Forearm":
            return jointAngles["left_elbow_angle"]
        case "L Thigh", "L Shank":
            return jointAngles["left_knee_angle"]
        case "Pelvis", "Lumbar", "Thoracic", "Neck":
            return jointAngles["spine_angle"]
        default:
            return nil
        }
    }

    // MARK: - Private

    private func buildJoints() {
        let mesh = MeshResource.generateSphere(radius: Self.jointRadius)
        let material = SimpleMaterial(color: .yellow, isMetallic: false)

        for name in Self.allJointNames {
            let entity = ModelEntity(mesh: mesh, materials: [material])
            entity.name = "joint_\(name)"
            rootEntity.addChild(entity)
            jointEntities[name] = entity
        }
    }

    private func buildSegments() {
        // Use thin box as cylinder approximation (generateCylinder requires iOS 18+).
        let mesh = MeshResource.generateBox(
            width: Self.segmentRadius * 2,
            height: 1.0,
            depth: Self.segmentRadius * 2
        )

        for (name, seg) in skeletonModel.segments {
            let color = Self.colorForSegment(seg.name)
            let mat = SimpleMaterial(color: color, isMetallic: false)
            let entity = ModelEntity(mesh: mesh, materials: [mat])
            entity.name = "segment_\(name)"
            rootEntity.addChild(entity)
            segmentEntities[name] = entity
        }
    }

    private static func colorForSegment(_ name: String) -> UIColor {
        if name == "Pelvis" || name == "Lumbar" || name == "Thoracic" {
            return .blue.withAlphaComponent(0.8)
        }
        if name == "Neck" || name == "Head" {
            return .yellow.withAlphaComponent(0.8)
        }
        if name.hasPrefix("L ") {
            return .green.withAlphaComponent(0.8)
        }
        if name.hasPrefix("R ") {
            return .red.withAlphaComponent(0.8)
        }
        return .cyan.withAlphaComponent(0.8)
    }

    private static let allJointNames: Set<String> = [
        "root", "neck", "head", "spineMid",
        "leftShoulder", "rightShoulder", "leftElbow", "rightElbow",
        "leftWrist", "rightWrist", "leftHand", "rightHand",
        "leftHip", "rightHip", "leftKnee", "rightKnee",
        "leftAnkle", "rightAnkle", "leftFoot", "rightFoot",
    ]
}

private func allFinite(_ m: simd_float4x4) -> Bool {
    for col in 0..<4 {
        for row in 0..<4 {
            guard m[col][row].isFinite else { return false }
        }
    }
    return true
}
