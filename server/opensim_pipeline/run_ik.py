import argparse
import json
import sys
from pathlib import Path

import opensim as osim


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run OpenSim Inverse Kinematics")
    parser.add_argument("--model", required=True, help="Path to scaled .osim model")
    parser.add_argument("--trc", required=True, help="Path to TRC marker trajectory file")
    parser.add_argument("--output", required=True, help="Path for IK .mot output")
    parser.add_argument("--weights-json", default=None, help="Optional path to marker weight JSON")
    return parser.parse_args(argv)


def run_ik(model_path: Path, trc_path: Path, output_path: Path, weights_path: Path | None = None) -> None:
    model = osim.Model(str(model_path))
    model.initSystem()

    ik_tool = osim.InverseKinematicsTool()
    ik_tool.setModel(model)
    ik_tool.setMarkerDataFileName(str(trc_path))
    ik_tool.setOutputMotionFileName(str(output_path))

    if weights_path and weights_path.exists():
        weights = json.loads(weights_path.read_text(encoding="utf-8"))
        marker_weights = osim.MarkerWeights()
        for marker_name, weight in weights.items():
            marker_weights.cloneAndAppend(osim.MarkerWeight(marker_name, float(weight)))
        ik_tool.set_marker_weights(marker_weights)

    time_range = model.getTimeRange()
    ik_tool.setStartTime(time_range[0])
    ik_tool.setEndTime(time_range[1])

    ik_tool.run()


def main() -> None:
    args = parse_args()
    model_path = Path(args.model)
    trc_path = Path(args.trc)
    output_path = Path(args.output)
    weights_path = Path(args.weights_json) if args.weights_json else None
    try:
        run_ik(model_path, trc_path, output_path, weights_path)
        print(f"IK results written to {output_path}")
    except Exception as exc:
        print(f"Error running IK: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
