"""Repository and storage adapters.

Current default backend is SQLite with local-disk object storage.
"""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import uuid4

from .schemas import FidelityTier, Handedness, SessionStatus


def utcnow() -> datetime:
    return datetime.now(tz=UTC)


def _dt_to_str(value: datetime) -> str:
    return value.isoformat()


def _str_to_dt(value: str) -> datetime:
    return datetime.fromisoformat(value)


@dataclass
class UserRecord:
    id: str
    name: str
    height_cm: float
    handedness: Handedness
    weight_kg: float | None
    created_at: datetime


@dataclass
class SessionRecord:
    id: str
    user_id: str
    status: SessionStatus
    video_filename: str
    video_path: Path
    created_at: datetime
    updated_at: datetime
    fidelity_tier: FidelityTier | None = None
    analysis_result: dict[str, Any] | None = field(default=None)
    error_message: str | None = None
    upload_metadata: dict[str, Any] | None = None
    uploaded_artifacts: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class StoredObject:
    key: str
    path: Path


class LocalDiskObjectStore:
    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def put_bytes(self, *, filename: str, data: bytes) -> StoredObject:
        safe_name = filename.replace("/", "_").replace("\\", "_")
        key = f"{uuid4()}_{safe_name}"
        path = self.root_dir / key
        path.write_bytes(data)
        return StoredObject(key=key, path=path)

    def get_local_path(self, key: str) -> Path:
        return self.root_dir / key


class S3ObjectStore:
    def __init__(self, bucket: str) -> None:
        self.bucket = bucket

    def put_bytes(self, *, filename: str, data: bytes) -> StoredObject:
        raise NotImplementedError("S3 object store integration is not implemented yet")

    def get_local_path(self, key: str) -> Path:
        raise NotImplementedError("S3 object store does not provide local paths")


