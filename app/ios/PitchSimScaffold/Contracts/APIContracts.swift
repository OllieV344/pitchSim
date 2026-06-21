import Foundation

enum Handedness: String, Codable {
    case right = "R"
    case left = "L"
}

enum Sex: String, Codable, CaseIterable {
    case male
    case female
}

enum FidelityTier: String, Codable, CaseIterable {
    case quick
    case full
    case research
}

enum SessionStatus: String, Codable {
    case uploaded
    case queued
    case processing
    case completed
    case failed
}

struct UserCreateRequest: Codable {
    let name: String
    let heightCm: Double
    let handedness: Handedness
    let weightKg: Double?
    let sex: Sex?

    enum CodingKeys: String, CodingKey {
        case name
        case heightCm = "height_cm"
        case handedness
        case weightKg = "weight_kg"
        case sex
    }
}

struct UserResponse: Codable, Identifiable {
    let id: String
    let name: String
    let heightCm: Double
    let handedness: Handedness
    let weightKg: Double?
    let sex: Sex?
    let createdAt: Date

    enum CodingKeys: String, CodingKey {
        case id
        case name
        case heightCm = "height_cm"
        case handedness
        case weightKg = "weight_kg"
        case sex
        case createdAt = "created_at"
    }
}

struct SessionArtifact: Codable, Identifiable {
    let artifactId: String
    let filename: String
    let contentType: String
    let sizeBytes: Int
    let uploadedAt: Date

    var id: String { artifactId }

    enum CodingKeys: String, CodingKey {
        case artifactId = "artifact_id"
        case filename
        case contentType = "content_type"
        case sizeBytes = "size_bytes"
        case uploadedAt = "uploaded_at"
    }
}

struct SessionResponse: Codable, Identifiable {
    let id: String
    let userId: String
    let status: SessionStatus
    let fidelityTier: FidelityTier?
    let createdAt: Date
    let updatedAt: Date
    let uploadMetadata: [String: JSONValue]?
    let uploadedArtifacts: [SessionArtifact]?

    enum CodingKeys: String, CodingKey {
        case id
        case userId = "user_id"
        case status
        case fidelityTier = "fidelity_tier"
        case createdAt = "created_at"
        case updatedAt = "updated_at"
        case uploadMetadata = "upload_metadata"
        case uploadedArtifacts = "uploaded_artifacts"
    }
}

struct SessionDetailResponse: Codable, Identifiable {
    let id: String
    let userId: String
    let status: SessionStatus
    let fidelityTier: FidelityTier?
    let createdAt: Date
    let updatedAt: Date
    let videoFilename: String
    let analysisResult: [String: JSONValue]?
    let uploadMetadata: [String: JSONValue]?
    let uploadedArtifacts: [SessionArtifact]?

    enum CodingKeys: String, CodingKey {
        case id
        case userId = "user_id"
        case status
        case fidelityTier = "fidelity_tier"
        case createdAt = "created_at"
        case updatedAt = "updated_at"
        case videoFilename = "video_filename"
        case analysisResult = "analysis_result"
        case uploadMetadata = "upload_metadata"
        case uploadedArtifacts = "uploaded_artifacts"
    }
}

struct ArtifactUploadResponse: Codable {
    let sessionId: String
    let uploadedCount: Int
    let uploadedArtifacts: [SessionArtifact]

    enum CodingKeys: String, CodingKey {
        case sessionId = "session_id"
        case uploadedCount = "uploaded_count"
        case uploadedArtifacts = "uploaded_artifacts"
    }
}

struct AnalyzeRequest: Codable {
    let fidelityTier: FidelityTier

    enum CodingKeys: String, CodingKey {
        case fidelityTier = "fidelity_tier"
    }
}

struct AnalyzeResponse: Codable {
    let sessionId: String
    let status: SessionStatus
    let fidelityTier: FidelityTier

    enum CodingKeys: String, CodingKey {
        case sessionId = "session_id"
        case status
        case fidelityTier = "fidelity_tier"
    }
}

struct SimulateRequest: Codable {
    let timingOffsetMs: Double
    let speedMultiplier: Double
    let romDeltaDeg: Double

    enum CodingKeys: String, CodingKey {
        case timingOffsetMs = "timing_offset_ms"
        case speedMultiplier = "speed_multiplier"
        case romDeltaDeg = "rom_delta_deg"
    }
}

struct SimulateResponse: Codable {
    let sessionId: String
    let baselineVelocityMph: Double
    let predictedVelocityMph: Double
    let assumptions: [String: Double]

    enum CodingKeys: String, CodingKey {
        case sessionId = "session_id"
        case baselineVelocityMph = "baseline_velocity_mph"
        case predictedVelocityMph = "predicted_velocity_mph"
        case assumptions
    }
}

struct HealthResponse: Codable {
    let status: String
    let service: String
    let version: String
}

enum JSONValue: Codable {
    case string(String)
    case number(Double)
    case bool(Bool)
    case object([String: JSONValue])
    case array([JSONValue])
    case null

    init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()
        if container.decodeNil() {
            self = .null
        } else if let value = try? container.decode(Bool.self) {
            self = .bool(value)
        } else if let value = try? container.decode(Double.self) {
            self = .number(value)
        } else if let value = try? container.decode(String.self) {
            self = .string(value)
        } else if let value = try? container.decode([String: JSONValue].self) {
            self = .object(value)
        } else if let value = try? container.decode([JSONValue].self) {
            self = .array(value)
        } else {
            throw DecodingError.dataCorruptedError(in: container, debugDescription: "Invalid JSON value")
        }
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        switch self {
        case .string(let value):
            try container.encode(value)
        case .number(let value):
            try container.encode(value)
        case .bool(let value):
            try container.encode(value)
        case .object(let value):
            try container.encode(value)
        case .array(let value):
            try container.encode(value)
        case .null:
            try container.encodeNil()
        }
    }
}

extension JSONValue {
    var stringValue: String? {
        guard case .string(let value) = self else { return nil }
        return value
    }

    var numberValue: Double? {
        guard case .number(let value) = self else { return nil }
        return value
    }

    var boolValue: Bool? {
        guard case .bool(let value) = self else { return nil }
        return value
    }

    var objectValue: [String: JSONValue]? {
        guard case .object(let value) = self else { return nil }
        return value
    }

    var arrayValue: [JSONValue]? {
        guard case .array(let value) = self else { return nil }
        return value
    }

    var displayString: String {
        switch self {
        case .string(let value):
            return value
        case .number(let value):
            if abs(value.rounded() - value) < 0.0001 {
                return String(format: "%.0f", value)
            }
            if abs(value) >= 100 {
                return String(format: "%.1f", value)
            }
            return String(format: "%.3f", value)
        case .bool(let value):
            return value ? "true" : "false"
        case .object, .array:
            return "[complex]"
        case .null:
            return "n/a"
        }
    }
}
