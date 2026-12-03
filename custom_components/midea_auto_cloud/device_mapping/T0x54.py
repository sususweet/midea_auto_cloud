"""Meiju MHS-AC-02 temperature and humidity sensor."""

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, Platform, UnitOfTemperature

MODEL_SN8 = "402M0001"
MEIJU_APP_ID = "900"

DEVICE_MAPPING = {
    MODEL_SN8: {
        "cloud_app_id": MEIJU_APP_ID,
        "queries": [],
        "entities": {
            Platform.SENSOR: {
                "temperature": {
                    "translation_key": "temperature",
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "suggested_display_precision": 1,
                    "condition": {"eq": ["temperature_valid", True]},
                },
                "humidity": {
                    "translation_key": "humidity",
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "suggested_display_precision": 0,
                    "condition": {"eq": ["humidity_valid", True]},
                },
                "battery": {
                    "translation_key": "battery_level",
                    "device_class": SensorDeviceClass.BATTERY,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "suggested_display_precision": 0,
                    "condition": {"eq": ["battery_valid", True]},
                },
            },
        },
    },
}
