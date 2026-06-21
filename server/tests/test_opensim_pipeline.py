from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Ensure server/ and project root are on sys.path so opensim_pipeline and shared are found
_SERVER_DIR = Path(__file__).resolve().parents[1]
_PROJECT_ROOT = _SERVER_DIR.parent
for _p in (_SERVER_DIR, _PROJECT_ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

# ---------------------------------------------------------------------------
# Section 1: marker_map.py — pure data, no mocking needed
# ---------------------------------------------------------------------------

from opensim_pipeline.marker_map import ALL_MARKERS, MARKER_MAP, get_expected_marker_count  # noqa: E402


class TestMarkerMap:
    EXPECTED_JOINTS = frozenset({
        "head", "neck", "spine_mid", "root",
        "left_shoulder", "right_shoulder",
        "left_elbow", "right_elbow",
        "left_wrist", "right_wrist",
        "left_hip", "right_hip",
        "left_knee", "right_knee",
        "left_ankle", "right_ankle",
        "left_foot", "right_foot",
        "left_hand", "right_hand",
    })

    def test_has_all_expected_joint_keys(self):
        assert set(MARKER_MAP.keys()) == self.EXPECTED_JOINTS

    def test_each_joint_has_at_least_one_marker(self):
        for joint, markers in MARKER_MAP.items():
            assert len(markers) >= 1, f"Joint {joint!r} has no markers"

    def test_marker_count_is_at_least_30(self):
        assert get_expected_marker_count() >= 30

    def test_all_markers_length_matches_marker_count(self):
        assert len(ALL_MARKERS) == get_expected_marker_count()

    def test_no_duplicate_marker_names(self):
        flat = [m for markers in MARKER_MAP.values() for m in markers]
        assert len(flat) == len(set(flat)), "Duplicate marker names found across joints"

    def test_all_markers_are_sorted(self):
        assert sorted(ALL_MARKERS) == ALL_MARKERS

    def test_marker_count_matches_actual_distinct_markers(self):
        actual = len({m for markers in MARKER_MAP.values() for m in markers})
        assert get_expected_marker_count() == actual


# ---------------------------------------------------------------------------
# Section 2: Script arg-parsers and scale_model helpers
#
# scale_model.py / run_ik.py / run_id.py / run_so.py all have
# `import opensim as osim` at module level, so we patch sys.modules
# before the first import.
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def _opensim_mock():
    mock = MagicMock()
    with patch.dict("sys.modules", {"opensim": mock}):
        yield mock


class TestScaleModel:
    @pytest.fixture(autouse=True)
    def _import(self):
        with patch.dict("sys.modules", {"opensim": MagicMock()}):
            import opensim_pipeline.scale_model as _m
        self.mod = _m

    def test_compute_scale_factors_default(self):
        factors = self.mod.compute_scale_factors({"height_cm": 175.0})
        assert factors == {"default": 1.0}

    def test_compute_scale_factors_custom_height(self):
        factors = self.mod.compute_scale_factors({"height_cm": 180.0})
        assert factors == {"default": 180.0 / 175.0}

    def test_compute_scale_factors_with_segments(self):
        factors = self.mod.compute_scale_factors({
            "height_cm": 175.0,
            "segment_lengths_cm": {"torso": 30.0, "thigh": 26.0},
        })
        assert factors["torso"] == pytest.approx(30.0 / 28.6)
        assert factors["thigh"] == pytest.approx(26.0 / 24.5)
        assert factors["default"] == 1.0

    def test_compute_scale_factors_unknown_segment_defaults_to_overall(self):
        factors = self.mod.compute_scale_factors({
            "height_cm": 190.0,
            "segment_lengths_cm": {"bogus": 20.0},
        })
        assert factors["bogus"] == 190.0 / 175.0

    def test_parse_args(self):
        args = self.mod.parse_args([
            "--model", "/path/to/model.osim",
            "--scale-json", "/path/to/scale.json",
            "--output", "/path/to/output.osim",
        ])
        assert args.model == "/path/to/model.osim"
        assert args.scale_json == "/path/to/scale.json"
        assert args.output == "/path/to/output.osim"


class TestRunIK:
    @pytest.fixture(autouse=True)
    def _import(self):
        with patch.dict("sys.modules", {"opensim": MagicMock()}):
            import opensim_pipeline.run_ik as _m
        self.mod = _m

    def test_parse_args_required(self):
        args = self.mod.parse_args([
            "--model", "/m.osim",
            "--trc", "/t.trc",
            "--output", "/o.mot",
        ])
        assert args.model == "/m.osim"
        assert args.trc == "/t.trc"
        assert args.output == "/o.mot"
        assert args.weights_json is None

    def test_parse_args_with_weights(self):
        args = self.mod.parse_args([
            "--model", "/m.osim",
            "--trc", "/t.trc",
            "--output", "/o.mot",
            "--weights-json", "/w.json",
        ])
        assert args.weights_json == "/w.json"


class TestRunID:
    @pytest.fixture(autouse=True)
    def _import(self):
        with patch.dict("sys.modules", {"opensim": MagicMock()}):
            import opensim_pipeline.run_id as _m
        self.mod = _m

    def test_parse_args_required(self):
        args = self.mod.parse_args([
            "--model", "/m.osim",
            "--ik-mot", "/i.mot",
            "--output", "/o.sto",
        ])
        assert args.model == "/m.osim"
        assert args.ik_mot == "/i.mot"
        assert args.output == "/o.sto"
        assert args.grf_xml is None

    def test_parse_args_with_grf(self):
        args = self.mod.parse_args([
            "--model", "/m.osim",
            "--ik-mot", "/i.mot",
            "--output", "/o.sto",
            "--grf-xml", "/g.xml",
        ])
        assert args.grf_xml == "/g.xml"


class TestRunSO:
    @pytest.fixture(autouse=True)
    def _import(self):
        with patch.dict("sys.modules", {"opensim": MagicMock()}):
            import opensim_pipeline.run_so as _m
        self.mod = _m

    def test_parse_args_required(self):
        args = self.mod.parse_args([
            "--model", "/m.osim",
            "--ik-mot", "/i.mot",
            "--output", "/o.sto",
        ])
        assert args.model == "/m.osim"
        assert args.ik_mot == "/i.mot"
        assert args.output == "/o.sto"
        assert args.id_sto is None

    def test_parse_args_with_id_sto(self):
        args = self.mod.parse_args([
            "--model", "/m.osim",
            "--ik-mot", "/i.mot",
            "--output", "/o.sto",
            "--id-sto", "/d.sto",
        ])
        assert args.id_sto == "/d.sto"


# ---------------------------------------------------------------------------
# Section 3: run_pipeline.py — orchestration via subprocess (no opensim dep)
# ---------------------------------------------------------------------------

from opensim_pipeline.run_pipeline import TIERS, parse_args, run_stage  # noqa: E402
from opensim_pipeline.run_pipeline import main as pipeline_main  # noqa: E402


class TestRunPipeline:
    def test_parse_args_default_tier(self):
        args = parse_args([
            "--session-id", "s1",
            "--trc", "/t.trc",
            "--scale", "/s.json",
            "--output", "/tmp/out",
        ])
        assert args.session_id == "s1"
        assert args.tier == "quick"

    def test_parse_args_explicit_tier(self):
        for tier in TIERS:
            args = parse_args([
                "--session-id", "s1",
                "--trc", "/t.trc",
                "--scale", "/s.json",
                "--output", "/tmp/out",
                "--tier", tier,
            ])
            assert args.tier == tier

    def test_run_stage_logs_output(self, tmp_path: Path):
        log_dir = tmp_path / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        mock_proc = MagicMock(returncode=0, stdout="done", stderr="")
        with patch.object(subprocess, "run", return_value=mock_proc):
            result = run_stage("dummy.py", ["--flag"], log_dir, "test_stage")

        assert result["stage"] == "test_stage"
        assert result["returncode"] == 0
        assert result["error"] is None
        assert "duration_sec" in result
        log_file = log_dir / "test_stage.log"
        assert log_file.exists()
        assert "done" in log_file.read_text(encoding="utf-8")

    def test_run_stage_records_error(self, tmp_path: Path):
        log_dir = tmp_path / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        mock_proc = MagicMock(returncode=1, stdout="", stderr="something went wrong")
        with patch.object(subprocess, "run", return_value=mock_proc):
            result = run_stage("dummy.py", [], log_dir, "fail_stage")

        assert result["returncode"] == 1
        assert "something went wrong" in result["error"]

    # -- orchestration tier tests -------------------------------------------

    @staticmethod
    def _mock_successful_run():
        """Return a mock subprocess.run that succeeds and creates expected outputs."""
        return MagicMock(returncode=0, stdout="ok", stderr="")

    def _run_pipeline(self, tmp_path: Path, tier: str, subprocess_side_effects=None):
        """Execute pipeline_main with given tier, returning the metadata dict."""
        args = [
            "--session-id", "test-session",
            "--trc", str(tmp_path / "markers.trc"),
            "--scale", str(tmp_path / "scale.json"),
            "--output", str(tmp_path / "output"),
            "--tier", tier,
        ]
        for f in ["markers.trc", "scale.json"]:
            (tmp_path / f).write_text("{}", encoding="utf-8")

        out_dir = tmp_path / "output"
        out_dir.mkdir(parents=True, exist_ok=True)

        # Only create output files for stages that will run in this tier
        out_files = ["test-session_scaled.osim", "test-session_ik.mot"]
        if tier in ("full", "research"):
            out_files += ["test-session_id.sto", "test-session_so.sto"]
        for name in out_files:
            (out_dir / name).write_text("", encoding="utf-8")

        with patch.object(subprocess, "run") as mock_run:
            if subprocess_side_effects is not None:
                mock_run.side_effect = subprocess_side_effects
            else:
                mock_run.return_value = self._mock_successful_run()

            with patch.object(sys, "argv", ["run_pipeline.py", *args]):
                pipeline_main()

        metadata_path = out_dir / "test-session_metadata.json"
        assert metadata_path.exists(), f"Metadata not written at {metadata_path}"
        return json.loads(metadata_path.read_text(encoding="utf-8"))

    def test_main_quick_tier_calls_scale_and_ik_only(self, tmp_path: Path):
        metadata = self._run_pipeline(tmp_path, "quick")
        assert metadata["tier"] == "quick"
        assert metadata["status"] == "completed"
        stage_names = [s["stage"] for s in metadata["stages"]]
        assert stage_names == ["scale_model", "ik"]
        assert metadata["artifacts"]["id_sto"] is None
        assert metadata["artifacts"]["so_sto"] is None

    def test_main_full_tier_calls_all_stages(self, tmp_path: Path):
        metadata = self._run_pipeline(tmp_path, "full")
        stage_names = [s["stage"] for s in metadata["stages"]]
        assert stage_names == ["scale_model", "ik", "id", "so"]
        assert metadata["status"] == "completed"

    def test_main_research_tier_calls_all_stages(self, tmp_path: Path):
        metadata = self._run_pipeline(tmp_path, "research")
        stage_names = [s["stage"] for s in metadata["stages"]]
        assert stage_names == ["scale_model", "ik", "id", "so"]
        assert metadata["status"] == "completed"

    def test_main_scale_failure_continues_with_generic_model(self, tmp_path: Path):
        scale_fail = MagicMock(returncode=1, stdout="", stderr="scale error")
        success = MagicMock(returncode=0, stdout="ok", stderr="")
        side_effects = [scale_fail, success, success, success]

        out_dir = tmp_path / "output"
        out_dir.mkdir(parents=True, exist_ok=True)
        # Create IK output only (scale output won't exist due to failure)
        (out_dir / "test-session_ik.mot").write_text("", encoding="utf-8")

        args = [
            "--session-id", "test-session",
            "--trc", str(tmp_path / "markers.trc"),
            "--scale", str(tmp_path / "scale.json"),
            "--output", str(out_dir),
            "--tier", "full",
        ]
        for f in ["markers.trc", "scale.json"]:
            (tmp_path / f).write_text("{}", encoding="utf-8")

        with patch.object(subprocess, "run", side_effect=side_effects):
            with patch.object(sys, "argv", ["run_pipeline.py", *args]):
                with pytest.raises(SystemExit):
                    pipeline_main()

        metadata = json.loads((out_dir / "test-session_metadata.json").read_text(encoding="utf-8"))
        assert metadata["status"] == "error"
        assert len(metadata["errors"]) == 1
        assert "scale error" in metadata["errors"][0]
        assert metadata["artifacts"]["scaled_model"] is None

    def test_main_ik_failure_records_error(self, tmp_path: Path):
        success = MagicMock(returncode=0, stdout="ok", stderr="")
        ik_fail = MagicMock(returncode=1, stdout="", stderr="IK failed")

        out_dir = tmp_path / "output"
        out_dir.mkdir(parents=True, exist_ok=True)

        args = [
            "--session-id", "test-session",
            "--trc", str(tmp_path / "markers.trc"),
            "--scale", str(tmp_path / "scale.json"),
            "--output", str(out_dir),
            "--tier", "quick",
        ]
        for f in ["markers.trc", "scale.json"]:
            (tmp_path / f).write_text("{}", encoding="utf-8")

        with patch.object(subprocess, "run", side_effect=[success, ik_fail]):
            with patch.object(sys, "argv", ["run_pipeline.py", *args]):
                with pytest.raises(SystemExit):
                    pipeline_main()

        metadata = json.loads((out_dir / "test-session_metadata.json").read_text(encoding="utf-8"))
        assert metadata["status"] == "error"
        assert any("IK failed" in e for e in metadata["errors"])

    def test_metadata_structure(self, tmp_path: Path):
        metadata = self._run_pipeline(tmp_path, "quick")
        assert "session_id" in metadata
        assert "tier" in metadata
        assert "status" in metadata
        assert "duration_sec" in metadata
        assert "artifacts" in metadata
        assert "stages" in metadata
        assert "errors" in metadata
        assert metadata["session_id"] == "test-session"
        for s in metadata["stages"]:
            for key in ("stage", "returncode", "duration_sec", "log_path", "error"):
                assert key in s, f"Missing key {key!r} in stage {s.get('stage')}"

    def test_logs_directory_created(self, tmp_path: Path):
        out_dir = tmp_path / "output-logs"
        args = [
            "--session-id", "s1",
            "--trc", str(tmp_path / "markers.trc"),
            "--scale", str(tmp_path / "scale.json"),
            "--output", str(out_dir),
            "--tier", "quick",
        ]
        for f in ["markers.trc", "scale.json"]:
            (tmp_path / f).write_text("{}", encoding="utf-8")
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "s1_scaled.osim").write_text("", encoding="utf-8")
        (out_dir / "s1_ik.mot").write_text("", encoding="utf-8")

        with patch.object(subprocess, "run", return_value=self._mock_successful_run()):
            with patch.object(sys, "argv", ["run_pipeline.py", *args]):
                pipeline_main()

        assert (out_dir / "logs").is_dir()
        assert (out_dir / "logs" / "scale_model.log").exists()
        assert (out_dir / "logs" / "ik.log").exists()


