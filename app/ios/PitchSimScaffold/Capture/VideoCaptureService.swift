import AVFoundation
import Foundation

enum VideoCaptureError: Error {
    case permissionDenied
    case cameraUnavailable
    case cannotAddInput
    case cannotAddOutput
    case notRecording
    case recordingCancelled
}

final class VideoCaptureService: NSObject, ObservableObject {
    @Published private(set) var isConfigured = false
    @Published private(set) var isRunning = false
    @Published private(set) var isRecording = false

    let captureSession = AVCaptureSession()
    let poseEstimator = VisionPoseEstimator()

    private let sessionQueue = DispatchQueue(label: "pitchsim.capture.session")
    private let videoDataOutputQueue = DispatchQueue(label: "pitchsim.capture.video.frames")
    private let movieOutput = AVCaptureMovieFileOutput()
    private let videoDataOutput = AVCaptureVideoDataOutput()
    private var recordingContinuation: CheckedContinuation<URL, Error>?

    func prepareSessionIfNeeded() async throws {
        guard await requestVideoPermission() else {
            throw VideoCaptureError.permissionDenied
        }

        if !isConfigured {
            try await configureSession()
        }
        try await startSessionIfNeeded()
    }

    func startRecording() throws {
        guard isConfigured else {
            throw VideoCaptureError.cameraUnavailable
        }
        if movieOutput.isRecording {
            return
        }

        let url = Self.makeTempMovieURL()
        movieOutput.startRecording(to: url, recordingDelegate: self)
        isRecording = true
    }

    func stopRecording() async throws -> URL {
        guard movieOutput.isRecording else {
            throw VideoCaptureError.notRecording
        }

        return try await withCheckedThrowingContinuation { continuation in
            self.recordingContinuation = continuation
            self.movieOutput.stopRecording()
        }
    }

    private func requestVideoPermission() async -> Bool {
        let status = AVCaptureDevice.authorizationStatus(for: .video)
        switch status {
        case .authorized:
            return true
        case .notDetermined:
            return await withCheckedContinuation { continuation in
                AVCaptureDevice.requestAccess(for: .video) { granted in
                    continuation.resume(returning: granted)
                }
            }
        default:
            return false
        }
    }

    private func configureSession() async throws {
        try await withCheckedThrowingContinuation { continuation in
            sessionQueue.async {
                do {
                    self.captureSession.beginConfiguration()
                    self.captureSession.sessionPreset = .high

                    guard let device = AVCaptureDevice.default(
                        .builtInWideAngleCamera,
                        for: .video,
                        position: .back
                    ) else {
                        throw VideoCaptureError.cameraUnavailable
                    }

                    let input = try AVCaptureDeviceInput(device: device)

                    if self.captureSession.canAddInput(input) {
                        self.captureSession.addInput(input)
                    } else {
                        throw VideoCaptureError.cannotAddInput
                    }

                    if self.captureSession.canAddOutput(self.movieOutput) {
                        self.captureSession.addOutput(self.movieOutput)
                    } else {
                        throw VideoCaptureError.cannotAddOutput
                    }

                    self.videoDataOutput.alwaysDiscardsLateVideoFrames = true
                    self.videoDataOutput.videoSettings = [
                        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA
                    ]
                    self.videoDataOutput.setSampleBufferDelegate(self.poseEstimator, queue: self.videoDataOutputQueue)

                    if self.captureSession.canAddOutput(self.videoDataOutput) {
                        self.captureSession.addOutput(self.videoDataOutput)
                    } else {
                        throw VideoCaptureError.cannotAddOutput
                    }

                    if let connection = self.videoDataOutput.connection(with: .video),
                       connection.isVideoOrientationSupported {
                        connection.videoOrientation = .portrait
                    }

                    self.captureSession.commitConfiguration()

                    Task { @MainActor in
                        self.isConfigured = true
                    }
                    continuation.resume(returning: ())
                } catch {
                    self.captureSession.commitConfiguration()
                    continuation.resume(throwing: error)
                }
            }
        }
    }

    private func startSessionIfNeeded() async throws {
        try await withCheckedThrowingContinuation { continuation in
            sessionQueue.async {
                if !self.captureSession.isRunning {
                    self.captureSession.startRunning()
                }
                Task { @MainActor in
                    self.isRunning = true
                }
                continuation.resume(returning: ())
            }
        }
    }

    private static func makeTempMovieURL() -> URL {
        let directory = FileManager.default.temporaryDirectory
        return directory.appendingPathComponent("pitchsim_\(UUID().uuidString).mov")
    }
}

extension VideoCaptureService: AVCaptureFileOutputRecordingDelegate {
    func fileOutput(
        _ output: AVCaptureFileOutput,
        didFinishRecordingTo outputFileURL: URL,
        from connections: [AVCaptureConnection],
        error: Error?
    ) {
        Task { @MainActor in
            self.isRecording = false
            let continuation = self.recordingContinuation
            self.recordingContinuation = nil

            if let error {
                continuation?.resume(throwing: error)
                return
            }

            if FileManager.default.fileExists(atPath: outputFileURL.path) {
                continuation?.resume(returning: outputFileURL)
            } else {
                continuation?.resume(throwing: VideoCaptureError.recordingCancelled)
            }
        }
    }
}
