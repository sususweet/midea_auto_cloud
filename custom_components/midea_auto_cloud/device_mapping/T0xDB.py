from copy import deepcopy

from homeassistant.const import Platform, UnitOfElectricPotential, UnitOfTemperature, UnitOfTime
from homeassistant.components.sensor import SensorStateClass, SensorDeviceClass
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.switch import SwitchDeviceClass

DEVICE_MAPPING = {
    "default": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "calculate": {
            "get": [
                {
                    "lvalue": "[remaining_time]",
                    "rvalue": "[remain_time]"
                }
            ],
            "set": {
            }
        },
        "entities": {
            Platform.NUMBER: {
                "temperature": {
                    "min": 0,
                    "max": 100,
                    "step": 1
                },
                "detergent": {
                    "min": 0,
                    "max": 5,
                    "step": 1
                },
                "softener": {
                    "min": 0,
                    "max": 5,
                    "step": 1
                },
                "dehydration_time": {
                    "min": 0,
                    "max": 9,
                    "step": 1
                },
                "dehydration_speed": {
                    "min": 0,
                    "max": 1600,
                    "step": 100
                },
                "dirty_degree": {
                    "min": 0,
                    "max": 4,
                    "step": 1
                },
                "soak_count": {
                    "min": 0,
                    "max": 5,
                    "step": 1
                },
                "wash_time": {
                    "min": 0,
                    "max": 20,
                    "step": 1
                },
            },
            Platform.BINARY_SENSOR: {
                "softener_lack": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                },
                "detergent_lack": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                },
                "door_opened": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                },
                "bucket_water_overheating": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                },
            },
            Platform.LOCK: {
                "lock": {
                    "translation_key": "child_lock",
                },
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "control_status": {
                    "rationale": ["pause", "start"],
                },
                "flocks_switcher": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "ultraviolet_lamp": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["0", "1"],
                },
                "eye_wash": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["0", "1"],
                },
                "microbubble": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["0", "1"],
                },
                "wind_dispel": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["0", "1"],
                },
                "cycle_memory": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
            },
            Platform.SELECT: {
                "mode": {
                    "options": {
                        "normal": {"mode": "normal"},
                        "factory_test": {"mode": "factory_test"},
                        "service": {"mode": "service"},
                        "normal_continus": {"mode": "normal_continus"}
                    }
                },
                "water_level": {
                    "options": {
                        "low": {"water_level": "low"},
                        "medium": {"water_level": "mid"},
                        "high": {"water_level": "high"},
                        "auto": {"water_level": "auto"}
                    }
                },
                "program": {
                    "options": {
                        "cotton": {"program": "cotton"},
                        "eco": {"program": "eco"},
                        "fast_wash": {"program": "fast_wash"},
                        "mixed_wash": {"program": "mixed_wash"},
                        "wool": {"program": "wool"},
                        "ssp": {"program": "ssp"},
                        "sport_clothes": {"program": "sport_clothes"},
                        "single_dehytration": {"program": "single_dehytration"},
                        "rinsing_dehydration": {"program": "rinsing_dehydration"},
                        "big": {"program": "big"},
                        "baby_clothes": {"program": "baby_clothes"},
                        "down_jacket": {"program": "down_jacket"},
                        "color": {"program": "color"},
                        "intelligent": {"program": "intelligent"},
                        "quick_wash": {"program": "quick_wash"},
                        "shirt": {"program": "shirt"},
                        "fiber": {"program": "fiber"},
                        "enzyme": {"program": "enzyme"},
                        "underwear": {"program": "underwear"},
                        "outdoor": {"program": "outdoor"},
                        "air_wash": {"program": "air_wash"},
                        "single_drying": {"program": "single_drying"},
                        "steep": {"program": "steep"},
                        "kids": {"program": "kids"},
                        "water_cotton": {"program": "water_cotton"},
                        "fast_wash_30": {"program": "fast_wash_30"},
                        "fast_wash_60": {"program": "fast_wash_60"},
                        "water_mixed_wash": {"program": "water_mixed_wash"},
                        "water_fiber": {"program": "water_fiber"},
                        "water_kids": {"program": "water_kids"},
                        "water_underwear": {"program": "water_underwear"},
                        "specialist": {"program": "specialist"},
                        "love": {"program": "love"},
                        "water_intelligent": {"program": "water_intelligent"},
                        "water_steep": {"program": "water_steep"},
                        "water_fast_wash_30": {"program": "water_fast_wash_30"},
                        "new_water_cotton": {"program": "new_water_cotton"},
                        "water_eco": {"program": "water_eco"},
                        "wash_drying_60": {"program": "wash_drying_60"},
                        "self_wash_5": {"program": "self_wash_5"},
                        "fast_wash_min": {"program": "fast_wash_min"},
                        "mixed_wash_min": {"program": "mixed_wash_min"},
                        "dehydration_min": {"program": "dehydration_min"},
                        "self_wash_min": {"program": "self_wash_min"},
                        "baby_clothes_min": {"program": "baby_clothes_min"},
                        "diy0": {"program": "diy0"},
                        "diy1": {"program": "diy1"},
                        "diy2": {"program": "diy2"},
                        "silk_wash": {"program": "silk_wash"},
                        "prevent_allergy": {"program": "prevent_allergy"},
                        "cold_wash": {"program": "cold_wash"},
                        "soft_wash": {"program": "soft_wash"},
                        "remove_mite_wash": {"program": "remove_mite_wash"},
                        "water_intense_wash": {"program": "water_intense_wash"},
                        "fast_dry": {"program": "fast_dry"},
                        "water_outdoor": {"program": "water_outdoor"},
                        "spring_autumn_wash": {"program": "spring_autumn_wash"},
                        "summer_wash": {"program": "summer_wash"},
                        "winter_wash": {"program": "winter_wash"},
                        "jean": {"program": "jean"},
                        "new_clothes_wash": {"program": "new_clothes_wash"},
                        "silk": {"program": "silk"},
                        "insight_wash": {"program": "insight_wash"},
                        "fitness_clothes": {"program": "fitness_clothes"},
                        "mink": {"program": "mink"},
                        "fresh_air": {"program": "fresh_air"},
                        "bucket_dry": {"program": "bucket_dry"},
                        "jacket": {"program": "jacket"},
                        "bath_towel": {"program": "bath_towel"},
                        "night_fresh_wash": {"program": "night_fresh_wash"},
                        "heart_wash": {"program": "heart_wash"},
                        "water_cold_wash": {"program": "water_cold_wash"},
                        "water_prevent_allergy": {"program": "water_prevent_allergy"},
                        "water_remove_mite_wash": {"program": "water_remove_mite_wash"},
                        "water_ssp": {"program": "water_ssp"},
                        "standard": {"program": "standard"},
                        "green_wool": {"program": "green_wool"},
                        "cook_wash": {"program": "cook_wash"},
                        "fresh_remove_wrinkle": {"program": "fresh_remove_wrinkle"},
                        "steam_sterilize_wash": {"program": "steam_sterilize_wash"},
                        "aromatherapy": {"program": "aromatherapy"},
                        "sterilize_wash": {"program": "sterilize_wash"},
                        "white_clothes_clean": {"program": "white_clothes_clean"},
                        "clean_stains": {"program": "clean_stains"},
                        "tube_clean_all": {"program": "tube_clean_all"},
                        "no_channeling_color": {"program": "no_channeling_color"},
                        "scald_wash": {"program": "scald_wash"},
                        "hanfu_spring_summer": {"program": "hanfu_spring_summer"},
                        "hanfu_autumn_winter": {"program": "hanfu_autumn_winter"},
                        "skin_care_wash": {"program": "skin_care_wash"},
                        "hanfu_wash": {"program": "hanfu_wash"}
                    }
                },
            },
            Platform.SENSOR: {
                "running_status": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "appointment_time": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "remain_time": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "dryer": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "remote_control_flag": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "progress": {
                    "device_class": SensorDeviceClass.ENUM,
                    "translation_key": "db_wash_progress"
                },
                "customize_machine_cycle": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "detergent_global": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "softener_global": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "detergent_density_global": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "softener_density_global": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "fresh_air_time": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "flocks_remind_period": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "expert_step": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "error_code": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "flocks_wash_count": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "active_oxygen": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "cloud_cycle_jiepai_time2": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "wash_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "default_front_load_washer": {
        "queries": [{}],
        "centralized": [],
        "rationale": ["off", "on"],
        "entities": {
            Platform.BINARY_SENSOR: {
                "door_status": {
                    "device_class": BinarySensorDeviceClass.OPENING,
                },
                "door_opened": {
                    "device_class": BinarySensorDeviceClass.OPENING,
                },
                "detergent_lack": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                },
                "bucket_water_overheating": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                }
            },
            Platform.LOCK: {
                "lock": {
                    "translation_key": "child_lock",
                },
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "control_status": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["pause", "start"],
                },
                "nightly": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "wind_dispel": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["0", "1"],
                },
            },
            Platform.SELECT: {
                "mode": {
                    "options": {
                        "normal": {"mode": "normal"},
                        "factory_test": {"mode": "factory_test"},
                        "service": {"mode": "service"},
                        "normal_continus": {"mode": "normal_continus"}
                    }
                },
                "program": {
                    "options": {
                        "baby_clothes": {"program": "baby_clothes"},
                        "big": {"program": "big"},
                        "clean_stains": {"program": "clean_stains"},
                        "cold_wash": {"program": "cold_wash"},
                        "cotton": {"program": "cotton"},
                        "deep_ssp": {"program": "deep_ssp"},
                        "down_jacket": {"program": "down_jacket"},
                        "enzyme": {"program": "enzyme"},
                        "fast_wash": {"program": "fast_wash"},
                        "fast_wash_30": {"program": "fast_wash_30"},
                        "fiber": {"program": "fiber"},
                        "intelligent": {"program": "intelligent"},
                        "jacket": {"program": "jacket"},
                        "jean": {"program": "jean"},
                        "mixed_wash": {"program": "mixed_wash"},
                        "new_clothes_wash": {"program": "new_clothes_wash"},
                        "outdoor": {"program": "outdoor"},
                        "remove_mite_wash": {"program": "remove_mite_wash"},
                        "rinsing_dehydration": {"program": "rinsing_dehydration"},
                        "shirt": {"program": "shirt"},
                        "silk": {"program": "silk"},
                        "single_dehytration": {"program": "single_dehytration"},
                        "single_drying": {"program": "single_drying"},
                        "sport_clothes": {"program": "sport_clothes"},
                        "spring_autumn_wash": {"program": "spring_autumn_wash"},
                        "ssp": {"program": "ssp"},
                        "steam_sterilize_wash": {"program": "steam_sterilize_wash"},
                        "steep": {"program": "steep"},
                        "summer_wash": {"program": "summer_wash"},
                        "underwear": {"program": "underwear"},
                        "winter_wash": {"program": "wash"},
                        "wool": {"program": "wool"}
                    }
                },
                "dehydration_speed": {
                    "options": {
                        "no_spin": {"dehydration_speed": "0"},
                        "400rpm": {"dehydration_speed": "400"},
                        "600rpm": {"dehydration_speed": "600"},
                        "800rpm": {"dehydration_speed": "800"},
                        "1000rpm": {"dehydration_speed": "1000"},
                        "1200rpm": {"dehydration_speed": "1200"},
                        "1400rpm": {"dehydration_speed": "1400"}
                    }
                },
                "soak_count": {
                    "options": {
                        "1_time": {"soak_count": "1"},
                        "2_times": {"soak_count": "2"},
                        "3_times": {"soak_count": "3"},
                        "4_times": {"soak_count": "4"}
                    }
                },
                "water_level": {
                    "options": {
                        "auto": {"water_level": "auto"},
                        "l1": {"water_level": "low"},
                        "l2": {"water_level": "mid"},
                        "l3": {"water_level": "high"},
                        "l4": {"water_level": "4"}
                    }
                },
                "detergent": {
                    "options": {
                        "smart": {"detergent": "4"},
                        "off": {"detergent": "0"},
                        "l1": {"detergent": "1"},
                        "l2": {"detergent": "2"},
                        "l3": {"detergent": "3"},
                        "l4": {"detergent": "5"}
                    }
                },
                "temperature": {
                    "options": {
                        "cold_water": {"temperature": "0"},
                        "20c": {"temperature": "20"},
                        "30c": {"temperature": "30"},
                        "40c": {"temperature": "40"},
                        "60c": {"temperature": "60"},
                        "95c": {"temperature": "95"}
                    }
                },
                "stains": {
                    "options": {
                        "off": {"stains": "0"},
                        "sauce": {"stains": "83"},
                        "fruit": {"stains": "85"},
                        "makeup": {"stains": "84"}
                    }
                }
            },
            Platform.SENSOR: {
                "running_status": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "remain_time": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "progress": {
                    "device_class": SensorDeviceClass.ENUM,
                    "translation_key": "db_wash_progress"
                },
                "error_code": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "wash_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "dehydration_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "38133671": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "calculate": {
            "get": [
                {
                    "lvalue": "[remaining_time]",
                    "rvalue": "[remain_time]"
                }
            ],
            "set": {}
        },
        "entities": {
            Platform.BINARY_SENSOR: {
                "door_opened": {
                    "device_class": BinarySensorDeviceClass.OPENING,
                },
                "detergent_lack": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                },
                "softener_lack": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                },
                "bucket_water_overheating": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                }
            },
            Platform.LOCK: {
                "lock": {
                    "translation_key": "child_lock",
                },
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "control_status": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["pause", "start"],
                },
                "nightly": {
                    "device_class": SwitchDeviceClass.SWITCH,
                }
            },
            Platform.SELECT: {
                "mode": {
                    "options": {
                        "normal": {"mode": "normal"},
                        "factory_test": {"mode": "factory_test"},
                        "service": {"mode": "service"},
                        "normal_continus": {"mode": "normal_continus"}
                    }
                },
                "program": {
                    "options": {
                        "baby_clothes": {"program": "water_cotton"},
                        "big": {"program": "big"},
                        "clean_stains": {"program": "clean_stains"},
                        "cold_wash": {"program": "water_cold_wash"},
                        "cotton": {"program": "new_water_cotton"},
                        "deep_ssp": {"program": 163},
                        "down_jacket": {"program": "down_jacket"},
                        "enzyme": {"program": "enzyme"},
                        "fast_wash": {"program": "fast_wash"},
                        "fast_wash_30": {"program": "fast_wash_30"},
                        "fiber": {"program": "water_fiber"},
                        "intelligent": {"program": "water_intelligent"},
                        "jacket": {"program": "jacket"},
                        "jean": {"program": "jean"},
                        "mixed_wash": {"program": "water_mixed_wash"},
                        "new_clothes_wash": {"program": "new_clothes_wash"},
                        "outdoor": {"program": "water_outdoor"},
                        "remove_mite_wash": {"program": "water_remove_mite_wash"},
                        "rinsing_dehydration": {"program": "rinsing_dehydration"},
                        "shirt": {"program": "fast_wash_60"},
                        "silk": {"program": "silk"},
                        "single_dehytration": {"program": "single_dehytration"},
                        "sport_clothes": {"program": "sport_clothes"},
                        "spring_autumn_wash": {"program": "spring_autumn_wash"},
                        "ssp": {"program": "water_ssp"},
                        "steam_sterilize_wash": {"program": "steam_sterilize_wash"},
                        "steep": {"program": "water_steep"},
                        "summer_wash": {"program": "summer_wash"},
                        "underwear": {"program": "water_underwear"},
                        "winter_wash": {"program": "winter_wash"},
                        "wool": {"program": "green_wool"}
                    }
                },
                "dehydration_speed": {
                    "options": {
                        "免脱水": {"dehydration_speed": 0},
                        "400转": {"dehydration_speed": 400},
                        "600转": {"dehydration_speed": 600},
                        "800转": {"dehydration_speed": 800},
                        "1000转": {"dehydration_speed": 1000},
                        "1200转": {"dehydration_speed": 1200},
                        "1400转": {"dehydration_speed": 1400}
                    }
                },
                "soak_count": {
                    "options": {
                        "1次": {"soak_count": 1},
                        "2次": {"soak_count": 2},
                        "3次": {"soak_count": 3},
                        "4次": {"soak_count": 4}
                    }
                },
                "water_level": {
                    "options": {
                        "自动": {"water_level": "auto"},
                        "L1": {"water_level": "low"},
                        "L2": {"water_level": "mid"},
                        "L3": {"water_level": "high"},
                        "L4": {"water_level": 4}
                    }
                },
                "detergent": {
                    "options": {
                        "智能": {"detergent": 4},
                        "关闭": {"detergent": 0},
                        "L1": {"detergent": 1},
                        "L2": {"detergent": 2},
                        "L3": {"detergent": 3},
                        "L4": {"detergent": 5}
                    }
                },
                "temperature": {
                    "options": {
                        "冷水": {"temperature": 0},
                        "20℃": {"temperature": 20},
                        "30℃": {"temperature": 30},
                        "40℃": {"temperature": 40},
                        "60℃": {"temperature": 60},
                        "95℃": {"temperature": 95}
                    }
                },
                "stains": {
                    "options": {
                        "关闭": {"stains": 0},
                        "酱渍": {"stains": 83},
                        "果渍": {"stains": 85},
                        "妆渍": {"stains": 84}
                    }
                }
            },
            Platform.SENSOR: {
                "running_status": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "remain_time": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "progress": {
                    "device_class": SensorDeviceClass.ENUM,
                    "translation_key": "db_wash_progress"
                },
                "error_code": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "wash_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "dehydration_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    "38124914": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "calculate": {
            "get": [
                {
                    "lvalue": "[remaining_time]",
                    "rvalue": "[remain_time]"
                }
            ],
            "set": {}
        },
        "entities": {
            Platform.BINARY_SENSOR: {
                "door_opened": {
                    "device_class": BinarySensorDeviceClass.OPENING,
                },
                "detergent_lack": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                }
            },
            Platform.LOCK: {
                "lock": {
                    "translation_key": "child_lock",
                },
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "control_status": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["pause", "start"],
                },
            },
            Platform.SELECT: {
                "mode": {
                    "options": {
                        "normal": {"mode": "normal"},
                        "factory_test": {"mode": "factory_test"},
                        "service": {"mode": "service"},
                        "normal_continus": {"mode": "normal_continus"}
                    }
                },
                "soak_count": {
                    "options": {
                        "1次": {"soak_count": 1},
                        "2次": {"soak_count": 2},
                        "3次": {"soak_count": 3},
                        "4次": {"soak_count": 4}
                    }
                },
                "temperature": {
                    "options": {
                        "冷水": {"temperature": 0},
                        "20℃": {"temperature": 20},
                        "30℃": {"temperature": 30},
                        "40℃": {"temperature": 40},
                        "60℃": {"temperature": 60}
                    }
                },
                "program": {
                    "options": {
                        "baby_clothes": {"program": "baby_clothes"},
                        "cotton": {"program": "cotton"},
                        "enzyme": {"program": "enzyme"},
                        "fast_wash": {"program": "fast_wash"},
                        "fast_wash_30": {"program": "fast_wash_30"},
                        "mixed_wash": {"program": "mixed_wash"},
                        "remove_mite_wash": {"program": "remove_mite_wash"},
                        "shirt": {"program": "shirt"},
                        "single_dehytration": {"program": "single_dehytration"},
                        "sport_clothes": {"program": "sport_clothes"},
                        "ssp": {"program": "ssp"},
                        "steep": {"program": "steep"},
                        "underwear": {"program": "water_underwear"},
                        "kids": {"program": "kids"},
                        "cook_wash": {"program": "cook_wash"}
                    }
                }
            },
            Platform.SENSOR: {
                "running_status": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "remain_time": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "progress": {
                    "device_class": SensorDeviceClass.ENUM,
                    "translation_key": "db_wash_progress"
                },
                "error_code": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "wash_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "dehydration_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
    # Issue #275: Midea MF200 front-load (10.5 kg, sn8 38124685, subtype 17969,
    # protocol T_0000_DB_41). Dial/options verified on hardware vs panel; no auto-dose
    # drawer, no UV/microbubble/eye_wash. quick_wash≈45 min, fast_wash≈15 min.
    "38124685": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "centralized": [],
        "calculate": {
            "get": [
                {
                    "lvalue": "[remaining_time]",
                    "rvalue": "[remain_time]",
                }
            ],
            "set": {},
        },
        "entities": {
            Platform.LOCK: {
                "lock": {
                    "translation_key": "child_lock",
                },
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "control_status": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["pause", "start"],
                },
                # Pre Wash
                "beforehand_wash": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                # Extra Rinse (add_rinse stays 0 on this panel; super_clean_wash flips)
                "super_clean_wash": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                # Turbo — Lua writes three separate bits; panel sets all three together
                "speedy": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "also_set": ["old_speedy", "fast_clean_wash"],
                    "translation_key": "turbo",
                },
                "steam_wash": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                # Delay / appointment: Lua only writes appointment_time when
                # appointment is "on" in the *same* control frame (#275 follow-up).
                "appointment": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "include_current": ["appointment_time"],
                },
                "nightly": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
            },
            Platform.NUMBER: {
                # Panel delay 0–24 h — always pair with appointment on/off
                "appointment_time": {
                    "min": 0,
                    "max": 1440,
                    "step": 30,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "command": {
                        "appointment": "on",
                        "appointment_time": "{value}",
                    },
                    "command_if_zero": {
                        "appointment": "off",
                        "appointment_time": "0",
                    },
                },
            },
            Platform.SELECT: {
                "program": {
                    "options": {
                        "cotton": {"program": "cotton"},
                        "mixed_wash": {"program": "mixed_wash"},
                        "fiber": {"program": "fiber"},
                        "jean": {"program": "jean"},
                        # Manual: Cold Wash / 20°C
                        "color": {"program": "color"},
                        "allergy_care": {"program": "allergy_care"},
                        "steam_care": {"program": "steam_care"},
                        # Rapid 45' (remain_time ≈ 45)
                        "quick_wash": {"program": "quick_wash"},
                        # Quick 15' (remain_time ≈ 15)
                        "fast_wash": {"program": "fast_wash"},
                        "eco_40_60": {"program": "eco_40_60"},
                        "bulky": {"program": "bulky"},
                        "wool": {"program": "wool"},
                        "rinsing_dehydration": {"program": "rinsing_dehydration"},
                        "single_dehytration": {"program": "single_dehytration"},
                        # Drum Clean (button, not on dial)
                        "ssp": {"program": "ssp"},
                    }
                },
                "temperature": {
                    "options": {
                        "cold": {"temperature": "0"},
                        "20c": {"temperature": "20"},
                        "30c": {"temperature": "30"},
                        "40c": {"temperature": "40"},
                        "60c": {"temperature": "60"},
                        "90c": {"temperature": "90"},
                    }
                },
                "dehydration_speed": {
                    "options": {
                        "no_spin": {"dehydration_speed": "0"},
                        "400rpm": {"dehydration_speed": "400"},
                        "600rpm": {"dehydration_speed": "600"},
                        "800rpm": {"dehydration_speed": "800"},
                        "1000rpm": {"dehydration_speed": "1000"},
                        "1200rpm": {"dehydration_speed": "1200"},
                        "1400rpm": {"dehydration_speed": "1400"},
                    }
                },
                "water_level": {
                    "options": {
                        "auto": {"water_level": "auto"},
                        "l1": {"water_level": "low"},
                        "l2": {"water_level": "mid"},
                        "l3": {"water_level": "high"},
                        # Lua accepts "4"→0x04; status else-branch tostring → "4"
                        "l4": {"water_level": "4"},
                        # Spin-only reports "0"; not settable (control else → 0xff)
                    }
                },
                "soak_count": {
                    "options": {
                        "1": {"soak_count": "1"},
                        "2": {"soak_count": "2"},
                        "3": {"soak_count": "3"},
                        "4": {"soak_count": "4"},
                    }
                },
            },
            Platform.SENSOR: {
                "running_status": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "remain_time": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
                # Stage index while running (not a percentage). Standby often 8/32.
                "progress": {
                    "device_class": SensorDeviceClass.ENUM,
                    "translation_key": "db_wash_progress",
                },
                "error_code": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "wash_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
                "dehydration_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
            },
        },
    },
    # sn8 38132344 / subtype 12610: front-load washer that resets its selected
    # program when powered on, so the selected program has to be replayed before
    # the appointment frame. The delay is kept locally (number `restore`) and
    # only written when the appointment switch is turned on.
    "38132344": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "centralized": [],
        "entities": {
            Platform.BINARY_SENSOR: {
                "door_status": {
                    "device_class": BinarySensorDeviceClass.OPENING,
                },
                "door_opened": {
                    "device_class": BinarySensorDeviceClass.OPENING,
                },
                "detergent_lack": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                },
                "bucket_water_overheating": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                },
            },
            Platform.LOCK: {
                "lock": {
                    "translation_key": "child_lock",
                },
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "control_status": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["pause", "start"],
                },
                "nightly": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "wind_dispel": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["0", "1"],
                },
                # Delay / appointment: the frame is rejected while the unit is
                # off and the program is cleared on power-on, so power on and
                # replay the program in separate frames first.
                "appointment": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "translation_key": "appointment",
                    "command_on": {
                        "control_status": "start",
                        "appointment": "on",
                        "appointment_time": "{appointment_delay}",
                    },
                    "command_off": {
                        "control_status": "pause",
                        "appointment": "off",
                        "appointment_time": "0",
                    },
                    "pre_commands_on": [
                        {"power": "on"},
                        {"program": "{program}"},
                    ],
                    "pre_command": {"power": "on"},
                    "pre_command_wait": 2.0,
                    "require_positive": ["appointment_delay"],
                },
            },
            Platform.NUMBER: {
                "appointment_delay": {
                    "translation_key": "appointment_delay",
                    "min": 0,
                    "max": 1440,
                    "step": 1,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "default_value": 0,
                    "restore": True,
                },
            },
            Platform.SELECT: {
                "mode": {
                    "options": {
                        "normal": {"mode": "normal"},
                        "factory_test": {"mode": "factory_test"},
                        "service": {"mode": "service"},
                        "normal_continus": {"mode": "normal_continus"},
                    }
                },
                "program": {
                    "options": {
                        "baby_clothes": {"program": "baby_clothes"},
                        "big": {"program": "big"},
                        "clean_stains": {"program": "clean_stains"},
                        "cold_wash": {"program": "cold_wash"},
                        "cotton": {"program": "cotton"},
                        "deep_ssp": {"program": "deep_ssp"},
                        "down_jacket": {"program": "down_jacket"},
                        "enzyme": {"program": "enzyme"},
                        "fast_wash": {"program": "fast_wash"},
                        "fast_wash_30": {"program": "fast_wash_30"},
                        "fiber": {"program": "fiber"},
                        "intelligent": {"program": "intelligent"},
                        "jacket": {"program": "jacket"},
                        "jean": {"program": "jean"},
                        "mixed_wash": {"program": "mixed_wash"},
                        "new_clothes_wash": {"program": "new_clothes_wash"},
                        "outdoor": {"program": "outdoor"},
                        "remove_mite_wash": {"program": "remove_mite_wash"},
                        "rinsing_dehydration": {"program": "rinsing_dehydration"},
                        "shirt": {"program": "shirt"},
                        "silk": {"program": "silk"},
                        "single_dehytration": {"program": "single_dehytration"},
                        "single_drying": {"program": "single_drying"},
                        "sport_clothes": {"program": "sport_clothes"},
                        "spring_autumn_wash": {"program": "spring_autumn_wash"},
                        "ssp": {"program": "ssp"},
                        "steam_sterilize_wash": {"program": "steam_sterilize_wash"},
                        "steep": {"program": "steep"},
                        "summer_wash": {"program": "summer_wash"},
                        "underwear": {"program": "underwear"},
                        "winter_wash": {"program": "wash"},
                        "wool": {"program": "wool"},
                        # Water-assisted programs exposed by this subtype
                        "water_cotton": {"program": "water_cotton"},
                        "water_mixed_wash": {"program": "water_mixed_wash"},
                        "water_fiber": {"program": "water_fiber"},
                        "water_kids": {"program": "water_kids"},
                        "water_underwear": {"program": "water_underwear"},
                        "water_intelligent": {"program": "water_intelligent"},
                        "water_steep": {"program": "water_steep"},
                        "water_fast_wash_30": {"program": "water_fast_wash_30"},
                        "new_water_cotton": {"program": "new_water_cotton"},
                        "water_eco": {"program": "water_eco"},
                        "water_intense_wash": {"program": "water_intense_wash"},
                        "water_outdoor": {"program": "water_outdoor"},
                        "water_cold_wash": {"program": "water_cold_wash"},
                        "water_prevent_allergy": {"program": "water_prevent_allergy"},
                        "water_remove_mite_wash": {"program": "water_remove_mite_wash"},
                        "water_ssp": {"program": "water_ssp"},
                    }
                },
                "dehydration_speed": {
                    "options": {
                        "no_spin": {"dehydration_speed": "0"},
                        "400rpm": {"dehydration_speed": "400"},
                        "600rpm": {"dehydration_speed": "600"},
                        "800rpm": {"dehydration_speed": "800"},
                        "1000rpm": {"dehydration_speed": "1000"},
                        "1200rpm": {"dehydration_speed": "1200"},
                        "1400rpm": {"dehydration_speed": "1400"},
                    }
                },
                "soak_count": {
                    "options": {
                        "1_time": {"soak_count": "1"},
                        "2_times": {"soak_count": "2"},
                        "3_times": {"soak_count": "3"},
                        "4_times": {"soak_count": "4"},
                    }
                },
                "water_level": {
                    "options": {
                        "auto": {"water_level": "auto"},
                        "l1": {"water_level": "low"},
                        "l2": {"water_level": "mid"},
                        "l3": {"water_level": "high"},
                        "l4": {"water_level": "4"},
                    }
                },
                "detergent": {
                    "options": {
                        "smart": {"detergent": "4"},
                        "off": {"detergent": "0"},
                        "l1": {"detergent": "1"},
                        "l2": {"detergent": "2"},
                        "l3": {"detergent": "3"},
                        "l4": {"detergent": "5"},
                    }
                },
                "temperature": {
                    "options": {
                        "cold_water": {"temperature": "0"},
                        "20c": {"temperature": "20"},
                        "30c": {"temperature": "30"},
                        "40c": {"temperature": "40"},
                        "60c": {"temperature": "60"},
                        "95c": {"temperature": "95"},
                    }
                },
                "stains": {
                    "options": {
                        "off": {"stains": "0"},
                        "sauce": {"stains": "83"},
                        "fruit": {"stains": "85"},
                        "makeup": {"stains": "84"},
                    }
                },
            },
            Platform.SENSOR: {
                "running_status": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "remain_time": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
                "progress": {
                    "device_class": SensorDeviceClass.ENUM,
                    "translation_key": "db_wash_progress"
                },
                "error_code": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "wash_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
                "dehydration_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT,
                },
            },
        },
    },
    # sn8 38118574 / subtype 24881 (TD100V88WMUIADY5): front-load washer-dryer.
    # Same profile as default_front_load_washer plus a `dryer` select (0-6);
    # each level was verified by selecting it in the 美的美居 app and reading
    # the raw cloud status.
    "38118574": {
        "queries": [{}],
        "centralized": [],
        "rationale": ["off", "on"],
        "entities": {
            Platform.BINARY_SENSOR: {
                "door_status": {
                    "device_class": BinarySensorDeviceClass.OPENING,
                },
                "door_opened": {
                    "device_class": BinarySensorDeviceClass.OPENING,
                },
                "detergent_lack": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                },
                "bucket_water_overheating": {
                    "device_class": BinarySensorDeviceClass.PROBLEM,
                }
            },
            Platform.LOCK: {
                "lock": {
                    "translation_key": "child_lock",
                },
            },
            Platform.SWITCH: {
                "power": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "control_status": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["pause", "start"],
                },
                "nightly": {
                    "device_class": SwitchDeviceClass.SWITCH,
                },
                "wind_dispel": {
                    "device_class": SwitchDeviceClass.SWITCH,
                    "rationale": ["0", "1"],
                },
            },
            Platform.SELECT: {
                "mode": {
                    "options": {
                        "normal": {"mode": "normal"},
                        "factory_test": {"mode": "factory_test"},
                        "service": {"mode": "service"},
                        "normal_continus": {"mode": "normal_continus"}
                    }
                },
                "program": {
                    "options": {
                        "baby_clothes": {"program": "baby_clothes"},
                        "big": {"program": "big"},
                        "clean_stains": {"program": "clean_stains"},
                        "cold_wash": {"program": "cold_wash"},
                        "cotton": {"program": "cotton"},
                        "deep_ssp": {"program": "deep_ssp"},
                        "down_jacket": {"program": "down_jacket"},
                        "enzyme": {"program": "enzyme"},
                        "fast_wash": {"program": "fast_wash"},
                        "fast_wash_30": {"program": "fast_wash_30"},
                        "fiber": {"program": "fiber"},
                        "intelligent": {"program": "intelligent"},
                        "jacket": {"program": "jacket"},
                        "jean": {"program": "jean"},
                        "mixed_wash": {"program": "mixed_wash"},
                        "new_clothes_wash": {"program": "new_clothes_wash"},
                        "outdoor": {"program": "outdoor"},
                        "remove_mite_wash": {"program": "remove_mite_wash"},
                        "rinsing_dehydration": {"program": "rinsing_dehydration"},
                        "shirt": {"program": "shirt"},
                        "silk": {"program": "silk"},
                        "single_dehytration": {"program": "single_dehytration"},
                        "single_drying": {"program": "single_drying"},
                        "sport_clothes": {"program": "sport_clothes"},
                        "spring_autumn_wash": {"program": "spring_autumn_wash"},
                        "ssp": {"program": "ssp"},
                        "steam_sterilize_wash": {"program": "steam_sterilize_wash"},
                        "steep": {"program": "steep"},
                        "summer_wash": {"program": "summer_wash"},
                        "underwear": {"program": "underwear"},
                        "winter_wash": {"program": "wash"},
                        "wool": {"program": "wool"}
                    }
                },
                "dehydration_speed": {
                    "options": {
                        "no_spin": {"dehydration_speed": "0"},
                        "400rpm": {"dehydration_speed": "400"},
                        "600rpm": {"dehydration_speed": "600"},
                        "800rpm": {"dehydration_speed": "800"},
                        "1000rpm": {"dehydration_speed": "1000"},
                        "1200rpm": {"dehydration_speed": "1200"},
                        "1400rpm": {"dehydration_speed": "1400"}
                    }
                },
                "soak_count": {
                    "options": {
                        "1_time": {"soak_count": "1"},
                        "2_times": {"soak_count": "2"},
                        "3_times": {"soak_count": "3"},
                        "4_times": {"soak_count": "4"}
                    }
                },
                "water_level": {
                    "options": {
                        "auto": {"water_level": "auto"},
                        "l1": {"water_level": "low"},
                        "l2": {"water_level": "mid"},
                        "l3": {"water_level": "high"},
                        "l4": {"water_level": "4"}
                    }
                },
                "detergent": {
                    "options": {
                        "smart": {"detergent": "4"},
                        "off": {"detergent": "0"},
                        "l1": {"detergent": "1"},
                        "l2": {"detergent": "2"},
                        "l3": {"detergent": "3"},
                        "l4": {"detergent": "5"}
                    }
                },
                "temperature": {
                    "options": {
                        "cold_water": {"temperature": "0"},
                        "20c": {"temperature": "20"},
                        "30c": {"temperature": "30"},
                        "40c": {"temperature": "40"},
                        "60c": {"temperature": "60"},
                        "95c": {"temperature": "95"}
                    }
                },
                "stains": {
                    "options": {
                        "off": {"stains": "0"},
                        "sauce": {"stains": "83"},
                        "fruit": {"stains": "85"},
                        "makeup": {"stains": "84"}
                    }
                },
                "dryer": {
                    "name": "烘干",
                    "icon": "mdi:tumble-dryer",
                    "options": {
                        "关闭": {"dryer": "0"},
                        "标准": {"dryer": "1"},
                        "强烘": {"dryer": "2"},
                        "弱烘": {"dryer": "3"},
                        "30 分钟": {"dryer": "4"},
                        "60 分钟": {"dryer": "5"},
                        "90 分钟": {"dryer": "6"}
                    }
                }
            },
            Platform.SENSOR: {
                "running_status": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "remain_time": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "progress": {
                    "device_class": SensorDeviceClass.ENUM,
                    "translation_key": "db_wash_progress"
                },
                "error_code": {
                    "device_class": SensorDeviceClass.ENUM
                },
                "wash_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                },
                "dehydration_time_value": {
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.MINUTES,
                    "state_class": SensorStateClass.MEASUREMENT
                }
            }
        }
    },
}


