from copy import deepcopy

from homeassistant.const import Platform, UnitOfTemperature, UnitOfPower, PRECISION_HALVES, PRECISION_WHOLE, \
    PERCENTAGE
from ..const import CONCENTRATION_PARTS_PER_MILLION, CONCENTRATION_MICROGRAMS_PER_CUBIC_METER
from homeassistant.components.sensor import SensorStateClass, SensorDeviceClass
# from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.switch import SwitchDeviceClass
from homeassistant.exceptions import HomeAssistantError

# screen_display: Lua T_0000_AC_10006481 treats any non-nil value as LED toggle;
# state is reported on screen_display_now (on/off).
_SCREEN_DISPLAY_SWITCH = {
    "device_class": SwitchDeviceClass.SWITCH,
    "translation_key": "display_on_off",
    "state_attribute": "screen_display_now",
}


def _colmo_self_clean(attributes, turn_on):
    """Meiju sends a complete settings update on units without single control."""
    if attributes["single_control"] == 1:
        return {}
    if attributes["single_control"] != 0:
        raise ValueError("Unexpected COLMO single_control value")

    command = {
        "airoptimization": "off",
        "total_time_switch": 0,
        "sn8_string": attributes["sn8_string"],
    }
    if not turn_on:
        return command

    # Starting a cycle cancels timers and conflicting airflow and sleep settings.
    return {
        **command,
        "power": "off",
        "wind_speed": 102,
        "auto_humi": "off",
        "wind_straight": "off",
        "wind_swing_lr": "off",
        "wind_swing_ud": "off",
        "wind_avoid": "off",
        "no_wind_sense": "off",
        "energy_save": "off",
        "nobody_energy_save": "off",
        "cool_hot_sense": "off",
        "comfort_sleep": "off",
        "strong_wind": "off",
        "power_on_timer": "off",
        "power_on_time_value": 0,
        "power_off_timer": "off",
        "power_off_time_value": 0,
        "up_down_wind_direction": 0,
        "left_right_wind_direction": 0,
        "prevent_super_cool": 0,
        "eco": 0,
        "double_engine_heat": 0,
    }
    
    
def _colmo_dry(attributes, turn_on):
    """Dry the indoor coil after shutdown in supported operating modes."""
    if turn_on and (
        attributes["power"] != "on"
        or attributes["mode"] not in ("cool", "dry", "dryconstant")
    ):
        raise HomeAssistantError("Enable coil drying while cooling or dehumidifying")
    curve = attributes.get("comfort_sleep_curve")
    if attributes["single_control"] == 0 and attributes["comfort_sleep"] == "on" and isinstance(curve, str):
        return {"comfort_sleep_curve": curve}
    return {}


