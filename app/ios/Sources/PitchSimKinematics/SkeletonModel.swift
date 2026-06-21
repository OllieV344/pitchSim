import Foundation
import simd

public class SkeletonModel {
    public var segments: [String: RigidBodySegment] = [:]
    public var segmentTransforms: [String: simd_float4x4] = [:]

    private let segmentDefs: [SegmentDef]

    public init(heightCm: Double, bodyMassKg: Double, sex: String = "male") {
        self.segmentDefs = Self.makeSegmentDefs()
        buildSegments(heightCm: heightCm, bodyMassKg: bodyMassKg, sex: sex)
    }

    public func update(with joints: [String: simd_float3]) {
        var allJoints = joints

        if let lh = joints["leftHip"], let rh = joints["rightHip"] {
            allJoints["midHip"] = (lh + rh) * 0.5
        }

        var transforms: [String: simd_float4x4] = [:]
        transforms.reserveCapacity(segmentDefs.count)

        for def in segmentDefs {
            guard let a = allJoints[def.proximalKey] else { continue }
            guard let b = allJoints[def.distalKey] else { continue }
            transforms[def.name] = makeSegmentTransform(from: a, to: b)
        }

        segmentTransforms = transforms
    }

    public func transform(for segmentName: String) -> simd_float4x4 {
        segmentTransforms[segmentName] ?? matrix_identity_float4x4
    }

    public func jointPositions(from transforms: [String: simd_float4x4]) -> [String: simd_float3] {
        var positions: [String: simd_float3] = [:]
        positions.reserveCapacity(transforms.count)
        for (name, t) in transforms {
            positions[name] = simd_float3(t.columns.3.x, t.columns.3.y, t.columns.3.z)
        }
        return positions
    }

    // MARK: - Private

    private struct SegmentDef {
        let name: String
        let parent: String?
        let proximalKey: String
        let distalKey: String
    }

    private static func makeSegmentDefs() -> [SegmentDef] {
        [
            SegmentDef(name: "Pelvis", parent: nil, proximalKey: "root", distalKey: "midHip"),
            SegmentDef(name: "Lumbar", parent: "Pelvis", proximalKey: "midHip", distalKey: "spineMid"),
            SegmentDef(name: "Thoracic", parent: "Lumbar", proximalKey: "spineMid", distalKey: "neck"),
            SegmentDef(name: "Neck", parent: "Thoracic", proximalKey: "neck", distalKey: "head"),
            SegmentDef(name: "Head", parent: "Neck", proximalKey: "head", distalKey: "head"),
            SegmentDef(name: "L Upper Arm", parent: "Thoracic", proximalKey: "leftShoulder", distalKey: "leftElbow"),
            SegmentDef(name: "L Forearm", parent: "L Upper Arm", proximalKey: "leftElbow", distalKey: "leftWrist"),
            SegmentDef(name: "L Hand", parent: "L Forearm", proximalKey: "leftWrist", distalKey: "leftHand"),
            SegmentDef(name: "R Upper Arm", parent: "Thoracic", proximalKey: "rightShoulder", distalKey: "rightElbow"),
            SegmentDef(name: "R Forearm", parent: "R Upper Arm", proximalKey: "rightElbow", distalKey: "rightWrist"),
            SegmentDef(name: "R Hand", parent: "R Forearm", proximalKey: "rightWrist", distalKey: "rightHand"),
            SegmentDef(name: "L Thigh", parent: "Pelvis", proximalKey: "leftHip", distalKey: "leftKnee"),
            SegmentDef(name: "L Shank", parent: "L Thigh", proximalKey: "leftKnee", distalKey: "leftAnkle"),
            SegmentDef(name: "L Foot", parent: "L Shank", proximalKey: "leftAnkle", distalKey: "leftFoot"),
            SegmentDef(name: "R Thigh", parent: "Pelvis", proximalKey: "rightHip", distalKey: "rightKnee"),
            SegmentDef(name: "R Shank", parent: "R Thigh", proximalKey: "rightKnee", distalKey: "rightAnkle"),
            SegmentDef(name: "R Foot", parent: "R Shank", proximalKey: "rightAnkle", distalKey: "rightFoot"),
        ]
    }

