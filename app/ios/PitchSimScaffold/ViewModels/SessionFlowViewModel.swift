import Combine
import Foundation
import SwiftUI

enum MetricConfidenceBand: String {
    case high
    case medium
    case low

    var label: String {
        switch self {
        case .high:
            return "High"
        case .medium:
            return "Medium"
        case .low:
            return "Low"
        }
    }

    var color: Color {
        switch self {
        case .high:
            return .green
        case .medium:
            return .orange
        case .low:
            return .red
        }
    }
}

struct MetricQualityCard: Identifiable {
    let metricName: String
    let displayName: String
    let metricValue: String
    let metricRawValue: Double?
    let confidenceScore: Double
    let coverage: Double
    let qualityFlags: [String]
    let unitLabel: String
    let expectedRangeText: String
    let interpretation: String
    let meaning: String

    var id: String { metricName }

    var confidenceBand: MetricConfidenceBand {
        switch confidenceScore {
        case 0.75...:
            return .high
        case 0.45..<0.75:
            return .medium
        default:
            return .low
        }
    }

    var interpretationLine: String {
        if expectedRangeText == "n/a" {
            return interpretation
        }
        return "\(interpretation) (expected \(expectedRangeText))"
    }
}

enum AnalysisWarningSeverity: String {
    case info
    case warning
    case error
    case unknown

    init(rawValueOrUnknown value: String?) {
        switch value?.lowercased() {
        case "info":
            self = .info
        case "warning":
            self = .warning
        case "error":
            self = .error
        default:
            self = .unknown
        }
    }
}

struct AnalysisWarningItem: Identifiable {
    let id: String
    let code: String
    let severity: AnalysisWarningSeverity
    let message: String
    let metricName: String?
    let confidenceScore: Double?
    let qualityFlags: [String]
    let contextFields: [WarningContextField]
}

private struct MetricGuidance {
    let unitLabel: String
    let expectedRange: ClosedRange<Double>?
    let meaning: String
}

struct ReliabilityIssue: Identifiable {
    let id: String
    let title: String
    let detail: String
    let severity: AnalysisWarningSeverity
    let priority: Int
    let contextFields: [WarningContextField]
}

struct WarningContextField: Identifiable {
    let key: String
    let value: String

    var id: String { key }
}

@MainActor
final class SessionFlowViewModel: ObservableObject {
    @Published var user: UserResponse?
    @Published var session: SessionDetailResponse? {
        didSet {
            refreshAnalysisPresentation()
        }
    }
    @Published var isBusy = false
    @Published var statusText = "Idle"
    @Published var errorText: String?
    @Published var isRecording = false
    @Published var poseFrame: PoseFrame = .empty
    @Published var recordedPoseFrameCount = 0
    @Published var latestPoseRecordingURL: URL?
    @Published var latestSessionManifestURL: URL?
    @Published var ballOverlayPoint: CGPoint?
    @Published var ballTrackingConfidence: CGFloat = 0.0
    @Published var releaseFrameCandidate: Int?
    @Published var ballTrackingSource = "none"
    @Published var latestArtifactUploadCount = 0
    @Published var metricQualityCards: [MetricQualityCard] = []
    @Published var primaryWarnings: [AnalysisWarningItem] = []
    @Published var infoWarnings: [AnalysisWarningItem] = []
    @Published var topReliabilityIssues: [ReliabilityIssue] = []
    @Published var reliabilityIssueOverflowCount = 0
    @Published var isCheckingServerHealth = false
    @Published var serverHealthStatusText = "Unknown"
    @Published var serverHealthServiceVersion = ""
    @Published var serverHealthLastChecked: Date?

    private let apiClient: PitchSimAPIClient
    let captureService: VideoCaptureService
    private var cancellables = Set<AnyCancellable>()
    private var recordedPoseFrames: [PoseRecordingFrame] = []
    private var recordingPoseStartTimestampSec: Double?
    private let ballTracker = BallHeuristicTracker()

