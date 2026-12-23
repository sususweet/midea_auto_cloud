# Cleaning map for Midea robot vacuums

For supported `T0xB8` robot vacuums the integration can download the latest
cleaning map from Midea Cloud and expose it in Home Assistant. The map is
read-only: it does not start cleaning, change zones or edit the map.

## What you get

- An `image` entity with a rendered PNG of the floor plan, room names, route,
  forbidden zones and virtual walls. The last good map is cached in Home
  Assistant storage and survives a restart.
- A `midea_auto_cloud.get_cleaning_map` service that returns structured map
  data for dashboards.
- An optional Lovelace card (bundled source, installed manually) with:
  - tabs for several vacuum robots;
  - room colours, a route, forbidden zones and virtual walls, each with its own
    visibility toggle;
  - room selection with area share and cell count;
  - pan, zoom, reset, layer toggles and a manual refresh button;
  - a vacuum marker at the last valid point of the route history. Its label
    shows the vacuum name and current Home Assistant vacuum state, and its
    accent colour reflects cleaning, returning, paused, docked, error or idle.
    The marker stays visible when the route layer is hidden.

The marker is the **last recorded route point**, not a separate real-time
coordinate from the robot. While the vacuum is idle the map and marker can be
as old as the last refresh; the card always shows the map's update time. The
marker follows new data when the map is refreshed.

## How it works

- The vacuum (`device_type 0xB8`) gets an additional `image.*_cleaning_map`
  entity. The entity is `read-only`: it only reads cloud data and never sends
  vacuum commands.
- The data is fetched from the Midea cloud (`/v1/app2pro/m7/*`), not from the
  local LAN protocol.
- The map endpoint is a separate `mzrobo` service (not the MAS cloud `api_url`).
  It is selected by the existing configured cloud type (`CONF_CLOUD` / account
  cloud session) using an explicit verified mapping. **Only
  `https://api-ru.mzrobo.com` is confirmed at the moment.** For other/unconfirmed
  cloud regions the integration does **not** guess or fall back to RU; it fails
  with a clear "endpoint not configured for this cloud type" error.
- After a successful fetch the image and JSON payload are cached locally, so Home
  Assistant can show the last map after a restart.

## Map refresh

The image entity refreshes itself while Home Assistant is running. The interval
depends on the vacuum's `work_status`:

| Vacuum work status | Refresh interval |
| --- | --- |
| `work`, `auto_clean`, `charging` | 20 seconds |
| `clean_pause`, `charge_pause` | 60 seconds |
| anything else (idle, docked, unknown) | 30 minutes |

A change of `work_status` makes the next poll refresh promptly. A failed
request is retried after five minutes without discarding the last good map.
Pressing the card's refresh button (or passing `refresh: true` to the service)
forces a cloud request immediately.

## Entities and service

After updating the integration and restarting Home Assistant, each supported
robot gets an entity such as
`image.valera_cleaning_map`. No YAML configuration is needed. The map image
exposes these diagnostic attributes:

| Attribute | Meaning |
| --- | --- |
| `has_track` | Whether at least one valid route point is stored |
| `track_point_count` | Number of route points inside the map bounds |
| `room_count` | Number of rooms in the map |
| `forbidden_zone_count` | Number of forbidden zones |
| `virtual_wall_count` | Number of virtual walls |
| `floor_name` | Floor name reported by the cloud, when present |

The image state is the time of the last successful refresh.

The response-only service accepts one entity, a list, or no entity (all loaded
maps):

```yaml
action: midea_auto_cloud.get_cleaning_map
data:
  entity_id: image.valera_cleaning_map
  refresh: false
response_variable: cleaning_map
```

`cleaning_map.maps` is a list. Each item has the map's `entity_id`,
`updated` ISO timestamp, `width`, `height`, `floor_name`, run-length encoded
`cells`, `rooms`, `track` points `[x, y, kind]`, `virtual_walls`,
`forbidden_zones`, and the related `vacuum_entity_id` and
`battery_entity_id` when those entities share the same Home Assistant device.
Use `refresh: true` only when an immediate cloud request is needed.

## Optional interactive card

The card is a single dependency-free JavaScript module. It is not added to
Lovelace automatically.

1. Copy
   `custom_components/midea_auto_cloud/frontend/cleaning-map-card.js` to
   `<home-assistant-config>/www/midea_auto_cloud/cleaning-map-card.js`.
2. In **Settings → Dashboards → ⋮ → Resources**, add
   `/local/midea_auto_cloud/cleaning-map-card.js?v=1.1.0` as a **JavaScript
   Module**. If your dashboard is in YAML mode, add it to `lovelace.resources`
   instead.
3. Add a manual card to the dashboard:

```yaml
type: custom:midea-cleaning-map-card
entities:
  - entity: image.valera_cleaning_map
    name: Valera
  - entity: image.marusia_cleaning_map
    name: Marusia
```

For one robot, `entity: image.valera_cleaning_map` is also accepted. The card
discovers the vacuum and battery entities from the map payload. Reload the
browser page after adding or replacing the resource file. If the card is
already registered, bump the `?v=` value after updating it.

The card UI supports Russian, English and Chinese (selected from the Home
Assistant UI language; fallback: English). The map, robot names and room names
come from the integration and device data.

## Implementation and tests

- `core/cleaning_map.py` — cloud client, map/track/zone decoders, structured
  payload and PNG renderer.
- `image.py` — `image` entity, adaptive refresh, cache and service response.
- `cleaning_map_service.py` — read-only websocket service registration.
- `frontend/cleaning-map-card.js` — optional Lovelace card.
- `fonts/` — bundled DejaVu Sans subset and its licence, so room labels render
  consistently on Home Assistant installations without system fonts.
- `tests/test_cleaning_map.py` — offline tests for decoding, route filtering,
  payload shape, rendering and the refresh-interval policy.

Run the tests from the repository root:

```bash
python -m unittest discover \
  -s custom_components/midea_auto_cloud/tests -p 'test_*.py' -v
```

## 中文简介

该功能为受支持的 `T0xB8` 扫地机器人提供只读清洁地图：每台设备生成一个
`image.*_cleaning_map` 实体（PNG 平面图、房间、清扫路径、禁区、虚拟墙），
并注册 `midea_auto_cloud.get_cleaning_map` 只读服务。清洁中约每 20 秒、
暂停时每 60 秒、空闲时每 30 分钟刷新一次，失败后 5 分钟重试。可选的
Lovelace 卡片位于 `custom_components/midea_auto_cloud/frontend/`，需要按
上文步骤手动复制并注册资源。卡片会在地图上标出路线中的最后一个有效点以及
扫地机当前状态；该点是历史路线终点，不是额外的实时定位数据。当前卡片界面
为俄语，完整说明见上方英文部分。
