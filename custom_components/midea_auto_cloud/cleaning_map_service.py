"""Structured cleaning-map service used by the Lovelace card."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

SERVICE_GET_CLEANING_MAP = "get_cleaning_map"

SERVICE_GET_CLEANING_MAP_SCHEMA = vol.Schema(
    {
        vol.Optional("entity_id"): vol.Any(cv.entity_id, [cv.entity_id]),
        vol.Optional("refresh", default=False): cv.boolean,
    }
)


async def async_register_cleaning_map_services(hass: HomeAssistant) -> None:
    """Register the read-only map data service once per Home Assistant run."""
    if hass.services.has_service(DOMAIN, SERVICE_GET_CLEANING_MAP):
        return

    async def _async_get_cleaning_map(call: ServiceCall) -> ServiceResponse:
        images: dict[str, Any] = hass.data.get(DOMAIN, {}).get(
            "cleaning_map_images", {}
        )
        requested = call.data.get("entity_id")
        if requested is None:
            selected = list(images.values())
        else:
            entity_ids = [requested] if isinstance(requested, str) else requested
            selected = []
            for entity_id in entity_ids:
                image = images.get(entity_id)
                if image is None:
                    raise ServiceValidationError(
                        f"Cleaning map entity not found: {entity_id}"
                    )
                selected.append(image)
        if not selected:
            raise ServiceValidationError("No cleaning map entities are loaded")

        refresh = bool(call.data.get("refresh", False))
        maps: list[dict[str, Any]] = []
        for image in selected:
            try:
                payload = await image.async_get_cleaning_map(refresh=refresh)
            except HomeAssistantError as err:
                raise ServiceValidationError(str(err)) from err
            # Add the entity id without mutating the payload cached on the image.
            map_payload = {**payload, "entity_id": image.entity_id}
            vacuum_id, battery_id = _related_entities(hass, image.entity_id)
            map_payload["vacuum_entity_id"] = vacuum_id
            map_payload["battery_entity_id"] = battery_id
            maps.append(map_payload)
        return {"maps": maps}

    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_CLEANING_MAP,
        _async_get_cleaning_map,
        schema=SERVICE_GET_CLEANING_MAP_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )


def _related_entities(
    hass: HomeAssistant, image_entity_id: str
) -> tuple[str | None, str | None]:
    """Find the vacuum and battery entities sharing a device with the map."""
    registry = er.async_get(hass)
    entry = registry.async_get(image_entity_id)
    if entry is None or entry.device_id is None:
        return None, None
    vacuum_id = None
    battery_id = None
    for sibling in er.async_entries_for_device(
        registry, entry.device_id, include_disabled_entities=False
    ):
        unique_id = sibling.unique_id or ""
        if sibling.domain == "vacuum" and vacuum_id is None:
            vacuum_id = sibling.entity_id
        elif sibling.domain == "sensor" and (
            unique_id.endswith("_battery_percent")
            or sibling.original_name == "Battery Percent"
        ):
            battery_id = sibling.entity_id
    return vacuum_id, battery_id
