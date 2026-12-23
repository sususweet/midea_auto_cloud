"""Failed status queries are retried with a growing delay (no Home Assistant install required)."""

from __future__ import annotations

import asyncio
import importlib
import logging
import sys
import types
import unittest
from pathlib import Path
from typing import Generic, TypeVar
from unittest import mock

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "midea_query_retry_under_test"
POLL_INTERVAL = 20
HOUR = 3600 // POLL_INTERVAL

MAIN = {}
PARTS = {"query_type": "parts"}


class FakeCloud:
    """Cloud double: `rejects(query)` decides which queries get a lua analysis exception."""

    lua_status_analysis_msg = "lua analysis exception."

    def __init__(self, clock):
        self._clock = clock
        self.lua_status_analysis_error = False
        self.rejects = lambda query: False
        self.error = None
        self.sent = []

    async def get_device_status(self, appliance_code, query, **_):
        self.sent.append((self._clock.now, query))
        self.lua_status_analysis_error = False
        if self.rejects(query):
            if self.error is not None:
                raise self.error
            self.lua_status_analysis_error = True
            return None
        return {"polled_at": self._clock.now}

    def times(self, query):
        return [at for at, sent in self.sent if sent == query]


class MeijuCloud(FakeCloud):
    pass


class MSmartHomeCloud(FakeCloud):
    pass


class FakeClock:
    """Stands in for the `time` module of core/device.py."""

    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now


_T = TypeVar("_T")


class DataUpdateCoordinator(Generic[_T]):
    def __init__(self, hass, logger, **kwargs):
        self.hass = hass


def _load_modules():
    """Import the real device and coordinator; stub only what needs extra packages."""
    package = types.ModuleType(PACKAGE)
    package.__path__ = [str(PACKAGE_ROOT)]
    core = types.ModuleType(f"{PACKAGE}.core")
    core.__path__ = [str(PACKAGE_ROOT / "core")]
    cloud = types.ModuleType(f"{PACKAGE}.core.cloud")
    cloud.MideaCloud = FakeCloud
    cloud.MeijuCloud = MeijuCloud
    cloud.MSmartHomeCloud = MSmartHomeCloud
    update_coordinator = types.ModuleType("homeassistant.helpers.update_coordinator")
    update_coordinator.DataUpdateCoordinator = DataUpdateCoordinator

    stubs = {
        PACKAGE: package,
        f"{PACKAGE}.core": core,
        f"{PACKAGE}.core.cloud": cloud,
        "homeassistant.helpers.update_coordinator": update_coordinator,
    }
    for name in ("security", "packet_builder", "message", "lua_runtime", "util"):
        stubs[f"{PACKAGE}.core.{name}"] = mock.MagicMock()
    for name in ("", ".config_entries", ".core", ".exceptions", ".helpers", ".helpers.event"):
        stubs[f"homeassistant{name}"] = mock.MagicMock()
    with mock.patch.dict(sys.modules, stubs):
        return (
            importlib.import_module(f"{PACKAGE}.core.device"),
            importlib.import_module(f"{PACKAGE}.data_coordinator"),
        )


device_module, coordinator_module = _load_modules()