class InMemoryStore:
    def __init__(self, object_store: LocalDiskObjectStore | S3ObjectStore) -> None:
        self._lock = Lock()
        self._users: dict[str, UserRecord] = {}
        self._sessions: dict[str, SessionRecord] = {}
        self.object_store = object_store

    def create_user(
        self,
        *,
        name: str,
        height_cm: float,
        handedness: Handedness,
        weight_kg: float | None,
    ) -> UserRecord:
        with self._lock:
            user_id = str(uuid4())
            user = UserRecord(
                id=user_id,
                name=name,
                height_cm=height_cm,
                handedness=handedness,
                weight_kg=weight_kg,
                created_at=utcnow(),
            )
            self._users[user_id] = user
            return user

    def get_user(self, user_id: str) -> UserRecord | None:
        return self._users.get(user_id)

    def create_session(
        self,
        *,
        user_id: str,
        video_filename: str,
        video_bytes: bytes,
        upload_metadata: dict[str, Any] | None = None,
    ) -> SessionRecord:
        with self._lock:
            if user_id not in self._users:
                raise KeyError(f"unknown user_id: {user_id}")
            stored = self.object_store.put_bytes(filename=video_filename, data=video_bytes)
            now = utcnow()
            session_id = str(uuid4())
            session = SessionRecord(
                id=session_id,
                user_id=user_id,
                status=SessionStatus.uploaded,
                video_filename=video_filename,
                video_path=stored.path,
                created_at=now,
                updated_at=now,
                upload_metadata=upload_metadata,
                uploaded_artifacts=[],
            )
            self._sessions[session_id] = session
            return session

    def add_session_artifact(
        self,
        *,
        session_id: str,
        artifact_filename: str,
        artifact_bytes: bytes,
        content_type: str,
    ) -> dict[str, Any]:
        with self._lock:
            session = self._sessions.get(session_id)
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
            session.uploaded_artifacts.append(artifact)
            session.updated_at = utcnow()
            return artifact

    def get_session(self, session_id: str) -> SessionRecord | None:
        return self._sessions.get(session_id)

    def update_session_status(
        self,
        session_id: str,
        status: SessionStatus,
        *,
        fidelity_tier: FidelityTier | None = None,
        analysis_result: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> SessionRecord:
        with self._lock:
            session = self._sessions[session_id]
            session.status = status
            if fidelity_tier is not None:
                session.fidelity_tier = fidelity_tier
            if analysis_result is not None:
                session.analysis_result = analysis_result
            session.error_message = error_message
            session.updated_at = utcnow()
            return session


class SQLiteStore:
    def __init__(self, db_path: Path, object_store: LocalDiskObjectStore | S3ObjectStore) -> None:
        self._lock = Lock()
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.object_store = object_store
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    height_cm REAL NOT NULL,
                    handedness TEXT NOT NULL,
                    weight_kg REAL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    video_filename TEXT NOT NULL,
                    video_object_key TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    fidelity_tier TEXT,
                    analysis_result TEXT,
                    error_message TEXT,
                    upload_metadata TEXT,
                    uploaded_artifacts TEXT,
                    FOREIGN KEY(user_id) REFERENCES users(id)
                );
                """
            )

            self._ensure_column(
                conn,
                table_name="sessions",
                column_name="upload_metadata",
                column_definition="TEXT",
            )
            self._ensure_column(
                conn,
                table_name="sessions",
                column_name="uploaded_artifacts",
                column_definition="TEXT",
            )

    @staticmethod
    def _ensure_column(
        conn: sqlite3.Connection,
        *,
        table_name: str,
        column_name: str,
        column_definition: str,
    ) -> None:
        rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        existing = {row[1] for row in rows}
        if column_name in existing:
            return
        conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}")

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
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO users (id, name, height_cm, handedness, weight_kg, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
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
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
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
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (
                    id, user_id, status, video_filename, video_object_key,
                    created_at, updated_at, fidelity_tier, analysis_result,
                    error_message, upload_metadata, uploaded_artifacts
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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

        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE sessions
                SET uploaded_artifacts = ?,
                    updated_at = ?
                WHERE id = ?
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
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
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

        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE sessions
                SET status = ?,
                    updated_at = ?,
                    fidelity_tier = ?,
                    analysis_result = ?,
                    error_message = ?
                WHERE id = ?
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

    def _session_from_row(self, row: sqlite3.Row) -> SessionRecord:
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


def _build_object_store(uploads_dir: Path) -> LocalDiskObjectStore | S3ObjectStore:
    backend = os.getenv("PITCHSIM_OBJECT_STORE", "local").lower()
    if backend == "s3":
        bucket = os.getenv("PITCHSIM_S3_BUCKET")
        if not bucket:
            raise RuntimeError("PITCHSIM_S3_BUCKET is required when PITCHSIM_OBJECT_STORE=s3")
        return S3ObjectStore(bucket=bucket)
    return LocalDiskObjectStore(root_dir=uploads_dir)


SERVER_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("PITCHSIM_DATA_DIR", SERVER_ROOT / "data"))
UPLOADS_DIR = DATA_DIR / "uploads"
DB_PATH = Path(os.getenv("PITCHSIM_DB_PATH", DATA_DIR / "pitchsim.db"))

object_store = _build_object_store(UPLOADS_DIR)
store_backend = os.getenv("PITCHSIM_STORE_BACKEND", "sqlite").lower()
database_url = os.getenv("PITCHSIM_DATABASE_URL", "").lower()

if database_url.startswith("postgresql://") or database_url.startswith("postgres://"):
    from .postgresql_store import PostgreSQLStore

    store: InMemoryStore | SQLiteStore | PostgreSQLStore = PostgreSQLStore(
        db_url=os.getenv("PITCHSIM_DATABASE_URL", ""),
        object_store=object_store,
    )
elif store_backend == "memory":
    store = InMemoryStore(object_store=object_store)
else:
    store = SQLiteStore(db_path=DB_PATH, object_store=object_store)