# ---------------------------------------------------------------------------
# Section 4: app.pipeline.opensim — OpenSimRunner tests
# ---------------------------------------------------------------------------

from app.pipeline.opensim import OpenSimRunner  # noqa: E402
from app.schemas import FidelityTier  # noqa: E402


class TestOpenSimRunner:
    def test_init_creates_output_dir(self, tmp_path: Path):
        out = tmp_path / "nonexistent" / "deep"
        OpenSimRunner(output_dir=out)
        assert out.is_dir()

    def test_run_external_substitutes_command_template(self, tmp_path: Path):
        session_dir = tmp_path / "sub-test"
        session_dir.mkdir(parents=True, exist_ok=True)
        runner = OpenSimRunner(
            output_dir=tmp_path,
            command_template="run --session {session_id} --trc {trc_path} "
                             "--output-dir {session_dir} --scale {scale_json}",
        )
        trc = tmp_path / "markers.trc"
        trc.write_text("", encoding="utf-8")
        scale_json = tmp_path / "scale.json"
        scale_json.write_text("{}", encoding="utf-8")

        with patch.object(subprocess, "run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
            for name in ["sub-test_ik.mot", "sub-test_id.sto", "sub-test_so.sto"]:
                (session_dir / name).write_text("", encoding="utf-8")

            result = runner.run(
                session_id="sub-test",
                trc_path=trc,
                fidelity_tier=FidelityTier.quick,
                scale_config_path=scale_json,
            )

        assert result.mode != "external_command_failed"
        call_args = mock_run.call_args[0][0] if mock_run.call_args else ""
        assert "sub-test" in call_args
        assert str(trc) in call_args
        assert str(session_dir) in call_args
        assert str(scale_json) in call_args

    def test_run_external_session_dir_created(self, tmp_path: Path):
        runner = OpenSimRunner(
            output_dir=tmp_path,
            command_template="dummy --session {session_id}",
        )
        trc = tmp_path / "markers.trc"
        trc.write_text("", encoding="utf-8")
        (tmp_path / "scale.json").write_text("{}", encoding="utf-8")

        with patch.object(subprocess, "run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
            for name in ["session-dir-test_ik.mot", "session-dir-test_id.sto", "session-dir-test_so.sto"]:
                (tmp_path / name).write_text("", encoding="utf-8")

            runner.run(
                session_id="session-dir-test",
                trc_path=trc,
                fidelity_tier=FidelityTier.quick,
                scale_config_path=tmp_path / "scale.json",
            )

        session_dir = tmp_path / "session-dir-test"
        assert session_dir.is_dir()

    @pytest.mark.parametrize("tier", [FidelityTier.quick, FidelityTier.full, FidelityTier.research])
    def test_run_placeholder_produces_artifacts(self, tmp_path: Path, tier: FidelityTier):
        runner = OpenSimRunner(output_dir=tmp_path)
        trc = tmp_path / "placeholder.trc"
        trc.write_text("", encoding="utf-8")

        result = runner.run(
            session_id="placeholder-test",
            trc_path=trc,
            fidelity_tier=tier,
        )

        assert result.ik_mot.exists()
        assert result.mode == "placeholder"
        expected_dynamics = tier in {FidelityTier.full, FidelityTier.research}
        if expected_dynamics:
            assert result.id_sto is not None and result.id_sto.exists()
            assert result.soi_sto is not None and result.soi_sto.exists()
        else:
            assert result.id_sto is None
            assert result.soi_sto is None
        assert result.metadata_path is not None and result.metadata_path.exists()
        meta = json.loads(result.metadata_path.read_text(encoding="utf-8"))
        assert meta["mode"] == "placeholder"
        assert meta["fidelity_tier"] == tier.value

    def test_placeholder_artifact_content(self, tmp_path: Path):
        runner = OpenSimRunner(output_dir=tmp_path)
        trc = tmp_path / "t.trc"
        trc.write_text("", encoding="utf-8")

        result = runner.run(
            session_id="content-test",
            trc_path=trc,
            fidelity_tier=FidelityTier.quick,
        )

        content = result.ik_mot.read_text(encoding="utf-8")
        assert "Placeholder IK output" in content
        assert "endheader" in content
        assert "time" in content

    def test_run_external_success_quick(self, tmp_path: Path):
        """External command succeeds for quick tier — only IK is requested."""
        session_dir = tmp_path / "ext-success"
        session_dir.mkdir(parents=True, exist_ok=True)
        runner = OpenSimRunner(
            output_dir=tmp_path,
            command_template="echo quick-success",
        )
        trc = tmp_path / "m.trc"
        trc.write_text("", encoding="utf-8")
        (tmp_path / "scale.json").write_text("{}", encoding="utf-8")

        with patch.object(subprocess, "run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
            # Only create IK output (no ID/SO — quick tier didn't request them)
            (session_dir / "ext-success_ik.mot").write_text("fake", encoding="utf-8")

            result = runner.run(
                session_id="ext-success",
                trc_path=trc,
                fidelity_tier=FidelityTier.quick,
                scale_config_path=tmp_path / "scale.json",
            )

        assert result.mode in ("external_command", "external_command_with_fallback")
        assert result.artifact_status["ik_mot"] == "external"
        assert result.artifact_status["id_sto"] == "not_requested"

    def test_run_external_failure_raises(self, tmp_path: Path):
        runner = OpenSimRunner(
            output_dir=tmp_path,
            command_template="python -c 'import sys; sys.exit(1)'",
        )
        trc = tmp_path / "m.trc"
        trc.write_text("", encoding="utf-8")
        (tmp_path / "scale.json").write_text("{}", encoding="utf-8")

        with patch.object(subprocess, "run") as mock_run:
            mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="error msg")

            with pytest.raises(RuntimeError, match="OpenSim command failed"):
                runner.run(
                    session_id="ext-fail",
                    trc_path=trc,
                    fidelity_tier=FidelityTier.quick,
                    scale_config_path=tmp_path / "scale.json",
                )

    def test_run_external_fallback_when_missing_ik(self, tmp_path: Path):
        """When external command succeeds but no IK file is produced, fallback is generated."""
        runner = OpenSimRunner(
            output_dir=tmp_path,
            command_template="echo no-op",
        )
        trc = tmp_path / "m.trc"
        trc.write_text("", encoding="utf-8")
        (tmp_path / "scale.json").write_text("{}", encoding="utf-8")

        with patch.object(subprocess, "run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
            result = runner.run(
                session_id="ext-missing-ik",
                trc_path=trc,
                fidelity_tier=FidelityTier.quick,
                scale_config_path=tmp_path / "scale.json",
            )

        assert result.mode == "external_command_with_fallback"
        # Fallback should have been written
        assert result.ik_mot.exists()
        assert "fallback IK artifact" in result.ik_mot.read_text(encoding="utf-8")
        assert "ik_mot" in result.missing_required_artifacts

    def test_run_external_full_tier_produces_dynamics(self, tmp_path: Path):
        session_dir = tmp_path / "ext-full"
        session_dir.mkdir(parents=True, exist_ok=True)
        runner = OpenSimRunner(
            output_dir=tmp_path,
            command_template="echo full-success",
        )
        trc = tmp_path / "m.trc"
        trc.write_text("", encoding="utf-8")
        (tmp_path / "scale.json").write_text("{}", encoding="utf-8")

        with patch.object(subprocess, "run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
            for name in ["ext-full_ik.mot", "ext-full_id.sto", "ext-full_so.sto"]:
                (session_dir / name).write_text("fake", encoding="utf-8")

            result = runner.run(
                session_id="ext-full",
                trc_path=trc,
                fidelity_tier=FidelityTier.full,
                scale_config_path=tmp_path / "scale.json",
            )

        assert result.artifact_status["id_sto"] == "external"
        assert result.artifact_status["so_sto"] == "external"
        assert result.id_sto is not None and result.id_sto.exists()
        assert result.soi_sto is not None and result.soi_sto.exists()

    def test_run_external_quick_tier_detects_extra_outputs(self, tmp_path: Path):
        """In quick tier, if ID/SO files happen to exist, they appear as external_optional."""
        session_dir = tmp_path / "ext-quick-extra"
        session_dir.mkdir(parents=True, exist_ok=True)
        runner = OpenSimRunner(
            output_dir=tmp_path,
            command_template="echo quick",
        )
        trc = tmp_path / "m.trc"
        trc.write_text("", encoding="utf-8")
        (tmp_path / "scale.json").write_text("{}", encoding="utf-8")

        with patch.object(subprocess, "run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
            for name in ["ext-quick-extra_ik.mot", "ext-quick-extra_id.sto", "ext-quick-extra_so.sto"]:
                (session_dir / name).write_text("fake", encoding="utf-8")

            result = runner.run(
                session_id="ext-quick-extra",
                trc_path=trc,
                fidelity_tier=FidelityTier.quick,
                scale_config_path=tmp_path / "scale.json",
            )

        assert result.artifact_status["id_sto"] == "external_optional"
        assert result.artifact_status["so_sto"] == "external_optional"

    def test_placeholder_quick_artifact_status(self, tmp_path: Path):
        runner = OpenSimRunner(output_dir=tmp_path)
        trc = tmp_path / "t.trc"
        trc.write_text("", encoding="utf-8")
        result = runner.run(session_id="ps", trc_path=trc, fidelity_tier=FidelityTier.quick)
        assert result.artifact_status == {
            "ik_mot": "placeholder",
            "id_sto": "not_requested",
            "so_sto": "not_requested",
        }

    def test_placeholder_full_artifact_status(self, tmp_path: Path):
        runner = OpenSimRunner(output_dir=tmp_path)
        trc = tmp_path / "t.trc"
        trc.write_text("", encoding="utf-8")
        result = runner.run(session_id="pf", trc_path=trc, fidelity_tier=FidelityTier.full)
        assert result.artifact_status == {
            "ik_mot": "placeholder",
            "id_sto": "placeholder",
            "so_sto": "placeholder",
        }


# ---------------------------------------------------------------------------
# Section 5: app.services.analysis — scale.json written before OpenSim run
# ---------------------------------------------------------------------------

from app.schemas import FidelityTier, Handedness, SessionStatus  # noqa: E402
from app.services.analysis import _analyze_video  # noqa: E402
from app.store import SessionRecord, UserRecord  # noqa: E402


def _make_session(id: str = "test-session") -> SessionRecord:
    return SessionRecord(
        id=id,
        user_id="user-1",
        status=SessionStatus.uploaded,
        video_filename="pitch.mp4",
        video_path=Path("/tmp/fake.mp4"),
        created_at=datetime(2026, 6, 20, 12, 0, 0),
        updated_at=datetime(2026, 6, 20, 12, 0, 0),
        uploaded_artifacts=[],
    )


def _make_user() -> UserRecord:
    return UserRecord(
        id="user-1",
        name="Test Pitcher",
        height_cm=180.0,
        weight_kg=80.0,
        handedness=Handedness.right,
        created_at=datetime(2026, 6, 20, 12, 0, 0),
    )


class TestAnalysisScaleJson:
    """Verify that scale_config is written to disk before OpenSimRunner.run is called."""

    def test_scale_json_written_before_opensim_run(self, tmp_path: Path, monkeypatch):
        """The _analyze_video function writes scale.json, then passes it to OpenSimRunner."""
        opensim_out = tmp_path / "pipeline" / "opensim"
        opensim_out.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr("app.services.analysis.OPENSIM_OUTPUT_DIR", opensim_out)

        mock_pose_extractor = MagicMock()
        mock_ball_tracker = MagicMock()
        mock_trc_generator = MagicMock()
        mock_opensim_runner = MagicMock()

        monkeypatch.setattr("app.services.analysis.PoseExtractor", lambda *_, **__: mock_pose_extractor)
        monkeypatch.setattr("app.services.analysis.BallTracker", lambda *_, **__: mock_ball_tracker)
        monkeypatch.setattr("app.services.analysis.TRCGenerator", lambda *_, **__: mock_trc_generator)
        monkeypatch.setattr("app.services.analysis.OpenSimRunner", lambda *_, **__: mock_opensim_runner)

        mock_store = MagicMock()
        mock_store.get_session.return_value = _make_session()
        mock_store.get_user.return_value = _make_user()
        monkeypatch.setattr("app.services.analysis.store", mock_store)

        mock_trc_generator.run.return_value = Path("/tmp/fake.trc")

        mock_pose_result = MagicMock()
        mock_pose_result.backend = "synthetic"
        mock_pose_result.fps = 60
        mock_pose_result.frame_count = 100
        landmarks_file = tmp_path / "landmarks.json"
        landmarks_file.write_text(
            json.dumps({
                "landmarks": [
                    {
                        "frame": i,
                        "time_sec": i / 60.0,
                        "points": {
                            "right_wrist": [0.3, 0.6, 0.0],
                            "left_knee": [0.2, 0.8, 0.0],
                            "left_ankle": [0.2, 0.95, 0.0],
                        },
                    }
                    for i in range(100)
                ],
            }),
            encoding="utf-8",
        )
        mock_pose_result.landmarks_path = landmarks_file
        mock_pose_extractor.run.return_value = mock_pose_result

        mock_ball_result = MagicMock()
        mock_ball_result.backend = "pose_heuristic"
        mock_ball_result.confidence_score = 0.5
        mock_ball_result.detection_coverage = 0.3
        mock_ball_result.mean_detection_confidence = 0.5
        mock_ball_result.release_guess_frame = 80
        ball_positions_file = tmp_path / "ball.json"
        ball_positions_file.write_text(
            json.dumps({"positions": [{"x": 0.1, "y": 0.2, "z": 0.0} for _ in range(100)]}),
            encoding="utf-8",
        )
        mock_ball_result.positions_path = ball_positions_file
        mock_ball_tracker.run.return_value = mock_ball_result

        mock_opensim_result = MagicMock()
        mock_opensim_result.ik_mot = Path("/tmp/ik.mot")
        mock_opensim_result.id_sto = None
        mock_opensim_result.soi_sto = None
        mock_opensim_result.mode = "placeholder"
        mock_opensim_result.log_path = None
        mock_opensim_result.metadata_path = None
        mock_opensim_result.artifact_status = {
            "ik_mot": "placeholder", "id_sto": "not_requested", "so_sto": "not_requested",
        }
        mock_opensim_result.missing_required_artifacts = []
        mock_opensim_result.scale_config_path = None
        mock_opensim_runner.run.return_value = mock_opensim_result

        mock_session = mock_store.get_session.return_value

        # Execute
        with monkeypatch.context() as m:
            m.setattr("app.services.analysis._find_uploaded_pose_artifact_path", lambda *_, **__: None)
            m.setattr("app.services.analysis._build_pose_result_from_uploaded_artifact", lambda *_, **__: None)
            result = _analyze_video(mock_session, FidelityTier.quick)

        # Verify scale.json was written before opensim.run() was called
        scale_json_path = opensim_out / "test-session_scale.json"
        assert scale_json_path.exists(), "scale.json was not written"
        scale_config = json.loads(scale_json_path.read_text(encoding="utf-8"))
        assert scale_config["height_cm"] == 180.0
        assert scale_config["weight_kg"] == 80.0

        # Verify OpenSimRunner.run was called with the correct scale_config_path
        call_kwargs = mock_opensim_runner.run.call_args[1]
        assert str(call_kwargs["scale_config_path"]) == str(scale_json_path)
        assert call_kwargs["session_id"] == "test-session"
        assert call_kwargs["fidelity_tier"] == FidelityTier.quick

        # Verify the result includes opensim data
        assert "opensim_summary" in result
        assert result["pipeline"]["mode"] == "staged_pipeline"
