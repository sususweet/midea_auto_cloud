"""Read-only cleaning map image entities for Midea robot vacuums."""

from __future__ import annotations

import asyncio
import base64
import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.image import ImageEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .core.cleaning_map import (
    MideaCleaningMapClient,
    MideaMapError,
    CleaningMap,
    cleaning_map_refresh_interval,
    cleaning_map_to_payload,
    get_cleaning_map_base_url,
    render_cleaning_map_png,
    track_points_in_bounds,
)

_LOGGER = logging.getLogger(__name__)

ROBOT_DEVICE_TYPE = 0xB8
FAILED_REFRESH_RETRY = timedelta(minutes=5)
STORAGE_VERSION = 1
MAP_RENDER_VERSION = 2


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create one map image entity per supported robot vacuum."""
    account_bucket = hass.data.get(DOMAIN, {}).get("accounts", {}).get(
        config_entry.entry_id
    )
    if not account_bucket:
        async_add_entities([])
        return

    session = async_get_clientsession(hass)
    coordinator_map = account_bucket.get("coordinator_map", {})
    entities: list[MideaCleaningMapImage] = []
    for device_id in account_bucket.get("device_list", {}):
        coordinator = coordinator_map.get(device_id)
        device = coordinator.device if coordinator else None
        if device is None or getattr(device, "device_type", None) != ROBOT_DEVICE_TYPE:
            continue
        entities.append(MideaCleaningMapImage(hass, coordinator, session))
    async_add_entities(entities)


class MideaCleaningMapImage(ImageEntity):
    """Latest base map of one Midea robot vacuum, fetched on demand."""

    _attr_has_entity_name = True
    _attr_translation_key = "cleaning_map"
    _attr_content_type = "image/png"
    _attr_icon = "mdi:map"
    _attr_should_poll = True

    def __init__(self, hass: HomeAssistant, coordinator: Any, session: Any) -> None:
        device = coordinator.device
        super().__init__(hass)
        self._coordinator = coordinator
        self._device = device
        self._device_name = device.device_name
        self._attr_unique_id = f"{DOMAIN}.{device.device_id}_cleaning_map"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(device.device_id))}
        )
        cloud_name = getattr(getattr(device, "cloud", None), "cloud_name", None)
        self._map_base_url: str | None = None
        self._store = Store(
            hass,
            STORAGE_VERSION,
            f"{DOMAIN}.cleaning_map.{device.device_id}",
        )
        self._attr_png: bytes | None = None
        self._map_data: dict[str, Any] | None = None
        self._floor_name: str | None = None
        self._room_count = 0
        self._track_point_count = 0
        self._forbidden_zone_count = 0
        self._virtual_wall_count = 0
        self._next_attempt: datetime | None = None
        self._refresh_lock = asyncio.Lock()
        self._vacuum_status = self._current_work_status()
        self._last_error: str | None = None
        self._map_base_url: str | None = None
        self._client: MideaCleaningMapClient | None = None
        cloud_name = getattr(getattr(device, "cloud", None), "cloud_name", None)
        try:
            self._map_base_url = get_cleaning_map_base_url(cloud_name)
            self._client = MideaCleaningMapClient(
                session,
                device_id=device.device_id,
                sn8=getattr(device, "model", None) or getattr(device, "sn8", ""),
                base_url=self._map_base_url,
            )
        except MideaMapError as err:
            self._last_error = str(err)
            _LOGGER.warning(
                "Cleaning map is not available for %s (cloud=%s): %s",
                self._device_name,
                cloud_name,
                err,
            )

    @property
    def available(self) -> bool:
        """The entity is available while a map (fresh or cached) is present."""
        return self._attr_png is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose small diagnostics without the raw map or track history."""
        attributes: dict[str, Any] = {
            "room_count": self._room_count,
            "has_track": self._track_point_count > 0,
            "track_point_count": self._track_point_count,
            "forbidden_zone_count": self._forbidden_zone_count,
            "virtual_wall_count": self._virtual_wall_count,
        }
        if self._floor_name:
            attributes["floor_name"] = self._floor_name
        return attributes

    def _current_work_status(self) -> str | None:
        data = getattr(self._coordinator, "data", None)
        attributes = getattr(data, "attributes", None)
        if not isinstance(attributes, dict):
            return None
        value = attributes.get("work_status")
        return None if value is None else str(value)

    def _refresh_interval(self) -> timedelta:
        return cleaning_map_refresh_interval(self._vacuum_status)

    def _is_due(self) -> bool:
        return self._next_attempt is None or dt_util.utcnow() >= self._next_attempt

    async def async_added_to_hass(self) -> None:
        """Restore the last good map and watch vacuum activity."""
        await super().async_added_to_hass()
        images = self.hass.data.setdefault(DOMAIN, {}).setdefault(
            "cleaning_map_images", {}
        )
        images[self.entity_id] = self
        self.async_on_remove(lambda: images.pop(self.entity_id, None))
        await self._async_load_cache()
        self.async_on_remove(
            self._coordinator.async_add_listener(self._handle_coordinator_update)
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Show a pending refresh as soon as cleaning starts or stops."""
        status = self._current_work_status()
        if status == self._vacuum_status:
            return
        self._vacuum_status = status
        # Mark the map due; the normal entity poll then performs the request.
        self._next_attempt = dt_util.utcnow()

    async def _async_load_cache(self) -> None:
        """Load last good PNG from HA storage. Corrupt data is ignored."""
        try:
            stored = await self._store.async_load()
        except Exception as err:  # storage can be unavailable during startup
            _LOGGER.debug("Cleaning map cache load failed for %s: %s", self._device_name, err)
            return
        if not isinstance(stored, dict):
            return
        if stored.get("render_version") != MAP_RENDER_VERSION:
            _LOGGER.debug(
                "Ignoring cleaning map cache from another renderer for %s",
                self._device_name,
            )
            return
        try:
            png = base64.b64decode(stored["png"], validate=True)
            if not png.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("not a PNG")
            updated = dt_util.parse_datetime(stored["updated"])
            if updated is None:
                raise ValueError("invalid update time")
            floor_name = stored.get("floor_name")
            room_count = int(stored.get("room_count", 0))
            track_point_count = int(stored.get("track_point_count", 0))
            forbidden_zone_count = int(stored.get("forbidden_zone_count", 0))
            virtual_wall_count = int(stored.get("virtual_wall_count", 0))
            map_data = stored.get("map")
            if not (
                isinstance(map_data, dict)
                and isinstance(map_data.get("cells"), list)
                and isinstance(map_data.get("rooms"), list)
            ):
                map_data = None
            if min(
                room_count,
                track_point_count,
                forbidden_zone_count,
                virtual_wall_count,
            ) < 0:
                raise ValueError("negative layer count")
        except (KeyError, TypeError, ValueError) as err:
            _LOGGER.debug("Ignoring invalid cleaning map cache for %s: %s", self._device_name, err)
            return
        self._attr_png = png
        self._attr_image_last_updated = updated
        self._floor_name = floor_name if isinstance(floor_name, str) else None
        self._room_count = room_count
        self._track_point_count = track_point_count
        self._forbidden_zone_count = forbidden_zone_count
        self._virtual_wall_count = virtual_wall_count
        self._map_data = map_data
        self.async_update_token()
        # A cached map satisfies startup; the next periodic check refreshes it.
        self._next_attempt = dt_util.utcnow() + self._refresh_interval()

    async def _async_save_cache(self) -> None:
        if self._attr_png is None or self._attr_image_last_updated is None:
            return
        try:
            await self._store.async_save(
                {
                    "png": base64.b64encode(self._attr_png).decode("ascii"),
                    "updated": self._attr_image_last_updated.isoformat(),
                    "floor_name": self._floor_name,
                    "room_count": self._room_count,
                    "track_point_count": self._track_point_count,
                    "forbidden_zone_count": self._forbidden_zone_count,
                    "virtual_wall_count": self._virtual_wall_count,
                    "map": self._map_data,
                    "render_version": MAP_RENDER_VERSION,
                }
            )
        except Exception as err:  # a cache failure must not discard a fresh map
            _LOGGER.warning(
                "Could not save cleaning map cache for %s: %s", self._device_name, err
            )

    async def _async_refresh(self, *, force: bool = False) -> bool:
        """Fetch/render a map at most once per due interval."""
        async with self._refresh_lock:
            if not force and not self._is_due():
                return True
            try:
                if self._client is None:
                    raise MideaMapError(
                        self._last_error
                        or "Cleaning map endpoint is not configured for this cloud type."
                    )
                map_data: CleaningMap = await self._client.async_fetch()
                png = await self.hass.async_add_executor_job(
                    render_cleaning_map_png, map_data
                )
                payload = await self.hass.async_add_executor_job(
                    cleaning_map_to_payload, map_data
                )
            except Exception as err:
                self._next_attempt = dt_util.utcnow() + FAILED_REFRESH_RETRY
                message = f"{type(err).__name__}: {err}"
                if message != self._last_error:
                    _LOGGER.warning(
                        "Could not refresh cleaning map for %s: %s",
                        self._device_name,
                        message,
                    )
                    self._last_error = message
                else:
                    _LOGGER.debug(
                        "Cleaning map still unavailable for %s: %s",
                        self._device_name,
                        message,
                    )
                return False

            now = dt_util.utcnow()
            payload["updated"] = now.isoformat()
            self._attr_png = png
            self._map_data = payload
            self._attr_image_last_updated = now
            self._floor_name = map_data.floor_name
            self._room_count = len(map_data.rooms)
            self._track_point_count = len(track_points_in_bounds(map_data))
            self._forbidden_zone_count = len(map_data.forbidden_zones)
            self._virtual_wall_count = len(map_data.virtual_walls)
            self._next_attempt = now + self._refresh_interval()
            self._last_error = None
            self.async_update_token()
            self.async_write_ha_state()
            await self._async_save_cache()
            return True

    async def async_get_cleaning_map(
        self, *, refresh: bool = False
    ) -> dict[str, Any]:
        """Return structured map data, fetching it when missing or requested."""
        if refresh or self._map_data is None:
            refreshed = await self._async_refresh(force=True)
            if not refreshed and (refresh or self._map_data is None):
                raise HomeAssistantError(
                    "Failed to refresh cleaning map data"
                    + (f": {self._last_error}" if self._last_error else "")
                )
        if self._map_data is None:
            raise HomeAssistantError("Cleaning map is not loaded yet")
        return self._map_data

    async def async_update(self) -> None:
        """Scheduled polling entry point."""
        if self._is_due():
            await self._async_refresh()

    async def async_image(self) -> bytes | None:
        """Return PNG bytes; fetch a fresh map first when the cache is due."""
        if self._is_due():
            await self._async_refresh()
        return self._attr_png
