import Foundation

enum APIClientError: Error {
    case invalidResponse
    case serverError(Int, String)
}

final class PitchSimAPIClient {
    private let baseURL: URL
    private let session: URLSession
    private let decoder: JSONDecoder
    private let encoder: JSONEncoder

    init(baseURL: URL, session: URLSession = .shared) {
        self.baseURL = baseURL
        self.session = session

        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .custom { decoder in
            let container = try decoder.singleValueContainer()
            let value = try container.decode(String.self)

            let formatterWithFractional = ISO8601DateFormatter()
            formatterWithFractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]

            let formatter = ISO8601DateFormatter()
            formatter.formatOptions = [.withInternetDateTime]

            if let date = formatterWithFractional.date(from: value) ?? formatter.date(from: value) {
                return date
            }

            throw DecodingError.dataCorruptedError(
                in: container,
                debugDescription: "Invalid ISO8601 date: \(value)"
            )
        }
        self.decoder = decoder

        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        self.encoder = encoder
    }

    func createUser(_ request: UserCreateRequest) async throws -> UserResponse {
        let endpoint = baseURL.appending(path: "/api/v1/users")
        var urlRequest = URLRequest(url: endpoint)
        urlRequest.httpMethod = "POST"
        urlRequest.setValue("application/json", forHTTPHeaderField: "Content-Type")
        urlRequest.httpBody = try encoder.encode(request)
        return try await send(urlRequest)
    }

    func getUser(userId: String) async throws -> UserResponse {
        let endpoint = baseURL.appending(path: "/api/v1/users/\(userId)")
        var urlRequest = URLRequest(url: endpoint)
        urlRequest.httpMethod = "GET"
        return try await send(urlRequest)
    }

    func uploadSession(
        userId: String,
        videoData: Data,
        filename: String = "pitch.mov",
        sessionMetadata: SessionArtifactManifest? = nil
    ) async throws -> SessionResponse {
        let endpoint = baseURL.appending(path: "/api/v1/sessions")
        let boundary = "Boundary-\(UUID().uuidString)"

        var body = Data()
        body.appendMultipartField(name: "user_id", value: userId, boundary: boundary)
        if let sessionMetadata {
            let metadataData = try encoder.encode(sessionMetadata)
            let metadataString = String(decoding: metadataData, as: UTF8.self)
            body.appendMultipartField(name: "session_metadata", value: metadataString, boundary: boundary)
        }
        body.appendMultipartFile(
            name: "video",
            filename: filename,
            mimeType: "video/quicktime",
            fileData: videoData,
            boundary: boundary
        )
        body.appendString("--\(boundary)--\r\n")

        var urlRequest = URLRequest(url: endpoint)
        urlRequest.httpMethod = "POST"
        urlRequest.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        urlRequest.httpBody = body

        return try await send(urlRequest)
    }

    func getSession(sessionId: String) async throws -> SessionDetailResponse {
        let endpoint = baseURL.appending(path: "/api/v1/sessions/\(sessionId)")
        var urlRequest = URLRequest(url: endpoint)
        urlRequest.httpMethod = "GET"
        return try await send(urlRequest)
    }

    func analyzeSession(sessionId: String, fidelity: FidelityTier) async throws -> AnalyzeResponse {
        let endpoint = baseURL.appending(path: "/api/v1/sessions/\(sessionId)/analyze")
        var urlRequest = URLRequest(url: endpoint)
        urlRequest.httpMethod = "POST"
        urlRequest.setValue("application/json", forHTTPHeaderField: "Content-Type")
        urlRequest.httpBody = try encoder.encode(AnalyzeRequest(fidelityTier: fidelity))
        return try await send(urlRequest)
    }

    func simulateSession(
        sessionId: String,
        timingOffsetMs: Double,
        speedMultiplier: Double,
        romDeltaDeg: Double
    ) async throws -> SimulateResponse {
        let endpoint = baseURL.appending(path: "/api/v1/sessions/\(sessionId)/simulate")
        let request = SimulateRequest(
            timingOffsetMs: timingOffsetMs,
            speedMultiplier: speedMultiplier,
            romDeltaDeg: romDeltaDeg
        )
        var urlRequest = URLRequest(url: endpoint)
        urlRequest.httpMethod = "POST"
        urlRequest.setValue("application/json", forHTTPHeaderField: "Content-Type")
        urlRequest.httpBody = try encoder.encode(request)
        return try await send(urlRequest)
    }

    func exportMetricsCSV(sessionId: String) async throws -> String {
        let endpoint = baseURL.appending(path: "/api/v1/sessions/\(sessionId)/export/csv")
        var urlRequest = URLRequest(url: endpoint)
        urlRequest.httpMethod = "GET"
        let (data, response) = try await session.data(for: urlRequest)
        try validate(response: response, data: data)
        return String(decoding: data, as: UTF8.self)
    }

    func checkServerHealth() async throws -> HealthResponse {
        let endpoint = baseURL.appending(path: "/api/v1/health")
        var urlRequest = URLRequest(url: endpoint)
        urlRequest.httpMethod = "GET"
        return try await send(urlRequest)
    }

    func uploadSessionArtifacts(sessionId: String, artifactURLs: [URL]) async throws -> ArtifactUploadResponse {
        let filtered = artifactURLs.filter { FileManager.default.fileExists(atPath: $0.path) }
        if filtered.isEmpty {
            return ArtifactUploadResponse(sessionId: sessionId, uploadedCount: 0, uploadedArtifacts: [])
        }

        let endpoint = baseURL.appending(path: "/api/v1/sessions/\(sessionId)/artifacts")
        let boundary = "Boundary-\(UUID().uuidString)"

        var body = Data()
        for url in filtered {
            let data = try Data(contentsOf: url)
            let mimeType = Self.mimeType(for: url)
            body.appendMultipartFile(
                name: "artifacts",
                filename: url.lastPathComponent,
                mimeType: mimeType,
                fileData: data,
                boundary: boundary
            )
        }
        body.appendString("--\(boundary)--\r\n")

        var request = URLRequest(url: endpoint)
        request.httpMethod = "POST"
        request.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        request.httpBody = body

        return try await send(request)
    }

    private func send<T: Decodable>(_ request: URLRequest) async throws -> T {
        let (data, response) = try await session.data(for: request)
        try validate(response: response, data: data)
        return try decoder.decode(T.self, from: data)
    }

    private func validate(response: URLResponse, data: Data) throws {
        guard let http = response as? HTTPURLResponse else {
            throw APIClientError.invalidResponse
        }
        guard (200...299).contains(http.statusCode) else {
            let body = String(decoding: data, as: UTF8.self)
            throw APIClientError.serverError(http.statusCode, body)
        }
    }

    private static func mimeType(for url: URL) -> String {
        switch url.pathExtension.lowercased() {
        case "json":
            return "application/json"
        case "mov":
            return "video/quicktime"
        case "csv":
            return "text/csv"
        default:
            return "application/octet-stream"
        }
    }
}

private extension Data {
    mutating func appendString(_ value: String) {
        append(value.data(using: .utf8) ?? Data())
    }

    mutating func appendMultipartField(name: String, value: String, boundary: String) {
        appendString("--\(boundary)\r\n")
        appendString("Content-Disposition: form-data; name=\"\(name)\"\r\n\r\n")
        appendString("\(value)\r\n")
    }

    mutating func appendMultipartFile(
        name: String,
        filename: String,
        mimeType: String,
        fileData: Data,
        boundary: String
    ) {
        appendString("--\(boundary)\r\n")
        appendString("Content-Disposition: form-data; name=\"\(name)\"; filename=\"\(filename)\"\r\n")
        appendString("Content-Type: \(mimeType)\r\n\r\n")
        append(fileData)
        appendString("\r\n")
    }
}
