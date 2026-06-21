import SwiftUI

@main
struct PitchSimScaffoldApp: App {
    @StateObject private var captureService = VideoCaptureService()

    var body: some Scene {
        WindowGroup {
            ContentView(
                viewModel: SessionFlowViewModel(
                    apiClient: PitchSimAPIClient(baseURL: AppConfig.apiBaseURL),
                    captureService: captureService
                )
            )
        }
    }
}

private enum AppConfig {
    private static let infoKey = "PitchSimAPIBaseURL"
    private static let fallback = "http://127.0.0.1:8000"

    static var apiBaseURL: URL {
        if
            let configured = Bundle.main.object(forInfoDictionaryKey: infoKey) as? String,
            let url = URL(string: configured),
            !configured.isEmpty
        {
            return url
        }

        return URL(string: fallback)!
    }
}
