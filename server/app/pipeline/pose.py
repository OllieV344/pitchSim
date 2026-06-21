"""Pose extraction stage.

Uses MediaPipe Pose when available; falls back to deterministic synthetic output.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class PoseExtractionResult:
    frame_count: int
    fps: int
    landmarks_path: Path
    backend: str


class PoseExtractor:
    """Extracts body landmarks from a video file."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(self, *, session_id: str, video_path: Path) -> PoseExtractionResult:
        payload = self._run_mediapipe(video_path)
        if payload is None:
            payload = self._run_synthetic(session_id=session_id, video_path=video_path)

        landmarks_path = self.output_dir / f"{session_id}_landmarks.json"
        landmarks_path.write_text(json.dumps(payload), encoding="utf-8")

        return PoseExtractionResult(
            frame_count=int(payload["frame_count"]),
            fps=int(payload["fps"]),
            landmarks_path=landmarks_path,
            backend=str(payload["backend"]),
        )

    def _run_synthetic(self, *, session_id: str, video_path: Path) -> dict[str, Any]:
        file_size = video_path.stat().st_size
        frame_count = max(30, min(240, int(file_size / 1280)))
        fps = 60

        return {
            "session_id": session_id,
            "backend": "synthetic",
            "fps": fps,
            "frame_count": frame_count,
            "landmarks": [
                {
                    "frame": idx,
                    "time_sec": round(idx / fps, 5),
                    "points": {
                        "right_wrist": [0.30 + idx * 0.0010, 0.60 - idx * 0.0002, -0.10],
                        "left_wrist": [0.22 + idx * 0.0006, 0.58 - idx * 0.0001, -0.12],
                        "left_knee": [0.10, 0.70 - idx * 0.0004, -0.05],
                        "right_knee": [0.18, 0.72 - idx * 0.0003, -0.04],
                        "left_ankle": [0.10, 0.90 - idx * 0.0002, -0.01],
                        "right_ankle": [0.18, 0.92 - idx * 0.0001, -0.01],
                    },
                }
                for idx in range(frame_count)
            ],
        }

    def _run_mediapipe(self, video_path: Path) -> dict[str, Any] | None:
        try:
            import cv2  # type: ignore
            import mediapipe as mp  # type: ignore
        except Exception:
            return None

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return None

        fps = int(cap.get(cv2.CAP_PROP_FPS))
        if fps <= 0:
            fps = 30

        max_frames = int(os.getenv("PITCHSIM_MAX_FRAMES", "600"))
        landmarks: list[dict[str, Any]] = []

        pose = mp.solutions.pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

        frame_idx = 0
        try:
            while frame_idx < max_frames:
                ok, frame = cap.read()
                if not ok:
                    break
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = pose.process(rgb)
                points: dict[str, list[float]] = {}

                if result.pose_landmarks:
                    lm = result.pose_landmarks.landmark
                    points = {
                        "left_wrist": [lm[15].x, lm[15].y, lm[15].z],
                        "right_wrist": [lm[16].x, lm[16].y, lm[16].z],
                        "left_knee": [lm[25].x, lm[25].y, lm[25].z],
                        "right_knee": [lm[26].x, lm[26].y, lm[26].z],
                        "left_ankle": [lm[27].x, lm[27].y, lm[27].z],
                        "right_ankle": [lm[28].x, lm[28].y, lm[28].z],
                        "left_shoulder": [lm[11].x, lm[11].y, lm[11].z],
                        "right_shoulder": [lm[12].x, lm[12].y, lm[12].z],
                    }

                landmarks.append(
                    {
                        "frame": frame_idx,
                        "time_sec": round(frame_idx / fps, 5),
                        "points": points,
                    }
                )
                frame_idx += 1
        finally:
            pose.close()
            cap.release()

        if frame_idx == 0:
            return None

        return {
            "backend": "mediapipe",
            "fps": fps,
            "frame_count": frame_idx,
            "landmarks": landmarks,
        }
