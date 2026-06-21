import simd

public struct JointAngleComputer {

    public init() {}

    public func hipAngle(leftHip: simd_float3, rightHip: simd_float3, root: simd_float3) -> Float {
        let left = simd_normalize(leftHip - root)
        let right = simd_normalize(rightHip - root)
        return acos(simd_clamp(simd_dot(left, right), -1, 1)) * (180.0 / .pi)
    }

    public func kneeAngle(hip: simd_float3, knee: simd_float3, ankle: simd_float3) -> Float {
        let thigh = simd_normalize(hip - knee)
        let shank = simd_normalize(ankle - knee)
        return acos(simd_clamp(simd_dot(thigh, shank), -1, 1)) * (180.0 / .pi)
    }

    public func shoulderAngle(shoulder: simd_float3, elbow: simd_float3, wrist: simd_float3) -> Float {
        let upperArm = simd_normalize(elbow - shoulder)
        let up = simd_float3(0, 1, 0)
        return acos(simd_clamp(simd_dot(upperArm, up), -1, 1)) * (180.0 / .pi)
    }

    public func elbowAngle(shoulder: simd_float3, elbow: simd_float3, wrist: simd_float3) -> Float {
        let upperArm = simd_normalize(shoulder - elbow)
        let forearm = simd_normalize(wrist - elbow)
        return acos(simd_clamp(simd_dot(upperArm, forearm), -1, 1)) * (180.0 / .pi)
    }

    public func spineAngle(root: simd_float3, spine: simd_float3, neck: simd_float3) -> Float {
        let trunk = simd_normalize(neck - root)
        let up = simd_float3(0, 1, 0)
        return acos(simd_clamp(simd_dot(trunk, up), -1, 1)) * (180.0 / .pi)
    }

    public func computeAllAngles(joints: [String: simd_float3]) -> [String: Float] {
        var angles: [String: Float] = [:]

        if let leftHip = joints["leftHip"], let rightHip = joints["rightHip"], let root = joints["root"] {
            angles["hip_angle"] = hipAngle(leftHip: leftHip, rightHip: rightHip, root: root)
        }
        if let hip = joints["leftHip"], let knee = joints["leftKnee"], let ankle = joints["leftAnkle"] {
            angles["left_knee_angle"] = kneeAngle(hip: hip, knee: knee, ankle: ankle)
        }
        if let hip = joints["rightHip"], let knee = joints["rightKnee"], let ankle = joints["rightAnkle"] {
            angles["right_knee_angle"] = kneeAngle(hip: hip, knee: knee, ankle: ankle)
        }
        if let shoulder = joints["leftShoulder"], let elbow = joints["leftElbow"], let wrist = joints["leftWrist"] {
            angles["left_shoulder_angle"] = shoulderAngle(shoulder: shoulder, elbow: elbow, wrist: wrist)
        }
        if let shoulder = joints["rightShoulder"], let elbow = joints["rightElbow"], let wrist = joints["rightWrist"] {
            angles["right_shoulder_angle"] = shoulderAngle(shoulder: shoulder, elbow: elbow, wrist: wrist)
        }
        if let shoulder = joints["leftShoulder"], let elbow = joints["leftElbow"], let wrist = joints["leftWrist"] {
            angles["left_elbow_angle"] = elbowAngle(shoulder: shoulder, elbow: elbow, wrist: wrist)
        }
        if let shoulder = joints["rightShoulder"], let elbow = joints["rightElbow"], let wrist = joints["rightWrist"] {
            angles["right_elbow_angle"] = elbowAngle(shoulder: shoulder, elbow: elbow, wrist: wrist)
        }
        if let root = joints["root"], let spine = joints["spineMid"], let neck = joints["neck"] {
            angles["spine_angle"] = spineAngle(root: root, spine: spine, neck: neck)
        }

        return angles
    }
}
