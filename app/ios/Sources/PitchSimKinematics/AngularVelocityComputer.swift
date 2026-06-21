import Foundation

public struct AngularVelocityComputer {

    public init() {}

    public func angularVelocity(
        currentAngles: [String: Float],
        previousAngles: [String: Float],
        dt: TimeInterval
    ) -> [String: Float] {
        var velocities: [String: Float] = [:]
        let invDt = Float(1.0 / max(dt, 1e-6))

        for (key, current) in currentAngles {
            guard let previous = previousAngles[key] else { continue }
            var diff = current - previous
            if diff > 180 {
                diff -= 360
            } else if diff < -180 {
                diff += 360
            }
            velocities[key] = diff * invDt
        }

        return velocities
    }

    public func angularAcceleration(
        current: [String: Float],
        previous: [String: Float],
        dt: TimeInterval
    ) -> [String: Float] {
        var accelerations: [String: Float] = [:]
        let invDt = Float(1.0 / max(dt, 1e-6))

        for (key, currentVel) in current {
            guard let previousVel = previous[key] else { continue }
            var diff = currentVel - previousVel
            if diff > 180 {
                diff -= 360
            } else if diff < -180 {
                diff += 360
            }
            accelerations[key] = diff * invDt
        }

        return accelerations
    }
}