# Little Swan TDH12K700. The same program name can select a different wire ID
# in Wash, Wash & Dry, Dry, and Care. Use the codec's symbolic values where
# available so the select also follows changes made from the dial or app.
_TDH12K700_PROGRAMS = {
    "mixed_wash": "water_mixed_wash",
    "blue_oxygen_wash": 164,
    "clean_stains": "clean_stains",
    "fast_wash": "fast_wash",
    "fast_wash_30": "fast_wash_30",
    "water_intelligent": "water_intelligent",
    "wool": "green_wool",
    "down_jacket": "down_jacket",
    "sterilization_wash": "enzyme",
    "tub_clean": "water_ssp",
    "single_dehytration": "single_dehytration",
    "wash_dry_59": 91,
    "wash_dry_90": 74,
    "mixed_wash_dry": 70,
    "blue_oxygen_wash_dry": 71,
    "cold_wash_dry": 79,
    "stain_wash_dry": 72,
    "down_jacket_wash_dry": 75,
    "wool_wash_dry": 73,
    "whites_wash_dry": 78,
    "auto_wash_dry": 94,
    "mixed_dry": 166,
    "dry_3kg": 167,
    "auto_dry": 222,
    "wool_dry": 168,
    "down_jacket_dry": 169,
    "hygiene_dry": 174,
    "baby_clothes_dry": 172,
    "timed_dry": 175,
    "quilt_care": 187,
    "down_jacket_care": 178,
    "silk_care": 179,
    "outdoor_care": 180,
    "warm_clothes": 189,
    "trench_coat_care": 183,
    "pet_care": 191,
    "blue_oxygen_deodorize": 227,
    "jean": "jean",
    "bedding_light_wash": 220,
    "bedding_heavy_wash": 223,
    "underwear": "water_underwear",
    "sport_clothes": "sport_clothes",
    "shirt": "fast_wash_60",
    "cotton": "new_water_cotton",
    "jacket": "jacket",
    "baby_clothes": "water_cotton",
    "silk": "silk",
    "steep": "water_steep",
    "sanitize": "sterilize_wash",
    "cold_wash": "water_cold_wash",
    "whites_wash": "white_clothes_clean",
    "new_clothes_wash": "new_clothes_wash",
    "eco": "water_eco",
    "rinsing_dehydration": "rinsing_dehydration",
    "denim_wash_dry": 88,
    "underwear_wash_dry": 89,
    "towel_wash_dry": 95,
    "quick_dry_fabric_wash_dry": 225,
    "yoga_wash_dry": 226,
    "sportswear_wash_dry": 90,
    "shirt_wash_dry": 83,
    "cotton_wash_dry": 84,
    "outdoor_wash_dry": 85,
    "baby_clothes_wash_dry": 86,
    "wash_dry_5kg": 92,
    "hygiene_wash_dry": 77,
    "silk_wash_dry": 87,
    "bedding_light_wash_dry": 221,
    "bedding_heavy_wash_dry": 224,
    "denim_dry": 177,
    "underwear_dry": 176,
    "sportswear_dry": 182,
    "shirt_dry": 171,
    "bedding_light_dry": 228,
    "bedding_heavy_dry": 229,
    "cotton_dry": 181,
    "outdoor_dry": 173,
    "silk_dry": 184,
    "small_load_dry": 188,
    "quick_dry": 219,
    "towel_dry": 216,
    "plush_care": 192,
    "suit_care": 193,
    "wool_care": 195,
    "warm_baby_clothes": 194,
    "wool_coat_care": 198,
    "silk_quilt_care": 199,
    "shirt_care": 185,
    "hygiene_care": 196,
    "cool_air_refresh": 190,
}

