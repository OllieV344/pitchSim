"""Analysis orchestration service.

Current implementation runs staged placeholder pipeline pieces:
pose extraction -> TRC generation -> OpenSim artifacts.
"""

from __future__ import annotations

import json
import math
import os
import re
import statistics
import sys
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from shared.anthropometrics import estimate_segment_lengths, estimate_segment_masses
from shared.biomechanics import (
    central_difference,
    detect_ball_release_frame,
    detect_front_foot_contact_frame,
    detect_max_knee_height_frame,
)

from ..pipeline.ball import BallTracker
from ..pipeline.opensim import OpenSimResult, OpenSimRunner
from ..pipeline.pose import PoseExtractionResult, PoseExtractor
from ..pipeline.trc import TRCGenerator
from ..schemas import FidelityTier, SessionStatus
from ..store import DATA_DIR, SessionRecord, store

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

PIPELINE_DIR = DATA_DIR / "pipeline"
POSE_OUTPUT_DIR = PIPELINE_DIR / "pose"
BALL_OUTPUT_DIR = PIPELINE_DIR / "ball"
TRC_OUTPUT_DIR = PIPELINE_DIR / "trc"
OPENSIM_OUTPUT_DIR = PIPELINE_DIR / "opensim"


def _fidelity_multiplier(tier: FidelityTier) -> float:
    if tier == FidelityTier.quick:
        return 0.95
    if tier == FidelityTier.full:
        return 1.0
    return 1.02


def _series_from_points(
    frames: Iterable[dict[str, object]],
    point_name: str,
    axis: int,
    *,
    fallback: float = 0.0,
) -> list[float]:
    values: list[float] = []
    for frame in frames:
        points = frame.get("points", {})
        if isinstance(points, dict):
            point = points.get(point_name)
            if isinstance(point, list) and len(point) == 3:
                values.append(float(point[axis]))
                continue
        values.append(fallback)
    return values


