import Foundation

struct UserProfile: Codable {
    let name: String
    let heightCm: Double
    let handedness: Handedness
    let weightKg: Double?
    let sex: Sex?
}

final class ProfileStore {
    private static let profileKey = "com.pitchsim.userProfile"

    static func save(_ profile: UserProfile) {
        guard let data = try? JSONEncoder().encode(profile) else { return }
        UserDefaults.standard.set(data, forKey: profileKey)
    }

    static func load() -> UserProfile? {
        guard let data = UserDefaults.standard.data(forKey: profileKey) else { return nil }
        return try? JSONDecoder().decode(UserProfile.self, from: data)
    }

    static func clear() {
        UserDefaults.standard.removeObject(forKey: profileKey)
    }
}
