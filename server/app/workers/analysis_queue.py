"""Queue-backed analysis worker."""

from __future__ import annotations

import queue
import threading
from dataclasses import dataclass

from ..schemas import FidelityTier
from ..services.analysis import process_session_analysis


@dataclass
class AnalysisJob:
    session_id: str
    fidelity_tier: FidelityTier


class AnalysisQueue:
    def __init__(self) -> None:
        self._queue: queue.Queue[AnalysisJob] = queue.Queue()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="analysis-worker", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        self._stop.set()
        self._queue.put(AnalysisJob(session_id="", fidelity_tier=FidelityTier.quick))
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def submit(self, session_id: str, fidelity_tier: FidelityTier) -> None:
        self._queue.put(AnalysisJob(session_id=session_id, fidelity_tier=fidelity_tier))

    def _run(self) -> None:
        while not self._stop.is_set():
            job = self._queue.get()
            if self._stop.is_set():
                break
            if not job.session_id:
                continue
            process_session_analysis(job.session_id, job.fidelity_tier)