    private static let metricDisplayNames: [String: String] = [
        "hip_shoulder_separation_deg": "Hip-Shoulder Separation",
        "trunk_tilt_deg": "Trunk Tilt",
        "stride_length_norm_shoulder_width": "Stride Length (Normalized)",
        "elbow_extension_velocity_proxy_deg_per_s": "Elbow Extension Velocity Proxy",
        "release_height_norm": "Release Height (Normalized)",
    ]

    private static let metricGuidanceByName: [String: MetricGuidance] = [
        "hip_shoulder_separation_deg": MetricGuidance(
            unitLabel: "deg",
            expectedRange: 20.0...70.0,
            meaning: "Separation between shoulder and hip lines at release; larger values suggest more torso-hip dissociation."
        ),
        "trunk_tilt_deg": MetricGuidance(
            unitLabel: "deg",
            expectedRange: 10.0...45.0,
            meaning: "Forward trunk tilt at release relative to vertical; influences release height and posture."
        ),
        "stride_length_norm_shoulder_width": MetricGuidance(
            unitLabel: "x shoulder width",
            expectedRange: 0.8...2.2,
            meaning: "Lead/rear ankle distance at release normalized by shoulder width; proxy for lower-body reach."
        ),
        "elbow_extension_velocity_proxy_deg_per_s": MetricGuidance(
            unitLabel: "deg/s",
            expectedRange: 250.0...1800.0,
            meaning: "Peak rate of change in throwing elbow angle; proxy for arm acceleration through release window."
        ),
        "release_height_norm": MetricGuidance(
            unitLabel: "normalized",
            expectedRange: 0.2...0.85,
            meaning: "Normalized vertical wrist coordinate at release; lower values are closer to image top."
        ),
    ]

    init(apiClient: PitchSimAPIClient, captureService: VideoCaptureService) {
        self.apiClient = apiClient
        self.captureService = captureService

        captureService.poseEstimator.$latestPose
            .receive(on: DispatchQueue.main)
            .sink { [weak self] frame in
                self?.poseFrame = frame
                self?.recordPoseFrameIfNeeded(frame)
                self?.updateBallTrackingIfNeeded(frame)
            }
            .store(in: &cancellables)
    }

    private func updateBallTrackingIfNeeded(_ frame: PoseFrame) {
        let handedness = user?.handedness ?? .right
        let state = ballTracker.update(frame: frame, throwingHandedness: handedness)
        if let state {
            ballOverlayPoint = CGPoint(x: state.normalizedX, y: state.normalizedY)
            ballTrackingConfidence = state.confidence
            releaseFrameCandidate = state.releaseFrameCandidate
            ballTrackingSource = state.source
        } else {
            ballOverlayPoint = nil
            ballTrackingConfidence = 0.0
            ballTrackingSource = "none"
        }
    }

    private func recordPoseFrameIfNeeded(_ frame: PoseFrame) {
        guard isRecording else { return }
        guard !frame.joints.isEmpty else { return }

        if recordingPoseStartTimestampSec == nil {
            recordingPoseStartTimestampSec = frame.timestampSec
        }
        let base = recordingPoseStartTimestampSec ?? frame.timestampSec
        let relativeTimestamp = max(0.0, frame.timestampSec - base)

        var joints: [String: PoseRecordingJoint] = [:]
        joints.reserveCapacity(frame.joints.count)
        for (key, point) in frame.joints {
            joints[key] = PoseRecordingJoint(
                x: Double(point.x),
                y: Double(point.y),
                confidence: Double(point.confidence)
            )
        }

        recordedPoseFrames.append(
            PoseRecordingFrame(timestampSec: relativeTimestamp, joints: joints)
        )
        recordedPoseFrameCount = recordedPoseFrames.count
    }

