"""Ball tracking stage.

Supports optional YOLO-based ball detection with temporal smoothing, and
falls back to pose-driven heuristic trajectories when CV dependencies are not
available.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .pose import PoseExtractionResult


@dataclass
class BallTrackingResult:
    frame_count: int
    positions_path: Path
    backend: str
    release_guess_frame: int
    confidence_score: float
    quality_flags: list[str]
    detection_coverage: float
    mean_detection_confidence: float | None


class BallTracker:
    """Generates ball trajectory artifacts.

    Detection modes:
    - `auto` (default): try YOLO first, fallback to pose heuristic.
    - `yolo`: require YOLO; fallback if unavailable.
    - `heuristic`: always use pose-driven heuristic.
    """

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(
        self,
        *,
        session_id: str,
        pose_result: PoseExtractionResult,
        video_path: Path,
        throwing_side: str,
    ) -> BallTrackingResult:
        payload = json.loads(pose_result.landmarks_path.read_text(encoding="utf-8"))
        frames: list[dict[str, object]] = payload.get("landmarks", [])
        frame_count = int(payload.get("frame_count", pose_result.frame_count))
        fps = int(payload.get("fps", pose_result.fps))

        wrist_key = f"{throwing_side}_wrist"
        wrist_positions = [self._extract_point(frame, wrist_key) for frame in frames]
        if len(wrist_positions) < frame_count:
            wrist_positions.extend([(0.2, 0.6, -0.1)] * (frame_count - len(wrist_positions)))

        backend_pref = os.getenv("PITCHSIM_BALL_TRACK_BACKEND", "auto").lower()
        yolo_positions: list[tuple[float, float]] | None = None
        yolo_release_guess: int | None = None
        yolo_coverage: float | None = None
        yolo_mean_conf: float | None = None
        yolo_used = False

        if backend_pref in {"auto", "yolo"}:
            yolo_output = self._try_yolo_track(video_path=video_path, frame_count=frame_count, fps=fps)
            if yolo_output is not None:
                yolo_positions, yolo_release_guess, yolo_coverage, yolo_mean_conf = yolo_output
                yolo_used = True

        if yolo_used and yolo_positions is not None and yolo_release_guess is not None:
            release_guess = yolo_release_guess
            positions = self._compose_3d_positions_from_2d(yolo_positions, wrist_positions)
            backend = "yolo_g_h_filter"
            quality = self._quality_from_yolo(
                detection_coverage=yolo_coverage or 0.0,
                mean_confidence=yolo_mean_conf,
            )
        else:
            release_guess = int(max(1, frame_count) * 0.72)
            positions = self._heuristic_positions(
                frame_count=frame_count,
                fps=fps,
                release_guess=release_guess,
                wrist_positions=wrist_positions,
            )
            backend = "pose_heuristic"
            quality = self._quality_from_heuristic()

        positions_path = self.output_dir / f"{session_id}_ball.json"
        positions_path.write_text(
            json.dumps(
                {
                    "backend": backend,
                    "frame_count": frame_count,
                    "release_guess_frame": release_guess,
                    "quality": {
                        "confidence_score": quality["confidence_score"],
                        "quality_flags": quality["quality_flags"],
                        "detection_coverage": quality["detection_coverage"],
                        "mean_detection_confidence": quality["mean_detection_confidence"],
                    },
                    "positions": [
                        {
                            "frame": idx,
                            "x": pos[0],
                            "y": pos[1],
                            "z": pos[2],
                        }
                        for idx, pos in enumerate(positions)
                    ],
                }
            ),
            encoding="utf-8",
        )

        return BallTrackingResult(
            frame_count=frame_count,
            positions_path=positions_path,
            backend=backend,
            release_guess_frame=release_guess,
            confidence_score=float(quality["confidence_score"]),
            quality_flags=list(quality["quality_flags"]),
            detection_coverage=float(quality["detection_coverage"]),
            mean_detection_confidence=(
                float(quality["mean_detection_confidence"])
                if quality["mean_detection_confidence"] is not None
                else None
            ),
        )

    @staticmethod
    def _quality_from_heuristic() -> dict[str, object]:
        return {
            "confidence_score": 0.35,
            "quality_flags": ["heuristic_only", "no_detector_observations"],
            "detection_coverage": 0.0,
            "mean_detection_confidence": None,
        }

    @staticmethod
    def _quality_from_yolo(
        *,
        detection_coverage: float,
        mean_confidence: float | None,
    ) -> dict[str, object]:
        conf = mean_confidence if mean_confidence is not None else 0.0
        overall = max(0.0, min(1.0, 0.65 * detection_coverage + 0.35 * conf))

        flags: list[str] = []
        if detection_coverage < 0.35:
            flags.append("sparse_ball_detections")
        if mean_confidence is None or mean_confidence < 0.25:
            flags.append("low_detection_confidence")
        if not flags:
            flags.append("ok")

        return {
            "confidence_score": round(overall, 3),
            "quality_flags": flags,
            "detection_coverage": round(detection_coverage, 3),
            "mean_detection_confidence": round(conf, 3) if mean_confidence is not None else None,
        }

    def _heuristic_positions(
        self,
        *,
        frame_count: int,
        fps: int,
        release_guess: int,
        wrist_positions: list[tuple[float, float, float]],
    ) -> list[tuple[float, float, float]]:
        dt = 1.0 / max(fps, 1)
        vx = 0.18
        vy = -0.10
        vz = 0.02
        positions: list[tuple[float, float, float]] = []
        for idx in range(frame_count):
            wx, wy, wz = wrist_positions[idx]
            if idx < release_guess:
                positions.append((wx, wy, wz))
            else:
                t = (idx - release_guess) * dt
                positions.append((wx + vx * t, wy + vy * t, wz + vz * t))
        return positions

    def _compose_3d_positions_from_2d(
        self,
        xy_positions: list[tuple[float, float]],
        wrist_positions: list[tuple[float, float, float]],
    ) -> list[tuple[float, float, float]]:
        out: list[tuple[float, float, float]] = []
        for idx, (x, y) in enumerate(xy_positions):
            wz = wrist_positions[idx][2] if idx < len(wrist_positions) else -0.1
            out.append((x, y, wz))
        return out

    def _try_yolo_track(
        self,
        *,
        video_path: Path,
        frame_count: int,
        fps: int,
    ) -> tuple[list[tuple[float, float]], int, float, float | None] | None:
        try:
            import cv2  # type: ignore
            from ultralytics import YOLO  # type: ignore
        except Exception:
            return None

        model_path = os.getenv("PITCHSIM_BALL_MODEL", "yolov8n.pt")
        conf_threshold = float(os.getenv("PITCHSIM_BALL_CONF", "0.2"))
        ball_class_id = int(os.getenv("PITCHSIM_BALL_CLASS_ID", "32"))

        try:
            model = YOLO(model_path)
        except Exception:
            return None

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return None

        detections: list[tuple[float, float] | None] = []
        confs: list[float] = []
        frames_read = 0
        try:
            while frames_read < frame_count:
                ok, frame = cap.read()
                if not ok:
                    break
                h, w = frame.shape[:2]
                pred = model.predict(frame, verbose=False, conf=conf_threshold)
                xy, det_conf = self._extract_ball_xy(pred, w, h, ball_class_id)
                detections.append(xy)
                if det_conf is not None:
                    confs.append(det_conf)
                frames_read += 1
        finally:
            cap.release()

        if frames_read == 0:
            return None

        if len(detections) < frame_count:
            detections.extend([None] * (frame_count - len(detections)))

        smoothed = self._smooth_positions_g_h(detections, dt=1.0 / max(fps, 1))
        release_guess = self._release_guess_from_distance(smoothed)
        valid_count = sum(1 for item in detections if item is not None)
        coverage = valid_count / max(frame_count, 1)
        mean_conf = (sum(confs) / len(confs)) if confs else None
        return smoothed, release_guess, coverage, mean_conf

    @staticmethod
    def _extract_ball_xy(
        pred: object,
        width: int,
        height: int,
        ball_class_id: int,
    ) -> tuple[tuple[float, float] | None, float | None]:
        try:
            results = list(pred)
            if not results:
                return None, None
            boxes = results[0].boxes
            if boxes is None:
                return None, None
            best_conf = -1.0
            best_xy: tuple[float, float] | None = None
            for box in boxes:
                cls_idx = int(box.cls[0].item())
                if cls_idx != ball_class_id:
                    continue
                conf = float(box.conf[0].item())
                if conf < best_conf:
                    continue
                xywh = box.xywh[0].tolist()
                x = float(xywh[0]) / max(width, 1)
                y = float(xywh[1]) / max(height, 1)
                best_conf = conf
                best_xy = (x, y)
            if best_xy is None:
                return None, None
            return best_xy, best_conf
        except Exception:
            return None, None

    @staticmethod
    def _smooth_positions_g_h(
        measurements: Iterable[tuple[float, float] | None],
        dt: float,
        alpha: float = 0.60,
        beta: float = 0.10,
    ) -> list[tuple[float, float]]:
        x = 0.2
        y = 0.6
        vx = 0.0
        vy = 0.0
        initialized = False
        out: list[tuple[float, float]] = []

        for meas in measurements:
            x_pred = x + vx * dt
            y_pred = y + vy * dt

            if meas is not None:
                mx, my = meas
                if not initialized:
                    x_pred, y_pred = mx, my
                    initialized = True
                rx = mx - x_pred
                ry = my - y_pred
                x = x_pred + alpha * rx
                y = y_pred + alpha * ry
                vx = vx + (beta / max(dt, 1e-6)) * rx
                vy = vy + (beta / max(dt, 1e-6)) * ry
            else:
                x, y = x_pred, y_pred

            out.append((x, y))

        return out

    @staticmethod
    def _release_guess_from_distance(positions_xy: list[tuple[float, float]]) -> int:
        if not positions_xy:
            return 0
        anchor = positions_xy[0]
        threshold = 0.08
        for idx, pos in enumerate(positions_xy):
            dx = pos[0] - anchor[0]
            dy = pos[1] - anchor[1]
            dist = (dx * dx + dy * dy) ** 0.5
            if dist >= threshold:
                return idx
        return int(len(positions_xy) * 0.72)

    @staticmethod
    def _extract_point(frame: dict[str, object], key: str) -> tuple[float, float, float]:
        points = frame.get("points", {})
        if isinstance(points, dict):
            value = points.get(key)
            if isinstance(value, list) and len(value) == 3:
                return (float(value[0]), float(value[1]), float(value[2]))
        return (0.2, 0.6, -0.1)