def _positions_from_points(
    frames: Iterable[dict[str, object]],
    point_name: str,
    *,
    fallback: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> list[tuple[float, float, float]]:
    out: list[tuple[float, float, float]] = []
    for frame in frames:
        points = frame.get("points", {})
        if isinstance(points, dict):
            point = points.get(point_name)
            if isinstance(point, list) and len(point) == 3:
                out.append((float(point[0]), float(point[1]), float(point[2])))
                continue
        out.append(fallback)
    return out


def _point_series_2d(
    frames: Iterable[dict[str, object]],
    point_name: str,
    *,
    fallback: tuple[float, float] = (0.0, 0.0),
) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for frame in frames:
        points = frame.get("points", {})
        if isinstance(points, dict):
            point = points.get(point_name)
            if isinstance(point, list) and len(point) >= 2:
                out.append((float(point[0]), float(point[1])))
                continue
        out.append(fallback)
    return out


def _point_series_2d_with_presence(
    frames: Iterable[dict[str, object]],
    point_name: str,
    *,
    fallback: tuple[float, float] = (0.0, 0.0),
) -> tuple[list[tuple[float, float]], list[bool]]:
    out: list[tuple[float, float]] = []
    present: list[bool] = []
    for frame in frames:
        points = frame.get("points", {})
        if isinstance(points, dict):
            point = points.get(point_name)
            if isinstance(point, list) and len(point) >= 2:
                out.append((float(point[0]), float(point[1])))
                present.append(True)
                continue
        out.append(fallback)
        present.append(False)
    return out, present


def _coverage_ratio(present: list[bool]) -> float:
    if not present:
        return 0.0
    return sum(1 for v in present if v) / len(present)


def _present_at(present: list[bool], index: int) -> bool:
    if not present:
        return False
    clamped = max(0, min(index, len(present) - 1))
    return bool(present[clamped])


def _metric_quality_payload(confidence: float, coverage: float, flags: list[str]) -> dict[str, Any]:
    conf = max(0.0, min(1.0, confidence))
    cov = max(0.0, min(1.0, coverage))
    quality_flags = flags[:] if flags else ["ok"]
    return {
        "confidence_score": round(conf, 3),
        "coverage": round(cov, 3),
        "quality_flags": quality_flags,
    }


def _distance_2d(a: tuple[float, float], b: tuple[float, float]) -> float:
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    return math.sqrt(dx * dx + dy * dy)


def _orientation_angle_deg(a: tuple[float, float], b: tuple[float, float]) -> float:
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    return math.degrees(math.atan2(dy, dx))


def _angle_three_points_deg(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
) -> float | None:
    ba = (a[0] - b[0], a[1] - b[1])
    bc = (c[0] - b[0], c[1] - b[1])
    norm_ba = math.sqrt(ba[0] * ba[0] + ba[1] * ba[1])
    norm_bc = math.sqrt(bc[0] * bc[0] + bc[1] * bc[1])
    if norm_ba <= 1e-6 or norm_bc <= 1e-6:
        return None
    dot = (ba[0] * bc[0] + ba[1] * bc[1]) / (norm_ba * norm_bc)
    dot = max(-1.0, min(1.0, dot))
    return math.degrees(math.acos(dot))


def _safe_series_derivative_max_abs(values: list[float], dt: float) -> float | None:
    if len(values) < 3:
        return None
    deriv = central_difference(values, dt)
    if not deriv:
        return None
    return max(abs(v) for v in deriv)


def _center_point(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    return ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5)


def _get_point_at(points: list[tuple[float, float]], index: int) -> tuple[float, float]:
    if not points:
        return (0.0, 0.0)
    clamped = max(0, min(index, len(points) - 1))
    return points[clamped]


def _compute_kinematic_metrics(
    *,
    frames: list[dict[str, object]],
    release_frame: int,
    throwing_side: str,
    lead_side: str,
    dt: float,
) -> tuple[dict[str, Any], dict[str, Any]]:
    ls, ls_present = _point_series_2d_with_presence(frames, "left_shoulder")
    rs, rs_present = _point_series_2d_with_presence(frames, "right_shoulder")
    lh, lh_present = _point_series_2d_with_presence(frames, "left_hip")
    rh, rh_present = _point_series_2d_with_presence(frames, "right_hip")
    la, la_present = _point_series_2d_with_presence(frames, "left_ankle")
    ra, ra_present = _point_series_2d_with_presence(frames, "right_ankle")

    elbow_key = f"{throwing_side}_elbow"
    wrist_key = f"{throwing_side}_wrist"
    shoulder_key = f"{throwing_side}_shoulder"

    shoulder_series, shoulder_present = _point_series_2d_with_presence(frames, shoulder_key)
    elbow_series, elbow_present = _point_series_2d_with_presence(frames, elbow_key)
    wrist_series, wrist_present = _point_series_2d_with_presence(frames, wrist_key)

    # Shoulder and hip orientation separation at release
    ls_rel = _get_point_at(ls, release_frame)
    rs_rel = _get_point_at(rs, release_frame)
    lh_rel = _get_point_at(lh, release_frame)
    rh_rel = _get_point_at(rh, release_frame)

    shoulder_orientation = _orientation_angle_deg(ls_rel, rs_rel)
    hip_orientation = _orientation_angle_deg(lh_rel, rh_rel)
    hip_shoulder_separation = abs(shoulder_orientation - hip_orientation)
    if hip_shoulder_separation > 180:
        hip_shoulder_separation = 360 - hip_shoulder_separation

    hip_shoulder_cov = statistics.mean(
        [
            _coverage_ratio(ls_present),
            _coverage_ratio(rs_present),
            _coverage_ratio(lh_present),
            _coverage_ratio(rh_present),
        ]
    )
    hip_shoulder_release_ok = all(
        [
            _present_at(ls_present, release_frame),
            _present_at(rs_present, release_frame),
            _present_at(lh_present, release_frame),
            _present_at(rh_present, release_frame),
        ]
    )
    hip_shoulder_conf = hip_shoulder_cov * (1.0 if hip_shoulder_release_ok else 0.55)
    hip_shoulder_flags: list[str] = []
    if hip_shoulder_cov < 0.6:
        hip_shoulder_flags.append("low_joint_coverage")
    if not hip_shoulder_release_ok:
        hip_shoulder_flags.append("release_joint_missing")

    # Trunk tilt against image vertical (release frame)
    shoulder_center = _center_point(ls_rel, rs_rel)
    hip_center = _center_point(lh_rel, rh_rel)
    trunk_vec = (shoulder_center[0] - hip_center[0], shoulder_center[1] - hip_center[1])
    trunk_norm = math.sqrt(trunk_vec[0] * trunk_vec[0] + trunk_vec[1] * trunk_vec[1])
    trunk_tilt_deg = None
    if trunk_norm > 1e-6:
        vertical = (0.0, -1.0)
        dot = (trunk_vec[0] * vertical[0] + trunk_vec[1] * vertical[1]) / trunk_norm
        dot = max(-1.0, min(1.0, dot))
        trunk_tilt_deg = math.degrees(math.acos(dot))

    trunk_conf = hip_shoulder_cov * (1.0 if trunk_tilt_deg is not None else 0.0)
    trunk_flags: list[str] = []
    if trunk_tilt_deg is None:
        trunk_flags.append("invalid_geometry")
    if hip_shoulder_cov < 0.6:
        trunk_flags.append("low_joint_coverage")

    # Stride length proxy normalized by shoulder width median
    lead_ankle_series = la if lead_side == "left" else ra
    rear_ankle_series = ra if lead_side == "left" else la
    lead_ankle_present = la_present if lead_side == "left" else ra_present
    rear_ankle_present = ra_present if lead_side == "left" else la_present
    lead_ankle_rel = _get_point_at(lead_ankle_series, release_frame)
    rear_ankle_rel = _get_point_at(rear_ankle_series, release_frame)
    stride_length = _distance_2d(lead_ankle_rel, rear_ankle_rel)

    shoulder_widths = [_distance_2d(ls[i], rs[i]) for i in range(min(len(ls), len(rs)))]
    shoulder_widths = [w for w in shoulder_widths if w > 1e-6]
    shoulder_width_median = statistics.median(shoulder_widths) if shoulder_widths else None
    stride_length_norm = None
    if shoulder_width_median and shoulder_width_median > 1e-6:
        stride_length_norm = stride_length / shoulder_width_median

    stride_cov = statistics.mean(
        [
            _coverage_ratio(lead_ankle_present),
            _coverage_ratio(rear_ankle_present),
            _coverage_ratio(ls_present),
            _coverage_ratio(rs_present),
        ]
    )
    stride_release_ok = (
        _present_at(lead_ankle_present, release_frame)
        and _present_at(rear_ankle_present, release_frame)
    )
    stride_conf = stride_cov * (1.0 if stride_release_ok and stride_length_norm is not None else 0.45)
    stride_flags: list[str] = []
    if stride_cov < 0.6:
        stride_flags.append("low_joint_coverage")
    if not stride_release_ok:
        stride_flags.append("release_ankle_missing")
    if stride_length_norm is None:
        stride_flags.append("missing_normalization_baseline")

    # Throwing elbow extension velocity proxy
    elbow_angles: list[float] = []
    elbow_valid_count = 0
    for i in range(min(len(shoulder_series), len(elbow_series), len(wrist_series))):
        angle = _angle_three_points_deg(shoulder_series[i], elbow_series[i], wrist_series[i])
        if angle is not None:
            elbow_angles.append(angle)
            elbow_valid_count += 1
    elbow_extension_velocity_proxy = _safe_series_derivative_max_abs(elbow_angles, dt)

    elbow_cov = statistics.mean(
        [
            _coverage_ratio(shoulder_present),
            _coverage_ratio(elbow_present),
            _coverage_ratio(wrist_present),
        ]
    )
    angle_valid_ratio = elbow_valid_count / max(1, min(len(shoulder_series), len(elbow_series), len(wrist_series)))
    elbow_conf = elbow_cov * angle_valid_ratio
    if elbow_extension_velocity_proxy is None:
        elbow_conf *= 0.0
    elbow_flags: list[str] = []
    if elbow_cov < 0.6:
        elbow_flags.append("low_joint_coverage")
    if angle_valid_ratio < 0.4:
        elbow_flags.append("insufficient_valid_angle_samples")
    if elbow_extension_velocity_proxy is None:
        elbow_flags.append("missing_velocity_proxy")

    release_height_norm = _get_point_at(wrist_series, release_frame)[1] if wrist_series else None

    release_height_cov = _coverage_ratio(wrist_present)
    release_height_ok = _present_at(wrist_present, release_frame)
    release_height_conf = release_height_cov * (1.0 if release_height_ok else 0.35)
    release_height_flags: list[str] = []
    if release_height_cov < 0.6:
        release_height_flags.append("low_joint_coverage")
    if not release_height_ok:
        release_height_flags.append("release_wrist_missing")

    metrics = {
        "hip_shoulder_separation_deg": round(hip_shoulder_separation, 3),
        "trunk_tilt_deg": round(trunk_tilt_deg, 3) if trunk_tilt_deg is not None else None,
        "stride_length_norm_shoulder_width": round(stride_length_norm, 3) if stride_length_norm is not None else None,
        "elbow_extension_velocity_proxy_deg_per_s": (
            round(elbow_extension_velocity_proxy, 3) if elbow_extension_velocity_proxy is not None else None
        ),
        "release_height_norm": round(release_height_norm, 3) if release_height_norm is not None else None,
    }

    metrics_quality = {
        "hip_shoulder_separation_deg": _metric_quality_payload(hip_shoulder_conf, hip_shoulder_cov, hip_shoulder_flags),
        "trunk_tilt_deg": _metric_quality_payload(trunk_conf, hip_shoulder_cov, trunk_flags),
        "stride_length_norm_shoulder_width": _metric_quality_payload(stride_conf, stride_cov, stride_flags),
        "elbow_extension_velocity_proxy_deg_per_s": _metric_quality_payload(elbow_conf, elbow_cov, elbow_flags),
        "release_height_norm": _metric_quality_payload(release_height_conf, release_height_cov, release_height_flags),
    }

    return metrics, metrics_quality


def _build_metric_quality_warnings(metrics_quality: dict[str, Any]) -> list[dict[str, Any]]:
    threshold = float(os.getenv("PITCHSIM_METRIC_CONF_WARNING_THRESHOLD", "0.4"))
    warnings: list[dict[str, Any]] = []
    for metric_name, quality in metrics_quality.items():
        if not isinstance(quality, dict):
            continue
        conf = float(quality.get("confidence_score", 0.0))
        if conf >= threshold:
            continue
        warnings.append(
            {
                "code": "low_metric_confidence",
                "severity": "warning",
                "message": f"Metric '{metric_name}' has low confidence.",
                "context": {
                    "metric": metric_name,
                    "confidence_score": round(conf, 3),
                    "threshold": threshold,
                    "quality_flags": quality.get("quality_flags", []),
                },
            }
        )
    return warnings


def _load_ball_positions(ball_json_path: Path, expected_count: int) -> list[tuple[float, float, float]]:
    payload = json.loads(ball_json_path.read_text(encoding="utf-8"))
    positions = payload.get("positions", [])
    out: list[tuple[float, float, float]] = []
    for item in positions:
        if isinstance(item, dict):
            out.append(
                (
                    float(item.get("x", 0.0)),
                    float(item.get("y", 0.0)),
                    float(item.get("z", 0.0)),
                )
            )
    if len(out) < expected_count:
        out.extend([(0.0, 0.0, 0.0)] * (expected_count - len(out)))
    return out[:expected_count]


def _build_quality_warnings(
    *,
    confidence_score: float,
    detection_coverage: float,
) -> list[dict[str, object]]:
    warnings: list[dict[str, object]] = []
    confidence_threshold = float(os.getenv("PITCHSIM_BALL_CONFIDENCE_WARNING_THRESHOLD", "0.5"))
    coverage_threshold = float(os.getenv("PITCHSIM_BALL_COVERAGE_WARNING_THRESHOLD", "0.2"))

    if confidence_score < confidence_threshold:
        warnings.append(
            {
                "code": "low_ball_tracking_confidence",
                "severity": "warning",
                "message": "Ball tracking confidence is below threshold; velocity and release metrics may be noisy.",
                "context": {
                    "confidence_score": round(confidence_score, 3),
                    "threshold": confidence_threshold,
                },
            }
        )

    if detection_coverage < coverage_threshold:
        warnings.append(
            {
                "code": "sparse_ball_tracking_coverage",
                "severity": "warning",
                "message": "Ball detections cover too few frames; review camera angle and lighting.",
                "context": {
                    "detection_coverage": round(detection_coverage, 3),
                    "threshold": coverage_threshold,
                },
            }
        )

    return warnings


def _resolve_artifact_path(artifact_id: str) -> Path | None:
    object_store = getattr(store, "object_store", None)
    if object_store is None:
        return None
    try:
        return object_store.get_local_path(artifact_id)
    except Exception:
        return None


def _snake_case_joint_name(name: str) -> str:
    if not name:
        return name
    if "_" in name:
        return name.lower()
    converted = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return converted.lower()


def _find_uploaded_pose_artifact_path(session: SessionRecord) -> Path | None:
    for item in session.uploaded_artifacts or []:
        artifact_id = str(item.get("artifact_id", ""))
        filename = str(item.get("filename", "")).lower()
        if not artifact_id:
            continue
        if not (filename.endswith(".pose.json") or "pose" in filename):
            continue
        path = _resolve_artifact_path(artifact_id)
        if path and path.exists():
            return path
    return None


def _build_pose_payload_from_client_recording(raw: dict[str, Any]) -> dict[str, Any] | None:
    frames_raw = raw.get("frames")
    if not isinstance(frames_raw, list) or not frames_raw:
        return None

    timestamps: list[float] = []
    landmarks: list[dict[str, Any]] = []

    for idx, frame in enumerate(frames_raw):
        if not isinstance(frame, dict):
            continue

        ts_value = frame.get("timestampSec")
        if ts_value is None:
            ts_value = frame.get("timestamp_sec", idx / 60.0)
        try:
            timestamp = float(ts_value)
        except (TypeError, ValueError):
            timestamp = idx / 60.0

        joints = frame.get("joints", {})
        points: dict[str, list[float]] = {}

        if isinstance(joints, dict):
            for joint_name, joint_value in joints.items():
                if not isinstance(joint_value, dict):
                    continue
                x = joint_value.get("x")
                y = joint_value.get("y")
                if x is None or y is None:
                    continue
                try:
                    points[_snake_case_joint_name(str(joint_name))] = [float(x), float(y), 0.0]
                except (TypeError, ValueError):
                    continue

        landmarks.append(
            {
                "frame": len(landmarks),
                "time_sec": round(timestamp, 5),
                "points": points,
            }
        )
        timestamps.append(timestamp)

    if not landmarks:
        return None

    intervals = [
        timestamps[i] - timestamps[i - 1]
        for i in range(1, len(timestamps))
        if (timestamps[i] - timestamps[i - 1]) > 0
    ]
    if intervals:
        median_dt = statistics.median(intervals)
        fps = round(1.0 / median_dt) if median_dt > 0 else 60
    else:
        fps = 60
    fps = max(15, min(240, fps))

    return {
        "backend": "client_pose_recording",
        "fps": fps,
        "frame_count": len(landmarks),
        "landmarks": landmarks,
    }


def _build_pose_result_from_uploaded_artifact(session_id: str, artifact_path: Path) -> PoseExtractionResult | None:
    raw = _load_json_if_exists(artifact_path)
    if not isinstance(raw, dict):
        return None
    payload = _build_pose_payload_from_client_recording(raw)
    if payload is None:
        return None

    POSE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    landmarks_path = POSE_OUTPUT_DIR / f"{session_id}_landmarks_client.json"
    landmarks_path.write_text(json.dumps(payload), encoding="utf-8")
    return PoseExtractionResult(
        frame_count=int(payload["frame_count"]),
        fps=int(payload["fps"]),
        landmarks_path=landmarks_path,
        backend="client_pose_recording",
    )


def _load_json_if_exists(path: Path) -> Any | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _split_table_tokens(line: str) -> list[str]:
    return [token for token in re.split(r"[,\t ]+", line.strip()) if token]


def _parse_opensim_table(path: Path) -> tuple[list[str], list[list[float]], str]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except Exception as exc:
        return [], [], f"read_error:{exc.__class__.__name__}"

    column_line_index = None
    for idx, raw in enumerate(lines):
        if raw.strip().lower() == "endheader":
            for body_idx in range(idx + 1, len(lines)):
                body_line = lines[body_idx].strip()
                if not body_line or body_line.startswith("#"):
                    continue
                tokens = _split_table_tokens(body_line)
                if tokens:
                    column_line_index = body_idx
                    break
            break

    if column_line_index is None:
        for idx, raw in enumerate(lines):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            tokens = _split_table_tokens(line)
            if tokens and tokens[0].lower() == "time" and len(tokens) > 1:
                column_line_index = idx
                break

    if column_line_index is None:
        return [], [], "header_not_found"

    columns = _split_table_tokens(lines[column_line_index])
    if not columns:
        return [], [], "header_not_found"

    rows: list[list[float]] = []
    for raw in lines[column_line_index + 1 :]:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        tokens = _split_table_tokens(line)
        if len(tokens) != len(columns):
            continue
        try:
            rows.append([float(token) for token in tokens])
        except ValueError:
            continue

    if not rows:
        return columns, [], "no_rows"

    return columns, rows, "ok"


def _summarize_opensim_artifact(path: Path | None, *, required: bool) -> dict[str, Any]:
    if path is None:
        return {
            "status": "not_requested",
            "required": required,
            "path": None,
            "row_count": 0,
            "column_count": 0,
            "columns": [],
            "column_stats": {},
        }

    if not path.exists():
        return {
            "status": "missing",
            "required": required,
            "path": str(path),
            "row_count": 0,
            "column_count": 0,
            "columns": [],
            "column_stats": {},
        }

    columns, rows, parse_status = _parse_opensim_table(path)
    if not columns:
        return {
            "status": "unparsed",
            "required": required,
            "parse_status": parse_status,
            "path": str(path),
            "row_count": 0,
            "column_count": 0,
            "columns": [],
            "column_stats": {},
        }

    summary: dict[str, Any] = {
        "status": "ok" if parse_status == "ok" else parse_status,
        "required": required,
        "parse_status": parse_status,
        "path": str(path),
        "row_count": len(rows),
        "column_count": len(columns),
        "columns": columns,
        "column_stats": {},
    }

    if not rows:
        return summary

    time_idx = next((idx for idx, name in enumerate(columns) if name.lower() == "time"), None)
    if time_idx is not None:
        time_values = [row[time_idx] for row in rows]
        summary["time_range_sec"] = {
            "start": round(min(time_values), 5),
            "end": round(max(time_values), 5),
        }

    column_stats: dict[str, dict[str, float]] = {}
    for idx, name in enumerate(columns):
        if time_idx is not None and idx == time_idx:
            continue
        values = [row[idx] for row in rows]
        if not values:
            continue
        column_stats[name] = {
            "min": round(min(values), 5),
            "max": round(max(values), 5),
            "mean": round(statistics.fmean(values), 5),
        }
    summary["column_stats"] = column_stats
    return summary


def _build_opensim_summary(opensim_result: OpenSimResult, *, fidelity_tier: FidelityTier) -> dict[str, Any]:
    metadata_payload = None
    if opensim_result.metadata_path is not None:
        parsed = _load_json_if_exists(opensim_result.metadata_path)
        if isinstance(parsed, dict):
            metadata_payload = parsed

    requires_dynamics = fidelity_tier in {FidelityTier.full, FidelityTier.research}
    ik_summary = _summarize_opensim_artifact(opensim_result.ik_mot, required=True)
    id_summary = _summarize_opensim_artifact(opensim_result.id_sto, required=requires_dynamics)
    so_summary = _summarize_opensim_artifact(opensim_result.soi_sto, required=requires_dynamics)

    return {
        "mode": opensim_result.mode,
        "artifact_status": opensim_result.artifact_status,
        "missing_required_artifacts": opensim_result.missing_required_artifacts,
        "ik": ik_summary,
        "id": id_summary,
        "so": so_summary,
        "metadata": metadata_payload,
    }


def _summarize_uploaded_client_artifacts(session: SessionRecord) -> dict[str, Any]:
    artifacts = session.uploaded_artifacts or []
    files: list[dict[str, Any]] = []
    manifest_payload: dict[str, Any] | None = None
    pose_payload: dict[str, Any] | None = None

    for item in artifacts:
        artifact_id = str(item.get("artifact_id", ""))
        filename = str(item.get("filename", "artifact.bin"))
        path = _resolve_artifact_path(artifact_id) if artifact_id else None
        exists = bool(path and path.exists())

        entry = {
            "artifact_id": artifact_id,
            "filename": filename,
            "content_type": item.get("content_type"),
            "size_bytes": item.get("size_bytes"),
            "uploaded_at": item.get("uploaded_at"),
            "local_path": str(path) if path else None,
            "exists": exists,
        }
        files.append(entry)

        if not exists or path is None:
            continue

        lower_name = filename.lower()
        if lower_name.endswith(".manifest.json") or "manifest" in lower_name:
            parsed = _load_json_if_exists(path)
            if isinstance(parsed, dict):
                manifest_payload = parsed
        elif lower_name.endswith(".pose.json") or "pose" in lower_name:
            parsed = _load_json_if_exists(path)
            if isinstance(parsed, dict):
                pose_payload = parsed

    pose_summary: dict[str, Any] | None = None
    if isinstance(pose_payload, dict):
        pose_summary = {
            "total_frames": pose_payload.get("totalFrames")
            if "totalFrames" in pose_payload
            else pose_payload.get("total_frames"),
            "recorded_at": pose_payload.get("recordedAtISO8601")
            if "recordedAtISO8601" in pose_payload
            else pose_payload.get("recorded_at"),
            "has_frames": bool(pose_payload.get("frames")),
        }

    return {
        "uploaded_count": len(files),
        "files": files,
        "manifest": manifest_payload,
        "pose_recording": pose_summary,
    }


def process_session_analysis(session_id: str, fidelity_tier: FidelityTier) -> None:
    """Run analysis for a session and update persisted status."""

    session = store.get_session(session_id)
    if session is None:
        return

    try:
        store.update_session_status(session_id, SessionStatus.processing, fidelity_tier=fidelity_tier)
        result = _analyze_video(session, fidelity_tier)
        store.update_session_status(
            session_id,
            SessionStatus.completed,
            fidelity_tier=fidelity_tier,
            analysis_result=result,
        )
    except Exception as exc:  # pragma: no cover
        store.update_session_status(
            session_id,
            SessionStatus.failed,
            fidelity_tier=fidelity_tier,
            error_message=str(exc),
        )


def _analyze_video(session: SessionRecord, fidelity_tier: FidelityTier) -> dict[str, object]:
    pose_extractor = PoseExtractor(output_dir=POSE_OUTPUT_DIR)
    ball_tracker = BallTracker(output_dir=BALL_OUTPUT_DIR)
    trc_generator = TRCGenerator(output_dir=TRC_OUTPUT_DIR)
    opensim_runner = OpenSimRunner(output_dir=OPENSIM_OUTPUT_DIR)

    t0 = time.perf_counter()
    client_pose_artifact_path = _find_uploaded_pose_artifact_path(session)
    pose_result = None
    if client_pose_artifact_path is not None:
        pose_result = _build_pose_result_from_uploaded_artifact(session.id, client_pose_artifact_path)
    if pose_result is None:
        pose_result = pose_extractor.run(session_id=session.id, video_path=session.video_path)
    t1 = time.perf_counter()

    user = store.get_user(session.user_id)
    if user is None:
        raise RuntimeError("missing user record")

    throwing_side = "right" if user.handedness.value == "R" else "left"
    lead_side = "left" if throwing_side == "right" else "right"

    ball_result = ball_tracker.run(
        session_id=session.id,
        pose_result=pose_result,
        video_path=session.video_path,
        throwing_side=throwing_side,
    )
    t_ball = time.perf_counter()

    trc_path = trc_generator.run(session_id=session.id, pose_result=pose_result)
    t2 = time.perf_counter()

    scale_config = {
        "height_cm": user.height_cm,
        "weight_kg": user.weight_kg or 75.0,
        "segment_lengths_cm": {},
    }
    scale_json_path = OPENSIM_OUTPUT_DIR / f"{session.id}_scale.json"
    scale_json_path.write_text(json.dumps(scale_config), encoding="utf-8")

    opensim_result = opensim_runner.run(
        session_id=session.id,
        trc_path=trc_path,
        fidelity_tier=fidelity_tier,
        scale_config_path=scale_json_path,
    )
    t3 = time.perf_counter()

    pose_payload = json.loads(pose_result.landmarks_path.read_text(encoding="utf-8"))
    frames: list[dict[str, object]] = pose_payload.get("landmarks", [])

    dt = 1.0 / pose_result.fps
    hand_path = _series_from_points(frames, f"{throwing_side}_wrist", 0, fallback=0.2)
    hand_velocity = central_difference(hand_path, dt)
    peak_hand_speed_mps = max(hand_velocity) * _fidelity_multiplier(fidelity_tier) * 4.5
    velocity_estimate_mph = peak_hand_speed_mps * 2.23694 * 0.88

    lead_knee_y = _series_from_points(frames, f"{lead_side}_knee", 1, fallback=0.7)
    lead_ankle_y = _series_from_points(frames, f"{lead_side}_ankle", 1, fallback=0.9)
    wrist_positions = _positions_from_points(frames, f"{throwing_side}_wrist", fallback=(0.2, 0.6, -0.1))
    ball_positions = _load_ball_positions(ball_result.positions_path, pose_result.frame_count)

    max_knee_height_frame = detect_max_knee_height_frame(lead_knee_y)
    front_foot_contact_frame = detect_front_foot_contact_frame(lead_ankle_y, dt)
    release_frame = detect_ball_release_frame(wrist_positions, ball_positions)

    client_artifacts = _summarize_uploaded_client_artifacts(session)
    manifest = client_artifacts.get("manifest") if isinstance(client_artifacts, dict) else None
    manifest_release_candidate = None
    if isinstance(manifest, dict):
        candidate = manifest.get("release_frame_candidate")
        if isinstance(candidate, int):
            manifest_release_candidate = candidate

    estimated_mass = user.weight_kg if user.weight_kg is not None else 0.42 * user.height_cm - 16.58
    segment_lengths = estimate_segment_lengths(user.height_cm, sex="male")
    segment_masses = estimate_segment_masses(max(estimated_mass, 40.0), sex="male")
    warnings = _build_quality_warnings(
        confidence_score=ball_result.confidence_score,
        detection_coverage=ball_result.detection_coverage,
    )

    if pose_result.backend == "client_pose_recording":
        warnings.append(
            {
                "code": "pose_source_client_recording",
                "severity": "info",
                "message": "Server analysis used uploaded client pose recording as primary pose source.",
                "context": {
                    "pose_backend": pose_result.backend,
                },
            }
        )

    if manifest_release_candidate is not None and (release_frame <= 1 or ball_result.confidence_score < 0.3):
        release_frame = manifest_release_candidate
        warnings.append(
            {
                "code": "release_frame_fallback_to_manifest",
                "severity": "info",
                "message": "Release frame inferred from uploaded client manifest due low tracking confidence.",
                "context": {
                    "manifest_release_frame_candidate": manifest_release_candidate,
                    "ball_tracking_confidence": ball_result.confidence_score,
                },
            }
        )

    kinematic_metrics, kinematic_metrics_quality = _compute_kinematic_metrics(
        frames=frames,
        release_frame=release_frame,
        throwing_side=throwing_side,
        lead_side=lead_side,
        dt=dt,
    )

    warnings.extend(_build_metric_quality_warnings(kinematic_metrics_quality))

    opensim_summary = _build_opensim_summary(opensim_result, fidelity_tier=fidelity_tier)
    ik_summary_status = str(opensim_summary.get("ik", {}).get("status", "unknown"))
    if ik_summary_status != "ok":
        warnings.append(
            {
                "code": "opensim_ik_summary_unavailable",
                "severity": "warning",
                "message": "OpenSim IK output could not be fully summarized.",
                "context": {
                    "status": ik_summary_status,
                    "mode": opensim_result.mode,
                },
            }
        )

    if fidelity_tier in {FidelityTier.full, FidelityTier.research}:
        id_status = str(opensim_summary.get("id", {}).get("status", "unknown"))
        so_status = str(opensim_summary.get("so", {}).get("status", "unknown"))
        if id_status != "ok" or so_status != "ok":
            warnings.append(
                {
                    "code": "opensim_dynamics_summary_incomplete",
                    "severity": "warning",
                    "message": "OpenSim dynamics outputs are incomplete for requested fidelity tier.",
                    "context": {
                        "id_status": id_status,
                        "so_status": so_status,
                        "fidelity_tier": fidelity_tier,
                    },
                }
            )

    if opensim_result.missing_required_artifacts:
        warnings.append(
            {
                "code": "opensim_external_missing_artifacts",
                "severity": "warning",
                "message": (
                    "OpenSim external execution did not produce all required artifacts;"
                    " fallback placeholders were used."
                ),
                "context": {
                    "missing_required_artifacts": opensim_result.missing_required_artifacts,
                    "opensim_mode": opensim_result.mode,
                    "artifact_status": opensim_result.artifact_status,
                },
            }
        )

    return {
        "pipeline": {
            "mode": "staged_pipeline",
            "fidelity_tier": fidelity_tier,
            "pose_backend": pose_result.backend,
            "ball_backend": ball_result.backend,
            "ball_tracking": {
                "confidence_score": ball_result.confidence_score,
                "quality_flags": ball_result.quality_flags,
                "detection_coverage": ball_result.detection_coverage,
                "mean_detection_confidence": ball_result.mean_detection_confidence,
            },
            "frame_count": pose_result.frame_count,
            "fps": pose_result.fps,
            "stage_durations_sec": {
                "pose": round(t1 - t0, 4),
                "ball": round(t_ball - t1, 4),
                "trc": round(t2 - t_ball, 4),
                "opensim": round(t3 - t2, 4),
            },
        },
        "events": {
            "max_knee_height_frame": max_knee_height_frame,
            "front_foot_contact_frame": front_foot_contact_frame,
            "release_frame": release_frame,
            "ball_release_guess_frame": ball_result.release_guess_frame,
            "manifest_release_frame_candidate": manifest_release_candidate,
        },
        "metrics": {
            "peak_hand_speed_mps": round(peak_hand_speed_mps, 3),
            "velocity_estimate_mph": round(velocity_estimate_mph, 2),
            "release_frame": release_frame,
            **kinematic_metrics,
        },
        "metrics_quality": kinematic_metrics_quality,
        "anthropometrics": {
            "estimated_body_mass_kg": round(max(estimated_mass, 40.0), 2),
            "segment_lengths_cm": segment_lengths,
            "segment_masses_kg": segment_masses,
        },
        "opensim_summary": opensim_summary,
        "artifacts": {
            "uploaded_video": str(session.video_path),
            "client_uploaded": client_artifacts,
            "pose_landmarks": str(pose_result.landmarks_path),
            "ball_track": str(ball_result.positions_path),
            "trc": str(trc_path),
            "opensim": {
                "ik_mot": str(opensim_result.ik_mot),
                "id_sto": str(opensim_result.id_sto) if opensim_result.id_sto else None,
                "so_sto": str(opensim_result.soi_sto) if opensim_result.soi_sto else None,
                "mode": opensim_result.mode,
                "log": str(opensim_result.log_path) if opensim_result.log_path else None,
                "metadata": str(opensim_result.metadata_path) if opensim_result.metadata_path else None,
                "artifact_status": opensim_result.artifact_status,
                "missing_required_artifacts": opensim_result.missing_required_artifacts,
            },
        },
        "warnings": warnings,
    }