_TDH12K700_STAINS = {
    "off": 0,
    "grass": 1,
    "mud": 2,
    "blood": 3,
    "coffee": 5,
    "wine": 6,
    "sweat": 7,
    "tea": 80,
    "oil": 81,
    "ketchup": 82,
    "sauce": 83,
    "makeup": 84,
    "fruit": 85,
    "watercolor": 86,
    "dragon_fruit": 87,
    "bean_paste": 88,
    "oil_pastel": 89,
    "milk_tea": 90,
    "urine": 91,
    "baby_food": 92,
    "cola": 94,
    "vinegar": 95,
    "milk": 96,
    "egg": 97,
    "curry": 98,
    "strawberry": 99,
    "hot_pot": 100,
    "chili_sauce": 101,
    "watermelon": 102,
    "carrot_puree": 103,
    "iodine": 104,
}

# Reuse common washer entities, overriding the controls with model-specific
# options. The vendor varies the allowed subset with the current program.
_TDH12K700 = deepcopy(DEVICE_MAPPING["default_front_load_washer"])
_TDH12K700_ENTITIES = _TDH12K700["entities"]
_TDH12K700_ENTITIES[Platform.BINARY_SENSOR].pop("door_status")
_TDH12K700_ENTITIES[Platform.BINARY_SENSOR].update({
    "softener_lack": {"device_class": BinarySensorDeviceClass.PROBLEM},
    "filter_box_need_clean": {"device_class": BinarySensorDeviceClass.PROBLEM},
})
_TDH12K700_SELECTS = _TDH12K700_ENTITIES[Platform.SELECT]
_TDH12K700_SELECTS.pop("mode")  # factory/service modes are not consumer controls
_TDH12K700_SELECTS["program"] = {
    "translation_key": "tdh12k700_program",
    "options": {name: {"program": code} for name, code in _TDH12K700_PROGRAMS.items()},
}
_TDH12K700_SELECTS["soak_count"]["translation_key"] = "washer_rinse_count"
_TDH12K700_SELECTS["detergent"]["options"].pop("l4")
_TDH12K700_SELECTS["detergent"]["translation_key"] = "washer_detergent_dose"
_TDH12K700_SELECTS["softener"] = {
    "translation_key": "tdh12k700_softener",
    "options": {
        "smart": {"softener": "1"},
        "off": {"softener": "0"},
        "l1": {"softener": "2"},
        "l2": {"softener": "3"},
        "l3": {"softener": "4"},
    },
}
_TDH12K700_SELECTS["stains"] = {
    "translation_key": "tdh12k700_stains",
    "options": {name: {"stains": str(code)} for name, code in _TDH12K700_STAINS.items()},
}
_TDH12K700_SELECTS["dryer"] = {
    "translation_key": "tdh12k700_dryer",
    "icon": "mdi:tumble-dryer",
    # 0 and 1 are the dryer states confirmed on this model. Timed Dry
    # is provided separately by the program selector.
    "options": {
        "off": {"dryer": "0"},
        "smart": {"dryer": "1"},
    },
}
_TDH12K700_SELECTS["turbo_dry"] = {
    # This setting is only present in the extended control frame. The report
    # provides turbo_dry alone, so match it independently of protocol_v.
    "options": {
        "off": {"turbo_dry": "off", "protocol_v": 2},
        "on": {"turbo_dry": "on", "protocol_v": 2},
    },
    "state_options": {
        "off": {"turbo_dry": "off"},
        "on": {"turbo_dry": "on"},
    },
}
_TDH12K700_ENTITIES[Platform.SENSOR]["program_code"] = {"attribute": "program"}
DEVICE_MAPPING[("subtype", "12866")] = _TDH12K700
