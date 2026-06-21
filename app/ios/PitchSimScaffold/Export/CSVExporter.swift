import Foundation

struct CSVExporter {
    private static let numberFormatter: NumberFormatter = {
        let fmt = NumberFormatter()
        fmt.minimumFractionDigits = 4
        fmt.maximumFractionDigits = 4
        fmt.decimalSeparator = "."
        fmt.usesGroupingSeparator = false
        return fmt
    }()

    private static func format(_ value: Double) -> String {
        numberFormatter.string(from: NSNumber(value: value)) ?? String(format: "%.4f", value)
    }

    private static func format(_ value: Float) -> String {
        format(Double(value))
    }

    private static func csvEscape(_ value: String) -> String {
        if value.contains(",") || value.contains("\"") || value.contains("\n") {
            return "\"\(value.replacingOccurrences(of: "\"", with: "\"\""))\""
        }
        return value
    }

    private static func nearestSample(
        samples: [AngleSample],
        at timestamp: Double,
        tolerance: Double = 0.05
    ) -> AngleSample? {
        guard !samples.isEmpty else { return nil }
        let closest = samples.min { abs($0.timestampSec - timestamp) < abs($1.timestampSec - timestamp) }!
        guard abs(closest.timestampSec - timestamp) <= tolerance else { return nil }
        return closest
    }

    /// Export joint angle timeseries as CSV string.
    /// Columns: timestamp_sec, angleName1, angleName2, ..., velocityName1, velocityName2, ..., is_event1, is_event2, ...
    static func exportAngleTimeseries(
        angleSamples: [String: [AngleSample]],
        velocitySamples: [String: [AngleSample]],
        eventFrames: [String: Double]
    ) -> String {
        let angleKeys = angleSamples.keys.sorted()
        let velocityKeys = velocitySamples.keys.sorted()
        let eventKeys = eventFrames.keys.sorted()

        var timestampSet = Set<Double>()
        for samples in angleSamples.values {
            for sample in samples {
                timestampSet.insert(sample.timestampSec)
            }
        }
        for samples in velocitySamples.values {
            for sample in samples {
                timestampSet.insert(sample.timestampSec)
            }
        }
        let sortedTimestamps = timestampSet.sorted()

        var headerParts = ["timestamp_sec"]
        for key in angleKeys {
            headerParts.append(csvEscape(key))
        }
        for key in velocityKeys {
            headerParts.append(csvEscape(key))
        }
        for event in eventKeys {
            headerParts.append("is_\(csvEscape(event.lowercased().replacingOccurrences(of: " ", with: "_")))")
        }

        var lines = [headerParts.joined(separator: ",")]
        let eventMatchingTolerance: Double = 0.02

        for ts in sortedTimestamps {
            var rowParts = [format(ts)]

            for key in angleKeys {
                if let samples = angleSamples[key],
                   let sample = nearestSample(samples: samples, at: ts) {
                    rowParts.append(format(sample.angleDeg))
                } else {
                    rowParts.append("")
                }
            }

            for key in velocityKeys {
                if let samples = velocitySamples[key],
                   let sample = nearestSample(samples: samples, at: ts) {
                    rowParts.append(format(sample.angleDeg))
                } else {
                    rowParts.append("")
                }
            }

            for event in eventKeys {
                if let eventTs = eventFrames[event], abs(ts - eventTs) < eventMatchingTolerance {
                    rowParts.append("1")
                } else {
                    rowParts.append("0")
                }
            }

            lines.append(rowParts.joined(separator: ","))
        }

        return lines.joined(separator: "\n")
    }

    /// Export metrics summary as CSV string.
    /// One row per angle with peak velocity, range of motion, and angle values at known events.
    static func exportMetricsSummary(
        angleSamples: [String: [AngleSample]],
        velocitySamples: [String: [AngleSample]],
        eventFrames: [String: Double]
    ) -> String {
        let angleKeys = angleSamples.keys.sorted()
        let eventKeys = eventFrames.keys.sorted()

        var headerParts = ["event", "timestamp_sec", "peak_velocity", "rom"]
        for event in eventKeys {
            headerParts.append("angle_at_\(csvEscape(event.lowercased()))")
        }

        var lines = [headerParts.joined(separator: ",")]

        for key in angleKeys {
            guard let samples = angleSamples[key], !samples.isEmpty else { continue }

            let minAngle = samples.min(by: { $0.angleDeg < $1.angleDeg })!.angleDeg
            let maxAngle = samples.max(by: { $0.angleDeg < $1.angleDeg })!.angleDeg
            let rom = Double(maxAngle - minAngle)

            var peakVelocity: Double = 0
            if let velSamples = velocitySamples[key], !velSamples.isEmpty {
                peakVelocity = Double(velSamples.max(by: { abs($0.angleDeg) < abs($1.angleDeg) })!.angleDeg)
            }

            let timestamp = samples.last!.timestampSec

            var rowParts = [csvEscape(key), format(timestamp), format(peakVelocity), format(rom)]

            for event in eventKeys {
                if let eventTs = eventFrames[event],
                   let sample = nearestSample(samples: samples, at: eventTs) {
                    rowParts.append(format(sample.angleDeg))
                } else {
                    rowParts.append("")
                }
            }

            lines.append(rowParts.joined(separator: ","))
        }

        return lines.joined(separator: "\n")
    }

    /// Write CSV string to a temp file and return its URL.
    @discardableResult
    static func writeToTempFile(_ csv: String, filename: String) -> URL {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(filename)
        try? csv.write(to: url, atomically: true, encoding: .utf8)
        return url
    }
}
