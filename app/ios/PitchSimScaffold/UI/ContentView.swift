import Foundation
import SwiftUI

struct ContentView: View {
    @StateObject var viewModel: SessionFlowViewModel
    @State private var showInfoWarnings = false
    @State private var expandedReliabilityIssueIDs: Set<String> = []

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                Text("PitchSim Scaffold")
                    .font(.title2)
                    .bold()

                ZStack {
                    CameraPreviewView(session: viewModel.captureService.captureSession)
                    PoseOverlayView(frame: viewModel.poseFrame)
                    BallOverlayView(
                        normalizedPoint: viewModel.ballOverlayPoint,
                        releaseFrameCandidate: viewModel.releaseFrameCandidate,
                        confidence: viewModel.ballTrackingConfidence
                    )
                }
                .frame(height: 280)
                .clipShape(RoundedRectangle(cornerRadius: 12))

                Text("Pose joints tracked: \(viewModel.poseFrame.joints.count)")
                    .font(.footnote)

                Text(String(format: "Ball tracking confidence: %.2f", viewModel.ballTrackingConfidence))
                    .font(.footnote)

                Text("Ball tracking source: \(viewModel.ballTrackingSource)")
                    .font(.footnote)

                if let releaseFrameCandidate = viewModel.releaseFrameCandidate {
                    Text("Release frame candidate: \(releaseFrameCandidate)")
                        .font(.footnote)
                }

                Text("Recorded pose frames: \(viewModel.recordedPoseFrameCount)")
                    .font(.footnote)

                if let poseURL = viewModel.latestPoseRecordingURL {
                    Text("Pose JSON: \(poseURL.lastPathComponent)")
                        .font(.footnote)
                }

                if let manifestURL = viewModel.latestSessionManifestURL {
                    Text("Manifest JSON: \(manifestURL.lastPathComponent)")
                        .font(.footnote)
                }

                if viewModel.latestArtifactUploadCount > 0 {
                    Text("Uploaded artifacts: \(viewModel.latestArtifactUploadCount)")
                        .font(.footnote)
                }

                Text("Status: \(viewModel.statusText)")

                VStack(alignment: .leading, spacing: 4) {
                    Text("Server health: \(viewModel.serverHealthStatusText)")
                        .font(.footnote)

                    if !viewModel.serverHealthServiceVersion.isEmpty {
                        Text("Service: \(viewModel.serverHealthServiceVersion)")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }

                    if let checkedAt = viewModel.serverHealthLastChecked {
                        Text("Last check: \(Self.healthDateFormatter.string(from: checkedAt))")
                            .font(.caption2)
                            .foregroundStyle(.secondary)
                    }
                }

                if let user = viewModel.user {
                    Text("User: \(user.name) (\(user.id))")
                        .font(.footnote)
                }

                if let session = viewModel.session {
                    Text("Session: \(session.id)")
                        .font(.footnote)
                    Text("Session status: \(session.status.rawValue)")
                        .font(.footnote)
                }

