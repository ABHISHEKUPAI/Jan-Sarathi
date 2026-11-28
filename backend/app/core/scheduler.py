"""Async background scheduler for periodic SLA breach detection and auto-escalation."""

import asyncio
import contextlib
import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.modules.dispatch.escalation import AutoEscalationSweepResult, run_auto_escalation_sweep

logger = logging.getLogger(__name__)


class EscalationScheduler:
    """Periodic background watchdog executing SLA escalation and 181 auto-refiling sweeps."""

    def __init__(
        self,
        session_factory: Callable[[], Session] = SessionLocal,
        interval_seconds: int | None = None,
        initial_delay_seconds: float | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.interval_seconds = (
            interval_seconds
            if interval_seconds is not None
            else settings.escalation_sweep_interval_seconds
        )
        self.initial_delay_seconds = (
            initial_delay_seconds
            if initial_delay_seconds is not None
            else float(settings.escalation_initial_delay_seconds)
        )
        self._task: asyncio.Task[None] | None = None
        self._stop_event: asyncio.Event | None = None
        self.last_run_at: datetime | None = None
        self.last_escalated_count: int = 0
        self.total_runs: int = 0
        self.total_escalations: int = 0
        self.last_error: str | None = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    def run_once(self, now: datetime | None = None) -> AutoEscalationSweepResult:
        """Execute a single synchronous escalation sweep using a fresh DB session."""
        with self.session_factory() as db:
            result = run_auto_escalation_sweep(db=db, now=now)
        self.last_run_at = result.ran_at
        self.last_escalated_count = result.escalated_count
        self.total_runs += 1
        self.total_escalations += result.escalated_count
        self.last_error = None
        if result.escalated_count > 0:
            logger.info(
                "Escalation watchdog auto-escalated %d complaint(s) (notices issued: %d).",
                result.escalated_count,
                result.accountability_notices_issued,
            )
        return result

    async def _loop(self) -> None:
        assert self._stop_event is not None
        if self.initial_delay_seconds > 0:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self.initial_delay_seconds,
                )

        while not self._stop_event.is_set():
            try:
                await asyncio.to_thread(self.run_once)
            except Exception as exc:
                self.last_error = str(exc)
                self.last_run_at = datetime.now(UTC)
                logger.warning("Escalation watchdog sweep failed: %s", exc, exc_info=True)

            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=max(5, self.interval_seconds),
                )

    def start(self) -> None:
        """Start the background loop unless disabled or running inside pytest."""
        if not settings.enable_escalation_scheduler:
            return
        if os.environ.get("PYTEST_CURRENT_TEST"):
            return
        if self.is_running:
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._loop(), name="jan-saarthi-escalation-watchdog")
        logger.info(
            "Started SLA escalation watchdog (interval=%ss).",
            self.interval_seconds,
        )

    async def stop(self) -> None:
        """Gracefully stop the background loop."""
        if self._stop_event is not None:
            self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    def status_snapshot(self) -> dict:
        return {
            "status": "running" if self.is_running else "idle",
            "enabled": settings.enable_escalation_scheduler,
            "interval_seconds": self.interval_seconds,
            "last_run_at": self.last_run_at.isoformat() if self.last_run_at else None,
            "last_escalated_count": self.last_escalated_count,
            "total_runs": self.total_runs,
            "total_escalations": self.total_escalations,
            "last_error": self.last_error,
        }


escalation_scheduler = EscalationScheduler()
