"""TRC generation stage."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from .pose import PoseExtractionResult


class TRCGenerator:
    """Converts pose landmarks into OpenSim-compatible TRC artifacts."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(self, *, session_id: str, pose_result: PoseExtractionResult) -> Path:
        payload = json.loads(pose_result.landmarks_path.read_text(encoding="utf-8"))
        frames: list[dict[str, object]] = payload.get("landmarks", [])
        marker_names = self._collect_marker_names(frames)

        trc_path = self.output_dir / f"{session_id}.trc"
        with trc_path.open("w", encoding="utf-8") as f:
            f.write("PathFileType\t4\t(X/Y/Z)\t")
            f.write(trc_path.name)
            f.write("\n")
            f.write("DataRate\tCameraRate\tNumFrames\tNumMarkers\tUnits\tOrigDataRate\tOrigDataStartFrame\tOrigNumFrames\n")
            f.write(
                f"{pose_result.fps}\t{pose_result.fps}\t{pose_result.frame_count}\t{len(marker_names)}\tm\t"
                f"{pose_result.fps}\t1\t{pose_result.frame_count}\n"
            )
            f.write("Frame#\tTime\t")
            f.write("\t".join(self._axis_columns(marker_names)))
            f.write("\n")

            dt = 1.0 / pose_result.fps
            for frame in range(pose_result.frame_count):
                t = frame * dt
                record = frames[frame] if frame < len(frames) else {"points": {}}
                points = record.get("points", {})
                values: list[str] = []

                for marker in marker_names:
                    x, y, z = self._point_to_meters(points.get(marker))
                    values.extend([f"{x:.5f}", f"{y:.5f}", f"{z:.5f}"])

                f.write(f"{frame + 1}\t{t:.5f}\t")
                f.write("\t".join(values))
                f.write("\n")
        return trc_path

    @staticmethod
    def _collect_marker_names(frames: Iterable[dict[str, object]]) -> list[str]:
        names: set[str] = set()
        for frame in frames:
            points = frame.get("points", {})
            if isinstance(points, dict):
                names.update(str(k) for k in points)
        if not names:
            return ["right_wrist"]
        return sorted(names)

    @staticmethod
    def _axis_columns(marker_names: Iterable[str]) -> list[str]:
        cols: list[str] = []
        for marker in marker_names:
            label = marker.replace("_", "")
            cols.extend([f"{label}X", f"{label}Y", f"{label}Z"])
        return cols

    @staticmethod
    def _point_to_meters(point: object) -> tuple[float, float, float]:
        if not isinstance(point, list) or len(point) != 3:
            return (0.0, 0.0, 0.0)
        x = float(point[0]) * 2.0
        y = (1.0 - float(point[1])) * 2.0
        z = float(point[2])
        return (x, y, z)