                if !viewModel.metricQualityCards.isEmpty {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Metric Confidence")
                            .font(.headline)

                        ForEach(viewModel.metricQualityCards) { metric in
                            MetricQualityCardView(metric: metric)
                        }
                    }
                }

                if !viewModel.topReliabilityIssues.isEmpty {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Top Reliability Issues")
                            .font(.headline)

                        ForEach(viewModel.topReliabilityIssues) { issue in
                            ReliabilityIssueRow(
                                issue: issue,
                                isExpanded: expandedReliabilityIssueIDs.contains(issue.id),
                                onToggleExpand: {
                                    toggleIssueExpansion(issue.id)
                                }
                            )
                        }

                        if viewModel.reliabilityIssueOverflowCount > 0 {
                            Text("+\(viewModel.reliabilityIssueOverflowCount) additional issue(s) in warnings below")
                                .font(.caption2)
                                .foregroundStyle(.secondary)
                        }
                    }
                }

                if !viewModel.primaryWarnings.isEmpty || !viewModel.infoWarnings.isEmpty {
                    VStack(alignment: .leading, spacing: 6) {
                        Text("Analysis Warnings")
                            .font(.headline)

                        ForEach(viewModel.primaryWarnings) { warning in
                            Text("\(warning.code): \(warning.message)")
                                .font(.caption)
                                .foregroundStyle(.orange)
                        }

                        if !viewModel.infoWarnings.isEmpty {
                            Button(showInfoWarnings ? "Hide Info Warnings" : "Show Info Warnings (\(viewModel.infoWarnings.count))") {
                                showInfoWarnings.toggle()
                            }
                            .buttonStyle(.bordered)

                            if showInfoWarnings {
                                ForEach(viewModel.infoWarnings) { warning in
                                    Text("\(warning.code): \(warning.message)")
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                }
                            }
                        }
                    }
                }

                if let error = viewModel.errorText {
                    Text("Error: \(error)")
                        .foregroundStyle(.red)
                        .font(.footnote)
                }

                HStack {
                    Button("Create User") {
                        Task { await viewModel.bootstrapUserIfNeeded() }
                    }
                    .buttonStyle(.bordered)

                    Button(viewModel.isRecording ? "Stop + Analyze" : "Start Recording") {
                        Task {
                            if viewModel.isRecording {
                                await viewModel.stopRecordingAndAnalyze()
                            } else {
                                viewModel.startRecording()
                            }
                        }
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(viewModel.isBusy)
                }

                Button("Upload Fake Clip") {
                    Task {
                        let fakeVideo = Data(repeating: 48, count: 50_000)
                        await viewModel.uploadAndAnalyze(videoData: fakeVideo)
                    }
                }
                .buttonStyle(.bordered)
                .disabled(viewModel.isBusy)

                Button(viewModel.isCheckingServerHealth ? "Checking Health..." : "Check Server Health") {
                    Task { await viewModel.refreshServerHealth() }
                }
                .buttonStyle(.bordered)
                .disabled(viewModel.isCheckingServerHealth)
            }
            .padding()
        }
        .task {
            await viewModel.prepareCameraIfNeeded()
            await viewModel.refreshServerHealth()
        }
        .onChange(of: viewModel.session?.id) { _ in
            showInfoWarnings = false
            expandedReliabilityIssueIDs = []
        }
    }

    private func toggleIssueExpansion(_ issueID: String) {
        if expandedReliabilityIssueIDs.contains(issueID) {
            expandedReliabilityIssueIDs.remove(issueID)
        } else {
            expandedReliabilityIssueIDs.insert(issueID)
        }
    }

    private static let healthDateFormatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.dateStyle = .none
        formatter.timeStyle = .medium
        return formatter
    }()
}

private struct MetricQualityCardView: View {
    let metric: MetricQualityCard

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .center) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(metric.displayName)
                        .font(.subheadline)
                        .bold()

                    Text("Value: \(metric.metricValue)")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }

                Spacer()

                MetricConfidenceBadge(metric: metric)
            }

            Text(String(format: "Coverage: %.0f%%", metric.coverage * 100.0))
                .font(.caption2)
                .foregroundStyle(.secondary)

            Text(metric.interpretationLine)
                .font(.caption2)
                .foregroundStyle(.secondary)

            Text(metric.meaning)
                .font(.caption2)
                .foregroundStyle(.secondary)

            if !(metric.qualityFlags.count == 1 && metric.qualityFlags.first == "ok") {
                Text("Flags: \(metric.qualityFlags.joined(separator: ", "))")
                    .font(.caption2)
                    .foregroundStyle(.orange)
            }
        }
        .padding(10)
        .background(.thinMaterial, in: RoundedRectangle(cornerRadius: 10))
    }
}

private struct ReliabilityIssueRow: View {
    let issue: ReliabilityIssue
    let isExpanded: Bool
    let onToggleExpand: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text(issue.title)
                    .font(.caption)
                    .bold()
                    .foregroundStyle(severityColor(issue.severity))

                Spacer()

                Button(isExpanded ? "Hide details" : "Show details") {
                    onToggleExpand()
                }
                .buttonStyle(.bordered)
                .font(.caption2)
            }

            Text(issue.detail)
                .font(.caption2)
                .foregroundStyle(.secondary)

            if isExpanded {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Raw context")
                        .font(.caption2)
                        .bold()
                        .foregroundStyle(.secondary)

                    if issue.contextFields.isEmpty {
                        Text("No context fields available")
                            .font(.caption2)
                            .foregroundStyle(.secondary)
                    } else {
                        ForEach(issue.contextFields) { field in
                            Text("\(field.key): \(field.value)")
                                .font(.caption2)
                                .foregroundStyle(.secondary)
                        }
                    }
                }
            }
        }
        .padding(8)
        .background(.thinMaterial, in: RoundedRectangle(cornerRadius: 8))
    }

    private func severityColor(_ severity: AnalysisWarningSeverity) -> Color {
        switch severity {
        case .error:
            return .red
        case .warning:
            return .orange
        case .info:
            return .blue
        case .unknown:
            return .secondary
        }
    }
}

private struct MetricConfidenceBadge: View {
    let metric: MetricQualityCard

    var body: some View {
        Text(String(format: "%@ %.2f", metric.confidenceBand.label, metric.confidenceScore))
            .font(.caption2)
            .bold()
            .padding(.horizontal, 8)
            .padding(.vertical, 4)
            .foregroundStyle(.white)
            .background(metric.confidenceBand.color, in: Capsule())
    }
}
