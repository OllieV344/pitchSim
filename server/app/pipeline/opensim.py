"""OpenSim stage.

Supports either placeholder artifact generation or an external runner command.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from ..schemas import FidelityTier


@dataclass
class OpenSimResult:
    ik_mot: Path
    id_sto: Path | None
    soi_sto: Path | None
    mode: str
    log_path: Path | None
    metadata_path: Path | None
    artifact_status: dict[str, str]
    missing_required_artifacts: list[str]
    scale_config_path: Path | None = None


class OpenSimRunner:
    """Produces OpenSim artifacts using configured execution mode."""

    def __init__(self, output_dir: Path, command_template: str | None = None) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.command_template = command_template or os.getenv("PITCHSIM_OPENSIM_CMD")

    def run(
        self,
        *,
        session_id: str,
        trc_path: Path,
        fidelity_tier: FidelityTier,
        scale_config_path: Path | None = None,
    ) -> OpenSimResult:
        if self.command_template:
            return self._run_external(
                session_id=session_id,
                trc_path=trc_path,
                fidelity_tier=fidelity_tier,
                scale_config_path=scale_config_path,
            )

        return self._run_placeholder(
            session_id=session_id,
            trc_path=trc_path,
            fidelity_tier=fidelity_tier,
            scale_config_path=scale_config_path,
        )

    @staticmethod
    def _default_ik_rows() -> list[tuple[float, float, float, float]]:
        return [
            (0.0, 4.2, 34.8, 51.3),
            (0.01, 5.1, 37.2, 49.8),
            (0.02, 6.7, 40.4, 46.9),
            (0.03, 8.9, 44.7, 42.6),
        ]

    @staticmethod
    def _default_id_rows() -> list[tuple[float, float, float, float]]:
        return [
            (0.0, 10.4, 17.8, 21.1),
            (0.01, 11.7, 19.0, 22.5),
            (0.02, 12.5, 20.3, 23.8),
            (0.03, 11.9, 19.1, 22.9),
        ]

    @staticmethod
    def _default_so_rows() -> list[tuple[float, float, float, float]]:
        return [
            (0.0, 0.28, 0.42, 0.31),
            (0.01, 0.34, 0.48, 0.39),
            (0.02, 0.41, 0.55, 0.47),
            (0.03, 0.36, 0.50, 0.43),
        ]

    @staticmethod
    def _write_timeseries_artifact(
        *,
        path: Path,
        artifact_label: str,
        columns: Sequence[str],
        rows: Sequence[Sequence[float]],
        comment: str,
    ) -> None:
        if rows:
            time_min = rows[0][0]
            time_max = rows[-1][0]
        else:
            time_min = 0.0
            time_max = 0.0

        lines = [
            f"# {comment}",
            f"name {artifact_label}",
            f"datacolumns {len(columns)}",
            f"datarows {len(rows)}",
            f"range {time_min:.5f} {time_max:.5f}",
            "endheader",
            "\t".join(columns),
        ]
        for row in rows:
            lines.append("\t".join(f"{value:.6f}" for value in row))
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _run_placeholder(
        self,
        *,
        session_id: str,
        trc_path: Path,
        fidelity_tier: FidelityTier,
        scale_config_path: Path | None = None,
    ) -> OpenSimResult:
        _ = trc_path
        _ = scale_config_path
        session_dir = self.output_dir / session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        ik_mot = session_dir / f"{session_id}_ik.mot"
        self._write_timeseries_artifact(
            path=ik_mot,
            artifact_label=f"{session_id}_ik",
            columns=["time", "pelvis_tilt", "hip_flexion_r", "knee_angle_r"],
            rows=self._default_ik_rows(),
            comment="Placeholder IK output",
        )

        id_sto = None
        soi_sto = None
        artifact_status: dict[str, str] = {
            "ik_mot": "placeholder",
            "id_sto": "not_requested",
            "so_sto": "not_requested",
        }
        if fidelity_tier in {FidelityTier.full, FidelityTier.research}:
            id_sto = session_dir / f"{session_id}_id.sto"
            self._write_timeseries_artifact(
                path=id_sto,
                artifact_label=f"{session_id}_id",
                columns=["time", "hip_flexion_moment_r", "knee_moment_r", "ankle_moment_r"],
                rows=self._default_id_rows(),
                comment="Placeholder ID output",
            )
            soi_sto = session_dir / f"{session_id}_so.sto"
            self._write_timeseries_artifact(
                path=soi_sto,
                artifact_label=f"{session_id}_so",
                columns=["time", "glut_max_r", "vas_med_r", "biceps_fem_r"],
                rows=self._default_so_rows(),
                comment="Placeholder SO output",
            )
            artifact_status["id_sto"] = "placeholder"
            artifact_status["so_sto"] = "placeholder"

        metadata_path = self._write_metadata(
            session_id=session_id,
            payload={
                "mode": "placeholder",
                "fidelity_tier": fidelity_tier.value,
                "command": None,
                "returncode": None,
                "duration_sec": 0.0,
                "artifacts": {
                    "ik_mot": {"path": str(ik_mot), "status": artifact_status["ik_mot"]},
                    "id_sto": {"path": str(id_sto) if id_sto else None, "status": artifact_status["id_sto"]},
                    "so_sto": {"path": str(soi_sto) if soi_sto else None, "status": artifact_status["so_sto"]},
                },
                "missing_required_artifacts": [],
            },
        )

        return OpenSimResult(
            ik_mot=ik_mot,
            id_sto=id_sto,
            soi_sto=soi_sto,
            mode="placeholder",
            log_path=None,
            metadata_path=metadata_path,
            artifact_status=artifact_status,
            missing_required_artifacts=[],
            scale_config_path=scale_config_path,
        )

    def _run_external(
        self,
        *,
        session_id: str,
        trc_path: Path,
        fidelity_tier: FidelityTier,
        scale_config_path: Path | None = None,
    ) -> OpenSimResult:
        assert self.command_template is not None
        session_dir = self.output_dir / session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        log_path = session_dir / f"{session_id}_opensim.log"
        metadata_path = session_dir / f"{session_id}_opensim_meta.json"
        ik_mot_path = session_dir / f"{session_id}_ik.mot"
        id_sto_path = session_dir / f"{session_id}_id.sto"
        so_sto_path = session_dir / f"{session_id}_so.sto"
        scale_json = str(scale_config_path) if scale_config_path else ""
        command = self.command_template.format(
            session_id=session_id,
            trc_path=trc_path,
            output_dir=session_dir,
            session_dir=session_dir,
            fidelity_tier=fidelity_tier.value,
            ik_mot_path=ik_mot_path,
            id_sto_path=id_sto_path,
            so_sto_path=so_sto_path,
            log_path=log_path,
            scale_json=scale_json,
        )
        start = time.perf_counter()
        proc = subprocess.run(shlex.split(command), capture_output=True, text=True, check=False)
        duration_sec = round(time.perf_counter() - start, 4)
        log_path.write_text(
            f"command: {command}\nreturncode: {proc.returncode}\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}\n",
            encoding="utf-8",
        )
        if proc.returncode != 0:
            metadata_path.write_text(
                json.dumps(
                    {
                        "mode": "external_command_failed",
                        "fidelity_tier": fidelity_tier.value,
                        "command": command,
                        "returncode": proc.returncode,
                        "duration_sec": duration_sec,
                        "artifacts": {
                            "ik_mot": {"path": str(ik_mot_path), "status": "missing"},
                            "id_sto": {"path": str(id_sto_path), "status": "missing"},
                            "so_sto": {"path": str(so_sto_path), "status": "missing"},
                        },
                        "missing_required_artifacts": ["ik_mot"],
                        "stderr": proc.stderr.strip(),
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            raise RuntimeError(f"OpenSim command failed with code {proc.returncode}: {proc.stderr.strip()}")

        artifact_status: dict[str, str] = {
            "ik_mot": "external" if ik_mot_path.exists() else "placeholder_fallback",
            "id_sto": "not_requested",
            "so_sto": "not_requested",
        }
        missing_required_artifacts: list[str] = []

        if not ik_mot_path.exists():
            self._write_timeseries_artifact(
                path=ik_mot_path,
                artifact_label=f"{session_id}_ik_fallback",
                columns=["time", "pelvis_tilt", "hip_flexion_r", "knee_angle_r"],
                rows=self._default_ik_rows(),
                comment="External run completed; generated fallback IK artifact",
            )
            missing_required_artifacts.append("ik_mot")

        id_sto = None
        soi_sto = None
        requires_dynamics = fidelity_tier in {FidelityTier.full, FidelityTier.research}
        if requires_dynamics:
            id_sto = id_sto_path
            soi_sto = so_sto_path

            if id_sto.exists():
                artifact_status["id_sto"] = "external"
            else:
                self._write_timeseries_artifact(
                    path=id_sto,
                    artifact_label=f"{session_id}_id_fallback",
                    columns=["time", "hip_flexion_moment_r", "knee_moment_r", "ankle_moment_r"],
                    rows=self._default_id_rows(),
                    comment="External run completed; generated fallback ID artifact",
                )
                artifact_status["id_sto"] = "placeholder_fallback"
                missing_required_artifacts.append("id_sto")

            if soi_sto.exists():
                artifact_status["so_sto"] = "external"
            else:
                self._write_timeseries_artifact(
                    path=soi_sto,
                    artifact_label=f"{session_id}_so_fallback",
                    columns=["time", "glut_max_r", "vas_med_r", "biceps_fem_r"],
                    rows=self._default_so_rows(),
                    comment="External run completed; generated fallback SO artifact",
                )
                artifact_status["so_sto"] = "placeholder_fallback"
                missing_required_artifacts.append("so_sto")
        else:
            if id_sto_path.exists():
                id_sto = id_sto_path
                artifact_status["id_sto"] = "external_optional"
            if so_sto_path.exists():
                soi_sto = so_sto_path
                artifact_status["so_sto"] = "external_optional"

        mode = "external_command" if not missing_required_artifacts else "external_command_with_fallback"
        metadata_path.write_text(
            json.dumps(
                {
                    "mode": mode,
                    "fidelity_tier": fidelity_tier.value,
                    "command": command,
                    "returncode": proc.returncode,
                    "duration_sec": duration_sec,
                    "artifacts": {
                        "ik_mot": {"path": str(ik_mot_path), "status": artifact_status["ik_mot"]},
                        "id_sto": {"path": str(id_sto) if id_sto else None, "status": artifact_status["id_sto"]},
                        "so_sto": {"path": str(soi_sto) if soi_sto else None, "status": artifact_status["so_sto"]},
                    },
                    "missing_required_artifacts": missing_required_artifacts,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        return OpenSimResult(
            ik_mot=ik_mot_path,
            id_sto=id_sto,
            soi_sto=soi_sto,
            mode=mode,
            log_path=log_path,
            metadata_path=metadata_path,
            artifact_status=artifact_status,
            missing_required_artifacts=missing_required_artifacts,
            scale_config_path=scale_config_path,
        )

    def _write_metadata(self, *, session_id: str, payload: dict[str, object]) -> Path:
        path = self.output_dir / f"{session_id}_opensim_meta.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return path
