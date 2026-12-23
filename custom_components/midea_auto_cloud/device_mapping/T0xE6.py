from homeassistant.components.switch import SwitchDeviceClass
from homeassistant.const import Platform, UnitOfElectricPotential, UnitOfTemperature, UnitOfTime, UnitOfPressure
from homeassistant.components.sensor import SensorStateClass, SensorDeviceClass
from homeassistant.components.binary_sensor import BinarySensorDeviceClass

DEVICE_MAPPING = {
    "default": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "entities": {
            Platform.NUMBER: {
                "current_heat_set_temperature": {
                    "min": 25,
                    "max": 80,
                    "step": 1,
                },
                "current_bath_set_temperature": {
                    "min": 25,
                    "max": 80,
                    "step": 1,
                },
            },
            Platform.SWITCH: {
                "winter_mode": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "summer_mode": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
            },
            Platform.SENSOR: {
                "heat_exchanger": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "fan_type": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "ignitor_output": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "fan_output": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "heat_out_water_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "bath_out_water_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                # The appliance reports water pressure as an integer in 0.1 bar
                # steps (e.g. 14 => 1.4 bar). It is not Pa.
                "water_gage": {
                    "device_class": SensorDeviceClass.PRESSURE,
                    "unit_of_measurement": UnitOfPressure.BAR,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "value_scale": 0.1,
                    "suggested_display_precision": 1,
                },
            },
            Platform.BINARY_SENSOR: {
                "heating_work": {
                    "device_class": BinarySensorDeviceClass.RUNNING
                },
                "bathing_work": {
                    "device_class": BinarySensorDeviceClass.RUNNING
                },
            },
        }
    }
}
