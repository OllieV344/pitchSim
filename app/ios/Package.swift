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
    ],
    targets: [
        .target(
            name: "PitchSimScaffold",
            path: "PitchSimScaffold",
            exclude: [
                "Support/Info.plist",
                "Support/Info.xtool.plist",
            ]
        ),
    ],
    swiftLanguageModes: [
        .v5,
    ]
)