    private func buildSegments(heightCm: Double, bodyMassKg: Double, sex: String) {
        let lengthsCm = DeLeva.estimateSegmentLengths(heightCm: heightCm, sex: sex)
        let masses = DeLeva.estimateSegmentMasses(bodyMassKg: bodyMassKg, sex: sex)

        let trunkLengthM = lengthsCm["trunk"]! / 100.0
        let trunkMass = masses["trunk"]!

        let pelvisLength = 0.20 * trunkLengthM
        let lumbarLength = 0.30 * trunkLengthM
        let thoracicLength = 0.35 * trunkLengthM
        let neckLength = 0.15 * trunkLengthM

        let pelvisMass = 0.25 * trunkMass
        let lumbarMass = 0.25 * trunkMass
        let thoracicMass = 0.40 * trunkMass
        let neckMass = 0.10 * trunkMass

        let headLength = lengthsCm["head"]! / 100.0
        let headMass = masses["head"]!

        let upperArmLengthM = lengthsCm["upper_arm"]! / 100.0
        let forearmLengthM = lengthsCm["forearm"]! / 100.0
        let handLengthM = lengthsCm["hand"]! / 100.0

        let upperArmMass = masses["upper_arm"]!
        let forearmMass = masses["forearm"]!
        let handMass = masses["hand"]!

        let thighLengthM = lengthsCm["thigh"]! / 100.0
        let shankLengthM = lengthsCm["shank"]! / 100.0
        let footLengthM = lengthsCm["foot"]! / 100.0

        let thighMass = masses["thigh"]!
        let shankMass = masses["shank"]!
        let footMass = masses["foot"]!

        let all: [RigidBodySegment] = [
            RigidBodySegment(name: "Pelvis", mass: pelvisMass, length: pelvisLength, parentName: nil, comFraction: 0.40),
            RigidBodySegment(name: "Lumbar", mass: lumbarMass, length: lumbarLength, parentName: "Pelvis", comFraction: 0.45),
            RigidBodySegment(name: "Thoracic", mass: thoracicMass, length: thoracicLength, parentName: "Lumbar", comFraction: 0.50),
            RigidBodySegment(name: "Neck", mass: neckMass, length: neckLength, parentName: "Thoracic", comFraction: 0.50),
            RigidBodySegment(name: "Head", mass: headMass, length: headLength, parentName: "Neck", comFraction: 0.50),
            RigidBodySegment(name: "L Upper Arm", mass: upperArmMass, length: upperArmLengthM, parentName: "Thoracic", comFraction: 0.44),
            RigidBodySegment(name: "L Forearm", mass: forearmMass, length: forearmLengthM, parentName: "L Upper Arm", comFraction: 0.42),
            RigidBodySegment(name: "L Hand", mass: handMass, length: handLengthM, parentName: "L Forearm", comFraction: 0.50),
            RigidBodySegment(name: "R Upper Arm", mass: upperArmMass, length: upperArmLengthM, parentName: "Thoracic", comFraction: 0.44),
            RigidBodySegment(name: "R Forearm", mass: forearmMass, length: forearmLengthM, parentName: "R Upper Arm", comFraction: 0.42),
            RigidBodySegment(name: "R Hand", mass: handMass, length: handLengthM, parentName: "R Forearm", comFraction: 0.50),
            RigidBodySegment(name: "L Thigh", mass: thighMass, length: thighLengthM, parentName: "Pelvis", comFraction: 0.41),
            RigidBodySegment(name: "L Shank", mass: shankMass, length: shankLengthM, parentName: "L Thigh", comFraction: 0.42),
            RigidBodySegment(name: "L Foot", mass: footMass, length: footLengthM, parentName: "L Shank", comFraction: 0.50),
            RigidBodySegment(name: "R Thigh", mass: thighMass, length: thighLengthM, parentName: "Pelvis", comFraction: 0.41),
            RigidBodySegment(name: "R Shank", mass: shankMass, length: shankLengthM, parentName: "R Thigh", comFraction: 0.42),
            RigidBodySegment(name: "R Foot", mass: footMass, length: footLengthM, parentName: "R Shank", comFraction: 0.50),
        ]

        for seg in all {
            segments[seg.name] = seg
        }
    }

    private func makeSegmentTransform(from a: simd_float3, to b: simd_float3) -> simd_float4x4 {
        let direction = b - a
        let length = simd_length(direction)
        guard length > 0.001 else {
            return simd_float4x4(translate: a)
        }
        let mid = (a + b) * 0.5
        let yAxis = direction / length

        let ref: simd_float3 = abs(yAxis.y) < 0.9 ? [0, 1, 0] : [1, 0, 0]
        let xAxis = simd_normalize(simd_cross(ref, yAxis))
        let zAxis = simd_cross(yAxis, xAxis)

        var t = matrix_identity_float4x4
        t.columns.0 = simd_float4(xAxis, 0)
        t.columns.1 = simd_float4(yAxis * length, 0)
        t.columns.2 = simd_float4(zAxis, 0)
        t.columns.3 = simd_float4(mid, 1)
        return t
    }
}

private extension simd_float4x4 {
    init(translate v: simd_float3) {
        self = matrix_identity_float4x4
        columns.3 = simd_float4(v, 1)
    }
}
