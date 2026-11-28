"""Select: the active snapshot; choosing another one recalls it."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SnapshotsConfigEntry
from .api import SnapshotsApiError
from .entity import SnapshotsEntity


async def async_setup_entry(hass: HomeAssistant, entry: SnapshotsConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([SnapshotSelect(entry.runtime_data)])


class SnapshotSelect(SnapshotsEntity, SelectEntity):
    """Active snapshot (None when no or several snapshots match the current setup)."""

    _attr_translation_key = "snapshot"
    _object_id = "bluesound_snapshot"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "snapshot")
        self._fixed_entity_id("select")

    @property
    def options(self) -> list[str]:
        return [s["name"] for s in self.state_data.get("snapshots", [])]

    @property
    def current_option(self) -> str | None:
        active = self.state_data.get("activeAll") or []
        return active[0] if len(active) == 1 else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        recall = self.state_data.get("recall") or {}
        return {"active_all": self.state_data.get("activeAll") or [], "recall_running": recall.get("status") == "running"}

    async def async_select_option(self, option: str) -> None:
        snapshot = next((s for s in self.state_data.get("snapshots", []) if s["name"] == option), None)
        if snapshot is None:
            raise HomeAssistantError(f"Unknown snapshot {option}")
        try:
            await self.coordinator.api.recall(snapshot["id"])
        except SnapshotsApiError as err:
            raise HomeAssistantError(f"Recall of {option} failed: {err}") from err
