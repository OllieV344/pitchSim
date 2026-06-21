import Foundation
import simd

public struct NewtonEulerVelocityComputer {

    public static func handEndpointVelocity(
        skeletonModel: SkeletonModel,
        jointAngularVelocities: [String: Float],
        jointPositions: [String: simd_float3],
        previousJointPositions: [String: simd_float3],
        dt: TimeInterval,
        handedness: String = "right"
    ) -> Float {
        let prefix = handedness == "right" ? "right" : "left"
        let invDt = Float(1.0 / max(dt, 1e-6))
        let degToRad = Float.pi / 180.0

        guard let spineMid = jointPositions["spineMid"],
              let prevSpineMid = previousJointPositions["spineMid"] else {
            return 0
        }
        let vTrunk = (spineMid - prevSpineMid) * invDt

        guard let shoulder = jointPositions["\(prefix)Shoulder"],
              let elbow = jointPositions["\(prefix)Elbow"],
              let wrist = jointPositions["\(prefix)Wrist"],
              let hand = jointPositions["\(prefix)Hand"] else {
            return simd_length(vTrunk)
        }

        let upperArmVec = elbow - shoulder
        let forearmVec = wrist - elbow
        let upperArmLen = simd_length(upperArmVec)
        let forearmLen = simd_length(forearmVec)

        var vTotal = vTrunk

        if upperArmLen > 0.001 {
            let shoulderAngleKey = "\(prefix)_shoulder_angle"
            let shoulderRateDeg = jointAngularVelocities[shoulderAngleKey] ?? 0
            let shoulderRateRad = shoulderRateDeg * degToRad

            let upperArmDir = upperArmVec / upperArmLen
            let up = simd_float3(0, 1, 0)
            let shoulderAxis = simd_cross(upperArmDir, up)
            let shoulderAxisLen = simd_length(shoulderAxis)
            if shoulderAxisLen > 0.001 {
                let wUpperArm = (shoulderAxis / shoulderAxisLen) * shoulderRateRad
                vTotal += simd_cross(wUpperArm, upperArmVec)
            }
        }

        if forearmLen > 0.001, upperArmLen > 0.001 {
            let elbowAngleKey = "\(prefix)_elbow_angle"
            let elbowRateDeg = jointAngularVelocities[elbowAngleKey] ?? 0
            let elbowRateRad = elbowRateDeg * degToRad

            let upperArmDir = upperArmVec / upperArmLen
            let forearmDir = forearmVec / forearmLen
            let elbowAxis = simd_cross(upperArmDir, forearmDir)
            let elbowAxisLen = simd_length(elbowAxis)
            if elbowAxisLen > 0.001 {
                let wForearm = (elbowAxis / elbowAxisLen) * elbowRateRad
                vTotal += simd_cross(wForearm, forearmVec)
            }
        }

        let handVec = hand - wrist
        let handLen = simd_length(handVec)
        if handLen > 0.001 {
            let handDir = handVec / handLen
            let prevWrist = previousJointPositions["\(prefix)Wrist"] ?? wrist
            let prevHand = previousJointPositions["\(prefix)Hand"] ?? hand
            let prevHandVec = prevHand - prevWrist
            let prevHandLen = simd_length(prevHandVec)
            if prevHandLen > 0.001 {
                let prevHandDir = prevHandVec / prevHandLen
                let handDirDot = (handDir - prevHandDir) * invDt
                let wHand = simd_cross(handDir, handDirDot)
                let handSegName = "\(prefix == "right" ? "R" : "L") Hand"
                let segLength = Float(skeletonModel.segments[handSegName]?.length ?? 0.1)
                let handTipOffset = handDir * segLength
                vTotal += simd_cross(wHand, handTipOffset)
            }
        }

        return simd_length(vTotal)
    }
}