DEVICE_MAPPING = {
    "default": {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type":"run_status"}, {"query_type":"indoor_humidity"},
                    {"query_type":"indoor_temperature"}, {"query_type": "group_data_four"}],
        "centralized": [],
        "calculate": {
            "get": [
                {
                    "lvalue": "[real_time_power_value]",
                    "rvalue": "float([real_time_power]) / 10"
                },
            ],
        },
        "entities": {
            Platform.FAN: {
                "fan": {
                    "power": "new_wind_machine",
                    "speeds": list({"fresh_air_fan_speed": value + 1} for value in range(0, 100)),
                    "preset_modes": {
                        "heat_exchange": {
                            "fresh_air_mode": 1,
                            "wind_strength": 0
                        },
                        "smooth_in": {
                            "fresh_air_mode": 2,
                            "wind_strength": 0
                        },
                        "rough_in": {
                            "fresh_air_mode": 2,
                            "wind_strength": 1
                        },
                        "smooth_out": {
                            "fresh_air_mode": 3,
                            "wind_strength": 0
                        },
                        "rough_out": {
                            "fresh_air_mode": 3,
                            "wind_strength": 1
                        },
                        "auto": {
                            "fresh_air_mode": 4,
                            "wind_strength": 0
                        },
                        "innercycle": {
                            "fresh_air_mode": 5,
                            "wind_strength": 0
                        },
                    }
                }
            },
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "comfort_power_save": "off",
                            "cool_power_saving": 0,
                            # "comfort_sleep": "off",
                            "strong_wind": "off"
                        },
                        "eco": {"eco": "on", "cool_power_saving": 1},
                        "comfort": {"comfort_power_save": "on"},
                        # "sleep": {"comfort_sleep": "on"},
                        "boost": {"strong_wind": "on"}
                    },
                    "swing_modes": {
                        "off": {"wind_swing_lr": "off", "wind_swing_ud": "off"},
                        "both": {"wind_swing_lr": "on", "wind_swing_ud": "on"},
                        "horizontal": {"wind_swing_lr": "on", "wind_swing_ud": "off"},
                        "vertical": {"wind_swing_lr": "off", "wind_swing_ud": "on"},
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "fresh_air_remove_odor": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                },
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_straight_wind": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1]
                },
                "aux_heat": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "follow_body_sense": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "command": {"follow_body_sense_enable": 1},
                    "rationale": ["off", "on"],
                },
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "indoor_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "real_time_power_value": {
                    "device_class": SensorDeviceClass.POWER,
                    "unit_of_measurement": UnitOfPower.WATT,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "real_time_power",
                }
            }
        }
    },
    # Midea KFR-71L/XA1P floor-standing AC (subtype 32773, sn8 222G0331,
    # smart_product_id 10015297, Lua T_0000_AC_222G0331_2026061001.lua).
    # Derived from the device's cloud status (120 fields, 68 in Lua analysis_value)
    # and verified on hardware 2026-12-24. Replaces the generic default profile so
    # non-existent new_wind_machine / follow_body_sense entities are not created.
    # The eco preset is omitted: the device ignores it in auto/heat mode.
    # cool_power_saving, prevent_super_cool and prevent_straight_wind are only
    # exposed in cool mode, matching the official app's mode restrictions.
    ("subtype", 32773): {
                            "rationale": [
                                "off",
                                "on"
                            ],
                            "queries": [
                                {},
                                {
                                    "query_type": "run_status"
                                }
                            ],
                            "centralized": [
                                "power",
                                "temperature",
                                "small_temperature",
                                "mode",
                                "wind_speed",
                                "comfort_power_save",
                                "strong_wind",
                                "ptc",
                                "ptc_default_rule",
                                "dry",
                                "prevent_straight_wind",
                                "prevent_cold",
                                "prevent_super_cool",
                                "self_clean",
                                "fresh_air",
                                "purifier",
                                "voice_control",
                                "screen_display",
                                "wind_swing_lr",
                                "wind_swing_ud",
                                "wind_swing_lr_under",
                                "wind_swing_lr_left",
                                "wind_swing_lr_right",
                                "wind_swing_ud_left",
                                "wind_swing_ud_right",
                                "wind_swing_lr_angle",
                                "wind_swing_ud_angle",
                                "light_sensitive",
                                "power_on_timer",
                                "power_off_timer",
                                "child_lock",
                                "inner_purifier"
                            ],
                            "entities": {
                                Platform.CLIMATE: {
                                    "thermostat": {
                                        "power": "power",
                                        "hvac_modes": {
                                            "off": {
                                                "power": "off"
                                            },
                                            "heat": {
                                                "power": "on",
                                                "mode": "heat"
                                            },
                                            "cool": {
                                                "power": "on",
                                                "mode": "cool"
                                            },
                                            "auto": {
                                                "power": "on",
                                                "mode": "auto"
                                            },
                                            "dry": {
                                                "power": "on",
                                                "mode": "dry"
                                            },
                                            "fan_only": {
                                                "power": "on",
                                                "mode": "fan"
                                            }
                                        },
                                        "preset_modes": {
                                            "none": {
                                                "comfort_power_save": "off",
                                                "strong_wind": "off"
                                            },
                                            "comfort": {
                                                "comfort_power_save": "on"
                                            },
                                            "boost": {
                                                "strong_wind": "on"
                                            }
                                        },
                                        "swing_modes": {
                                            "off": {
                                                "wind_swing_lr": "off",
                                                "wind_swing_ud": "off",
                                                "wind_swing_lr_under": "off",
                                                "wind_swing_lr_left": "off",
                                                "wind_swing_lr_right": "off",
                                                "wind_swing_ud_left": "off",
                                                "wind_swing_ud_right": "off"
                                            },
                                            "both": {
                                                "wind_swing_lr": "on",
                                                "wind_swing_ud": "on",
                                                "wind_swing_lr_under": "on",
                                                "wind_swing_lr_left": "on",
                                                "wind_swing_lr_right": "on",
                                                "wind_swing_ud_left": "on",
                                                "wind_swing_ud_right": "on"
                                            },
                                            "horizontal": {
                                                "wind_swing_lr": "on",
                                                "wind_swing_ud": "off",
                                                "wind_swing_lr_under": "on",
                                                "wind_swing_lr_left": "on",
                                                "wind_swing_lr_right": "on",
                                                "wind_swing_ud_left": "off",
                                                "wind_swing_ud_right": "off"
                                            },
                                            "vertical": {
                                                "wind_swing_lr": "off",
                                                "wind_swing_ud": "on",
                                                "wind_swing_lr_under": "off",
                                                "wind_swing_lr_left": "off",
                                                "wind_swing_lr_right": "off",
                                                "wind_swing_ud_left": "on",
                                                "wind_swing_ud_right": "on"
                                            }
                                        },
                                        "fan_modes": {
                                            "silent": {
                                                "wind_speed": 20
                                            },
                                            "low": {
                                                "wind_speed": 40
                                            },
                                            "medium": {
                                                "wind_speed": 60
                                            },
                                            "high": {
                                                "wind_speed": 80
                                            },
                                            "full": {
                                                "wind_speed": 100
                                            },
                                            "auto": {
                                                "wind_speed": 102
                                            }
                                        },
                                        "target_temperature": [
                                            "temperature",
                                            "small_temperature"
                                        ],
                                        "current_temperature": "indoor_temperature",
                                        "pre_mode": "mode",
                                        "aux_heat": "ptc",
                                        "min_temp": 17,
                                        "max_temp": 30,
                                        "temperature_unit": "°C",
                                        "precision": PRECISION_HALVES
                                    }
                                },
                                Platform.SWITCH: {
                                    "aux_heat": {
                                        "device_class": SwitchDeviceClass.SWITCH,
                                        "attribute": "ptc"
                                    },
                                    "cool_power_saving": {
                                        "device_class": SwitchDeviceClass.SWITCH,
                                        "condition": {
                                            "eq": [
                                                "mode",
                                                "cool"
                                            ]
                                        }
                                    },
                                    "dry": {
                                        "device_class": SwitchDeviceClass.SWITCH
                                    },
                                    "prevent_straight_wind": {
                                        "device_class": SwitchDeviceClass.SWITCH,
                                        "rationale": [
                                            0,
                                            1
                                        ],
                                        "condition": {
                                            "eq": [
                                                "mode",
                                                "cool"
                                            ]
                                        }
                                    },
                                    "prevent_super_cool": {
                                        "device_class": SwitchDeviceClass.SWITCH,
                                        "condition": {
                                            "eq": [
                                                "mode",
                                                "cool"
                                            ]
                                        }
                                    },
                                    "self_clean": {
                                        "device_class": SwitchDeviceClass.SWITCH
                                    },
                                    "purifier": {
                                        "device_class": SwitchDeviceClass.SWITCH
                                    },
                                    "voice_control": {
                                        "device_class": SwitchDeviceClass.SWITCH
                                    },
                                    "screen_display": {
                                        "device_class": SwitchDeviceClass.SWITCH,
                                        "translation_key": "display_on_off",
                                        "state_attribute": "screen_display_now"
                                    },
                                    "fresh_air_remove_odor": {
                                        "device_class": SwitchDeviceClass.SWITCH,
                                        "rationale": [
                                            0,
                                            1
                                        ]
                                    },
                                    "power_on_timer": {
                                        "device_class": SwitchDeviceClass.SWITCH
                                    },
                                    "power_off_timer": {
                                        "device_class": SwitchDeviceClass.SWITCH
                                    },
                                    "child_lock": {
                                        "device_class": SwitchDeviceClass.SWITCH
                                    },
                                    "inner_purifier": {
                                        "device_class": SwitchDeviceClass.SWITCH
                                    }
                                },
                                Platform.SELECT: {
                                    "ptc_default_rule": {
                                        "options": {
                                            "auto_mode_one": {
                                                "ptc_default_rule": 0
                                            },
                                            "auto_mode_two": {
                                                "ptc_default_rule": 1
                                            }
                                        }
                                    },
                                    "light_sensitive": {
                                        "options": {
                                            "off": {
                                                "light_sensitive": 0
                                            },
                                            "low": {
                                                "light_sensitive": 1
                                            },
                                            "medium": {
                                                "light_sensitive": 2
                                            },
                                            "high": {
                                                "light_sensitive": 3
                                            }
                                        }
                                    },
                                    "wind_swing_ud_angle": {
                                        "options": {
                                            "off": {
                                                "wind_swing_ud_angle": 0,
                                                "left_ud_wind_angle": 0,
                                                "wind_swing_ud": "off",
                                                "wind_swing_ud_left": "off",
                                                "wind_swing_ud_right": "off"
                                            },
                                            "on": {
                                                "wind_swing_ud_angle": 0,
                                                "wind_swing_ud": "on",
                                                "wind_swing_ud_left": "on",
                                                "wind_swing_ud_right": "on"
                                            },
                                            "top": {
                                                "wind_swing_ud_angle": 1,
                                                "left_ud_wind_angle": 1,
                                                "wind_swing_ud": "off"
                                            },
                                            "upper": {
                                                "wind_swing_ud_angle": 25,
                                                "left_ud_wind_angle": 25,
                                                "wind_swing_ud": "off"
                                            },
                                            "middle": {
                                                "wind_swing_ud_angle": 50,
                                                "left_ud_wind_angle": 50,
                                                "wind_swing_ud": "off"
                                            },
                                            "lower": {
                                                "wind_swing_ud_angle": 75,
                                                "left_ud_wind_angle": 75,
                                                "wind_swing_ud": "off"
                                            },
                                            "bottom": {
                                                "wind_swing_ud_angle": 100,
                                                "left_ud_wind_angle": 100,
                                                "wind_swing_ud": "off"
                                            }
                                        }
                                    },
                                    "wind_swing_lr_angle": {
                                        "options": {
                                            "off": {
                                                "wind_swing_lr_angle": 0,
                                                "left_lr_wind_angle": 0,
                                                "wind_swing_lr": "off",
                                                "wind_swing_lr_left": "off",
                                                "wind_swing_lr_right": "off",
                                                "wind_swing_lr_under": "off"
                                            },
                                            "on": {
                                                "wind_swing_lr_angle": 0,
                                                "wind_swing_lr": "on",
                                                "wind_swing_lr_left": "on",
                                                "wind_swing_lr_right": "on",
                                                "wind_swing_lr_under": "on"
                                            },
                                            "leftmost": {
                                                "wind_swing_lr_angle": 1,
                                                "left_lr_wind_angle": 1,
                                                "wind_swing_lr": "off"
                                            },
                                            "left": {
                                                "wind_swing_lr_angle": 25,
                                                "left_lr_wind_angle": 25,
                                                "wind_swing_lr": "off"
                                            },
                                            "middle": {
                                                "wind_swing_lr_angle": 50,
                                                "left_lr_wind_angle": 50,
                                                "wind_swing_lr": "off"
                                            },
                                            "right": {
                                                "wind_swing_lr_angle": 75,
                                                "left_lr_wind_angle": 75,
                                                "wind_swing_lr": "off"
                                            },
                                            "rightmost": {
                                                "wind_swing_lr_angle": 100,
                                                "left_lr_wind_angle": 100,
                                                "wind_swing_lr": "off"
                                            }
                                        }
                                    }
                                },
                                Platform.SENSOR: {
                                    "mode": {
                                        "device_class": SensorDeviceClass.ENUM
                                    },
                                    "indoor_temperature": {
                                        "device_class": SensorDeviceClass.TEMPERATURE,
                                        "unit_of_measurement": UnitOfTemperature.CELSIUS,
                                        "state_class": SensorStateClass.MEASUREMENT
                                    },
                                    "indoor_humidity": {
                                        "device_class": SensorDeviceClass.HUMIDITY,
                                        "unit_of_measurement": PERCENTAGE,
                                        "state_class": SensorStateClass.MEASUREMENT
                                    }
                                }
                            }
                        },

    # Midea portable split family (subtype/modelNumber 524, smartProductId 10006481 -
    # the latter names the protocol lua T_0000_AC_10006481_*.lua). The sn8 on these units
    # is the shared placeholder "00000Q1F" (the same code appears on unrelated device
    # types, e.g. a dehumidifier in midea_ac_lan#664), so subtype is the only reliable
    # key. Differences from "default", all verified on hardware 2026-07-16:
    #   - min_temp 16: the unit accepts and holds 16 (set from the Midea app, mirrored
    #     back, and cloud-controlled at 16 all day). The device protocol lua
    #     (T_0000_AC_10006481_*.lua) validates 13..16 as an extended range with its own
    #     encoding next to the normal 17..30 - the static 17 was the integration
    #     clamping, not the hardware. 16 is the deepest the vendor app itself offers.
    #   - whole-degree steps: the unit rounds half-degree targets.
    #   - single vertical louvre: no left/right swing motor (wind_swing_lr does nothing).
    #   - no fresh-air module, no body-presence sensor, no straight-wind vane, and the
    #     humidity register reads a constant 0 -> those entities/queries are dropped.
    ("subtype", 524): {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type": "run_status"},
                    {"query_type": "indoor_temperature"}, {"query_type": "group_data_four"}],
        "centralized": [],
        "calculate": {
            "get": [
                {
                    "lvalue": "[real_time_power_value]",
                    "rvalue": "float([real_time_power]) / 10"
                },
            ],
        },
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "comfort_power_save": "off",
                            "cool_power_saving": 0,
                            "strong_wind": "off"
                        },
                        "eco": {"eco": "on", "cool_power_saving": 1},
                        "comfort": {"comfort_power_save": "on"},
                        "boost": {"strong_wind": "on"}
                    },
                    "swing_modes": {
                        "off": {"wind_swing_lr": "off", "wind_swing_ud": "off"},
                        "vertical": {"wind_swing_lr": "off", "wind_swing_ud": "on"},
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 16,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_WHOLE,
                }
            },
            Platform.SWITCH: {
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "aux_heat": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "screen_display": _SCREEN_DISPLAY_SWITCH,
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "real_time_power_value": {
                    "device_class": SensorDeviceClass.POWER,
                    "unit_of_measurement": UnitOfPower.WATT,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "real_time_power",
                }
            }
        }
    },
    # Issue #211：22012895 调温需带 power/mode，避免实体误显示 off
    "22012895": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "centralized": [
            "power",
            "mode",
            "temperature",
            "small_temperature",
            "wind_speed",
            "eco",
            "comfort_power_save",
            "strong_wind",
            "wind_swing_lr",
            "wind_swing_ud",
            "ptc",
            "dry",
        ],
        "calculate": {
            "get": [
                {
                    "lvalue": "[real_time_power_value]",
                    "rvalue": "float([real_time_power]) / 10"
                },
            ],
        },
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"},
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "comfort_power_save": "off",
                            "cool_power_saving": 0,
                            "strong_wind": "off",
                        },
                        "eco": {"eco": "on", "cool_power_saving": 1},
                        "comfort": {"comfort_power_save": "on"},
                        "boost": {"strong_wind": "on"},
                    },
                    "swing_modes": {
                        "off": {"wind_swing_lr": "off", "wind_swing_ud": "off"},
                        "both": {"wind_swing_lr": "on", "wind_swing_ud": "on"},
                        "horizontal": {"wind_swing_lr": "on", "wind_swing_ud": "off"},
                        "vertical": {"wind_swing_lr": "off", "wind_swing_ud": "on"},
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102},
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_straight_wind": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                },
                "aux_heat": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
                "indoor_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT,
                },
                "real_time_power_value": {
                    "device_class": SensorDeviceClass.POWER,
                    "unit_of_measurement": UnitOfPower.WATT,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "real_time_power",
                },
            },
        },
    },
    "default_wall_air_conditioner": {
        "rationale": ["off", "on"],
        "queries": [
            {},
            {"query_type": "no_wind_sense"},
            {"query_type": "prevent_straight_wind"},
            {"query_type": "prevent_super_cool"},
            {"query_type": "wind_swing_lr_angle"},
            {"query_type": "wind_swing_ud_angle"},
            {"query_type": "group_data_four"}
        ],
        "centralized": ["buzzer"],
        "calculate": {
            "get": [
                {
                    "lvalue": "[real_time_power_value]",
                    "rvalue": "float([real_time_power]) / 10"
                },
            ],
            "set": []
        },
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "comfort_power_save": "off",
                            "cool_power_saving": 0,
                            "strong_wind": "off"
                        },
                        "eco": {"eco": "on", "cool_power_saving": 1},
                        "comfort": {"comfort_power_save": "on"},
                        "boost": {"strong_wind": "on"}
                    },
                    "swing_modes": {
                        "off": {"wind_swing_lr": "off", "wind_swing_ud": "off"},
                        "both": {"wind_swing_lr": "on", "wind_swing_ud": "on"},
                        "horizontal": {"wind_swing_lr": "on", "wind_swing_ud": "off"},
                        "vertical": {"wind_swing_lr": "off", "wind_swing_ud": "on"},
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SELECT: {
                "wind_swing_ud_angle": {
                    "options": {
                        "off": {"wind_swing_ud_angle": 0},
                        "top": {"wind_swing_ud_angle": 1},
                        "upper": {"wind_swing_ud_angle": 25},
                        "middle": {"wind_swing_ud_angle": 50},
                        "lower": {"wind_swing_ud_angle": 75},
                        "bottom": {"wind_swing_ud_angle": 100}
                    }
                },
                "wind_swing_lr_angle": {
                    "options": {
                        "off": {"wind_swing_lr_angle": 0},
                        "leftmost": {"wind_swing_lr_angle": 1},
                        "left": {"wind_swing_lr_angle": 25},
                        "middle": {"wind_swing_lr_angle": 50},
                        "right": {"wind_swing_lr_angle": 75},
                        "rightmost": {"wind_swing_lr_angle": 100}
                    }
                },
                "no_wind_sense": {
                    "options": {
                        "off": {"no_wind_sense": 0},
                        "up_down_no_wind": {"no_wind_sense": 1},
                        "up_no_wind": {"no_wind_sense": 2},
                        "down_no_wind": {"no_wind_sense": 3},
                    }
                }
            },
            Platform.SWITCH: {
                "fresh_air_remove_odor": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                },
                "buzzer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "default_value": "on",
                },
                "screen_display": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "display_on_off",
                    # Read state from screen_display_now when reported (string
                    # or numeric, device dependent). Write numeric 0/100 unless
                    # the device decodes screen_display as an on/off string, in
                    # which case the wire format is mirrored.
                    "state_attribute": "screen_display_now",
                    "rationale": [0, 100],
                },
                "prevent_straight_wind": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [1, 2]
                },
                "prevent_super_cool": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "aux_heat",
                },
                "follow_body_sense": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "command": {"follow_body_sense_enable": 1},
                    "rationale": ["off", "on"],
                }
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "cur_temperature"
                },
                "outdoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "indoor_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "real_time_power_value": {
                    "device_class": SensorDeviceClass.POWER,
                    "unit_of_measurement": UnitOfPower.WATT,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "real_time_power",
                }
            }
        }
    },
    ("22040055", "22040023", "22040053"): {
        "rationale": ["off", "on"],
        "queries": [
            {},
            {"query_type": "prevent_straight_wind"},
            {"query_type": "prevent_super_cool"},
            {"query_type": "wind_swing_lr_angle"},
            {"query_type": "wind_swing_ud_angle"}
        ],
        "centralized": ["buzzer"],
        "calculate":{
            "get": [],
            "set": []
        },
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "comfort_power_save": "off"
                        },
                        "eco": {"eco": "on"},
                        "comfort": {"comfort_power_save": "on"}
                    },
                    "swing_modes": {
                        "off": {"wind_swing_lr": "off", "wind_swing_ud": "off"},
                        "both": {"wind_swing_lr": "on", "wind_swing_ud": "on"},
                        "horizontal": {"wind_swing_lr": "on", "wind_swing_ud": "off"},
                        "vertical": {"wind_swing_lr": "off", "wind_swing_ud": "on"},
                    },
                    "fan_modes": {
                        "20": {"wind_speed": 20},
                        "40": {"wind_speed": 40},
                        "60": {"wind_speed": 60},
                        "80": {"wind_speed": 80},
                        "100": {"wind_speed": 100},
                        "102": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES
                }
            },
            Platform.SELECT: {
                "wind_swing_ud_angle": {
                    "options": {
                        "off": {"wind_swing_ud_angle": 0},
                        "top": {"wind_swing_ud_angle": 1},
                        "upper": {"wind_swing_ud_angle": 25},
                        "middle": {"wind_swing_ud_angle": 50},
                        "lower": {"wind_swing_ud_angle": 75},
                        "bottom": {"wind_swing_ud_angle": 100}
                    }
                },
                "wind_swing_lr_angle": {
                    "options": {
                        "off": {"wind_swing_lr_angle": 0},
                        "leftmost": {"wind_swing_lr_angle": 1},
                        "left": {"wind_swing_lr_angle": 25},
                        "middle": {"wind_swing_lr_angle": 50},
                        "right": {"wind_swing_lr_angle": 75},
                        "rightmost": {"wind_swing_lr_angle": 100}
                    }
                }
            },
            Platform.SWITCH: {
                "buzzer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "default_value": "on",
                },
                "screen_display": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "display_on_off",
                    # Read state from screen_display_now when reported (string
                    # or numeric, device dependent). Write numeric 0/100 unless
                    # the device decodes screen_display as an on/off string, in
                    # which case the wire format is mirrored.
                    "state_attribute": "screen_display_now",
                    "rationale": [0, 100],
                },
                "prevent_straight_wind": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [1, 2]
                },
                "prevent_super_cool": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "aux_heat",
                }
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "cur_temperature"
                },
                "outdoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "default_central_air_conditioner": {
        "rationale": ["off", "on"],
        "queries": [
            {},
            {"query_type": "indoor_temperature"},
            {"query_type": "indoor_humidity"},
            {"query_type": "prevent_super_cool"},
            {"query_type": "run_status"}
        ],
        "calculate": {
            "get": [
                {
                    "lvalue": "[total_elec_value]",
                    "rvalue": "float([total_elec]) / 1000"
                },
            ],
        },
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "cool_power_saving": 0,
                            "strong_wind": "off"
                        },
                        "eco": {"eco": "on", "cool_power_saving": 1},
                        "boost": {"strong_wind": "on"}
                    },
                    "fan_modes": {
                        "20": {"wind_speed": 20},
                        "40": {"wind_speed": 40},
                        "60": {"wind_speed": 60},
                        "80": {"wind_speed": 80},
                        "100": {"wind_speed": 100},
                        "102": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "fengguan_remove_odor": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["on", "off"],
                },
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_super_cool": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "aux_heat",
                },
                "follow_body_sense": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "command": {"follow_body_sense_enable": 1},
                    "rationale": ["off", "on"],
                }
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "cur_temperature"
                },
                "indoor_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "total_elec_value": {
                    "device_class": SensorDeviceClass.ENERGY,
                    "unit_of_measurement": "kWh",
                    "state_class": SensorStateClass.TOTAL_INCREASING
                }
            }
        }
    },
    ("22396505", "22396517", "22396521", "22396525", "22396533"): {
        "rationale": ["off", "on"],
        "queries": [
            {},
            {"query_type": "indoor_temperature"},
            {"query_type": "indoor_humidity"},
            {"query_type": "prevent_super_cool"},
            {"query_type": "run_status"}
        ],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {"strong_wind": "off"},
                        "boost": {"strong_wind": "on"}
                    },
                    "fan_modes": {
                        "20": {"wind_speed": 20},
                        "40": {"wind_speed": 40},
                        "60": {"wind_speed": 60},
                        "80": {"wind_speed": 80},
                        "100": {"wind_speed": 100},
                        "102": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_super_cool": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1]
                },
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "ac_dry"
                },
                "follow_body_sense": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "command": {"follow_body_sense_enable": 1},
                    "rationale": ["off", "on"],
                }
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "cur_temperature"
                },
                "indoor_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "cur_humidity"
                },
                "outdoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "23096245": {
        "rationale": ["off", "on"],
        "queries": [
            {},
            {"query_type": "indoor_temperature"}
        ],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "fan_modes": {
                        "20": {"wind_speed": 20},
                        "40": {"wind_speed": 40},
                        "60": {"wind_speed": 60},
                        "80": {"wind_speed": 80},
                        "100": {"wind_speed": 100},
                        "102": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_WHOLE
                }
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "aux_heat",
                }
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "cur_temperature"
                }
            }
        }
    },
    "default_central_fresh_air": {
        "rationale": ["off", "on"],
        "queries": [
            {},
            {"query_type": "fresh_air_mode"},
            {"query_type": "fresh_filter_time"},
            {"query_type": "indoor_temperature"},
            {"query_type": "new_wind_humidity"},
            {"query_type": "run_status"},
            {"query_type": "wind_strength"}
        ],
        "centralized": [],
        "entities": {
            Platform.FAN: {
                "fan": {
                    "translation_key": "fresh_air_fan",
                    "power": "new_wind_machine",
                    "speeds": list({"fresh_air_fan_speed": value + 1} for value in range(0, 100)),
                    "preset_modes": {
                        "normal": {
                            "fresh_air_mode": 1,
                        },
                        "smooth_in": {
                            "fresh_air_mode": 2,
                            "exhaust_strength": 0,
                            "wind_strength": 0
                        },
                        "rough_in": {
                            "fresh_air_mode": 2,
                            "exhaust_strength": 0,
                            "wind_strength": 1
                        },
                        "smooth_out": {
                            "fresh_air_mode": 3,
                            "exhaust_strength": 0,
                            "wind_strength": 0
                        },
                        "rough_out": {
                            "fresh_air_mode": 3,
                            "exhaust_strength": 1,
                            "wind_strength": 0
                        },
                        "auto": {
                            "fresh_air_mode": 4
                        },
                        "innercycle": {
                            "fresh_air_mode": 5,
                        },
                        "innercycle-auto": {
                            "fresh_air_mode": 6,
                        },
                    }
                }
            },
            Platform.SWITCH: {
                "fresh_air_remove_odor": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                }
            },
            Platform.SENSOR: {
                "fresh_filter_time": {
                    "native_unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "native_unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
                "new_wind_outdoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "native_unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
                "new_wind_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "native_unit_of_measurement": PERCENTAGE,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "21293193": {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type": "query_all"}],
        "centralized": [],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "smart_mode"},
                    },
                    "preset_modes": {
                        "auto": {"water_model_temperature_auto": "on", "temperature_control_switch": 0},
                        "manual": {"water_model_temperature_auto": "off", "temperature_control_switch": 0},
                        "link": {"water_model_temperature_auto": "on", "temperature_control_switch": 1}
                    },
                    "target_temperature": "effluent_temperature",
                    "pre_mode": "mode",
                    "min_temp": 25,
                    "max_temp": 60,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.NUMBER: {
                "temperature": {
                    "min": 16,
                    "max": 30,
                    "step": 0.5,
                    "translation_key": "heating_target_temperature",
                },
            },
            Platform.SWITCH: {
                "out_mode": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                    "translation_key": "water_model_go_out",
                },
                "mute_voice": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                    "translation_key": "mute",
                },
                "eco": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "temperature_control_switch": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                    "translation_key": "room_temp_ctrl",
                },
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                }
            }
        }
    },
    "22259015": {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type": "run_status"}, {"query_type": "module_30"}, {"query_type": "module_31"},
                    {"query_type": "module_32"}],
        "centralized": [],
        "calculate": {
            "get": [
                {
                    "lvalue": "[indoor_humidity]",
                    "rvalue": "[humidity_value]"
                },
                {
                    "lvalue": "[indoor_temperature]",
                    "rvalue": "[t1_temp]"
                },
                {
                    "lvalue": "[co2_value]",
                    "rvalue": "[co2_concentration]"
                },
                {
                    "lvalue": "[pm25_value]",
                    "rvalue": "[dust_co2]"
                }
            ],
            "set": []
        },
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "comfort_power_save": "off",
                            "cool_power_saving": 0,
                            "strong_wind": "off"
                        },
                        "eco": {"eco": "on", "cool_power_saving": 1},
                        "comfort": {"comfort_power_save": "on"},
                        "boost": {"strong_wind": "on"}
                    },
                    "swing_modes": {
                        "off": {"wind_swing_lr": "off", "wind_swing_ud": "off"},
                        "both": {"wind_swing_lr": "on", "wind_swing_ud": "on"},
                        "horizontal": {"wind_swing_lr": "on", "wind_swing_ud": "off"},
                        "vertical": {"wind_swing_lr": "off", "wind_swing_ud": "on"},
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_straight_wind": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1]
                },
                "aux_heat": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "elec_dust_remove": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "auto_comfort_fresh_air": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1]
                },
                "auto_fresh_off_co2": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1]
                },
                "comfort_fresh_air": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1]
                },
                "manul_humi":{
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "remove_arofene":{
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1]
                },
                "disinfect":{
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "remove_peculiar_smell":{
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                    "condition": {
                        "not": ["remove_peculiar_smell", "air_exhaust"]
                    }
                },
                "air_exhaust": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                    "condition": {
                        "not": ["remove_peculiar_smell", "air_exhaust"]
                    }
                },
                "down_wind_left_switch": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [1, 0],
                    "condition": {
                        "not": ["down_wind_left_switch", "down_wind_right_switch"]
                    }
                },
                "down_wind_right_switch": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [1, 0],
                    "condition": {
                        "not": ["down_wind_left_switch", "down_wind_right_switch"]
                    }
                }
            },
            Platform.NUMBER: {
                "manul_humi_value": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "min": 40,
                    "max": 70,
                    "step": 1,
                    "unit_of_measurement": "%",
                    "mode": "slider"
                },
                "auto_purifier_on_pm": {
                    "device_class": SensorDeviceClass.PM25,
                    "min": 75,
                    "max": 180,
                    "step": 1,
                    "unit_of_measurement": "µg/m³",
                    "mode": "slider",
                    "icon": "mdi:air-filter"
                }
            },
            Platform.SELECT: {
                "fresh_air_fan_speed": {
                    "device_class": "enum",
                    "query": "fresh_air_fan_speed",
                    "value_mapping": {
                        40: "低速",
                        60: "中速",
                        80: "高速",
                        100: "全速"
                    },
                    "options": {
                        "低速": {"fresh_air_fan_speed": 40},
                        "中速": {"fresh_air_fan_speed": 60},
                        "高速": {"fresh_air_fan_speed": 80},
                        "全速": {"fresh_air_fan_speed": 100}
                    }
                },
                "fresh_air_setting_mode": {
                    "device_class": "enum",
                    "query": "fresh_air_setting_mode",
                    "value_mapping": {
                        0: "内外循环",
                        1: "外循环"
                    },
                    "options": {
                        "内外循环": {"fresh_air_setting_mode": 0},
                        "外循环": {"fresh_air_setting_mode": 1}
                    },
                    "condition": {
                        "eq": ["comfort_fresh_air", 1]
                    }
                }
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "indoor_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "co2_value": {
                    "device_class": SensorDeviceClass.CO2,
                    "unit_of_measurement": CONCENTRATION_PARTS_PER_MILLION,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
                "pm25_value": {
                    "device_class": SensorDeviceClass.PM25,
                    "unit_of_measurement": CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
            }
        }
    },
    ("22019031", "22019035", "22019045"): {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type":"fresh_air"}, {"query_type":"indoor_humidity"}, {"query_type":"indoor_temperature"}, {"query_type":"outdoor_temperature"}],
        "centralized": [],
        "entities": {
            Platform.FAN: {
                "fan": {
                    "power": "fresh_air",
                    "speeds": [
                        {"fresh_air": "on", "fresh_air_fan_speed": 40},
                        {"fresh_air": "on", "fresh_air_fan_speed": 60},
                        {"fresh_air": "on", "fresh_air_fan_speed": 80},
                        {"fresh_air": "on", "fresh_air_fan_speed": 100}
                    ],
                }
            },
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "comfort_power_save": "off",
                            "cool_power_saving": 0,
                            # "comfort_sleep": "off",
                            "strong_wind": "off"
                        },
                        "eco": {"eco": "on", "cool_power_saving": 1},
                        "comfort": {"comfort_power_save": "on"},
                        # "sleep": {"comfort_sleep": "on"},
                        "boost": {"strong_wind": "on"}
                    },
                    "swing_modes": {
                        "off": {"wind_swing_lr": "off", "wind_swing_ud": "off"},
                        "both": {"wind_swing_lr": "on", "wind_swing_ud": "on"},
                        "horizontal": {"wind_swing_lr": "on", "wind_swing_ud": "off"},
                        "vertical": {"wind_swing_lr": "off", "wind_swing_ud": "on"},
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "fresh_air_remove_odor": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                },
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_straight_wind": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1]
                },
                "aux_heat": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "outdoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "fresh_air_temp": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "indoor_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "17497071": {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type": "water_model_run_status"}],
        "centralized": [],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "water_model_power",
                    "hvac_modes": {
                        "off": {"water_model_power": "off"},
                        "heat": {"water_model_power": "on"},
                    },
                    "preset_modes": {
                        "auto": {"water_model_temperature_auto": "on", "water_temp_linkage_switch": 0},
                        "link": {"water_model_temperature_auto": "off", "water_temp_linkage_switch": 1},
                        "manual": {"water_model_temperature_auto": "off", "water_temp_linkage_switch": 0}
                    },
                    "target_temperature": "water_model_temperature_set",
                    "current_temperature": ["temperature", "small_temperature"],
                    "pre_mode": "mode",
                    "aux_heat": "water_model_ptc",
                    "min_temp": 25,
                    "max_temp": 60,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "water_model_power_save": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "water_model_go_out": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "water_model_ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "aux_heat",
                },
            },
            Platform.SENSOR: {
                "tw1_in_water_temp": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "tw1_out_water_temp": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "10693145": {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type": "water_model_run_status"}],
        "centralized": [],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "water_model_power",
                    "hvac_modes": {
                        "off": {"water_model_power": "off"},
                        "heat": {"water_model_power": "on"},
                    },
                    "preset_modes": {
                        "auto": {"water_model_temperature_auto": "on", "water_temp_linkage_switch": 0},
                        "link": {"water_model_temperature_auto": "off", "water_temp_linkage_switch": 1},
                        "manual": {"water_model_temperature_auto": "off", "water_temp_linkage_switch": 0}
                    },
                    "target_temperature": "water_model_temperature_set",
                    "current_temperature": ["tw_out_water_temp", "small_temperature"],
                    "pre_mode": "mode",
                    "aux_heat": "water_model_ptc",
                    "min_temp": 25,
                    "max_temp": 60,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "water_model_power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "water_model_power_save": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "water_model_go_out": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
            },
            Platform.SENSOR: {
                "tw1_in_water_temp": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "tw_out_water_temp": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
            }
        }
    },
    "106J6363": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "centralized": [],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "water_model_power",
                    "hvac_modes": {
                        "off": {"water_model_power": "off"},
                        "heat": {"water_model_power": "on", "water_model_temperature_auto": "off"},
                        "auto": {"water_model_power": "on", "water_model_temperature_auto": "on"},
                    },
                    "preset_modes": {
                        "none": {"water_model_go_out": "off"},
                        "go out": {"water_model_go_out": "on"},
                    },
                    "target_temperature": "water_model_temperature_set",
                    "min_temp": 25,
                    "max_temp": 60,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_WHOLE,
                }
            },
        }
    },
    # T_0000_AC_26093137: wall AC with fresh-air module (fresh_air 0-3)
    "26093137": {
        "rationale": ["off", "on"],
        "queries": [
            {},
            {"query_type": "fresh_air"},
            {"query_type": "degerming"},
        ],
        "centralized": ["fresh_air", "fresh_air_mode", "fresh_air_fan_speed", "fresh_air_temp"],
        "entities": {
            Platform.FAN: {
                "fan": {
                    "translation_key": "fresh_air_fan",
                    "power": "fresh_air",
                    "rationale": [0, 3],
                    "speeds": list(
                        {"fresh_air": 3, "fresh_air_fan_speed": value + 1}
                        for value in range(0, 100)
                    ),
                    # This Lua has no wind_strength; modes are distinguished by fresh_air_mode only.
                    "preset_modes": {
                        "heat_exchange": {"fresh_air_mode": 1},
                        "rough_in": {"fresh_air_mode": 2},
                        "smooth_in": {"fresh_air_mode": 3},
                        "rough_out": {"fresh_air_mode": 4},
                        "smooth_out": {"fresh_air_mode": 5},
                    },
                }
            },
            Platform.SWITCH: {
                "degerming": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["off", "on"],
                    "translation_key": "disinfect",
                },
            },
        },
    },
    "26093139": {
        "rationale": [0, 3],
        "queries": [{}, {"query_type": "run_status"}],
        "centralized": ["fresh_air", "fresh_air_mode", "fresh_air_fan_speed", "fresh_air_temp"],
        "entities": {
            Platform.FAN: {
                "fan": {
                    "power": "fresh_air",
                    "speeds": list({"fresh_air": 3, "fresh_air_fan_speed": value + 1} for value in range(0, 100)),
                    "preset_modes": {
                        "heat_exchange": {
                            "fresh_air_mode": 1,
                            "wind_strength": 0
                        },
                        "smooth_in": {
                            "fresh_air_mode": 2,
                            "wind_strength": 0
                        },
                        "rough_in": {
                            "fresh_air_mode": 2,
                            "wind_strength": 1
                        },
                        "smooth_out": {
                            "fresh_air_mode": 3,
                            "wind_strength": 0
                        },
                        "rough_out": {
                            "fresh_air_mode": 3,
                            "wind_strength": 1
                        },
                        "auto": {
                            "fresh_air_mode": 4,
                            "wind_strength": 0
                        },
                        "innercycle": {
                            "fresh_air_mode": 5,
                            "wind_strength": 0
                        },
                    }
                }
            },
        }
    },
    "22012227": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "centralized": ["power", "temperature", "small_temperature", "mode", "eco", "comfort_power_save",
                        "strong_wind", "wind_swing_lr", "wind_swing_ud", "wind_speed",
                        "ptc", "dry"],

        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "comfort_power_save": "off",
                            # "comfort_sleep": "off",
                            "strong_wind": "off"
                        },
                        "eco": {"eco": "on"},
                        "comfort": {"comfort_power_save": "on"},
                        # "sleep": {"comfort_sleep": "on"},
                        "boost": {"strong_wind": "on"}
                    },
                    "swing_modes": {
                        "off": {"wind_swing_lr": "off", "wind_swing_ud": "off"},
                        "both": {"wind_swing_lr": "on", "wind_swing_ud": "on"},
                        "horizontal": {"wind_swing_lr": "on", "wind_swing_ud": "off"},
                        "vertical": {"wind_swing_lr": "off", "wind_swing_ud": "on"},
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_straight_wind": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [1, 2]
                },
                "aux_heat": {
                    "device_class": SwitchDeviceClass.SWITCH,
                }
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "outdoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
            }
        }
    },
    ("22013167", "22013285"): {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type": "run_status"}],
        "centralized": ["power", "temperature", "small_temperature", "mode", "eco", "comfort_power_save",
                        "strong_wind", "wind_speed",
                        "ptc", "ptc_default_rule", "cool_power_saving", "dry", "screen_display", "natural_wind",
                        "inner_purifier", "purifier", "self_clean", "light_sensitive", "buzzer_all", "buzzer_off_status", "prevent_super_cool", "prevent_straight_wind"],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "comfort_power_save": "off",
                            "strong_wind": "off",
                            "natural_wind": "off"
                        },
                        "eco": {"eco": "on"},
                        "comfort": {"comfort_power_save": "on"},
                        "boost": {"strong_wind": "on"},
                        "nature": {"natural_wind": "on"}
                    },
                    "swing_modes": {
                        "off": {"wind_swing_ud": "off", "wind_swing_lr": "off", "wind_swing_lr_under": "off", "wind_swing_param": 1, "buzzer": "on"},
                        "both": {"wind_swing_ud": "on", "wind_swing_lr": "on", "wind_swing_lr_under": "on", "wind_swing_param": 1, "buzzer": "on"},
                        "horizontal": {"wind_swing_ud": "off", "wind_swing_lr": "on", "wind_swing_lr_under": "on", "wind_swing_param": 1, "buzzer": "on"},
                        "vertical": {"wind_swing_ud": "on", "wind_swing_lr": "off", "wind_swing_lr_under": "off", "wind_swing_param": 1, "buzzer": "on"},
                    },
                    "swing_state_modes": {
                        "off": {"wind_swing_ud": "off", "wind_swing_lr": "off"},
                        "both": {"wind_swing_ud": "on", "wind_swing_lr": "on"},
                        "horizontal": {"wind_swing_ud": "off", "wind_swing_lr": "on"},
                        "vertical": {"wind_swing_ud": "on", "wind_swing_lr": "off"},
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": "temperature",
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 16,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "cool_power_saving": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "buzzer_all": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "buzzer_off_status": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_super_cool": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_straight_wind": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
            },
            Platform.SELECT: {
                "ptc_default_rule": {
                    "options": {
                        "auto_mode_one": {"ptc_default_rule": 0},
                        "auto_mode_two": {"ptc_default_rule": 1},
                    }
                },
                "light_sensitive": {
                    "options": {
                        "off": {"light_sensitive": "0"},
                        "low": {"light_sensitive": "1"},
                        "medium": {"light_sensitive": "2"},
                        "high": {"light_sensitive": "3"},
                    }
                },
                "wind_swing_ud_angle": {
                    "command": {"buzzer": "on"},
                    "options": {
                        "off": {"wind_swing_ud": "off", "wind_swing_param": 1},
                        "on": {"wind_swing_ud": "on", "wind_swing_param": 1},
                        "top": {"wind_swing_ud_angle": 1},
                        "upper": {"wind_swing_ud_angle": 25},
                        "middle": {"wind_swing_ud_angle": 50},
                        "lower": {"wind_swing_ud_angle": 75},
                        "bottom": {"wind_swing_ud_angle": 100}
                    },
                    "state_options": {
                        "off": {"wind_swing_ud_angle": 0},
                        "on": {"wind_swing_ud": "on"},
                        "top": {"wind_swing_ud_angle": 1},
                        "upper": {"wind_swing_ud_angle": 25},
                        "middle": {"wind_swing_ud_angle": 50},
                        "lower": {"wind_swing_ud_angle": 75},
                        "bottom": {"wind_swing_ud_angle": 100}
                    }
                },
                "wind_swing_lr_angle": {
                    "command": {"buzzer": "on"},
                    "options": {
                        "off": {"wind_swing_lr": "off", "wind_swing_lr_under": "off", "wind_swing_param": 1},
                        "on": {"wind_swing_lr": "on", "wind_swing_lr_under": "on", "wind_swing_param": 1},
                        "leftmost": {"wind_swing_lr_angle": 1},
                        "left": {"wind_swing_lr_angle": 25},
                        "middle": {"wind_swing_lr_angle": 50},
                        "right": {"wind_swing_lr_angle": 75},
                        "rightmost": {"wind_swing_lr_angle": 100}
                    },
                    "state_options": {
                        "off": {"wind_swing_lr_angle": 0},
                        "on": {"wind_swing_lr": "on"},
                        "leftmost": {"wind_swing_lr_angle": 1},
                        "left": {"wind_swing_lr_angle": 25},
                        "middle": {"wind_swing_lr_angle": 50},
                        "right": {"wind_swing_lr_angle": 75},
                        "rightmost": {"wind_swing_lr_angle": 100},
                    }
                },
            },
            Platform.SENSOR: {
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
            },
        }
    },
    ("22251749"): {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type": "run_status"}],
        "centralized": [],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "comfort_power_save": "off",
                            "strong_wind": "off",
                            "natural_wind": "off"
                        },
                        "eco": {"eco": "on"},
                        "comfort": {"comfort_power_save": "on"},
                        "boost": {"strong_wind": "on"},
                        "nature": {"natural_wind": "on"}
                    },
                    "swing_modes": {
                        "off": {"wind_swing_ud": "off", "wind_swing_lr": "off", "wind_swing_lr_under": "off", "wind_swing_param": 1, "buzzer": "on"},
                        "both": {"wind_swing_ud": "on", "wind_swing_lr": "on", "wind_swing_lr_under": "on", "wind_swing_param": 1, "buzzer": "on"},
                        "horizontal": {"wind_swing_ud": "off", "wind_swing_lr": "on", "wind_swing_lr_under": "on", "wind_swing_param": 1, "buzzer": "on"},
                        "vertical": {"wind_swing_ud": "on", "wind_swing_lr": "off", "wind_swing_lr_under": "off", "wind_swing_param": 1, "buzzer": "on"},
                    },
                    "swing_state_modes": {
                        "off": {"wind_swing_ud": "off", "wind_swing_lr": "off"},
                        "both": {"wind_swing_ud": "on", "wind_swing_lr": "on"},
                        "horizontal": {"wind_swing_ud": "off", "wind_swing_lr": "on"},
                        "vertical": {"wind_swing_ud": "on", "wind_swing_lr": "off"},
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": "temperature",
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 16,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "cool_power_saving": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "buzzer_all": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "buzzer_off_status": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_super_cool": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_straight_wind": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
            },
            Platform.SELECT: {
                "ptc_default_rule": {
                    "options": {
                        "auto_mode_one": {"ptc_default_rule": 0},
                        "auto_mode_two": {"ptc_default_rule": 1},
                    }
                },
                "wind_swing_ud_angle": {
                    "command": {"buzzer": "on"},
                    "options": {
                        "off": {"wind_swing_ud": "off", "wind_swing_param": 1},
                        "on": {"wind_swing_ud": "on", "wind_swing_param": 1},
                        "top": {"wind_swing_ud_angle": 1},
                        "upper": {"wind_swing_ud_angle": 25},
                        "middle": {"wind_swing_ud_angle": 50},
                        "lower": {"wind_swing_ud_angle": 75},
                        "bottom": {"wind_swing_ud_angle": 100}
                    },
                    "state_options": {
                        "off": {"wind_swing_ud_angle": 0},
                        "on": {"wind_swing_ud": "on"},
                        "top": {"wind_swing_ud_angle": 1},
                        "upper": {"wind_swing_ud_angle": 25},
                        "middle": {"wind_swing_ud_angle": 50},
                        "lower": {"wind_swing_ud_angle": 75},
                        "bottom": {"wind_swing_ud_angle": 100},
                    }
                },
                "wind_swing_lr_angle": {
                    "command": {"buzzer": "on"},
                    "options": {
                        "off": {"wind_swing_lr": "off", "wind_swing_lr_under": "off", "wind_swing_param": 1},
                        "on": {"wind_swing_lr": "on", "wind_swing_lr_under": "on", "wind_swing_param": 1},
                        "leftmost": {"wind_swing_lr_angle": 1},
                        "left": {"wind_swing_lr_angle": 25},
                        "middle": {"wind_swing_lr_angle": 50},
                        "right": {"wind_swing_lr_angle": 75},
                        "rightmost": {"wind_swing_lr_angle": 100}
                    },
                    "state_options": {
                        "off": {"wind_swing_lr_angle": 0},
                        "on": {"wind_swing_lr": "on"},
                        "leftmost": {"wind_swing_lr_angle": 1},
                        "left": {"wind_swing_lr_angle": 25},
                        "middle": {"wind_swing_lr_angle": 50},
                        "right": {"wind_swing_lr_angle": 75},
                        "rightmost": {"wind_swing_lr_angle": 100},
                    }
                },
            },
            Platform.SENSOR: {
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
            },
        }
    },
    # Colmo Turing Central AC indoor units, different cooling capacity models share the same config.
    ("22396961", "22396963", "22396965", "22396969", "22396973","22397057","22397059","22397061","22397063","22397065","22397067"): {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type": "run_status"}, {"query_type": "out_run_status"}],
        "calculate": {
            "get": [
                {
                    "lvalue": "[total_elec_value]",
                    "rvalue": "float([total_elec]) / 1000"
                },
            ],
        },
        "cloud_queries": {"filter_score": {"interval": 3600}},
        "centralized": [],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "translation_key": "colmo_turing_central_ac_climate",
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "fan_only": {"power": "on", "mode": "fan"},
                        "dry": {"power": "on", "mode": "dryauto"},
                        "auto": {"power": "on", "mode": "dryconstant"},
                        # Note:
                        # For Colmo Turing AC, dry and auto mode is not displayed in the app/controller explicitly.
                        # Instead it defined 2 custom modes: dryauto (自动抽湿) and dryconstant (温湿灵控/恒温恒湿).
                        # So I mapped the custom modes to the similar pre-defineds:
                        #   - auto -> dryconstant (温湿灵控/恒温恒湿): able to set target T and H, and auto adjust them to maintain a comfortable environment.
                        #   - dry -> dryauto (自动抽湿): dehumidification mode, under which temperature is not adjustable.
                        # Translations are also modified (for only colmo_turing_central_ac_climate) accordingly.
                    },
                    "preset_modes": {
                        "none": {
                            "energy_save": "off",
                        },
                        "sleep": {"energy_save": "on"}
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "target_humidity": "dehumidity",
                    "current_humidity": "indoor_humidity",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 16,
                    "max_temp": 30,
                    "min_humidity": 45,
                    "max_humidity": 65,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SENSOR: {
                "outdoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "indoor_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "filter_score": {
                    "state_class": SensorStateClass.MEASUREMENT,
                    "icon": "mdi:air-filter",
                },
                "wind_speed_real": {
                    "device_class": SensorDeviceClass.WIND_SPEED,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "total_elec_value": {
                    "device_class": SensorDeviceClass.ENERGY,
                    "unit_of_measurement": "kWh",
                    "state_class": SensorStateClass.TOTAL_INCREASING
                }
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "self_clean": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "command": _colmo_self_clean
                },
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "command": _colmo_dry,
                    "include_current": ["buzzer_control"],
                },
                "follow_body_sense": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "command": {"follow_body_sense_enable": 1},
                    "rationale": ["off", "on"],
                },
            },
        }
    },
    # Kitchen central AC (CAC36QN1E1, subtype '1', sn8 22397091).
    # Shares the Colmo Turing thermostat with the other indoor units, and additionally exposes the
    # kitchen-only cooking helpers: prepare_food (备菜), quick_fry (爆炒), quick_prepare_food_angle (备菜角度).
    # The switches/sensors of default_central_air_conditioner are kept so the already-registered
    # entities of this unit stay available after switching to this mapping.
    "22397091": {
        "rationale": ["off", "on"],
        "queries": [
            {},
            {"query_type": "indoor_temperature"},
            {"query_type": "indoor_humidity"},
            {"query_type": "run_status"}
        ],
        "calculate": {
            "get": [
                {
                    "lvalue": "[total_elec_value]",
                    "rvalue": "float([total_elec]) / 1000"
                },
            ],
        },
        "centralized": [],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "translation_key": "colmo_turing_central_ac_climate",
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "fan_only": {"power": "on", "mode": "fan"},
                        "dry": {"power": "on", "mode": "dryauto"},
                        "auto": {"power": "on", "mode": "dryconstant"},
                        # Same custom modes as the other Colmo Turing indoor units.
                    },
                    "preset_modes": {
                        "none": {
                            "energy_save": "off",
                        },
                        "sleep": {"energy_save": "on"}
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "target_humidity": "dehumidity",
                    "current_humidity": "indoor_humidity",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 16,
                    "max_temp": 30,
                    "min_humidity": 45,
                    "max_humidity": 65,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "fengguan_remove_odor": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["on", "off"],
                },
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "prevent_super_cool": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "aux_heat",
                },
                "follow_body_sense": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "command": {"follow_body_sense_enable": 1},
                    "rationale": ["off", "on"],
                },
                "prepare_food": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                },
                "quick_fry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [0, 1],
                },
            },
            Platform.NUMBER: {
                "quick_prepare_food_angle": {
                    "min": 0,
                    "max": 100,
                    "step": 1,
                    "unit_of_measurement": "%",
                },
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "cur_temperature"
                },
                "indoor_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "total_elec_value": {
                    "device_class": SensorDeviceClass.ENERGY,
                    "unit_of_measurement": "kWh",
                    "state_class": SensorStateClass.TOTAL_INCREASING
                },
                "wind_speed_real": {
                    "device_class": SensorDeviceClass.WIND_SPEED,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "23096653": {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type":"run_status"}, {"query_type":"indoor_humidity"}, {"query_type":"indoor_temperature"}],
        "calculate": {
            "get": [
                {
                    "lvalue": "[total_elec_value]",
                    "rvalue": "float([total_elec]) / 1000"
                },
            ],
        },
        "centralized": [],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "cool_power_saving": 0,
                            "strong_wind": "off"
                        },
                        "eco": {"eco": "on", "cool_power_saving": 1},
                        "boost": {"strong_wind": "on"}
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "fengguan_remove_odor": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["on", "off"],
                    "translation_key": "disinfect",
                },
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "aux_heat",
                },
                "follow_body_sense": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "command": {"follow_body_sense_enable": 1},
                    "rationale": ["off", "on"],
                }
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "translation_key": "cur_temperature"
                },
                "total_elec_value": {
                    "device_class": SensorDeviceClass.ENERGY,
                    "unit_of_measurement": "kWh",
                    "state_class": SensorStateClass.TOTAL_INCREASING
                }
            }
        }
    },
    "23096633": {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type":"run_status"}, {"query_type":"indoor_humidity"}, {"query_type":"indoor_temperature"}],
        "calculate": {
            "get": [
                {
                    "lvalue": "[total_elec_value]",
                    "rvalue": "float([total_elec]) / 1000"
                },
            ],
        },
        "centralized": [],
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "cool_power_saving": 0,
                            "strong_wind": "off"
                        },
                        "eco": {"eco": "on", "cool_power_saving": 1},
                        "boost": {"strong_wind": "on"}
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "aux_heat",
                },
                "follow_body_sense": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "command": {"follow_body_sense_enable": 1},
                    "rationale": ["off", "on"],
                }
            },
            Platform.SELECT: {
                "new_wind_model_intake_enable": {
                    "options": {
                        "off": {"new_wind_model_intake_switch": "off"},
                        "low": {"new_wind_model_intake_switch": "on", "new_wind_model_intake_wind": "40"},
                        "medium": {"new_wind_model_intake_switch": "on", "new_wind_model_intake_wind": "60"},
                        "high": {"new_wind_model_intake_switch": "on", "new_wind_model_intake_wind": "80"},
                        "full": {"new_wind_model_intake_switch": "on", "new_wind_model_intake_wind": "100"}
                    }
                },
                "new_wind_model_exhaust_enable": {
                    "options": {
                        "off": {"new_wind_model_exhaust_switch": "off"},
                        "silent": {"new_wind_model_exhaust_switch": "on", "new_wind_model_exhaust_wind": "20"},
                        "high": {"new_wind_model_exhaust_switch": "on", "new_wind_model_exhaust_wind": "80"},
                        "full": {"new_wind_model_exhaust_switch": "on", "new_wind_model_exhaust_wind": "100"}
                    }
                }
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "indoor_humidity": {
                    "device_class": SensorDeviceClass.HUMIDITY,
                    "unit_of_measurement": "%",
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "total_elec_value": {
                    "device_class": SensorDeviceClass.ENERGY,
                    "unit_of_measurement": "kWh",
                    "state_class": SensorStateClass.TOTAL_INCREASING
                }
            }
        }
    },
    "26096947": {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type":"run_status"}],
        "centralized": [],
        "entities": {
            Platform.SELECT: {
                "fresh_air_mode_select": {
                    "translation_key": "fresh_air_mode_select",
                    "device_class": "enum",
                    "options": {
                        "normal": {"fresh_air_mode": 1},
                        "smart": {"fresh_air_mode": 4},
                        "manual_recirculation": {"fresh_air_mode": 5},
                        "auto_recirculation": {"fresh_air_mode": 6},
                        "supply_air_gentle": {"fresh_air_mode": 2, "wind_strength": 0},
                        "supply_air_fast": {"fresh_air_mode": 2, "wind_strength": 1},
                        "exhaust_air_gentle": {"fresh_air_mode": 3, "wind_strength": 0},
                        "exhaust_air_fast": {"fresh_air_mode": 3, "wind_strength": 1}
                    }
                }
            },
            Platform.SWITCH: {
                "new_wind_machine": {
                    "translation_key": "new_wind_machine",
                    "device_class": SwitchDeviceClass.SWITCH
                },
                "anion_status": {
                    "translation_key": "anion_status",
                    "device_class": SwitchDeviceClass.SWITCH,
				    "rationale": [0, 1]
                }
            },
            Platform.NUMBER: {
			    "fresh_air_fan_speed": {
                    "translation_key": "fresh_air_fan_speed",
				    "unit_of_measurement": "%",
				    "min": 1,
				    "max": 100,
				    "step": 1
			    }
            },
		    Platform.SENSOR: {
                "fresh_filter_time": {
                    "translation_key": "fresh_filter_time",
                    "device_class": "percentage",
                    "unit_of_measurement": "%"
                },
                "new_wind_humidity": {
                    "device_class": "humidity",
                    "unit_of_measurement": "%"
                },
                "new_wind_outdoor_temperature": {
                    "translation_key": "new_wind_outdoor_temperature",
                    "device_class": "temperature",
                    "unit_of_measurement": "°C"
                }
            }
        }
    },
    ("22012369", "22040023", "22270043"): {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type": "prevent_straight_wind"}, {"query_type": "prevent_super_cool"},
                    {"query_type": "wind_swing_ud_angle"}, {"query_type": "wind_swing_lr_angle"}],
        "centralized": ["buzzer"],
        "calculate":{
            "get": [],
            "set": []
        },
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {
                            "eco": "off",
                            "comfort_power_save": "off"
                        },
                        "eco": {"eco": "on"},
                        "comfort": {"comfort_power_save": "on"}
                    },
                    "swing_modes": {
                        "off": {"wind_swing_lr": "off", "wind_swing_ud": "off"},
                        "both": {"wind_swing_lr": "on", "wind_swing_ud": "on"},
                        "horizontal": {"wind_swing_lr": "on", "wind_swing_ud": "off"},
                        "vertical": {"wind_swing_lr": "off", "wind_swing_ud": "on"},
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SELECT: {
                "wind_swing_ud_angle": {
                    "options": {
                        "关闭": {"wind_swing_ud_angle": 0},
                        "最上": {"wind_swing_ud_angle": 1},
                        "偏上": {"wind_swing_ud_angle": 25},
                        "中间": {"wind_swing_ud_angle": 50},
                        "偏下": {"wind_swing_ud_angle": 75},
                        "最下": {"wind_swing_ud_angle": 100}
                    }
                },
                "wind_swing_lr_angle": {
                    "options": {
                        "关闭": {"wind_swing_lr_angle": 0},
                        "最左": {"wind_swing_lr_angle": 1},
                        "偏左": {"wind_swing_lr_angle": 25},
                        "中间": {"wind_swing_lr_angle": 50},
                        "偏右": {"wind_swing_lr_angle": 75},
                        "最右": {"wind_swing_lr_angle": 100}
                    }
                }
            },
            Platform.SWITCH: {
                "buzzer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "default_value": "on",
                    "translation_key": "voice"
                },
                "screen_display": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "screen_close",
                    # Read state from screen_display_now when reported (string
                    # or numeric, device dependent). Write numeric 0/100 unless
                    # the device decodes screen_display as an on/off string, in
                    # which case the wire format is mirrored.
                    "state_attribute": "screen_display_now",
                    "rationale": [0, 100],
                },
                "prevent_straight_wind": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": [1, 2]
                },
                "prevent_super_cool": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "aux_heat",
                }
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "outdoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "22251077": {
        "rationale": ["off", "on"],
        "queries": [{}, {"query_type": "no_wind_sense"}, {"query_type": "prevent_super_cool"},
                    {"query_type": "wind_swing_ud_angle"}, {"query_type": "wind_swing_lr_angle"}],
        "centralized": ["buzzer"],
        "calculate":{
            "get": [],
            "set": []
        },
        "entities": {
            Platform.CLIMATE: {
                "thermostat": {
                    "power": "power",
                    "hvac_modes": {
                        "off": {"power": "off"},
                        "heat": {"power": "on", "mode": "heat"},
                        "cool": {"power": "on", "mode": "cool"},
                        "auto": {"power": "on", "mode": "auto"},
                        "dry": {"power": "on", "mode": "dry"},
                        "fan_only": {"power": "on", "mode": "fan"}
                    },
                    "preset_modes": {
                        "none": {"eco": "off"},
                        "eco": {"eco": "on"}
                    },
                    "swing_modes": {
                        "off": {"wind_swing_lr": "off", "wind_swing_lr_under": "off", "wind_swing_ud": "off"},
                        "both": {"wind_swing_lr": "on", "wind_swing_lr_under": "on", "wind_swing_ud": "on"},
                        "horizontal_upper_only": {"wind_swing_lr": "on", "wind_swing_lr_under": "off", "wind_swing_ud": "off"},
                        "horizontal_under_only": {"wind_swing_lr": "off", "wind_swing_lr_under": "on", "wind_swing_ud": "off"},
                        "horizontal_upper_under": {"wind_swing_lr": "on", "wind_swing_lr_under": "on", "wind_swing_ud": "off"},
                        "horizontal_upper_vertical": {"wind_swing_lr": "on", "wind_swing_lr_under": "off", "wind_swing_ud": "on"},
                        "horizontal_under_vertical": {"wind_swing_lr": "off", "wind_swing_lr_under": "on", "wind_swing_ud": "on"},
                        "vertical_only": {"wind_swing_lr": "off", "wind_swing_lr_under": "off", "wind_swing_ud": "on"},
                    },
                    "fan_modes": {
                        "silent": {"wind_speed": 20},
                        "low": {"wind_speed": 40},
                        "medium": {"wind_speed": 60},
                        "high": {"wind_speed": 80},
                        "full": {"wind_speed": 100},
                        "auto": {"wind_speed": 102}
                    },
                    "target_temperature": ["temperature", "small_temperature"],
                    "current_temperature": "indoor_temperature",
                    "pre_mode": "mode",
                    "aux_heat": "ptc",
                    "min_temp": 17,
                    "max_temp": 30,
                    "temperature_unit": UnitOfTemperature.CELSIUS,
                    "precision": PRECISION_HALVES,
                }
            },
            Platform.SELECT: {
                "wind_swing_ud_angle": {
                    "options": {
                        "关闭": {"wind_swing_ud_angle": 0},
                        "最上": {"wind_swing_ud_angle": 1},
                        "偏上": {"wind_swing_ud_angle": 25},
                        "中间": {"wind_swing_ud_angle": 50},
                        "偏下": {"wind_swing_ud_angle": 75},
                        "最下": {"wind_swing_ud_angle": 100}
                    }
                },
                "wind_swing_lr_angle": {
                    "options": {
                        "关闭": {"wind_swing_lr_angle": 0},
                        "最左": {"wind_swing_lr_angle": 1},
                        "偏左": {"wind_swing_lr_angle": 25},
                        "中间": {"wind_swing_lr_angle": 50},
                        "偏右": {"wind_swing_lr_angle": 75},
                        "最右": {"wind_swing_lr_angle": 100}
                    }
                },
                "no_wind_sense": {
                    "options": {
                        "关闭": {"no_wind_sense": 0},
                        "上+下无风感": {"no_wind_sense": 1},
                        "上无风感": {"no_wind_sense": 2},
                        "下无风感": {"no_wind_sense": 3},
                    }
                }
            },
            Platform.SWITCH: {
                "buzzer": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "default_value": "on",
                    "translation_key": "voice"
                },
                "screen_display": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "screen_close",
                    # Read state from screen_display_now when reported (string
                    # or numeric, device dependent). Write numeric 0/100 unless
                    # the device decodes screen_display as an on/off string, in
                    # which case the wire format is mirrored.
                    "state_attribute": "screen_display_now",
                    "rationale": [0, 100],
                },
                "prevent_super_cool": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "dry": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ptc": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "aux_heat",
                }
            },
            Platform.SENSOR: {
                "mode": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "indoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "outdoor_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    }
}

# Issue #263: Midea Breezeless (subtype 8, smartProductId 10006481 /
# T_0000_AC_10006481_*.lua). Same sn8 placeholder "00000Q1F" as subtype 524;
# subtype is the reliable key. Based on default plus LED screen_display switch.
_breezeless_subtype_8 = deepcopy(DEVICE_MAPPING["default"])
_breezeless_subtype_8["entities"][Platform.SWITCH]["screen_display"] = _SCREEN_DISPLAY_SWITCH
DEVICE_MAPPING[("subtype", 8)] = _breezeless_subtype_8