    private func refreshAnalysisPresentation() {
        guard let analysis = session?.analysisResult else {
            metricQualityCards = []
            primaryWarnings = []
            infoWarnings = []
            topReliabilityIssues = []
            reliabilityIssueOverflowCount = 0
            return
        }

        let metrics = analysis["metrics"]?.objectValue ?? [:]
        let metricsQuality = analysis["metrics_quality"]?.objectValue ?? [:]

        metricQualityCards = metricsQuality.compactMap { metricName, qualityValue in
            guard let qualityObject = qualityValue.objectValue else { return nil }

            let confidence = qualityObject["confidence_score"]?.numberValue ?? 0.0
            let coverage = qualityObject["coverage"]?.numberValue ?? 0.0
            let qualityFlags = qualityObject["quality_flags"]?.arrayValue?.compactMap(\.stringValue) ?? []
            let guidance = Self.metricGuidanceByName[metricName] ?? MetricGuidance(
                unitLabel: "",
                expectedRange: nil,
                meaning: "Metric meaning not yet defined in scaffold guidance."
            )
            let metricRawValue = Self.metricNumericValue(from: metrics[metricName])
            let metricValue = Self.formattedMetricValue(
                metricRawValue,
                fallback: metrics[metricName]?.displayString ?? "n/a",
                unitLabel: guidance.unitLabel
            )
            let expectedRangeText = Self.expectedRangeText(guidance)
            let interpretation = Self.metricInterpretation(value: metricRawValue, guidance: guidance)

            return MetricQualityCard(
                metricName: metricName,
                displayName: Self.metricDisplayName(for: metricName),
                metricValue: metricValue,
                metricRawValue: metricRawValue,
                confidenceScore: confidence,
                coverage: coverage,
                qualityFlags: qualityFlags,
                unitLabel: guidance.unitLabel,
                expectedRangeText: expectedRangeText,
                interpretation: interpretation,
                meaning: guidance.meaning
            )
        }
        .sorted { $0.displayName < $1.displayName }

        let warnings: [AnalysisWarningItem] = (analysis["warnings"]?.arrayValue ?? []).compactMap { warningValue in
            guard let warningObject = warningValue.objectValue else { return nil }
            guard let code = warningObject["code"]?.stringValue else { return nil }
            let message = warningObject["message"]?.stringValue ?? ""
            let severity = AnalysisWarningSeverity(rawValueOrUnknown: warningObject["severity"]?.stringValue)
            let contextObject = warningObject["context"]?.objectValue ?? [:]
            let metricName = contextObject["metric"]?.stringValue
            let confidenceScore = contextObject["confidence_score"]?.numberValue
            let qualityFlags = contextObject["quality_flags"]?.arrayValue?.compactMap(\.stringValue) ?? []
            let contextFields = Self.warningContextFields(from: contextObject)
            return AnalysisWarningItem(
                id: "\(code)-\(message)",
                code: code,
                severity: severity,
                message: message,
                metricName: metricName,
                confidenceScore: confidenceScore,
                qualityFlags: qualityFlags,
                contextFields: contextFields
            )
        }

        let sortedWarnings = warnings.sorted { lhs, rhs in
            let lhsPriority = Self.warningPriority(lhs)
            let rhsPriority = Self.warningPriority(rhs)
            if lhsPriority == rhsPriority {
                return lhs.code < rhs.code
            }
            return lhsPriority < rhsPriority
        }

        primaryWarnings = sortedWarnings.filter { $0.severity != AnalysisWarningSeverity.info }
        infoWarnings = sortedWarnings.filter { $0.severity == AnalysisWarningSeverity.info }

        let reliabilityIssues = Self.buildReliabilityIssues(
            warnings: sortedWarnings,
            metricCards: metricQualityCards
        )
        topReliabilityIssues = Array(reliabilityIssues.prefix(3))
        reliabilityIssueOverflowCount = max(0, reliabilityIssues.count - topReliabilityIssues.count)
    }

    private static func metricDisplayName(for metricName: String) -> String {
        if let mapped = metricDisplayNames[metricName] {
            return mapped
        }
        return metricName
            .split(separator: "_")
            .map { segment in
                segment.prefix(1).uppercased() + String(segment.dropFirst())
            }
            .joined(separator: " ")
    }

