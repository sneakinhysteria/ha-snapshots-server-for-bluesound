"""Snapshots Server for Bluesound: recall stored BluOS speaker setups from Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SnapshotsApi, SnapshotsApiError
from .const import CONF_URL
from .coordinator import SnapshotsCoordinator

PLATFORMS = [Platform.BUTTON, Platform.MEDIA_PLAYER, Platform.SELECT, Platform.SENSOR]

type SnapshotsConfigEntry = ConfigEntry[SnapshotsCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: SnapshotsConfigEntry) -> bool:
    api = SnapshotsApi(async_get_clientsession(hass), entry.data[CONF_URL])
    try:
        info = await api.info()
    except SnapshotsApiError as err:
        raise ConfigEntryNotReady(f"Server not reachable: {err}") from err
    # Entries must carry the server id as unique_id (prevents duplicates on rediscovery); repair older ones.
    if entry.unique_id != info["serverId"]:
        others = [e for e in hass.config_entries.async_entries(entry.domain) if e.unique_id == info["serverId"] and e.entry_id != entry.entry_id]
        if not others:
            hass.config_entries.async_update_entry(entry, unique_id=info["serverId"])
    coordinator = SnapshotsCoordinator(hass, entry, api, info)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.start_stream()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SnapshotsConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
