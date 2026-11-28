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

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.api.state()
        except SnapshotsApiError as err:
            raise UpdateFailed(f"Server not reachable: {err}") from err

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
