// swift-tools-version: 6.0

import PackageDescription

let package = Package(
    name: "PitchSimScaffold",
    platforms: [
        .iOS(.v17),
    ],
    products: [
        .library(
            name: "PitchSimScaffold",
            targets: ["PitchSimScaffold"]
        ),
        .library(
            name: "PitchSimKinematics",
            targets: ["PitchSimKinematics"]
        ),
    ],
    targets: [
        .target(
            name: "PitchSimScaffold",
            dependencies: ["PitchSimKinematics"],
            path: "PitchSimScaffold",
            exclude: [
                "Support/Info.plist",
                "Support/Info.xtool.plist",
            ]
        ),
        .target(
            name: "PitchSimKinematics"
        ),
    ],
    swiftLanguageModes: [
        .v5,
    ]
)
