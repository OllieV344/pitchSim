from __future__ import annotations

import json
import time
from pathlib import Path

from app.main import app
from fastapi.testclient import TestClient


def _create_user(client: TestClient) -> str:
    response = client.post(
        "/api/v1/users",
        json={
            "name": "Test Pitcher",
            "height_cm": 185.0,
            "handedness": "R",
            "weight_kg": 85.0,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_session_upload_and_analysis_flow() -> None:
    with TestClient(app) as client:
        health_resp = client.get("/api/v1/health")
        assert health_resp.status_code == 200
        assert health_resp.json()["status"] == "ok"
        assert health_resp.json()["service"] == "pitchsim-api"

        user_id = _create_user(client)

        upload_resp = client.post(
            "/api/v1/sessions",
            data={
                "user_id": user_id,
                "session_metadata": json.dumps(
                    {
                        "recorded_pose_frame_count": 42,
                        "release_frame_candidate": 17,
                        "ball_tracking_source": "wrist_heuristic",
                    }
                ),
            },
            files={"video": ("pitch.mov", b"0" * 40960, "video/quicktime")},
        )
        assert upload_resp.status_code == 201
        session_id = upload_resp.json()["id"]
        assert upload_resp.json()["upload_metadata"]["recorded_pose_frame_count"] == 42
        assert upload_resp.json()["uploaded_artifacts"] == []

        artifacts_resp = client.post(
            f"/api/v1/sessions/{session_id}/artifacts",
            files=[
                (
                    "artifacts",
                    (
                        "pose.pose.json",
                        json.dumps(
                            {
                                "total_frames": 42,
                                "recorded_at": "2026-06-20T00:00:00Z",
                                "frames": [
                                    {
                                        "timestamp_sec": 0.0,
                                        "joints": {
                                            "rightWrist": {"x": 0.3, "y": 0.6, "confidence": 0.9},
                                            "leftKnee": {"x": 0.2, "y": 0.8, "confidence": 0.8},
                                            "leftAnkle": {"x": 0.2, "y": 0.95, "confidence": 0.8},
                                        },
                                    },
                                    {
                                        "timestamp_sec": 0.033,
                                        "joints": {
                                            "rightWrist": {"x": 0.35, "y": 0.58, "confidence": 0.9},
                                            "leftKnee": {"x": 0.2, "y": 0.79, "confidence": 0.8},
                                            "leftAnkle": {"x": 0.2, "y": 0.95, "confidence": 0.8},
                                        },
                                    },
                                ],
                            }
                        ).encode("utf-8"),
                        "application/json",
                    ),
                ),
                (
                    "artifacts",
                    (
                        "session.manifest.json",
                        json.dumps(
                            {
                                "release_frame_candidate": 17,
                                "recorded_pose_frame_count": 42,
                                "ball_tracking_source": "wrist_heuristic",
                            }
                        ).encode("utf-8"),
                        "application/json",
                    ),
                ),
            ],
        )
        assert artifacts_resp.status_code == 200
        artifact_payload = artifacts_resp.json()
        assert artifact_payload["uploaded_count"] == 2
        assert len(artifact_payload["uploaded_artifacts"]) == 2

        analyze_resp = client.post(
            f"/api/v1/sessions/{session_id}/analyze",
            json={"fidelity_tier": "quick"},
        )
        assert analyze_resp.status_code == 200

        detail = None
        for _ in range(20):
            detail_resp = client.get(f"/api/v1/sessions/{session_id}")
            assert detail_resp.status_code == 200
            detail = detail_resp.json()
            if detail["status"] == "completed":
                break
            time.sleep(0.05)

        assert detail is not None
        assert detail["status"] == "completed"
        assert detail["analysis_result"] is not None
        assert detail["upload_metadata"]["release_frame_candidate"] == 17
        assert len(detail["uploaded_artifacts"]) == 2
        analysis = detail["analysis_result"]
        assert analysis["pipeline"]["pose_backend"] == "client_pose_recording"
        assert analysis["artifacts"]["client_uploaded"]["uploaded_count"] == 2
        assert analysis["events"]["manifest_release_frame_candidate"] == 17
        assert analysis["artifacts"]["client_uploaded"]["manifest"]["release_frame_candidate"] == 17
        assert analysis["pipeline"]["mode"] == "staged_pipeline"
        assert analysis["pipeline"]["pose_backend"] in {"synthetic", "mediapipe", "client_pose_recording"}
        assert analysis["pipeline"]["ball_backend"] in {"pose_heuristic", "yolo_g_h_filter"}
        assert "ball" in analysis["pipeline"]["stage_durations_sec"]
        ball_quality = analysis["pipeline"]["ball_tracking"]
        assert 0.0 <= ball_quality["confidence_score"] <= 1.0
        assert isinstance(ball_quality["quality_flags"], list)
        assert len(ball_quality["quality_flags"]) > 0
        assert 0.0 <= ball_quality["detection_coverage"] <= 1.0
        assert "ball_release_guess_frame" in analysis["events"]
        metrics = analysis["metrics"]
        assert "hip_shoulder_separation_deg" in metrics
        assert "trunk_tilt_deg" in metrics
        assert "stride_length_norm_shoulder_width" in metrics
        assert "elbow_extension_velocity_proxy_deg_per_s" in metrics
        assert "release_height_norm" in metrics
        metrics_quality = analysis["metrics_quality"]
        assert "hip_shoulder_separation_deg" in metrics_quality
        assert "trunk_tilt_deg" in metrics_quality
        assert "stride_length_norm_shoulder_width" in metrics_quality
        assert "elbow_extension_velocity_proxy_deg_per_s" in metrics_quality
        assert "release_height_norm" in metrics_quality
        assert 0.0 <= metrics_quality["hip_shoulder_separation_deg"]["confidence_score"] <= 1.0
        assert isinstance(analysis["warnings"], list)
        warning_codes = {w["code"] for w in analysis["warnings"]}
        assert "pose_source_client_recording" in warning_codes
        assert "low_ball_tracking_confidence" in warning_codes
        assert "low_metric_confidence" in warning_codes
        assert Path(analysis["artifacts"]["pose_landmarks"]).exists()
        assert Path(analysis["artifacts"]["ball_track"]).exists()
        assert Path(analysis["artifacts"]["trc"]).exists()
        assert Path(analysis["artifacts"]["opensim"]["ik_mot"]).exists()
        assert Path(analysis["artifacts"]["opensim"]["metadata"]).exists()
        assert analysis["artifacts"]["opensim"]["artifact_status"]["ik_mot"] in {
            "placeholder",
            "external",
            "placeholder_fallback",
        }
        opensim_summary = analysis["opensim_summary"]
        ik_summary = opensim_summary["ik"]
        assert ik_summary["status"] == "ok"
        assert ik_summary["row_count"] > 0
        assert "column_stats" in ik_summary
        assert opensim_summary["id"]["status"] in {"not_requested", "ok", "external_optional"}
        assert opensim_summary["so"]["status"] in {"not_requested", "ok", "external_optional"}

        simulate_resp = client.post(
            f"/api/v1/sessions/{session_id}/simulate",
            json={"timing_offset_ms": 15.0, "speed_multiplier": 1.1, "rom_delta_deg": 5.0},
        )
        assert simulate_resp.status_code == 200
        payload = simulate_resp.json()
        assert payload["predicted_velocity_mph"] > 0

        export_resp = client.get(f"/api/v1/sessions/{session_id}/export/csv")
        assert export_resp.status_code == 200
        assert "metric,value" in export_resp.text

        opensim_ik_resp = client.get(f"/api/v1/sessions/{session_id}/artifacts/opensim/ik_mot")
        assert opensim_ik_resp.status_code == 200
        assert "Placeholder IK output" in opensim_ik_resp.text or "fallback IK artifact" in opensim_ik_resp.text

        opensim_meta_resp = client.get(f"/api/v1/sessions/{session_id}/artifacts/opensim/metadata")
        assert opensim_meta_resp.status_code == 200
        opensim_meta = json.loads(opensim_meta_resp.text)
        assert "mode" in opensim_meta

        opensim_missing_resp = client.get(f"/api/v1/sessions/{session_id}/artifacts/opensim/so_sto")
        assert opensim_missing_resp.status_code == 404
