"""Read Meiju temperature, humidity and battery thing properties."""

from math import isfinite

from .core.device import MiedaDevice
from .device_mapping.T0x54 import MEIJU_APP_ID, MODEL_SN8

_PROPERTIES = {
    "temperature": "temperatureHumiditySensor.currentTemperature",
    "humidity": "temperatureHumiditySensor.currentHumidity",
    "battery": "battery.batteryLevel",
}


def is_meiju_environment_sensor(cloud, info: dict) -> bool:
    return (
        info.get("type") == 0x54
        and info.get("sn8") == MODEL_SN8
        and getattr(cloud, "APP_ID", None) == MEIJU_APP_ID
    )


def _measurement(raw, key):
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        return None
    try:
        value = float(raw)
    except (OverflowError, ValueError):
        return None
    if not isfinite(value):
        return None
    if key in ("humidity", "battery") and not 0 <= value <= 100:
        return None
    if key == "temperature" and value < -273.15:
        return None
    return int(value) if value.is_integer() else value


class ThingEnvironmentSensor(MiedaDevice):
    """Poll MHS-AC-02 measurements through the Meiju gateway."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.set_refresh_interval(60)

    async def refresh_status(self) -> bool:
        """Refresh each measurement independently when the gateway returns partial data."""
        reply = await self._cloud.get_thing_properties(self.device_id)
        properties = reply if isinstance(reply, dict) else {}
        status = {}
        for key, field in _PROPERTIES.items():
            value = _measurement(properties.get(field), key)
            status[key] = value
            status[f"{key}_valid"] = value is not None
        if any(status[f"{key}_valid"] for key in _PROPERTIES):
            self._parse_cloud_message(status)
            return True
        self.attributes.update(status)
        self._device_connected(False)
        return False
