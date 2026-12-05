"""Sensors: recall status, and AirPlay now playing (only when the server offers AirPlay)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SnapshotsConfigEntry
from homeassistant.util import slugify

from .const import DOMAIN, RECALL_STATES
from .entity import SnapshotsEntity


async def async_setup_entry(hass: HomeAssistant, entry: SnapshotsConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    async_add_entities([RecallSensor(coordinator)])
    server_id = coordinator.info["serverId"]

    # One status sensor per speaker the server knows; new speakers are added as they appear.
    known_speakers: set[str] = set()

    @callback
    def sync_speakers() -> None:
        new = [SpeakerSensor(coordinator, sp) for sp in (coordinator.data or {}).get("speakers", []) if sp["mac"] not in known_speakers]
        for e in new:
            known_speakers.add(e.mac)
        if new:
            async_add_entities(new)

    sync_speakers()
    entry.async_on_unload(coordinator.async_add_listener(sync_speakers))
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
    _unrecorded_attributes = frozenset({"steps", "history"})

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
            "steps": self.coordinator.steps,
            "history": self.coordinator.history,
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


ROLE_ICONS = {
    "leader": "mdi:speaker-multiple",
    "member": "mdi:speaker",
    "subwoofer": "mdi:speaker-wireless",
    "grouped": "mdi:speaker",
    "standalone": "mdi:speaker",
}


class SpeakerSensor(SnapshotsEntity, SensorEntity):
    """Online/offline and group role of one speaker (all on the server device)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["online", "offline"]
    _attr_translation_key = "speaker"

    def __init__(self, coordinator, speaker: dict) -> None:
        self.mac = speaker["mac"]
        super().__init__(coordinator, f"speaker_{self.mac.lower()}")
        self._object_id = f"bluesound_speaker_{slugify(speaker['name'])}"
        self._fixed_entity_id("sensor")

    @property
    def _speaker(self) -> dict | None:
        return next((s for s in self.state_data.get("speakers", []) if s["mac"] == self.mac), None)

    @property
    def name(self) -> str:
        s = self._speaker
        return s["name"] if s else self.mac

    @property
    def available(self) -> bool:
        return super().available and self._speaker is not None

    @property
    def native_value(self) -> str | None:
        s = self._speaker
        return None if s is None else ("online" if s.get("online") else "offline")

    @property
    def icon(self) -> str:
        s = self._speaker or {}
        if not s.get("online"):
            return "mdi:speaker-off"
        return ROLE_ICONS.get(s.get("role"), "mdi:speaker")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self._speaker or {}
        return {
            "role": s.get("role"),
            "group": s.get("group"),
            "channel": s.get("channel"),
            "ip": s.get("ip"),
            "via": s.get("via"),
            "model": s.get("model"),
            "firmware": s.get("firmware"),
            "mac": self.mac,
            "last_seen": s.get("lastSeen"),
        }
