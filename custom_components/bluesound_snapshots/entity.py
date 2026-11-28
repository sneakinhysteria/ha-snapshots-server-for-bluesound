"""Base entity: one device per server."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME
from .coordinator import SnapshotsCoordinator


class SnapshotsEntity(CoordinatorEntity[SnapshotsCoordinator]):
    """Entity of a Snapshots Server for Bluesound."""

    _attr_has_entity_name = True
    _object_id: str | None = None

    def __init__(self, coordinator: SnapshotsCoordinator, key: str) -> None:
        super().__init__(coordinator)
        server_id = coordinator.info["serverId"]
        self._attr_unique_id = f"{server_id}_{key}"
        version = (coordinator.info.get("version") or {}).get("commit") or ""
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, server_id)},
            name=NAME,
            manufacturer="Snapshots Server for Bluesound",
            model="Snapshot server",
            sw_version=version[:7] or None,
            configuration_url=coordinator.api.url,
        )

    def _fixed_entity_id(self, domain: str) -> None:
        # Fixed entity ids (e.g. select.bluesound_snapshot) so dashboards and HomeKit keep their references;
        # used only on first registration, renames in the UI stay.
        if self._object_id:
            self.entity_id = f"{domain}.{self._object_id}"

    @property
    def state_data(self) -> dict:
        return self.coordinator.data or {}
