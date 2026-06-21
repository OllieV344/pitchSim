import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

TIERS = ("quick", "full", "research")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the full OpenSim analysis pipeline for a session")
    parser.add_argument("--session-id", required=True, help="Unique session identifier")
    parser.add_argument("--trc", required=True, help="Path to TRC marker file")
    parser.add_argument("--scale", required=True, help="Path to scale JSON configuration")
    parser.add_argument("--output", required=True, help="Output directory for all artifacts")
    parser.add_argument("--tier", default="quick", choices=TIERS, help="Fidelity tier")
    return parser.parse_args(argv)


def run_stage(script: str, args: list[str], log_dir: Path, stage_name: str) -> dict:
    start = time.perf_counter()
    cmd = [sys.executable, script, *args]
    log_path = log_dir / f"{stage_name}.log"
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    duration = round(time.perf_counter() - start, 4)
    log_path.write_text(
        f"command: {' '.join(cmd)}\n"
        f"returncode: {result.returncode}\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}\n",
        encoding="utf-8",
    )
    return {
        "stage": stage_name,
        "returncode": result.returncode,
        "duration_sec": duration,
        "log_path": str(log_path),
        "error": result.stderr.strip() if result.returncode != 0 else None,
    }


def main() -> None:
    args = parse_args()
    session_id = args.session_id
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    log_dir = output_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    pipeline_dir = Path(__file__).resolve().parent
    scale_script = str(pipeline_dir / "scale_model.py")
    ik_script = str(pipeline_dir / "run_ik.py")
    id_script = str(pipeline_dir / "run_id.py")
    so_script = str(pipeline_dir / "run_so.py")
    generic_model_path = os.environ.get("OPENSIM_GENERIC_MODEL", "/models/Rajagopal2016.osim")

    model_output = output_dir / f"{session_id}_scaled.osim"
    ik_output = output_dir / f"{session_id}_ik.mot"
    id_output = output_dir / f"{session_id}_id.sto"
    so_output = output_dir / f"{session_id}_so.sto"

    stages: list[dict] = []
    overall_start = time.perf_counter()

    # Stage 1: Scale model
    stage_result = run_stage(scale_script, [
        "--model", generic_model_path,
        "--scale-json", args.scale,
        "--output", str(model_output),
    ], log_dir, "scale_model")
    stages.append(stage_result)
    stage_failed = stage_result["returncode"] != 0

    # Stage 2: Inverse Kinematics
    ik_args = [
        "--model", str(model_output) if not stage_failed else generic_model_path,
        "--trc", args.trc,
        "--output", str(ik_output),
    ]
    stage_result = run_stage(ik_script, ik_args, log_dir, "ik")
    stages.append(stage_result)

    # Stage 3 & 4: Inverse Dynamics + Static Optimization (full/research tiers)
    if args.tier in ("full", "research"):
        id_args = [
            "--model", str(model_output) if not stage_failed else generic_model_path,
            "--ik-mot", str(ik_output),
            "--output", str(id_output),
        ]
        stage_result = run_stage(id_script, id_args, log_dir, "id")
        stages.append(stage_result)

        so_args = [
            "--model", str(model_output) if not stage_failed else generic_model_path,
            "--ik-mot", str(ik_output),
            "--output", str(so_output),
        ]
        stage_result = run_stage(so_script, so_args, log_dir, "so")
        stages.append(stage_result)

    overall_duration = round(time.perf_counter() - overall_start, 4)

    artifacts = {
        "scaled_model": str(model_output) if model_output.exists() else None,
        "ik_mot": str(ik_output) if ik_output.exists() else None,
        "id_sto": str(id_output) if id_output.exists() else None,
        "so_sto": str(so_output) if so_output.exists() else None,
    }
    errors = [s["error"] for s in stages if s["error"] is not None]
    status = "error" if errors else "completed"

    metadata = {
        "session_id": session_id,
        "tier": args.tier,
        "status": status,
        "duration_sec": overall_duration,
        "artifacts": artifacts,
        "stages": stages,
        "errors": errors,
    }
    metadata_path = output_dir / f"{session_id}_metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Pipeline metadata written to {metadata_path}")

    if errors:
        print(f"Pipeline completed with errors: {errors}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
