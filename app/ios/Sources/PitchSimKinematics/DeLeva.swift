import Foundation

public struct DeLeva {

    private static let heightFractions: [String: [String: Double]] = [
        "male": [
            "head": 0.130,
            "trunk": 0.286,
            "upper_arm": 0.172,
            "forearm": 0.157,
            "hand": 0.106,
            "thigh": 0.245,
            "shank": 0.247,
            "foot": 0.145,
        ],
        "female": [
            "head": 0.127,
            "trunk": 0.285,
            "upper_arm": 0.175,
            "forearm": 0.151,
            "hand": 0.102,
            "thigh": 0.240,
            "shank": 0.245,
            "foot": 0.135,
        ],
    ]

    private static let massFractions: [String: [String: Double]] = [
        "male": [
            "head": 0.0694,
            "trunk": 0.4346,
            "upper_arm": 0.0271,
            "forearm": 0.0162,
            "hand": 0.0061,
            "thigh": 0.1417,
            "shank": 0.0433,
            "foot": 0.0137,
        ],
        "female": [
            "head": 0.0668,
            "trunk": 0.4257,
            "upper_arm": 0.0255,
            "forearm": 0.0138,
            "hand": 0.0056,
            "thigh": 0.1478,
            "shank": 0.0481,
            "foot": 0.0129,
        ],
    ]

    public static func estimateSegmentLengths(heightCm: Double, sex: String = "male") -> [String: Double] {
        precondition(heightCm > 0, "heightCm must be positive")
        guard let fractions = heightFractions[sex] else {
            preconditionFailure("sex must be \"male\" or \"female\"")
        }
        return fractions.mapValues { ($0 * heightCm).roundedToThree }
    }

    public static func estimateSegmentMasses(bodyMassKg: Double, sex: String = "male") -> [String: Double] {
        precondition(bodyMassKg > 0, "bodyMassKg must be positive")
        guard let fractions = massFractions[sex] else {
            preconditionFailure("sex must be \"male\" or \"female\"")
        }
        return fractions.mapValues { ($0 * bodyMassKg).roundedToFour }
    }
}

private extension Double {
    var roundedToThree: Double { (self * 1000).rounded(.toNearestOrEven) / 1000 }
    var roundedToFour: Double { (self * 10000).rounded(.toNearestOrEven) / 10000 }
}
