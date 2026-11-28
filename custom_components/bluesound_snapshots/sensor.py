"""Sensors: recall status, and AirPlay now playing (only when the server offers AirPlay)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SnapshotsConfigEntry
from .const import DOMAIN, RECALL_STATES
from .entity import SnapshotsEntity


async def async_setup_entry(hass: HomeAssistant, entry: SnapshotsConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    async_add_entities([RecallSensor(coordinator)])
    server_id = coordinator.info["serverId"]
    airplay: list[AirplaySensor] = []

    # The AirPlay sensor exists only while the server reports AirPlay (route A); otherwise it is removed.
    @callback
    def sync() -> None:
        available = bool((coordinator.data or {}).get("airplayAvailable"))
        if available and not airplay:
            airplay.append(AirplaySensor(coordinator))
            async_add_entities(airplay)
        elif not available:
            airplay.clear()
            registry = er.async_get(hass)
            entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{server_id}_airplay")
            if entity_id:
                registry.async_remove(entity_id)

    sync()
    entry.async_on_unload(coordinator.async_add_listener(sync))


class RecallSensor(SnapshotsEntity, SensorEntity):
    """Status of the last recall (or connection test)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = RECALL_STATES
    _attr_translation_key = "recall"
    _object_id = "bluesound_recall"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "recall")
        self._fixed_entity_id("sensor")

    @property
    def native_value(self) -> str:
        recall = self.state_data.get("recall")
        return recall["status"] if recall and recall.get("status") in RECALL_STATES else "idle"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        r = self.state_data.get("recall") or {}
        started, finished = r.get("startedAt"), r.get("finishedAt")
        duration = None
        if started and finished:
            from datetime import datetime
            duration = round((datetime.fromisoformat(finished.replace("Z", "+00:00")) - datetime.fromisoformat(started.replace("Z", "+00:00"))).total_seconds())
        return {
            "snapshot": r.get("snapshot"),
            "kind": r.get("kind"),
            "started": started,
            "finished": finished,
            "duration_s": duration,
            "differences": r.get("differences") or [],
            "last_message": r.get("lastMessage"),
        }


class AirplaySensor(SnapshotsEntity, SensorEntity):
    """What plays on the active setup's AirPlay receiver."""

    _attr_translation_key = "airplay"
    _attr_icon = "mdi:cast-audio"
    _object_id = "bluesound_airplay"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "airplay")
        self._fixed_entity_id("sensor")

    @property
    def _airplay(self) -> dict | None:
        return (self.state_data.get("primary") or {}).get("airplay")

    @property
    def native_value(self) -> str:
        a = self._airplay
        if not a or not a.get("playing"):
            return "idle"
        np = a.get("nowPlaying") or {}
        text = " – ".join(x for x in (np.get("artist"), np.get("title")) if x)
        return (text or "playing")[:255]

    @property
    def entity_picture(self) -> str | None:
        a = self._airplay or {}
        np = a.get("nowPlaying") or {}
        cover = np.get("cover")
        return f"{self.coordinator.api.url}{cover}" if a.get("playing") and cover else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        primary = self.state_data.get("primary") or {}
        np = (primary.get("airplay") or {}).get("nowPlaying") or {}
        return {
            "receiver": primary.get("airplayName"),
            "title": np.get("title"),
            "artist": np.get("artist"),
            "album": np.get("album"),
        }