    private static func metricNumericValue(from value: JSONValue?) -> Double? {
        guard let value else { return nil }
        if let number = value.numberValue {
            return number
        }
        if let string = value.stringValue {
            return Double(string)
        }
        return nil
    }

    private static func formattedMetricValue(_ value: Double?, fallback: String, unitLabel: String) -> String {
        guard let value else { return fallback }

        let numericText: String
        if abs(value.rounded() - value) < 0.0001 {
            numericText = String(format: "%.0f", value)
        } else if abs(value) >= 100 {
            numericText = String(format: "%.1f", value)
        } else {
            numericText = String(format: "%.3f", value)
        }

        guard !unitLabel.isEmpty else { return numericText }
        return "\(numericText) \(unitLabel)"
    }

    private static func expectedRangeText(_ guidance: MetricGuidance) -> String {
        guard let expectedRange = guidance.expectedRange else {
            return "n/a"
        }

        let lowerText: String
        let upperText: String
        if guidance.unitLabel == "deg/s" {
            lowerText = String(format: "%.0f", expectedRange.lowerBound)
            upperText = String(format: "%.0f", expectedRange.upperBound)
        } else if guidance.unitLabel == "deg" {
            lowerText = String(format: "%.0f", expectedRange.lowerBound)
            upperText = String(format: "%.0f", expectedRange.upperBound)
        } else {
            lowerText = String(format: "%.2f", expectedRange.lowerBound)
            upperText = String(format: "%.2f", expectedRange.upperBound)
        }

        if guidance.unitLabel.isEmpty {
            return "\(lowerText)-\(upperText)"
        }
        return "\(lowerText)-\(upperText) \(guidance.unitLabel)"
    }

    private static func metricInterpretation(value: Double?, guidance: MetricGuidance) -> String {
        guard let value else {
            return "Insufficient data"
        }
        guard let expectedRange = guidance.expectedRange else {
            return "No scaffold baseline"
        }

        if expectedRange.contains(value) {
            return "Within scaffold range"
        }
        if value < expectedRange.lowerBound {
            return "Below scaffold range"
        }
        return "Above scaffold range"
    }

    private static func warningPriority(_ warning: AnalysisWarningItem) -> Int {
        if warning.code == "low_metric_confidence" {
            return 0
        }

        switch warning.severity {
        case .error:
            return 1
        case .warning:
            return 2
        case .unknown:
            return 3
        case .info:
            return 4
        }
    }

    private static func warningContextFields(from context: [String: JSONValue]) -> [WarningContextField] {
        context.keys.sorted().compactMap { key in
            guard let value = context[key] else { return nil }
            return WarningContextField(key: key, value: jsonValueString(value))
        }
    }

    private static func jsonValueString(_ value: JSONValue) -> String {
        switch value {
        case .string(let stringValue):
            return stringValue
        case .number(let numberValue):
            if abs(numberValue.rounded() - numberValue) < 0.0001 {
                return String(format: "%.0f", numberValue)
            }
            return String(format: "%.3f", numberValue)
        case .bool(let boolValue):
            return boolValue ? "true" : "false"
        case .null:
            return "null"
        case .array(let arrayValue):
            return "[" + arrayValue.map { jsonValueString($0) }.joined(separator: ", ") + "]"
        case .object(let objectValue):
            let parts = objectValue.keys.sorted().map { key in
                let nestedValue = objectValue[key].map(jsonValueString) ?? "null"
                return "\(key): \(nestedValue)"
            }
            return "{" + parts.joined(separator: ", ") + "}"
        }
    }

