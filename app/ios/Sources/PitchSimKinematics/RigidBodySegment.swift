import Foundation
import simd

public struct RigidBodySegment {
    public let name: String
    public let mass: Double
    public let centerOfMassOffset: simd_float3
    public let inertiaTensor: simd_float3x3
    public let length: Double
    public let parentName: String?

    public init(
        name: String,
        mass: Double,
        centerOfMassOffset: simd_float3,
        inertiaTensor: simd_float3x3,
        length: Double,
        parentName: String?
    ) {
        self.name = name
        self.mass = mass
        self.centerOfMassOffset = centerOfMassOffset
        self.inertiaTensor = inertiaTensor
        self.length = length
        self.parentName = parentName
    }

    public init(
        name: String,
        mass: Double,
        length: Double,
        parentName: String?,
        comFraction: Double = 0.5
    ) {
        self.name = name
        self.mass = mass
        self.length = length
        self.parentName = parentName
        self.centerOfMassOffset = simd_float3(0, Float(comFraction * length), 0)
        let m = Float(mass)
        let l = Float(length)
        let i = (1.0 / 12.0) * m * l * l
        self.inertiaTensor = simd_float3x3(diagonal: simd_float3(i, 0.001, i))
    }
}
