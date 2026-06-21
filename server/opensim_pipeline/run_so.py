import argparse
import sys
from pathlib import Path

import opensim as osim


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run OpenSim Static Optimization")
    parser.add_argument("--model", required=True, help="Path to scaled .osim model")
    parser.add_argument("--ik-mot", required=True, help="Path to IK .mot motion file")
    parser.add_argument("--output", required=True, help="Path for SO .sto output")
    parser.add_argument("--id-sto", default=None, help="Optional path to ID .sto for activation tracking")
    return parser.parse_args(argv)


def run_so(model_path: Path, ik_mot_path: Path, output_path: Path, id_sto_path: Path | None = None) -> None:
    _ = id_sto_path
    model = osim.Model(str(model_path))
    model.initSystem()

    so_tool = osim.StaticOptimization()
    so_tool.setModel(model)
    so_tool.setCoordinatesFileName(str(ik_mot_path))
    so_tool.setOutputDir(str(output_path.parent))
    so_tool.setOutputFileName(str(output_path.name))

    time_range = model.getTimeRange()
    so_tool.setStartTime(time_range[0])
    so_tool.setEndTime(time_range[1])

    so_tool.run()


def main() -> None:
    args = parse_args()
    model_path = Path(args.model)
    ik_mot_path = Path(args.ik_mot)
    output_path = Path(args.output)
    id_sto_path = Path(args.id_sto) if args.id_sto else None
    try:
        run_so(model_path, ik_mot_path, output_path, id_sto_path)
        print(f"SO results written to {output_path}")
    except Exception as exc:
        print(f"Error running SO: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
