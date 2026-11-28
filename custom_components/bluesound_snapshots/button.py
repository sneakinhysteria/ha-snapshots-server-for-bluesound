"""Buttons: one "Recall <snapshot>" per snapshot, added and removed as snapshots change."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import slugify

from . import SnapshotsConfigEntry
from .api import SnapshotsApiError
from .const import DOMAIN
from .entity import SnapshotsEntity


async def async_setup_entry(hass: HomeAssistant, entry: SnapshotsConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    server_id = coordinator.info["serverId"]
    known: dict[int, RecallButton] = {}

    @callback
    def sync() -> None:
        snaps = {s["id"]: s for s in (coordinator.data or {}).get("snapshots", [])}
        new = [RecallButton(coordinator, sid) for sid in snaps if sid not in known]
        for b in new:
            known[b.snapshot_id] = b
        if new:
            async_add_entities(new)
        # Snapshots deleted on the server: remove their buttons from the registry.
        registry = er.async_get(hass)
        for sid in [sid for sid in known if sid not in snaps]:
            known.pop(sid)
            entity_id = registry.async_get_entity_id("button", DOMAIN, f"{server_id}_recall_{sid}")
            if entity_id:
                registry.async_remove(entity_id)

    sync()
    entry.async_on_unload(coordinator.async_add_listener(sync))


class RecallButton(SnapshotsEntity, ButtonEntity):
    """Recalls one snapshot."""

    _attr_icon = "mdi:speaker-multiple"

    def __init__(self, coordinator, snapshot_id: int) -> None:
        super().__init__(coordinator, f"recall_{snapshot_id}")
        self.snapshot_id = snapshot_id
        snap = self._snapshot
        self._object_id = f"bluesound_recall_{slugify(snap['name']) if snap else snapshot_id}"
        self._fixed_entity_id("button")

    @property
    def _snapshot(self) -> dict | None:
        return next((s for s in self.state_data.get("snapshots", []) if s["id"] == self.snapshot_id), None)

    @property
    def name(self) -> str:
        s = self._snapshot
        return f"Recall {s['name']}" if s else "Recall"

    @property
    def available(self) -> bool:
        return super().available and self._snapshot is not None

    async def async_press(self) -> None:
        try:
            await self.coordinator.api.recall(self.snapshot_id)
        except SnapshotsApiError as err:
            raise HomeAssistantError(f"Recall failed: {err}") from err
