from homeassistant.const import Platform, UnitOfTemperature, UnitOfTime, PERCENTAGE
from homeassistant.components.sensor import SensorStateClass, SensorDeviceClass
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.switch import SwitchDeviceClass
from homeassistant.components.humidifier import HumidifierDeviceClass

# Ambient light colors of sn8 20200012 (atmosphere_on_off), as the Midea app offers them.
ATMOSPHERE_20200012 = {
    "off": {"atmosphere_on_off": "off"},
    "red": {"atmosphere_on_off": "red"},
    "orange": {"atmosphere_on_off": "orange"},
    "yellow": {"atmosphere_on_off": "yellow"},
    "green": {"atmosphere_on_off": "green"},
    "cyan": {"atmosphere_on_off": "cyan"},
    "blue": {"atmosphere_on_off": "blue"},
    "pink": {"atmosphere_on_off": "pink"},
}

DEVICE_MAPPING = {
    "default": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "centralized": [
            "power", "disinfect_on_off", "netIons_on_off", "airDry_on_off",
            "wind_gear", "wind_speed", "light_color", "bright_led",
            "humidity_mode", "tank_status", "humidity", "cur_humidity"
        ],
        "entities": {
            Platform.SWITCH: {
                "netIons_on_off": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "netions_on_off",
                },
                "airDry_on_off": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "airdry_on_off",
                },
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "buzzer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "power_on_timer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "power_off_timer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                }
            },
            Platform.BINARY_SENSOR: {
                "add_water_flag": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                }
            },
            Platform.HUMIDIFIER: {
                "humidifier": {
                    "device_class": HumidifierDeviceClass.HUMIDIFIER,
                    "power": "power",
                    "target_humidity": "humidity",
                    "current_humidity": "cur_humidity",
                    "min_humidity": 30,
                    "max_humidity": 80,
                    "mode": "humidity_mode",
                    "modes": {
                        "manual": {"humidity_mode": "manual"},
                        "moist_skin": {"humidity_mode": "moist_skin"},
                        "sleep": {"humidity_mode": "sleep"}
                    },
                    # "external_humidity_sensor_map": {
                    #     # "202Z3XXX": "sensor.temperature_humidity_sensor_6510_humidity",
                    #     # "设备2-sn8": "sensor.master_bedroom_humidity",
                    #     # "设备3-sn8": "sensor.studyroom_humidity"
                    # }
                }
            },
            Platform.SELECT: {
                "humidity_mode": {
                    "options": {
                        "manual": {"humidity_mode": "manual"},
                        "moist_skin": {"humidity_mode": "moist_skin"},
                        "sleep": {"humidity_mode": "sleep"}
                    }
                },
                "wind_gear": {
                    "options": {
                        "low": {"wind_gear": "low"},
                        "medium": {"wind_gear": "medium"},
                        "high": {"wind_gear": "high"},
                        "auto": {"wind_gear": "auto"},
                        "invalid": {"wind_gear": "invalid"}
                    }
                },
                "wind_speed": {
                    "options": {
                        "low": {"wind_speed": "low"},
                        "medium": {"wind_speed": "medium"},
                        "high": {"wind_speed": "high"},
                        "auto": {"wind_speed": "auto"},
                        "invalid": {"wind_speed": "invalid"}
                    }
                },
                "light_color": {
                    "options": {
                        "warm": {"light_color": "warm"},
                        #"cool": {"light_color": "cool"},
                        #"white": {"light_color": "white"},
                        #"blue": {"light_color": "blue"},
                        #"green": {"light_color": "green"},
                        #"red": {"light_color": "red"},
                        "off": {"light_color": "off"}
                    }
                },
                "bright_led": {
                    "options": {
                        "light": {"bright_led": "light"},
                        "dark": {"bright_led": "dark"},
                        "exit": {"bright_led": "exit"}
                    }
                }
            },
            Platform.SENSOR: {
                "running_percent": {
                    "device_class": SensorDeviceClass.POWER_FACTOR,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "error_code": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "cur_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "sensor_battery": {
                    "device_class": SensorDeviceClass.BATTERY,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "sensor_humidify": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "sensor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "air_dry_left_time": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "time_on": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "time_off": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "tank_status": {
                    "device_class": SensorDeviceClass.BATTERY,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "202Z310H": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "centralized": [],
        "entities": {
            Platform.SWITCH: {
                "buzzer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "voice",
                },
                "airDry_on_off": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "airdry_on_off",
                },
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "power_on_timer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "power_off_timer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                }
            },
            Platform.BINARY_SENSOR: {
                "add_water_flag": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                }
            },
            Platform.SELECT: {
                "humidity_mode": {
                    "options": {
                        "manual": {"humidity_mode": "manual"},
                        "auto": {"humidity_mode": "auto"},
                        "sleep": {"humidity_mode": "sleep"}
                    }
                },
                "wind_speed": {
                    "options": {
                        "low": {"wind_speed": "low"},
                        "middle": {"wind_speed": "middle"},
                        "high": {"wind_speed": "high"}
                    }
                }
            },
            Platform.SENSOR: {
                "running_percent": {
                    "device_class": SensorDeviceClass.POWER_FACTOR,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "error_code": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "cur_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "cur_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "air_dry_left_time": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "time_on": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "time_off": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "tank_status": {
                    "device_class": SensorDeviceClass.BATTERY,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "202Z219V": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "centralized": [],
        "entities": {
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "bright_led": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["exit", "light"],
                    "translation_key": "light_mode"

                }
            },
            Platform.SELECT: {
                "humidity": {
                    "options": {
                        "40%": {"humidity": 40},
                        "45%": {"humidity": 45},
                        "50%": {"humidity": 50},
                        "55%": {"humidity": 55},
                        "60%": {"humidity": 60}
                    },
                    "command": {
                        "humidity_mode": "auto"
                    }
                },
                "wind_speed": {
                    "options": {
                        "low": {"wind_speed": "low"},
                        "middle": {"wind_speed": "middle"},
                        "high": {"wind_speed": "high"}
                    },
                    "command": {
                        "humidity_mode": "manual"
                    }
                }
            },
            Platform.SENSOR: {
                "cur_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    # Humidifier sn8 20200012 (subtype 0), sold as MSU16UW6SW / SCK-3A60W. Values verified by
    # changing each setting in the Midea app and reading the cloud state: manual mode has four
    # mist levels on wind_speed
    # (lowest/low/middle/high, the same table as the U12 lua), auto mode follows the target
    # humidity, sleep forces wind_speed lowest. The ambient light is atmosphere_on_off, and
    # the timers are power_off_timer/power_on_timer with the minutes in time_off/time_on
    # (1920 when no timer is set). It reports no add_water_flag and no air dry or disinfect
    # ("invalid"), so those entities are left out.
    "20200012": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "centralized": [],
        "entities": {
            Platform.HUMIDIFIER: {
                "humidifier": {
                    "device_class": HumidifierDeviceClass.HUMIDIFIER,
                    "power": "power",
                    "target_humidity": "humidity",
                    "current_humidity": "cur_humidity",
                    "min_humidity": 30,
                    "max_humidity": 80,
                    "mode": "humidity_mode",
                    "modes": {
                        "manual": {"humidity_mode": "manual"},
                        "auto": {"humidity_mode": "auto"},
                        "sleep": {"humidity_mode": "sleep"}
                    }
                }
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "buzzer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "power_off_timer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "power_on_timer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                # Warm mist: the device says cold or warm, not off or on.
                "fog_cold_warm_on_off": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["cold", "warm"],
                }
            },
            Platform.SELECT: {
                # The app's three modes; each mode's own control is available only in that mode.
                "humidity_mode": {
                    "options": {
                        "manual": {"humidity_mode": "manual"},
                        "auto": {"humidity_mode": "auto"},
                        "sleep": {"humidity_mode": "sleep"}
                    }
                },
                # Manual mode: mist level 1-4.
                "wind_speed": {
                    "translation_key": "mist_level",
                    "condition": {"eq": ["humidity_mode", "manual"]},
                    "options": {
                        "lowest": {"wind_speed": "lowest"},
                        "low": {"wind_speed": "low"},
                        "middle": {"wind_speed": "middle"},
                        "high": {"wind_speed": "high"}
                    },
                    "command": {"humidity_mode": "manual"}
                },
                "atmosphere_on_off": {
                    "options": ATMOSPHERE_20200012
                },
                # Reversed on this model: display_on_off is "off" while the panel is lit. A select,
                # because a switch always sends "on" to turn on when the current value is on/off.
                "display_on_off": {
                    "options": {
                        "on": {"display_on_off": "off"},
                        "off": {"display_on_off": "on"}
                    }
                },
                "bright_led": {
                    "options": {
                        "light": {"bright_led": "light"},
                        "dark": {"bright_led": "dark"},
                        "exit": {"bright_led": "exit"}
                    }
                }
            },
            Platform.NUMBER: {
                # Auto mode: the humidity it keeps.
                "target_humidity": {
                    "attribute": "humidity",
                    "condition": {"eq": ["humidity_mode", "auto"]},
                    "min": 30,
                    "max": 80,
                    "step": 1,
                    "mode": "slider",
                    "unit_of_measurement": PERCENTAGE
                },
                # Minutes until the humidifier turns off / on; 0 cancels the timer.
                "off_timer": {
                    "attribute": "time_off",
                    "zero_values": [1920],
                    "min": 0,
                    "max": 1440,
                    "step": 30,
                    "mode": "box",
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "command": {"power_off_timer": "on", "time_off": "{value}"},
                    "command_if_zero": {"power_off_timer": "off"}
                },
                "on_timer": {
                    "attribute": "time_on",
                    "zero_values": [1920],
                    "min": 0,
                    "max": 1440,
                    "step": 30,
                    "mode": "box",
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "command": {"power_on_timer": "on", "time_on": "{value}"},
                    "command_if_zero": {"power_on_timer": "off"}
                }
            },
            Platform.SENSOR: {
                "cur_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "cur_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "error_code": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "running_percent": {
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "time_on": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "time_off": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    }
}
