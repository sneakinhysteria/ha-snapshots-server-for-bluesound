"""Keeps the server state: live via Server-Sent Events, with a slow poll as fallback."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import SnapshotsApi, SnapshotsApiError
from .const import DOMAIN, POLL_SECONDS

_LOGGER = logging.getLogger(__name__)


class SnapshotsCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Server state (GET /api/state) for all entities of one server."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: SnapshotsApi, info: dict[str, Any]) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=timedelta(seconds=POLL_SECONDS), config_entry=entry)
        self.api = api
        self.info = info
        self._stream_task: asyncio.Task | None = None
        # Recall log (running or last job) and recent jobs, fetched when the recall in the state changes.
        self.steps: list[dict[str, Any]] = []
        self.history: list[dict[str, Any]] = []
        self._jobs_key: tuple | None = None

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            state = await self.api.state()
        except SnapshotsApiError as err:
            raise UpdateFailed(f"Server not reachable: {err}") from err
        await self._update_jobs(state)
        return state

    async def _update_jobs(self, state: dict[str, Any]) -> None:
        """Refresh steps (every new log line of a running recall) and history (when a job ends)."""
        recall = state.get("recall") or {}
        key = (recall.get("id"), recall.get("status"), recall.get("lastMessage"))
        if key == self._jobs_key:
            return
        ended = self._jobs_key is None or self._jobs_key[1] == "running" or recall.get("status") != "running"
        self._jobs_key = key
        try:
            if recall.get("id"):
                job = await self.api.job(recall["id"])
                self.steps = [{"t": l.get("t"), "level": l.get("level"), "msg": l.get("msg")} for l in job.get("log", [])]
            if ended:
                jobs = await self.api.jobs()
                self.history = [_summary(j) for j in jobs[:10]]
                if not recall.get("id") and jobs:  # e.g. after a server restart: the last stored job
                    self.steps = [{"t": l.get("t"), "level": l.get("level"), "msg": l.get("msg")} for l in jobs[0].get("log", [])]
        except SnapshotsApiError as err:
            _LOGGER.debug("Could not read recall jobs: %s", err)
            self._jobs_key = None  # try again with the next update

    def start_stream(self) -> None:
        self._stream_task = self.config_entry.async_create_background_task(
            self.hass, self._stream_loop(), f"{DOMAIN} state stream"
        )

    async def _stream_loop(self) -> None:
        delay = 1
        while True:
            try:
                async for state in self.api.stream():
                    delay = 1
                    await self._update_jobs(state)
                    self.async_set_updated_data(state)
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001 - reconnect on any stream error
                _LOGGER.debug("State stream ended: %s", err)
            # Stream ended or failed: refresh once (marks entities unavailable if the server is gone), then retry.
            await self.async_request_refresh()
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)

    async def async_shutdown(self) -> None:
        if self._stream_task:
            self._stream_task.cancel()
        await super().async_shutdown()


def _summary(job: dict[str, Any]) -> dict[str, Any]:
    """One history row: snapshot, kind, status, start, duration and the last error, if any."""
    errors = [l.get("msg") for l in job.get("log", []) if l.get("level") == "error"]
    duration = job.get("durationMs")
    return {
        "snapshot": job.get("snapshotName"),
        "kind": job.get("kind") or "recall",
        "status": job.get("status"),
        "started": job.get("startedAt"),
        "duration_s": round(duration / 1000) if isinstance(duration, (int, float)) else None,
        "last_error": errors[-1] if errors else ((job.get("differences") or [None])[-1]),
    }
