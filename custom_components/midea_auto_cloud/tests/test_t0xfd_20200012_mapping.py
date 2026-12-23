"""T0xFD sn8 20200012 humidifier mapping matches what the device reports (no HA install required)."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from unittest import mock

MAPPING = (
    Path(__file__).resolve().parents[1] / "device_mapping" / "T0xFD.py"
)


def _load():
    stubs = {
        name: mock.MagicMock()
        for name in (
            "homeassistant",
            "homeassistant.const",
            "homeassistant.components",
            "homeassistant.components.humidifier",
            "homeassistant.components.sensor",
            "homeassistant.components.binary_sensor",
            "homeassistant.components.switch",
        )
    }
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location("t0xfd_mapping_under_test", MAPPING)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.DEVICE_MAPPING["20200012"]["entities"], stubs["homeassistant.const"].Platform


class Humidifier20200012MappingTest(unittest.TestCase):
    def setUp(self):
        self.entities, self.platform = _load()

    def test_modes_are_the_app_modes(self):
        humidifier = self.entities[self.platform.HUMIDIFIER]["humidifier"]
        self.assertEqual(list(humidifier["modes"]), ["manual", "auto", "sleep"])
        for mode, command in humidifier["modes"].items():
            self.assertEqual(command, {"humidity_mode": mode})

    def test_mist_levels_switch_to_manual(self):
        level = self.entities[self.platform.SELECT]["wind_speed"]
        self.assertEqual(list(level["options"]), ["lowest", "low", "middle", "high"])
        self.assertEqual(level["command"], {"humidity_mode": "manual"})

    def test_each_mode_has_its_own_control(self):
        selects = self.entities[self.platform.SELECT]
        self.assertEqual(list(selects["humidity_mode"]["options"]), ["manual", "auto", "sleep"])
        self.assertNotIn("condition", selects["humidity_mode"])
        self.assertEqual(selects["wind_speed"]["condition"], {"eq": ["humidity_mode", "manual"]})
        target = self.entities[self.platform.NUMBER]["target_humidity"]
        self.assertEqual(target["attribute"], "humidity")
        self.assertEqual(target["condition"], {"eq": ["humidity_mode", "auto"]})

    def test_ambient_light_has_the_seven_app_colors_and_off(self):
        light = self.entities[self.platform.SELECT]["atmosphere_on_off"]
        self.assertEqual(
            list(light["options"]),
            ["off", "red", "orange", "yellow", "green", "cyan", "blue", "pink"],
        )

    def test_every_select_option_writes_its_own_key(self):
        for key, select in self.entities[self.platform.SELECT].items():
            if key == "display_on_off":  # reversed, see test_display_is_reversed
                continue
            for option, command in select["options"].items():
                self.assertEqual(command, {key: option}, f"{key}.{option}")

    def test_timers_turn_off_at_zero(self):
        numbers = self.entities[self.platform.NUMBER]
        for key, switch, minutes in (("off_timer", "power_off_timer", "time_off"),
                                     ("on_timer", "power_on_timer", "time_on")):
            timer = numbers[key]
            self.assertEqual(timer["attribute"], minutes)
            self.assertEqual(timer["command"], {switch: "on", minutes: "{value}"})
            self.assertEqual(timer["command_if_zero"], {switch: "off"})
            self.assertEqual(timer["zero_values"], [1920])

    def test_warm_mist_speaks_cold_and_warm(self):
        warm = self.entities[self.platform.SWITCH]["fog_cold_warm_on_off"]
        self.assertEqual(warm["rationale"], ["cold", "warm"])

    def test_display_is_reversed(self):
        # The device says "off" while the panel is lit, and must be sent "off" to light it.
        display = self.entities[self.platform.SELECT]["display_on_off"]
        self.assertEqual(
            display["options"],
            {"on": {"display_on_off": "off"}, "off": {"display_on_off": "on"}},
        )

    def test_sound_has_a_switch(self):
        self.assertIn("buzzer", self.entities[self.platform.SWITCH])

    def test_no_entities_for_fields_the_device_does_not_report(self):
        self.assertNotIn(self.platform.BINARY_SENSOR, self.entities)
        switches = self.entities[self.platform.SWITCH]
        for key in ("airDry_on_off", "netIons_on_off", "disinfect_on_off"):
            self.assertNotIn(key, switches)


if __name__ == "__main__":
    unittest.main()
