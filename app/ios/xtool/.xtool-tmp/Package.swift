// swift-tools-version: 6.0
import PackageDescription
let package = Package(
    name: "PitchSimScaffold-Builder",
    platforms: [
        .iOS("17.0"),
    ],
    dependencies: [
        .package(name: "RootPackage", path: "../.."),
    ],
    targets: [
        .executableTarget(
    name: "PitchSimScaffold-App",
    dependencies: [
        .product(name: "PitchSimScaffold", package: "RootPackage"),
    ],
    linkerSettings: [
    .unsafeFlags([
        "-Xlinker", "-rpath", "-Xlinker", "@executable_path/Frameworks",
    ]),
]
)
    ]
)
