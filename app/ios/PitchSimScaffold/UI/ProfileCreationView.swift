import SwiftUI

struct ProfileCreationView: View {
    @State private var name = ""
    @State private var heightCm = ""
    @State private var handedness: Handedness = .right
    @State private var weightKg = ""
    @State private var sex: Sex?
    @State private var showingValidationError = false
    @State private var validationErrorMessage = ""

    let onSave: (UserProfile) -> Void
    let onCancel: () -> Void
    var existingProfile: UserProfile?

    private var isEditing: Bool { existingProfile != nil }

    var body: some View {
        NavigationStack {
            Form {
                Section("Basic Info") {
                    TextField("Name", text: $name)

                    HStack {
                        Text("Height (cm)")
                        Spacer()
                        TextField("e.g. 183", text: $heightCm)
                            .keyboardType(.decimalPad)
                            .multilineTextAlignment(.trailing)
                            .frame(width: 100)
                    }

                    Picker("Handedness", selection: $handedness) {
                        Text("Right").tag(Handedness.right)
                        Text("Left").tag(Handedness.left)
                    }
                }

                Section("Optional") {
                    HStack {
                        Text("Weight (kg)")
                        Spacer()
                        TextField("e.g. 84", text: $weightKg)
                            .keyboardType(.decimalPad)
                            .multilineTextAlignment(.trailing)
                            .frame(width: 100)
                    }

                    Picker("Sex", selection: $sex) {
                        Text("Not specified").tag(nil as Sex?)
                        Text("Male").tag(Sex?.some(.male))
                        Text("Female").tag(Sex?.some(.female))
                    }
                }

                if showingValidationError {
                    Text(validationErrorMessage)
                        .foregroundStyle(.red)
                        .font(.caption)
                }
            }
            .navigationTitle(isEditing ? "Edit Profile" : "Create Profile")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { onCancel() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button(isEditing ? "Save" : "Save") { saveProfile() }
                        .bold()
                }
            }
            .onAppear {
                if let profile = existingProfile {
                    name = profile.name
                    heightCm = String(format: "%.0f", profile.heightCm)
                    handedness = profile.handedness
                    if let w = profile.weightKg {
                        weightKg = String(format: "%.0f", w)
                    }
                    sex = profile.sex
                }
            }
        }
    }

    private func saveProfile() {
        let trimmedName = name.trimmingCharacters(in: .whitespaces)
        guard !trimmedName.isEmpty else {
            validationErrorMessage = "Name is required"
            showingValidationError = true
            return
        }

        guard let heightValue = Double(heightCm), heightValue > 0 else {
            validationErrorMessage = "Enter a valid height in cm"
            showingValidationError = true
            return
        }

        let weightValue = parsedWeightKg()
        let profile = UserProfile(
            name: trimmedName,
            heightCm: heightValue,
            handedness: handedness,
            weightKg: weightValue,
            sex: sex
        )
        onSave(profile)
    }

    private func parsedWeightKg() -> Double? {
        let trimmed = weightKg.trimmingCharacters(in: .whitespaces)
        guard !trimmed.isEmpty else { return nil }
        return Double(trimmed)
    }
}
