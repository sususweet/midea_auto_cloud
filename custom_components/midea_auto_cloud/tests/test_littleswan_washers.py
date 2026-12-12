"""Exercise the built-in washer profiles and entity service handlers offline."""

from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import unittest
from unittest.mock import AsyncMock, MagicMock

if find_spec("homeassistant") is None:
    raise unittest.SkipTest("Home Assistant is required for the entity tests")

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.midea_auto_cloud import binary_sensor, select, sensor, switch
from custom_components.midea_auto_cloud import get_device_mapping, load_device_config
from custom_components.midea_auto_cloud.const import DOMAIN
from custom_components.midea_auto_cloud.core.cloud import MeijuCloud
from custom_components.midea_auto_cloud.core.device import MiedaDevice
from custom_components.midea_auto_cloud.data_coordinator import MideaDataUpdateCoordinator
from custom_components.midea_auto_cloud.device_mapping import T0xD9, T0xDB


class LittleSwanWasherTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        config_dir = self.enterContext(TemporaryDirectory())
        self.hass = HomeAssistant(config_dir)
        self.entry = SimpleNamespace(entry_id="test-washers")
        self.coordinators = {}
        self.devices = {}
        self.hass.data[DOMAIN] = {
            "accounts": {
                self.entry.entry_id: {
                    "device_list": self.devices,
                    "coordinator_map": self.coordinators,
                }
            }
        }

    async def asyncTearDown(self):
        for coordinator in self.coordinators.values():
            if coordinator.state_update_muted:
                coordinator.state_update_muted()
        await self.hass.async_stop(force=True)

    def add_device(self, device_type, subtype, **attributes):
        device_id = len(self.devices) + 1
        device = MiedaDevice(
            name="Test washer", device_id=device_id, device_type=device_type,
            ip_address=None, port=None, token=None, key=None, protocol=3,
            model=None, subtype=subtype, manufacturer_code=None, category=None,
            connected=True, sn=None, sn8=None, lua_file=None, cloud=None,
        )
        device.attributes.update(attributes)
        device._lua_runtime = AsyncMock()
        device._lua_runtime.async_build_control.return_value = "00"
        device._build_send = AsyncMock(return_value=True)
        coordinator = MideaDataUpdateCoordinator(self.hass, None, device)
        coordinator.async_set_updated_data(coordinator._snapshot())
        self.coordinators[device_id] = coordinator
        self.devices[device_id] = {"type": device_type}
        return device, coordinator

    async def entities(self, platform):
        created = []
        await platform.async_setup_entry(self.hass, self.entry, created.extend)
        return {
            entity.unique_id.removeprefix(f"{DOMAIN}.").partition("_")[2]: entity
            for entity in created
        }

    async def test_k700_select_and_report_programs(self):
        device, coordinator = self.add_device(
            0xDB, "12866", program="water_intelligent", dryer="0",
            detergent_lack="off", softener_lack="on", filter_box_need_clean="on",
        )
        controls = await self.entities(select)
        reports = await self.entities(sensor)
        flags = await self.entities(binary_sensor)
        program = controls["program"]
        self.assertEqual(program.current_option, "water_intelligent")
        self.assertNotIn("mode", controls)
        for option, code, dryer in (
            ("blue_oxygen_wash", 164, "0"),
            ("blue_oxygen_wash_dry", 71, "1"),
            ("bedding_light_wash_dry", 221, "1"),
            ("bedding_heavy_wash_dry", 224, "1"),
            ("auto_wash_dry", 94, "1"),
        ):
            with self.subTest(option=option):
                # A symbolic previous state must not stringify the next command.
                device.attributes["program"] = "water_intelligent"
                await program.async_select_option(option)
                control = device._lua_runtime.async_build_control.await_args.args[0]
                self.assertEqual(control, {"program": code})
                self.assertIs(type(control["program"]), int)
                device._parse_cloud_message({"program": str(code), "dryer": dryer}, update=False)
                coordinator.async_set_updated_data(coordinator._snapshot())
                self.assertEqual(program.current_option, option)
                self.assertEqual(reports["program_code"].native_value, code)
                self.assertEqual(controls["dryer"].current_option, "off" if dryer == "0" else "smart")
        device._parse_cloud_message({"program": "water_cotton"}, update=False)
        coordinator.async_set_updated_data(coordinator._snapshot())
        self.assertEqual(program.current_option, "baby_clothes")
        self.assertFalse(flags["detergent_lack"].is_on)
        self.assertTrue(flags["softener_lack"].is_on)
        self.assertTrue(flags["filter_box_need_clean"].is_on)

    async def test_k700_turbo_dry_uses_extended_frame(self):
        device, _ = self.add_device(0xDB, 12866, turbo_dry="off")
        control = (await self.entities(switch))["turbo_dry"]
        self.assertFalse(control.is_on)
        await control.async_turn_on()
        args = device._lua_runtime.async_build_control.await_args.args
        self.assertEqual(args[0], {"turbo_dry": "on", "protocol_v": 2})
        self.assertTrue(control.is_on)

    async def test_tndd20_targets_selected_drum_and_preserves_codes(self):
        device, coordinator = self.add_device(
            0xD9, 13113, db_program="standard", db_location=1, db_position=1,
            db_location_selection="left", db_temperature=3, db_rinse_count=2,
            db_progress=4, db_detergent_needed=1,
        )
        controls = await self.entities(select)
        program = controls["db_program"]
        self.assertEqual(program.current_option, "standard")
        for drum, location, option, code in (
            ("right", 2, "socks", 148),
            ("left", 1, "underpants", 156),
            ("right", 2, "fast_wash", 137),
        ):
            with self.subTest(drum=drum, option=option):
                await controls["db_location_selection"].async_select_option(drum)
                device.attributes["db_program"] = "standard"
                await program.async_select_option(option)
                wire = device._lua_runtime.async_build_control.await_args.args[0]
                self.assertEqual(wire, {"db_program": code, "db_location": location, "bucket": "db"})
                self.assertIs(type(wire["db_program"]), int)
                device._parse_cloud_message({"db_program": code}, update=False)
                coordinator.async_set_updated_data(coordinator._snapshot())
                self.assertEqual(program.current_option, option)
        await controls["db_temperature"].async_select_option("冷水")
        wire = device._lua_runtime.async_build_control.await_args.args[0]
        self.assertEqual(wire, {"db_temperature": 1, "db_location": 2, "bucket": "db"})
        self.assertEqual(controls["db_temperature"].current_option, "冷水")
        self.assertEqual(controls["db_rinse_count"].translation_key, "washer_rinse_count")
        self.assertEqual(set(controls["db_rinse_count"].options), {"1次", "2次", "3次", "4次", "5次"})
        reports = await self.entities(sensor)
        self.assertEqual(reports["db_progress"].native_value, 4)
        self.assertIsNone(reports["db_progress"].device_class)
        self.assertTrue((await self.entities(binary_sensor))["db_detergent_needed"].is_on)

    async def test_tndd20_cloud_fallback_keeps_drum_after_failed_selection(self):
        device, _ = self.add_device(
            0xD9, "13113", db_location=1, db_position=1,
            db_location_selection="left", db_temperature=3,
        )
        controls = await self.entities(select)
        device._lua_runtime = None
        device._cloud = MagicMock(spec=MeijuCloud)
        device._cloud.send_device_control.side_effect = [False, True]
        with self.assertRaises(HomeAssistantError):
            await controls["db_location_selection"].async_select_option("right")
        self.assertEqual(controls["db_location_selection"].current_option, "left")
        await controls["db_temperature"].async_select_option("冷水")
        called = device._cloud.send_device_control.await_args_list
        self.assertEqual(called[0].kwargs["control"], {
            "db_location_selection": "right", "db_location": 2, "bucket": "db",
        })
        self.assertEqual(called[1].kwargs["control"], {
            "db_temperature": 1, "db_location": 1, "bucket": "db",
        })

    async def test_model_boundaries_and_compatibility(self):
        for kind, subtype, mappings, field in (
            (0xDB, 12866, T0xDB.DEVICE_MAPPING, "program"),
            (0xD9, 13113, T0xD9.DEVICE_MAPPING, "db_program"),
        ):
            with self.subTest(kind=kind):
                config = await load_device_config(self.hass, kind, "", subtype)
                builtin = mappings[("subtype", str(subtype))]
                self.assertEqual(config["entities"][Platform.SELECT], builtin["entities"][Platform.SELECT])
                fallback = get_device_mapping(mappings, kind, subtype=42)
                self.assertIs(fallback, mappings["default"])
                self.assertNotEqual(fallback["entities"][Platform.SELECT][field], builtin["entities"][Platform.SELECT][field])
                unrelated, _ = self.add_device(kind, 42, **{field: "standard"})
                self.assertEqual(unrelated._convert_to_nested_structure({field: 71}), {field: "71"})
        k700, _ = self.add_device(0xDB, 12866, program="water_intelligent", temperature="40")
        self.assertEqual(
            k700._convert_to_nested_structure({"program": 71, "temperature": 60}),
            {"program": 71, "temperature": "60"},
        )

    def test_program_options_have_translated_labels(self):
        translations = Path(__file__).resolve().parents[1] / "translations"
        for lang in ("en", "zh-Hans", "zh-Hant"):
            strings = json.loads((translations / f"{lang}.json").read_text())
            for mappings, subtype, key, expected_size in (
                (T0xDB.DEVICE_MAPPING, "12866", "program", 90),
                (T0xD9.DEVICE_MAPPING, "13113", "db_program", 17),
            ):
                with self.subTest(lang=lang, subtype=subtype):
                    config = mappings[("subtype", subtype)]["entities"][Platform.SELECT][key]
                    labels = strings["entity"]["select"][config["translation_key"]]["state"]
                    self.assertEqual(set(config["options"]), set(labels))
                    self.assertEqual(len(set(labels.values())), expected_size)


if __name__ == "__main__":
    unittest.main()
