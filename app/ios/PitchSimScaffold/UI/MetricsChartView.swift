import Charts
import SwiftUI

struct MetricsChartView: View {
    let angleSamples: [AngleSample]
    let velocitySamples: [AngleSample]?
    let eventFrames: [String: Double]
    let title: String

    var body: some View {
        VStack(alignment: .leading) {
            Text(title).font(.caption)
            Chart {
                ForEach(angleSamples) { sample in
                    LineMark(
                        x: .value("Time", sample.timestampSec),
                        y: .value("Angle", sample.angleDeg)
                    )
                    .foregroundStyle(.blue)
                }
                if let velocitySamples {
                    ForEach(velocitySamples) { sample in
                        LineMark(
                            x: .value("Time", sample.timestampSec),
                            y: .value("Velocity", sample.angleDeg)
                        )
                        .foregroundStyle(.orange.opacity(0.6))
                    }
                }
                ForEach(Array(eventFrames.keys), id: \.self) { event in
                    if let ts = eventFrames[event] {
                        RuleMark(x: .value("Event", ts))
                            .foregroundStyle(.red)
                            .annotation(position: .top) {
                                Text(event).font(.caption2).foregroundStyle(.red)
                            }
                    }
                }
            }
            .frame(height: 120)
        }
    }
}
