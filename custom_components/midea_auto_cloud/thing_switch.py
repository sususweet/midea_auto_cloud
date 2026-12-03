"""Meiju thing properties for on/off lights, exhaust fans and wall switches."""

import asyncio

from homeassistant.const import Platform

from .core.device import MiedaDevice

_WALL_KEYS = {"M0400008": 2, "M0400009": 3}
_READ_LIMIT = asyncio.Semaphore(3)


def switch_profile(cloud, info: dict) -> tuple[str, ...] | None:
    """Return the power channels for a supported Meiju appliance."""
    if getattr(cloud, "APP_ID", None) != "900":
        return None
    device_type = info.get("type")
    product_id = str(info.get("smart_product_id"))
    if device_type == 0x13 and product_id == "10012741":
        return ("light",)
    if device_type == 0xFA and product_id == "10012742":
        return ("fan",)
    if device_type == 0x35:
        count = _WALL_KEYS.get(info.get("sn8"))
        if count:
            return tuple(f"wallSwitch{i}" for i in range(1, count + 1))
    return None


def switch_mapping(profile: tuple[str, ...]) -> dict:
    """Build entities using the same channels used for status and control."""
    if profile == ("light",):
        entities = {
            Platform.LIGHT: {
                "light": {
                    "power": "light.power",
                    "preset_modes": {},
                    "condition": {"eq": ["light.available", True]},
                },
            },
        }
    elif profile == ("fan",):
        entities = {
            Platform.FAN: {
                "fan": {
                    "power": "fan.power",
                    "speeds": [],
                    "directions": {},
                    "condition": {"eq": ["fan.available", True]},
                },
            },
        }
    else:
        switches = {}
        for index, channel in enumerate(profile, start=1):
            switches[f"relay_{index}"] = {
                "attribute": f"{channel}.power",
                "condition": {"eq": [f"{channel}.available", True]},
            }
        entities = {Platform.SWITCH: switches}
    return {"rationale": [False, True], "queries": [], "entities": entities}


class ThingSwitchDevice(MiedaDevice):
    """Read and control the supported channels through Meiju thing properties."""

    def configure_thing(self, profile: tuple[str, ...]) -> None:
        self.thing_profile = profile
        self._thing_lock = asyncio.Lock()
        self.set_refresh_interval(45)

    async def _read_power(self) -> bool:
        async with _READ_LIMIT:
            reply = await self._cloud.get_thing_properties(self.device_id)
        properties = reply if isinstance(reply, dict) else {}
        values = {}
        has_power = False
        for channel in self.thing_profile:
            key = f"{channel}.power"
            power = properties.get(key)
            valid = isinstance(power, bool)
            has_power = has_power or valid
            # A wall key in scene mode does not control the physical relay.
            mode = properties.get(f"{channel}.workMode")
            direct = (
                channel in ("light", "fan")
                or mode == "0"
                or (type(mode) is int and mode == 0)
            )
            values[key] = power if valid else None
            values[f"{channel}.available"] = valid and direct
        if has_power:
            self._parse_cloud_message(values)
            return True
        self.attributes.update(values)
        self._device_connected(False)
        return False

    async def refresh_status(self) -> bool:
        async with self._thing_lock:
            return await self._read_power()

    async def set_attribute(self, attribute, value) -> bool:
        return await self.set_attributes({attribute: value})

    async def set_attributes(self, attributes) -> bool:
        if len(attributes) != 1:
            return False
        key, target = next(iter(attributes.items()))
        if not isinstance(target, bool) or key not in {
            f"{channel}.power" for channel in self.thing_profile
        }:
            return False
        channel = key.split(".", 1)[0]
        async with self._thing_lock:
            available = f"{channel}.available"
            if not await self._read_power() or not self.attributes[available]:
                return False
            return await self._cloud.set_thing_properties(self.device_id, {key: target})