    private static func buildReliabilityIssues(
        warnings: [AnalysisWarningItem],
        metricCards: [MetricQualityCard]
    ) -> [ReliabilityIssue] {
        var issues: [ReliabilityIssue] = []
        var metricWarningNames = Set<String>()

        for warning in warnings where warning.severity != .info {
            if warning.code == "low_metric_confidence", let metricName = warning.metricName {
                metricWarningNames.insert(metricName)
                let displayName = metricDisplayName(for: metricName)
                var detailParts: [String] = []
                if let conf = warning.confidenceScore {
                    detailParts.append(String(format: "Confidence %.2f", conf))
                }
                if !warning.qualityFlags.isEmpty {
                    detailParts.append("Flags: \(warning.qualityFlags.joined(separator: ", "))")
                }
                let detail = detailParts.isEmpty ? warning.message : detailParts.joined(separator: " | ")
                issues.append(
                    ReliabilityIssue(
                        id: "metric-\(metricName)",
                        title: "Low confidence: \(displayName)",
                        detail: detail,
                        severity: warning.severity,
                        priority: 0,
                        contextFields: warning.contextFields
                    )
                )
                continue
            }

            issues.append(
                ReliabilityIssue(
                    id: "warning-\(warning.code)-\(warning.message)",
                    title: warning.code,
                    detail: warning.message,
                    severity: warning.severity,
                    priority: warningPriority(warning),
                    contextFields: warning.contextFields
                )
            )
        }

        for card in metricCards where card.confidenceScore < 0.45 {
            if metricWarningNames.contains(card.metricName) {
                continue
            }
            issues.append(
                ReliabilityIssue(
                    id: "metric-fallback-\(card.metricName)",
                    title: "Low confidence: \(card.displayName)",
                    detail: String(format: "Confidence %.2f | Coverage %.0f%%", card.confidenceScore, card.coverage * 100.0),
                    severity: .warning,
                    priority: 1,
                    contextFields: [
                        WarningContextField(key: "metric", value: card.metricName),
                        WarningContextField(key: "confidence_score", value: String(format: "%.3f", card.confidenceScore)),
                        WarningContextField(key: "coverage", value: String(format: "%.3f", card.coverage)),
                        WarningContextField(key: "quality_flags", value: "[\(card.qualityFlags.joined(separator: ", "))]"),
                    ]
                )
            )
        }

        return issues.sorted { lhs, rhs in
            if lhs.priority == rhs.priority {
                return lhs.title < rhs.title
            }
            return lhs.priority < rhs.priority
        }
    }

    func prepareCameraIfNeeded() async {
        do {
            try await captureService.prepareSessionIfNeeded()
            statusText = "Camera ready"
        } catch {
            errorText = String(describing: error)
            statusText = "Camera unavailable"
        }
    }

    func refreshServerHealth() async {
        isCheckingServerHealth = true
        defer { isCheckingServerHealth = false }

        do {
            let health = try await apiClient.checkServerHealth()
            serverHealthStatusText = health.status
            serverHealthServiceVersion = "\(health.service) \(health.version)"
            serverHealthLastChecked = Date()
        } catch {
            serverHealthStatusText = "unreachable"
            serverHealthServiceVersion = ""
            serverHealthLastChecked = Date()
        }
    }

    func startRecording() {
        do {
            recordedPoseFrames = []
            recordedPoseFrameCount = 0
            latestPoseRecordingURL = nil
            latestSessionManifestURL = nil
            latestArtifactUploadCount = 0
            metricQualityCards = []
            primaryWarnings = []
            infoWarnings = []
            topReliabilityIssues = []
            reliabilityIssueOverflowCount = 0
            recordingPoseStartTimestampSec = nil
            releaseFrameCandidate = nil
            ballTrackingSource = "none"
            ballTracker.reset()
            try captureService.startRecording()
            isRecording = true
            statusText = "Recording"
            errorText = nil
        } catch {
            errorText = String(describing: error)
            statusText = "Failed to start recording"
        }
    }

