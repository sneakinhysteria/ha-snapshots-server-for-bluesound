"""Small client for the Snapshots Server for Bluesound HTTP API."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import aiohttp


class SnapshotsApiError(Exception):
    """The server could not be reached or returned an error."""


class SnapshotsApi:
    """REST and Server-Sent Events access to one server."""

    def __init__(self, session: aiohttp.ClientSession, url: str) -> None:
        self.session = session
        self.url = url.rstrip("/")

    async def _request(self, method: str, path: str, json_body: Any = None) -> Any:
        try:
            async with self.session.request(
                method, f"{self.url}{path}", json=json_body, timeout=aiohttp.ClientTimeout(total=15)
            ) as resp:
                data = await resp.json(content_type=None)
                if resp.status >= 400:
                    raise SnapshotsApiError(data.get("message", f"HTTP {resp.status}") if isinstance(data, dict) else f"HTTP {resp.status}")
                return data
        except (aiohttp.ClientError, TimeoutError, json.JSONDecodeError) as err:
            raise SnapshotsApiError(str(err) or type(err).__name__) from err

    async def info(self) -> dict[str, Any]:
        return await self._request("GET", "/api/info")

    async def state(self) -> dict[str, Any]:
        return await self._request("GET", "/api/state")

    async def job(self, job_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/api/jobs/{job_id}")

    async def jobs(self) -> list[dict[str, Any]]:
        return await self._request("GET", "/api/jobs")

    async def recall(self, snapshot_id: int) -> dict[str, Any]:
        return await self._request("POST", f"/api/snapshots/{snapshot_id}/recall")

    async def stream(self) -> AsyncIterator[dict[str, Any]]:
        """Yields the full state on every change (event "state")."""
        timeout = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=90)  # the server pings every 25 s
        async with self.session.get(f"{self.url}/api/state/stream", timeout=timeout) as resp:
            if resp.status != 200:
                raise SnapshotsApiError(f"HTTP {resp.status}")
            event, data = None, []
            async for raw in resp.content:
                line = raw.decode("utf-8").rstrip("\r\n")
                if line.startswith("event:"):
                    event = line[6:].strip()
                elif line.startswith("data:"):
                    data.append(line[5:].lstrip())
                elif line == "":
                    if event == "state" and data:
                        yield json.loads("\n".join(data))
                    event, data = None, []
