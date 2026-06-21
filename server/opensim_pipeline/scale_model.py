import argparse
import json
import sys
from pathlib import Path

import opensim as osim


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scale an OpenSim model to subject anthropometrics")
    parser.add_argument("--model", required=True, help="Path to generic .osim model (e.g. Rajagopal2016.osim)")
    parser.add_argument("--scale-json", required=True, help="Path to JSON with anthropometric data")
    parser.add_argument("--output", required=True, help="Path for scaled .osim output")
    return parser.parse_args(argv)


def compute_scale_factors(scale_config: dict) -> dict[str, float]:
    height_cm = scale_config.get("height_cm", 175.0)
    reference_height_cm = 175.0
    overall_scale = height_cm / reference_height_cm
    segment_lengths = scale_config.get("segment_lengths_cm", {})
    if segment_lengths:
        body_scale_factors = {}
        reference_segments = {
            "torso": 28.6,
            "upper_arm": 17.2,
            "forearm": 15.7,
            "thigh": 24.5,
            "shank": 24.7,
            "foot": 14.5,
            "head": 13.0,
        }
        for seg_name, measured_cm in segment_lengths.items():
            ref_cm = reference_segments.get(seg_name)
            if ref_cm and ref_cm > 0:
                body_scale_factors[seg_name] = measured_cm / ref_cm
            else:
                body_scale_factors[seg_name] = overall_scale
        body_scale_factors.setdefault("default", overall_scale)
        return body_scale_factors
    return {"default": overall_scale}


def scale_model(model_path: Path, output_path: Path, scale_factors: dict[str, float]) -> None:
    model = osim.Model(str(model_path))
    model.initSystem()

    bodyset = model.getBodySet()
    for i in range(bodyset.getSize()):
        body = bodyset.get(i)
        name = body.getName()
        sf = scale_factors.get(name.lower(), scale_factors.get("default", 1.0))
        mass = body.getMass()
        body.setMass(mass * sf)
        mass_center = body.getMassCenter()
        mass_center_x = mass_center[0] * sf
        mass_center_y = mass_center[1] * sf
        mass_center_z = mass_center[2] * sf
        body.setMassCenter(osim.Vec3(mass_center_x, mass_center_y, mass_center_z))
        inertia = body.getInertia()
        body.setInertia(osim.Inertia(
            inertia[0] * sf ** 2,
            inertia[1] * sf ** 2,
            inertia[2] * sf ** 2,
            inertia[3] * sf ** 2,
            inertia[4] * sf ** 2,
            inertia[5] * sf ** 2,
        ))

    markers = model.getMarkerSet()
    for i in range(markers.getSize()):
        marker = markers.get(i)
        loc = marker.get_location()
        sf = scale_factors.get("default", 1.0)
        marker.set_location(osim.Vec3(loc[0] * sf, loc[1] * sf, loc[2] * sf))

    model.printToXML(str(output_path))


def main() -> None:
    args = parse_args()
    model_path = Path(args.model)
    output_path = Path(args.output)
    try:
        scale_config = json.loads(Path(args.scale_json).read_text(encoding="utf-8"))
        scale_factors = compute_scale_factors(scale_config)
        scale_model(model_path, output_path, scale_factors)
        print(f"Scaled model written to {output_path}")
    except Exception as exc:
        print(f"Error scaling model: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