class StatusQueryRetryTest(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        patcher = mock.patch.object(device_module, "time", self.clock)
        patcher.start()
        self.addCleanup(patcher.stop)
        logger = logging.getLogger(PACKAGE)
        logger.propagate = False
        self.addCleanup(setattr, logger, "propagate", True)
        handler = mock.Mock(level=logging.WARNING)
        logger.addHandler(handler)
        self.addCleanup(logger.removeHandler, handler)
        self.log_handler = handler

    def _setup(self, queries, cloud_class=MeijuCloud):
        self.cloud = cloud_class(self.clock)
        self.device = device_module.MiedaDevice(
            name="Test", device_id=1, device_type=0xFD, ip_address=None, port=None,
            token=None, key=None, protocol=2, model=None, subtype=0,
            manufacturer_code="0000", category=None, connected=True, sn="0" * 32,
            sn8="20200012", lua_file=None, cloud=self.cloud,
        )
        self.device.set_queries(queries)
        self.coordinator = coordinator_module.MideaDataUpdateCoordinator(
            None, None, self.device, cloud=self.cloud
        )

    def _poll(self, count=1):
        """Poll `count` times, one interval apart; return the availability after each poll."""
        available = []

        async def poll_all():
            for _ in range(count):
                self.clock.now += POLL_INTERVAL
                self.data = await self.coordinator.poll_device_state()
                available.append(self.data.available)

        asyncio.run(poll_all())
        return available

    def _reject(self, *queries):
        self.cloud.rejects = lambda query: query in queries

    def _device_messages(self):
        records = [call.args[0] for call in self.log_handler.handle.call_args_list]
        return [r.getMessage() for r in records if r.name.endswith("core.device")]

    def assertFresh(self):
        self.assertEqual(self.data.attributes["polled_at"], self.clock.now)

    def test_one_failure_is_retried_at_the_next_poll(self):
        for cloud_class in (MeijuCloud, MSmartHomeCloud):
            for error in (None, RuntimeError("boom")):
                with self.subTest(cloud=cloud_class.__name__, error=error):
                    self._setup([MAIN], cloud_class)
                    self.cloud.error = error
                    available = self._poll()
                    self._reject(MAIN)
                    available += self._poll()
                    self._reject()
                    available += self._poll()
                    self.assertFresh()
                    self.assertEqual(available, [True] * 3)
                    self.assertEqual(len(self.cloud.sent), 3)

    def test_unsupported_query_next_to_a_working_one(self):
        self._setup([MAIN, PARTS])
        self._reject(PARTS)
        available = self._poll(24 * HOUR)

        self.assertTrue(all(available))
        self.assertFresh()
        self.assertEqual(len(self.cloud.times(MAIN)), 24 * HOUR)

        times = self.cloud.times(PARTS)
        gaps = [after - before for before, after in zip(times, times[1:])]
        self.assertEqual(gaps[:7], [20, 60, 120, 240, 480, 960, 1920])
        self.assertEqual(set(gaps[7:]), {3600})
        self.assertEqual(len(self._device_messages()), 1)

    def test_only_query_failing_for_long_shows_as_unavailable_until_it_recovers(self):
        self._setup([MAIN])
        self._poll()
        self._reject(MAIN)
        available = self._poll(4 * HOUR)
        limit = coordinator_module.MAX_CONSECUTIVE_POLL_FAILURES
        self.assertEqual(available.index(False), limit - 1)
        self.assertFalse(any(available[limit - 1:]))

        times = self.cloud.times(MAIN)
        gaps = [after - before for before, after in zip(times, times[1:])]
        self.assertEqual(gaps[:5], [20, 20, 60, 120, 240])
        self.assertEqual(set(gaps[5:]), {300})

        self._reject()
        available = self._poll(300 // POLL_INTERVAL)
        self.assertTrue(available[-1])
        self.assertFresh()

        # The back-off starts over: the next single failure costs one poll only.
        self._reject(MAIN)
        self._poll()
        self._reject()
        self.assertEqual(self._poll(), [True])
        self.assertFresh()

    def test_working_query_lost_next_to_an_unsupported_one(self):
        self._setup([MAIN, PARTS])
        self._reject(PARTS)
        self._poll(HOUR)
        self._reject(MAIN, PARTS)
        self.assertFalse(self._poll(HOUR)[-1])
        self._reject(PARTS)
        self.assertTrue(self._poll(300 // POLL_INTERVAL)[-1])
        self.assertFresh()

    def test_device_whose_queries_never_worked_stays_available(self):
        self._setup([MAIN])
        self._reject(MAIN)
        self.assertTrue(all(self._poll(24 * HOUR)))
        self.assertLess(len(self.cloud.sent), 35)

        self._reject()
        self._poll(HOUR)
        self.assertFresh()

    def test_device_without_queries_stays_available(self):
        self._setup([])
        self.assertEqual(self._poll(5), [True] * 5)
        self.assertEqual(self.cloud.sent, [])


if __name__ == "__main__":
    unittest.main()
