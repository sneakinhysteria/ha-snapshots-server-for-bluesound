# Snapshots Server for Bluesound – Home Assistant integration

Home Assistant integration for [Snapshots Server for Bluesound](https://github.com/sneakinhysteria/Snapshots-Server-for-Bluesound), which stores BluOS speaker setups (stereo pairs, home cinema with surrounds and sub) and recalls them with one action.

Not affiliated with Bluesound or Lenbrook.

## Entities

| Entity | |
|---|---|
| `select.bluesound_snapshot` | Active snapshot; choosing another one recalls it. Empty while no (or more than one) snapshot matches the current setup; attribute `active_all` lists all matches. |
| `button.bluesound_recall_<name>` | One per snapshot; added and removed as snapshots change on the server. |
| `sensor.bluesound_recall` | Last recall: `idle`, `running`, `done`, `failed`; attributes snapshot, started, finished, duration, differences, `steps` (log of the running or last recall, updated live) and `history` (last 10 recalls/tests). `steps` and `history` are not stored in the recorder. |
| `media_player.bluesound_living_room` | Follows the active setup: mirrors and controls the native Bluesound player of its main group's leader (found by MAC). Unavailable during a recall. With an AirPlay receiver playing, shows its track and cover. |
| `sensor.bluesound_speaker_<name>` | One per speaker the server knows: `online` / `offline` (offline after ~11 min without an answer; speakers on a soundbar's own network count as online while the soundbar answers). Attributes role, group, channel, ip, via, model, firmware, mac, last_seen. All on the server device. |
| `sensor.bluesound_airplay` | What plays on the active setup's AirPlay receiver. Only when the server offers AirPlay. |

The player needs the core **Bluesound** integration for the speakers. Updates are pushed by the server (Server-Sent Events); a poll every 5 minutes is the fallback.

## Two ways to run the server

The integration works the same with both; features follow what the server reports (`/api/info`, `/api/state`).

**Home Assistant add-on**
- Found automatically via Supervisor discovery; no URL needed (default port 8090).
- No AirPlay receivers; AirPlay entities and attributes are not created.
- Volume protection and TV start volume pause while Home Assistant restarts.

**Standalone server** (Docker, NAS, Unraid)
- Set up by URL, e.g. `http://192.168.1.10:8095`.
- Runs independently of Home Assistant: the CEC volume protection and TV start volume keep working while Home Assistant restarts.
- Can offer AirPlay receivers for speakers without AirPlay 2; the AirPlay sensor and the player's AirPlay overlay appear then.
- Also serves the iOS/tvOS apps.

Run only one of them with the volume protection and TV start volume switched on for the same speakers.

## Installation

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=sneakinhysteria&repository=ha-snapshots-server-for-bluesound&category=integration)

Or: in HACS, search for **Snapshots Server for Bluesound** → download → restart Home Assistant.

Then add it (the add-on is found automatically; a standalone server by URL):

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=bluesound_snapshots)

The server itself runs as a Home Assistant add-on or as a standalone Docker container, see [Snapshots Server for Bluesound](https://github.com/sneakinhysteria/Snapshots-Server-for-Bluesound):

[![Add add-on repository](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fsneakinhysteria%2FSnapshots-Server-for-Bluesound)

Manual: copy `custom_components/bluesound_snapshots` into your Home Assistant `config/custom_components` folder and restart.

Requires Home Assistant 2025.1 or newer (the integration icon shows from 2026.3) and the add-on 0.1.2 or the standalone server from 2026-12-05 or newer.

Multi-zone devices (e.g. NAD CI 580, one player per zone on the same IP) are supported, but untested: we don't own such hardware. Feedback via GitHub issues is welcome.

## Changing the server address

*Settings → Devices & services → Snapshots Server for Bluesound → ⋮ → Reconfigure.*

## License

MIT for the code (see LICENSE). The icon and logo files in `custom_components/bluesound_snapshots/brand/` are not covered by the MIT License: © Holger Schueler, all rights reserved (see NOTICE).
