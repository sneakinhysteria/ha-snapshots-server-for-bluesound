"""Media player that follows the active setup: proxies the native bluesound player of its leader."""

from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (
    BrowseMedia,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
    RepeatMode,
)
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from . import SnapshotsConfigEntry
from .entity import SnapshotsEntity

MP = "media_player"
F = MediaPlayerEntityFeature
FORWARDED = (
    F.PAUSE | F.PLAY | F.STOP | F.NEXT_TRACK | F.PREVIOUS_TRACK | F.VOLUME_SET | F.VOLUME_STEP | F.VOLUME_MUTE
    | F.SELECT_SOURCE | F.PLAY_MEDIA | F.BROWSE_MEDIA | F.SHUFFLE_SET | F.REPEAT_SET | F.SEEK
)
AIRPLAY_SOURCE = "AirPlay"


async def async_setup_entry(hass: HomeAssistant, entry: SnapshotsConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([SetupPlayer(entry.runtime_data)])


def leader_entity_id(hass: HomeAssistant, speaker_id: str) -> str | None:
    """The bluesound media_player of a speaker: device connection by MAC, else the core unique id "<mac>-<port>".

    Zones of multi-zone devices (e.g. NAD CI 580) come as "MAC-port"; plain MAC means port 11000.
    """
    mac, _, port = speaker_id.partition("-")
    mac = format_mac(mac)
    if port and port != "11000":
        return er.async_get(hass).async_get_entity_id(MP, "bluesound", f"{mac}-{port}")
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    device = devices.async_get_device(connections={(dr.CONNECTION_NETWORK_MAC, mac)})
    if device:
        for e in er.async_entries_for_device(entities, device.id):
            if e.domain == MP and e.platform == "bluesound" and not e.disabled:
                return e.entity_id
    return entities.async_get_entity_id(MP, "bluesound", f"{mac}-11000")


class SetupPlayer(SnapshotsEntity, MediaPlayerEntity):
    """The main zone of the active snapshot, mirrored from its leader's native entity."""

    _attr_translation_key = "living_room"
    _object_id = "bluesound_living_room"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "player")
        self._fixed_entity_id("media_player")
        self._target: str | None = None
        self._unsub_target = None

    # ---- following the active leader ----

    @property
    def _primary(self) -> dict:
        return self.state_data.get("primary") or {}

    def _resolve(self) -> None:
        mac = self._primary.get("leaderMac")
        target = leader_entity_id(self.hass, mac) if mac else None
        if target == self._target:
            return
        if self._unsub_target:
            self._unsub_target()
            self._unsub_target = None
        self._target = target
        if target:
            self._unsub_target = async_track_state_change_event(self.hass, [target], self._target_changed)

    @callback
    def _target_changed(self, event: Event[EventStateChangedData]) -> None:
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._resolve()
        self.async_on_remove(lambda: self._unsub_target() if self._unsub_target else None)

    @callback
    def _handle_coordinator_update(self) -> None:
        self._resolve()
        super()._handle_coordinator_update()

    @property
    def _state(self) -> State | None:
        s = self.hass.states.get(self._target) if self._target else None
        return s if s and s.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN) else None

    def _attr(self, key: str) -> Any:
        s = self._state
        return s.attributes.get(key) if s else None

    @property
    def _airplay(self) -> dict | None:
        a = self._primary.get("airplay")
        return a if a and a.get("playing") and self.state_data.get("airplayAvailable") else None

    # ---- state ----

    @property
    def available(self) -> bool:
        recall = self.state_data.get("recall") or {}
        return super().available and recall.get("status") != "running" and self._state is not None

    @property
    def state(self) -> MediaPlayerState | None:
        s = self._state
        if not s:
            return None
        if self._airplay:
            return MediaPlayerState.PLAYING
        try:
            return MediaPlayerState(s.state)
        except ValueError:
            return None

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        return F(int(self._attr("supported_features") or 0)) & FORWARDED

    @property
    def volume_level(self) -> float | None:
        return self._attr("volume_level")

    @property
    def is_volume_muted(self) -> bool | None:
        return self._attr("is_volume_muted")

    @property
    def source(self) -> str | None:
        return AIRPLAY_SOURCE if self._airplay else self._attr("source")

    @property
    def source_list(self) -> list[str] | None:
        return self._attr("source_list")

    @property
    def shuffle(self) -> bool | None:
        return self._attr("shuffle")

    @property
    def repeat(self) -> RepeatMode | None:
        r = self._attr("repeat")
        return RepeatMode(r) if r in {m.value for m in RepeatMode} else None

    def _np(self, key: str) -> Any:
        return ((self._airplay or {}).get("nowPlaying") or {}).get(key)

    @property
    def media_title(self) -> str | None:
        return self._np("title") if self._airplay else self._attr("media_title")

    @property
    def media_artist(self) -> str | None:
        return self._np("artist") if self._airplay else self._attr("media_artist")

    @property
    def media_album_name(self) -> str | None:
        return self._np("album") if self._airplay else self._attr("media_album_name")

    @property
    def media_content_type(self) -> str | None:
        return MediaType.MUSIC if self._airplay else self._attr("media_content_type")

    @property
    def media_duration(self) -> int | None:
        return None if self._airplay else self._attr("media_duration")

    @property
    def media_position(self) -> int | None:
        return None if self._airplay else self._attr("media_position")

    @property
    def media_position_updated_at(self):
        return None if self._airplay else self._attr("media_position_updated_at")

    @property
    def media_image_url(self) -> str | None:
        if self._airplay:
            cover = self._np("cover")
            return f"{self.coordinator.api.url}{cover}" if cover else None
        return None

    @property
    def entity_picture(self) -> str | None:
        if self._airplay:
            return self.media_image_url
        return self._attr("entity_picture")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        p = self._primary
        return {
            "leader_entity_id": self._target,
            "leader_mac": p.get("leaderMac"),
            "snapshot": p.get("snapshot"),
            "group": p.get("groupName"),
            "airplay_receiver": p.get("airplayName"),
        }

    # ---- commands, forwarded to the leader ----

    async def _call(self, service: str, **data: Any) -> None:
        if not self._target:
            raise HomeAssistantError("No player for the active setup")
        await self.hass.services.async_call(MP, service, {ATTR_ENTITY_ID: self._target, **data}, blocking=True)

    async def async_media_play(self) -> None:
        await self._call("media_play")

    async def async_media_pause(self) -> None:
        await self._call("media_pause")

    async def async_media_stop(self) -> None:
        await self._call("media_stop")

    async def async_media_next_track(self) -> None:
        await self._call("media_next_track")

    async def async_media_previous_track(self) -> None:
        await self._call("media_previous_track")

    async def async_media_seek(self, position: float) -> None:
        await self._call("media_seek", seek_position=position)

    async def async_set_volume_level(self, volume: float) -> None:
        await self._call("volume_set", volume_level=volume)

    async def async_volume_up(self) -> None:
        await self._call("volume_up")

    async def async_volume_down(self) -> None:
        await self._call("volume_down")

    async def async_mute_volume(self, mute: bool) -> None:
        await self._call("volume_mute", is_volume_muted=mute)

    async def async_select_source(self, source: str) -> None:
        await self._call("select_source", source=source)

    async def async_set_shuffle(self, shuffle: bool) -> None:
        await self._call("shuffle_set", shuffle=shuffle)

    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        await self._call("repeat_set", repeat=repeat)

    async def async_play_media(self, media_type: str, media_id: str, **kwargs: Any) -> None:
        await self._call("play_media", media_content_type=media_type, media_content_id=media_id, **kwargs)

    async def async_browse_media(self, media_content_type: str | None = None, media_content_id: str | None = None) -> BrowseMedia:
        entity = self._target_entity()
        if entity is None:
            raise HomeAssistantError("No player for the active setup")
        return await entity.async_browse_media(media_content_type, media_content_id)

    def _target_entity(self) -> MediaPlayerEntity | None:
        try:
            from homeassistant.components.media_player.const import DATA_COMPONENT
            component = self.hass.data.get(DATA_COMPONENT)
        except ImportError:
            component = self.hass.data.get(MP)
        return component.get_entity(self._target) if component and self._target else None
