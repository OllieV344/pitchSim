import argparse
import sys
from pathlib import Path

import opensim as osim


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run OpenSim Inverse Dynamics")
    parser.add_argument("--model", required=True, help="Path to scaled .osim model")
    parser.add_argument("--ik-mot", required=True, help="Path to IK .mot motion file")
    parser.add_argument("--output", required=True, help="Path for ID .sto output")
    parser.add_argument("--grf-xml", default=None, help="Optional path to GRF XML settings")
    return parser.parse_args(argv)


def run_id(model_path: Path, ik_mot_path: Path, output_path: Path, grf_xml_path: Path | None = None) -> None:
    model = osim.Model(str(model_path))
    model.initSystem()

    id_tool = osim.InverseDynamicsTool()
    id_tool.setModel(model)
    id_tool.setCoordinatesFileName(str(ik_mot_path))
    id_tool.setOutputGenForceFileName(str(output_path))

    time_range = model.getTimeRange()
    id_tool.setStartTime(time_range[0])
    id_tool.setEndTime(time_range[1])

    if grf_xml_path and grf_xml_path.exists():
        id_tool.setExternalLoadsFileName(str(grf_xml_path))

    id_tool.run()


def main() -> None:
    args = parse_args()
    model_path = Path(args.model)
    ik_mot_path = Path(args.ik_mot)
    output_path = Path(args.output)
    grf_xml_path = Path(args.grf_xml) if args.grf_xml else None
    try:
        run_id(model_path, ik_mot_path, output_path, grf_xml_path)
        print(f"ID results written to {output_path}")
    except Exception as exc:
        print(f"Error running ID: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
