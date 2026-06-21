from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import uuid4

import psycopg2
import psycopg2.extras

from .schemas import FidelityTier, Handedness, SessionStatus
from .store import LocalDiskObjectStore, S3ObjectStore, SessionRecord, UserRecord


def utcnow() -> datetime:
    return datetime.now(tz=UTC)


def _dt_to_str(value: datetime) -> str:
    return value.isoformat()


def _str_to_dt(value: str) -> datetime:
    return datetime.fromisoformat(value)


class PostgreSQLStore:
    def __init__(self, db_url: str, object_store: LocalDiskObjectStore | S3ObjectStore) -> None:
        self._lock = Lock()
        self.db_url = db_url
        self.object_store = object_store
        self._init_db()

    def _connect(self) -> psycopg2.extensions.connection:
        conn = psycopg2.connect(self.db_url)
        conn.autocommit = True
        return conn

    def _init_db(self) -> None:
        migrations_dir = Path(__file__).resolve().parents[1] / "migrations" / "postgres"
        sql_path = migrations_dir / "001_initial.sql"
        if not sql_path.exists():
            raise RuntimeError(f"PostgreSQL migration file not found: {sql_path}")
        sql = sql_path.read_text()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)

    def create_user(
        self,
        *,
        name: str,
        height_cm: float,
        handedness: Handedness,
        weight_kg: float | None,
    ) -> UserRecord:
        user = UserRecord(
            id=str(uuid4()),
            name=name,
            height_cm=height_cm,
            handedness=handedness,
            weight_kg=weight_kg,
            created_at=utcnow(),
        )
        with self._lock:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO users (id, name, height_cm, handedness, weight_kg, created_at)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            user.id,
                            user.name,
                            user.height_cm,
                            user.handedness.value,
                            user.weight_kg,
                            _dt_to_str(user.created_at),
                        ),
                    )
        return user

    def get_user(self, user_id: str) -> UserRecord | None:
        with self._connect() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
                row = cur.fetchone()
        if row is None:
            return None
        return UserRecord(
            id=row["id"],
            name=row["name"],
            height_cm=float(row["height_cm"]),
            handedness=Handedness(row["handedness"]),
            weight_kg=float(row["weight_kg"]) if row["weight_kg"] is not None else None,
            created_at=_str_to_dt(row["created_at"]),
        )

    def create_session(
        self,
        *,
        user_id: str,
        video_filename: str,
        video_bytes: bytes,
        upload_metadata: dict[str, Any] | None = None,
    ) -> SessionRecord:
        if self.get_user(user_id) is None:
            raise KeyError(f"unknown user_id: {user_id}")

        stored = self.object_store.put_bytes(filename=video_filename, data=video_bytes)
        now = utcnow()
        session = SessionRecord(
            id=str(uuid4()),
            user_id=user_id,
            status=SessionStatus.uploaded,
            video_filename=video_filename,
            video_path=stored.path,
            created_at=now,
            updated_at=now,
            upload_metadata=upload_metadata,
            uploaded_artifacts=[],
        )
        with self._lock:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO sessions (
                            id, user_id, status, video_filename, video_object_key,
                            created_at, updated_at, fidelity_tier, analysis_result,
                            error_message, upload_metadata, uploaded_artifacts
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            session.id,
                            session.user_id,
                            session.status.value,
                            session.video_filename,
                            stored.key,
                            _dt_to_str(session.created_at),
                            _dt_to_str(session.updated_at),
                            None,
                            None,
                            None,
                            json.dumps(upload_metadata) if upload_metadata is not None else None,
                            json.dumps([]),
                        ),
                    )
        return session

    def add_session_artifact(
        self,
        *,
        session_id: str,
        artifact_filename: str,
        artifact_bytes: bytes,
        content_type: str,
    ) -> dict[str, Any]:
        session = self.get_session(session_id)
        if session is None:
            raise KeyError(f"unknown session_id: {session_id}")

        stored = self.object_store.put_bytes(filename=artifact_filename, data=artifact_bytes)
        artifact = {
            "artifact_id": stored.key,
            "filename": artifact_filename,
            "content_type": content_type,
            "size_bytes": len(artifact_bytes),
            "uploaded_at": _dt_to_str(utcnow()),
        }

        artifacts = list(session.uploaded_artifacts)
        artifacts.append(artifact)

        with self._lock:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE sessions
                        SET uploaded_artifacts = %s,
                            updated_at = %s
                        WHERE id = %s
                        """,
                        (
                            json.dumps(artifacts),
                            _dt_to_str(utcnow()),
                            session_id,
                        ),
                    )

        return artifact

    def get_session(self, session_id: str) -> SessionRecord | None:
        with self._connect() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("SELECT * FROM sessions WHERE id = %s", (session_id,))
                row = cur.fetchone()
        if row is None:
            return None
        return self._session_from_row(row)

    def update_session_status(
        self,
        session_id: str,
        status: SessionStatus,
        *,
        fidelity_tier: FidelityTier | None = None,
        analysis_result: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> SessionRecord:
        session = self.get_session(session_id)
        if session is None:
            raise KeyError(f"unknown session_id: {session_id}")

        next_tier = fidelity_tier if fidelity_tier is not None else session.fidelity_tier
        next_result = analysis_result if analysis_result is not None else session.analysis_result
        now = utcnow()

        with self._lock:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE sessions
                        SET status = %s,
                            updated_at = %s,
                            fidelity_tier = %s,
                            analysis_result = %s,
                            error_message = %s
                        WHERE id = %s
                        """,
                        (
                            status.value,
                            _dt_to_str(now),
                            next_tier.value if next_tier is not None else None,
                            json.dumps(next_result) if next_result is not None else None,
                            error_message,
                            session_id,
                        ),
                    )

        updated = self.get_session(session_id)
        if updated is None:
            raise KeyError(f"unknown session_id: {session_id}")
        return updated

    def _session_from_row(self, row: psycopg2.extras.RealDictRow) -> SessionRecord:
        analysis_result = None
        if row["analysis_result"]:
            analysis_result = json.loads(row["analysis_result"])
        fidelity_tier = FidelityTier(row["fidelity_tier"]) if row["fidelity_tier"] else None
        upload_metadata = json.loads(row["upload_metadata"]) if row["upload_metadata"] else None
        uploaded_artifacts = json.loads(row["uploaded_artifacts"]) if row["uploaded_artifacts"] else []
        return SessionRecord(
            id=row["id"],
            user_id=row["user_id"],
            status=SessionStatus(row["status"]),
            video_filename=row["video_filename"],
            video_path=self.object_store.get_local_path(row["video_object_key"]),
            created_at=_str_to_dt(row["created_at"]),
            updated_at=_str_to_dt(row["updated_at"]),
            fidelity_tier=fidelity_tier,
            analysis_result=analysis_result,
            error_message=row["error_message"],
            upload_metadata=upload_metadata,
            uploaded_artifacts=uploaded_artifacts,
        )
