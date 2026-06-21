import Foundation
import simd

public struct SegmentVelocityComputer {

    public static let trackedEndpoints: Set<String> = [
        "leftHand", "rightHand", "leftFoot", "rightFoot", "head"
    ]

    public init() {}

    public func endpointVelocities(
        current: [String: simd_float3],
        previous: [String: simd_float3],
        dt: TimeInterval
    ) -> [String: Float] {
        var speeds: [String: Float] = [:]
        let invDt = Float(1.0 / max(dt, 1e-6))

        for key in Self.trackedEndpoints {
            guard let cur = current[key], let prev = previous[key] else { continue }
            let velocity = (cur - prev) * invDt
            speeds[key + "_speed"] = simd_length(velocity)
        }

        return speeds
    }
}