    func stopRecordingAndAnalyze() async {
        do {
            let url = try await captureService.stopRecording()
            isRecording = false
            recordingPoseStartTimestampSec = nil
            var poseURL: URL?
            do {
                poseURL = try PoseRecordingWriter.write(frames: recordedPoseFrames, sourceVideoURL: url)
                latestPoseRecordingURL = poseURL
            } catch {
                errorText = "Pose recording write failed: \(String(describing: error))"
            }

            var manifest: SessionArtifactManifest?
            var artifactURLs: [URL] = []
            do {
                let written = try SessionArtifactManifestWriter.write(
                    sourceVideoURL: url,
                    poseRecordingURL: poseURL,
                    recordedPoseFrameCount: recordedPoseFrameCount,
                    releaseFrameCandidate: releaseFrameCandidate,
                    ballTrackingConfidence: ballTrackingConfidence,
                    ballTrackingSource: ballTrackingSource
                )
                manifest = written.manifest
                latestSessionManifestURL = written.manifestURL
                artifactURLs.append(written.manifestURL)
            } catch {
                errorText = "Manifest write failed: \(String(describing: error))"
            }

            if let poseURL {
                artifactURLs.append(poseURL)
            }

            statusText = "Uploading recording"
            await uploadAndAnalyze(videoURL: url, sessionMetadata: manifest, artifactURLs: artifactURLs)
        } catch {
            isRecording = false
            recordingPoseStartTimestampSec = nil
            errorText = String(describing: error)
            statusText = "Failed to stop recording"
        }
    }

    func bootstrapUserIfNeeded() async {
        guard user == nil else { return }
        isBusy = true
        defer { isBusy = false }

        do {
            let created = try await apiClient.createUser(
                UserCreateRequest(
                    name: "Scaffold User",
                    heightCm: 183,
                    handedness: .right,
                    weightKg: 84
                )
            )
            user = created
            statusText = "User ready"
        } catch {
            errorText = String(describing: error)
            statusText = "Failed to create user"
        }
    }

    func uploadAndAnalyze(
        videoData: Data,
        sessionMetadata: SessionArtifactManifest? = nil,
        artifactURLs: [URL] = []
    ) async {
        guard let user else {
            statusText = "Create user first"
            return
        }

        isBusy = true
        errorText = nil

        do {
            statusText = "Uploading"
            let uploaded = try await apiClient.uploadSession(
                userId: user.id,
                videoData: videoData,
                sessionMetadata: sessionMetadata
            )

            if !artifactURLs.isEmpty {
                statusText = "Uploading artifacts"
                let artifactResponse = try await apiClient.uploadSessionArtifacts(
                    sessionId: uploaded.id,
                    artifactURLs: artifactURLs
                )
                latestArtifactUploadCount = artifactResponse.uploadedCount
            }

            statusText = "Queueing analysis"
            _ = try await apiClient.analyzeSession(sessionId: uploaded.id, fidelity: .quick)

            statusText = "Polling status"
            session = try await pollSessionUntilFinished(sessionId: uploaded.id)
            statusText = "Done"
        } catch {
            errorText = String(describing: error)
            statusText = "Error"
        }

        isBusy = false
    }

    func uploadAndAnalyze(
        videoURL: URL,
        sessionMetadata: SessionArtifactManifest? = nil,
        artifactURLs: [URL] = []
    ) async {
        do {
            let data = try Data(contentsOf: videoURL)
            await uploadAndAnalyze(videoData: data, sessionMetadata: sessionMetadata, artifactURLs: artifactURLs)
            try? FileManager.default.removeItem(at: videoURL)
        } catch {
            errorText = String(describing: error)
            statusText = "Failed to read recording"
        }
    }

    private func pollSessionUntilFinished(sessionId: String) async throws -> SessionDetailResponse {
        var attempts = 0
        while attempts < 40 {
            let detail = try await apiClient.getSession(sessionId: sessionId)
            if detail.status == .completed || detail.status == .failed {
                return detail
            }
            attempts += 1
            try await Task.sleep(nanoseconds: 300_000_000)
        }
        return try await apiClient.getSession(sessionId: sessionId)
    }
}
