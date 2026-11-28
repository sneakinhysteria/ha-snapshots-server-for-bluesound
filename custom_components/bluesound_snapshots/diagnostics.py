"""Diagnostics download: server info and current state."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import SnapshotsConfigEntry

TO_REDACT = {"url", "configuration_url"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: SnapshotsConfigEntry) -> dict[str, Any]:
    coordinator = entry.runtime_data
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "info": coordinator.info,
        "last_update_success": coordinator.last_update_success,
        "state": coordinator.data,
    }
