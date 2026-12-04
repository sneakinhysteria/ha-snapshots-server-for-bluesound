"""Config flow: a standalone server by URL (route A) or the Home Assistant add-on via discovery (route B)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.hassio import HassioServiceInfo

from .api import SnapshotsApi, SnapshotsApiError
from .const import CONF_URL, DOMAIN, NAME


class SnapshotsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a Snapshots Server for Bluesound."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovered_url: str | None = None

    async def _info(self, url: str) -> dict[str, Any]:
        return await SnapshotsApi(async_get_clientsession(self.hass), url).info()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Route A: standalone server (Docker, NAS), entered by URL."""
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].strip().rstrip("/")
            try:
                info = await self._info(url)
            except SnapshotsApiError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(info["serverId"])
                self._abort_if_unique_id_configured(updates={CONF_URL: url})
                return self.async_create_entry(title=NAME, data={CONF_URL: url})
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_URL, default=(user_input or {}).get(CONF_URL, "http://")): str}),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change the server URL."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].strip().rstrip("/")
            try:
                info = await self._info(url)
            except SnapshotsApiError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(info["serverId"])
                self._abort_if_unique_id_mismatch(reason="wrong_server")
                return self.async_update_reload_and_abort(entry, data_updates={CONF_URL: url})
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({vol.Required(CONF_URL, default=entry.data[CONF_URL]): str}),
            errors=errors,
        )

    async def async_step_hassio(self, discovery_info: HassioServiceInfo) -> ConfigFlowResult:
        """Route B: the Home Assistant add-on, found via Supervisor discovery."""
        cfg = discovery_info.config
        url = f"http://{cfg['host']}:{cfg.get('port', 8095)}"
        try:
            info = await self._info(url)
        except SnapshotsApiError:
            return self.async_abort(reason="cannot_connect")
        await self.async_set_unique_id(info["serverId"])
        self._abort_if_unique_id_configured(updates={CONF_URL: url})
        self._discovered_url = url
        self.context["title_placeholders"] = {"name": NAME}
        self._set_confirm_only()
        return await self.async_step_hassio_confirm()

    async def async_step_hassio_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title=NAME, data={CONF_URL: self._discovered_url})
        return self.async_show_form(step_id="hassio_confirm")
