"""Offline tests for the read-only Midea cleaning map client/renderer."""

from __future__ import annotations

import asyncio
import base64
import importlib.util
import io
import sys
import unittest
import zlib
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "midea_cleaning_map", ROOT / "core" / "cleaning_map.py"
)
assert SPEC and SPEC.loader
cleaning_map = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = cleaning_map
SPEC.loader.exec_module(cleaning_map)


def whole_payload(pixels: list[int], width: int, height: int) -> str:
    """Build an info_map payload from TOP-DOWN pixels."""
    raw = b"".join(
        bytes(pixels[row * width : (row + 1) * width])
        for row in range(height - 1, -1, -1)
    )
    encoded = base64.b64encode(zlib.compress(raw)).decode("ascii")
    right = 10 + width - 1
    top = 20 + height - 1
    return f"info_map 0 10 20 {right} {top} {encoded}"


def partition_payload(rooms: list[tuple[int, int, int, int, int]]) -> str:
    parts = ["map_zone", "12", "6", "0", "0", "11", "5", str(len(rooms))]
    for room in rooms:
        parts.extend(str(value) for value in room)
    return " ".join(parts)


def track_payload(points: list[tuple[int, int, int]]) -> str:
    raw = ",".join(str(value) for point in points for value in point) + ","
    return base64.b64encode(zlib.compress(raw.encode("ascii"))).decode("ascii")


class RefreshIntervalTests(unittest.TestCase):
    def test_active_statuses_refresh_while_the_robot_moves(self):
        for status in ("work", "auto_clean", "charging"):
            with self.subTest(status=status):
                self.assertEqual(
                    cleaning_map.cleaning_map_refresh_interval(status),
                    timedelta(seconds=20),
                )

    def test_paused_statuses_refresh_more_slowly(self):
        for status in ("clean_pause", "charge_pause"):
            with self.subTest(status=status):
                self.assertEqual(
                    cleaning_map.cleaning_map_refresh_interval(status),
                    timedelta(seconds=60),
                )

    def test_idle_statuses_keep_the_long_interval(self):
        for status in (None, "idle", "unknown_future_status"):
            with self.subTest(status=status):
                self.assertEqual(
                    cleaning_map.cleaning_map_refresh_interval(status),
                    timedelta(minutes=30),
                )


class WholePayloadTests(unittest.TestCase):
    def test_reverses_rows_and_parses_bounds(self) -> None:
        decoded = cleaning_map.parse_whole_payload(whole_payload([1, 2, 3, 4, 5, 6], 3, 2))
        self.assertEqual((decoded.width, decoded.height), (3, 2))
        self.assertEqual((decoded.left, decoded.top), (10, 21))
        self.assertEqual(decoded.pixels, bytes([1, 2, 3, 4, 5, 6]))

    def test_rejects_bad_headers_and_bad_pixels(self) -> None:
        valid = whole_payload([1] * 6, 3, 2)
        invalid = [
            "",
            "map 0 1 2 3 4 5",
            "info_map 0 x 20 12 21 " + valid.rsplit(" ", 1)[1],
            "info_map 0 10 20 12 21 !!!",
            "info_map 0 10 20 12 21 " + base64.b64encode(zlib.compress(b"abc")).decode(),
            "info_map 0 10 20 9 21 " + valid.rsplit(" ", 1)[1],
        ]
        for payload in invalid:
            with self.subTest(payload=payload[:30]):
                with self.assertRaises(cleaning_map.MideaMapError):
                    cleaning_map.parse_whole_payload(payload)

    def test_rejects_oversized_dimensions(self) -> None:
        payload = "info_map 0 0 0 5000 1 " + base64.b64encode(zlib.compress(b"x")).decode()
        with self.assertRaises(cleaning_map.MideaMapError):
            cleaning_map.parse_whole_payload(payload)


class OptionalMetadataTests(unittest.TestCase):
    def test_partition_rooms(self) -> None:
        rooms = cleaning_map.parse_partition_payload(
            partition_payload([(1, 10, 20, 12, 22), (3, 14, 21, 20, 24)])
        )
        self.assertEqual(len(rooms), 2)
        self.assertEqual(rooms[0].room_id, 1)
        self.assertEqual(
            (rooms[0].left, rooms[0].bottom, rooms[0].right, rooms[0].top),
            (10, 20, 12, 22),
        )
        self.assertEqual(rooms[1].room_id, 3)

    def test_partition_ignores_trailing_firmware_field(self) -> None:
        rooms = cleaning_map.parse_partition_payload(
            partition_payload([(1, 10, 20, 12, 22)]) + " compressed-mask"
        )
        self.assertEqual(len(rooms), 1)
        self.assertEqual(rooms[0].room_id, 1)

    def test_empty_partition_is_allowed(self) -> None:
        self.assertEqual(cleaning_map.parse_partition_payload(""), ())
        self.assertEqual(cleaning_map.parse_partition_payload(None), ())

    def test_malformed_partition_is_rejected(self) -> None:
        invalid = [
            "not_map",
            "map_zone 1 2 3 4 5 6 7 1 1 2",
            "map_zone 1 2 3 4 5 6 7 1 1 2 3 4 x",
            partition_payload([(1, 0, 0, 1, 1), (2, 1, 1, 2, 2)])[:-3],
        ]
        for payload in invalid:
            with self.subTest(payload=payload[:30]):
                with self.assertRaises(cleaning_map.MideaMapError):
                    cleaning_map.parse_partition_payload(payload)

    def test_room_names_skip_invalid_entries(self) -> None:
        names = cleaning_map.parse_room_names(
            {"1": " Kitchen ", "2": "  ", "bad": "x", "3": "Hall"}
        )
        self.assertEqual(names, {1: "Kitchen", 3: "Hall"})
        self.assertEqual(cleaning_map.parse_room_names(None), {})


class EnvelopeTests(unittest.TestCase):
    def test_success_and_cloud_error(self) -> None:
        self.assertEqual(
            cleaning_map._extract_success_data({"errorCode": "0", "data": "x"}, "test"),
            "x",
        )
        with self.assertRaisesRegex(cleaning_map.MideaMapError, "cloud error 1001"):
            cleaning_map._extract_success_data(
                {"errorCode": "1001", "msg": "expired"}, "test"
            )
        with self.assertRaises(cleaning_map.MideaMapError):
            cleaning_map._extract_success_data({"errorCode": "0"}, "test")
        with self.assertRaises(cleaning_map.MideaMapError):
            cleaning_map._extract_success_data(["not", "an", "object"], "test")

    def test_floor_name(self) -> None:
        self.assertEqual(cleaning_map.parse_floor_name("  2 этаж  "), "2 этаж")
        self.assertIsNone(cleaning_map.parse_floor_name("  "))
        self.assertIsNone(cleaning_map.parse_floor_name(None))


class TrackPayloadTests(unittest.TestCase):
    def test_parses_triples_and_trailing_comma(self) -> None:
        points = cleaning_map.parse_track_payload(
            track_payload([(10, 25, 0), (11, 24, 50), (12, 23, 190)])
        )
        self.assertEqual(
            points,
            (
                cleaning_map.MapTrackPoint(10, 25, 0),
                cleaning_map.MapTrackPoint(11, 24, 50),
                cleaning_map.MapTrackPoint(12, 23, 190),
            ),
        )

    def test_missing_or_empty_track_is_allowed(self) -> None:
        self.assertEqual(cleaning_map.parse_track_payload(None), ())
        self.assertEqual(cleaning_map.parse_track_payload("  "), ())

    def test_rejects_malformed_track(self) -> None:
        invalid = [
            "not base64!",
            base64.b64encode(zlib.compress(b"10,20")).decode("ascii"),
            base64.b64encode(zlib.compress(b"10,20,thirty")).decode("ascii"),
            base64.b64encode(zlib.compress(b"\xff\xfe")).decode("ascii"),
            [10, 20, 0],
        ]
        for payload in invalid:
            with self.subTest(payload=str(payload)[:30]):
                with self.assertRaises(cleaning_map.MideaMapError):
                    cleaning_map.parse_track_payload(payload)


class OverlayPayloadTests(unittest.TestCase):
    def test_virtual_wall_segments(self) -> None:
        walls = cleaning_map.parse_virtual_walls(
            "line 457 431 457 407 351 304 377 304 1"
        )
        self.assertEqual(
            walls,
            (
                cleaning_map.MapLine(457, 431, 457, 407),
                cleaning_map.MapLine(351, 304, 377, 304),
            ),
        )

    def test_forbidden_zone_rectangles(self) -> None:
        zones = cleaning_map.parse_forbidden_zones(
            "forbid_zone 308 487 345 416 269 390 314 360 1"
        )
        self.assertEqual(
            zones,
            (
                cleaning_map.MapZone(308, 487, 345, 416),
                cleaning_map.MapZone(269, 390, 314, 360),
            ),
        )

    def test_missing_overlay_payloads_are_allowed(self) -> None:
        self.assertEqual(cleaning_map.parse_virtual_walls(None), ())
        self.assertEqual(cleaning_map.parse_forbidden_zones(""), ())
        self.assertEqual(cleaning_map.parse_forbidden_zones(None), ())

    def test_rejects_malformed_overlays(self) -> None:
        invalid_walls = [
            "polygon 1 2 3 4 0",
            "line 1 2 3",
            "line 1 2 3 four 0",
            "line 1 2 3 4 5 6 0",
            ["line", 1, 2, 3, 4],
        ]
        for payload in invalid_walls:
            with self.subTest(payload=str(payload)[:30]):
                with self.assertRaises(cleaning_map.MideaMapError):
                    cleaning_map.parse_virtual_walls(payload)
        for payload in ("line 1 2 3 4 0", "forbid_zone 1 2 3", "forbid_zone x y z w 0"):
            with self.subTest(payload=payload):
                with self.assertRaises(cleaning_map.MideaMapError):
                    cleaning_map.parse_forbidden_zones(payload)


class RendererTests(unittest.TestCase):
    def setUp(self) -> None:
        self.map = cleaning_map.CleaningMap(
            width=10,
            height=6,
            left=10,
            top=25,
            pixels=bytes(
                [1, 1, 1, 1, 100, 100, 100, 100, 99, 170] * 6
            ),
            rooms=(
                cleaning_map.MapRoom(1, 10, 20, 14, 22, "Кухня"),
                cleaning_map.MapRoom(4, 15, 20, 19, 24, "A very long room name"),
            ),
            floor_name="Первый этаж",
        )

    def test_bundled_font_supports_cyrillic(self) -> None:
        font = cleaning_map._load_font(18)
        self.assertEqual(font.getname()[0], "DejaVu Sans")
        self.assertGreater(font.getbbox("Гостиная")[2], 0)

    def test_png_rendering_is_valid_and_deterministic(self) -> None:
        from PIL import Image

        first = cleaning_map.render_cleaning_map_png(self.map)
        second = cleaning_map.render_cleaning_map_png(self.map)
        self.assertEqual(first, second)
        self.assertTrue(first.startswith(b"\x89PNG\r\n\x1a\n"))
        image = Image.open(io.BytesIO(first))
        self.assertEqual(image.format, "PNG")
        self.assertEqual(image.size, (10 * 4 + 48, 6 * 4 + 48 + 26))
        self.assertEqual(image.mode, "RGB")

    def test_top_down_palette_order_and_legacy_pixels(self) -> None:
        from PIL import Image

        test_map = cleaning_map.CleaningMap(
            width=3,
            height=2,
            left=0,
            top=1,
            pixels=bytes([1, 100, 99, 170, 0, 200]),
        )
        image = Image.open(
            io.BytesIO(cleaning_map.render_cleaning_map_png(test_map))
        ).convert("RGB")
        padding = 24
        self.assertEqual(image.getpixel((padding + 2, padding + 2)), (255, 122, 89))
        self.assertEqual(image.getpixel((padding + 6, padding + 2)), (58, 65, 77))
        self.assertEqual(image.getpixel((padding + 10, padding + 2)), (93, 102, 116))
        self.assertEqual(image.getpixel((padding + 2, padding + 6)), (50, 56, 66))
        self.assertEqual(image.getpixel((padding + 6, padding + 6)), (20, 24, 31))
        self.assertEqual(image.getpixel((padding + 10, padding + 6)), (90, 90, 90))

    def test_different_map_changes_png(self) -> None:
        other = cleaning_map.CleaningMap(
            width=self.map.width,
            height=self.map.height,
            left=self.map.left,
            top=self.map.top,
            pixels=bytes([2] * (self.map.width * self.map.height)),
        )
        self.assertNotEqual(
            cleaning_map.render_cleaning_map_png(self.map),
            cleaning_map.render_cleaning_map_png(other),
        )

    def test_overlay_layers_are_drawn_and_extend_the_image(self) -> None:
        from PIL import Image

        base_map = cleaning_map.CleaningMap(
            width=12,
            height=8,
            left=10,
            top=27,
            pixels=bytes([100] * (12 * 8)),
        )
        tracked = cleaning_map.CleaningMap(
            width=12,
            height=8,
            left=10,
            top=27,
            pixels=base_map.pixels,
            track=(
                cleaning_map.MapTrackPoint(10, 27, 0),
                cleaning_map.MapTrackPoint(14, 27, 0),
                cleaning_map.MapTrackPoint(15, 26, 0),
            ),
            forbidden_zones=(cleaning_map.MapZone(16, 26, 19, 23),),
            virtual_walls=(cleaning_map.MapLine(10, 21, 14, 21),),
        )
        base_png = cleaning_map.render_cleaning_map_png(base_map)
        overlay_png = cleaning_map.render_cleaning_map_png(tracked)
        self.assertNotEqual(base_png, overlay_png)
        base_image = Image.open(io.BytesIO(base_png))
        overlay_image = Image.open(io.BytesIO(overlay_png))
        self.assertEqual(overlay_image.height, base_image.height + cleaning_map.LEGEND_HEIGHT)
        self.assertEqual(
            overlay_image.getpixel((24 + 2, 24 + 2)),
            cleaning_map.ROUTE_COLOR,
        )

    def test_service_points_outside_map_are_ignored(self) -> None:
        from PIL import Image

        tracked = cleaning_map.CleaningMap(
            width=self.map.width,
            height=self.map.height,
            left=self.map.left,
            top=self.map.top,
            pixels=self.map.pixels,
            track=(
                cleaning_map.MapTrackPoint(2, 0, 2400),
                cleaning_map.MapTrackPoint(10, 25, 0),
                cleaning_map.MapTrackPoint(14, 24, 10),
            ),
        )
        self.assertEqual(
            cleaning_map.track_points_in_bounds(tracked),
            tracked.track[1:],
        )
        # A service point alone must not add a route legend or extra height.
        base_png = cleaning_map.render_cleaning_map_png(self.map)
        service_only = cleaning_map.CleaningMap(
            width=self.map.width,
            height=self.map.height,
            left=self.map.left,
            top=self.map.top,
            pixels=self.map.pixels,
            rooms=self.map.rooms,
            floor_name=self.map.floor_name,
            track=(cleaning_map.MapTrackPoint(2, 0, 2400),),
        )
        expected = Image.open(
            io.BytesIO(cleaning_map.render_cleaning_map_png(service_only))
        )
        self.assertEqual(expected.height, Image.open(io.BytesIO(base_png)).height)
        self.assertEqual(
            cleaning_map.render_cleaning_map_png(service_only),
            base_png,
        )

    def test_track_is_split_at_large_jumps(self) -> None:
        points = (
            cleaning_map.MapTrackPoint(0, 0, 0),
            cleaning_map.MapTrackPoint(1, 0, 0),
            cleaning_map.MapTrackPoint(10, 0, 0),
            cleaning_map.MapTrackPoint(11, 0, 0),
        )
        self.assertEqual(
            cleaning_map.split_track_segments(points, max_gap=3),
            (points[:2], points[2:]),
        )


class StructuredPayloadTests(unittest.TestCase):
    def test_payload_rle_rooms_track_and_overlays(self) -> None:
        import json

        pixels = bytes(
            [1, 1, 100, 99, 1, 2, 2, 255, 170, 0, 5, 5]
        )
        source = cleaning_map.CleaningMap(
            width=4,
            height=3,
            left=10,
            top=20,
            pixels=pixels,
            rooms=(
                cleaning_map.MapRoom(2, 12, 18, 13, 19, "Кухня"),
                cleaning_map.MapRoom(1, 10, 18, 11, 20),
            ),
            floor_name="Второй этаж",
            track=(
                cleaning_map.MapTrackPoint(10, 20, 0),
                cleaning_map.MapTrackPoint(12, 19, 1),
                cleaning_map.MapTrackPoint(99, 99, 0),
            ),
            virtual_walls=(cleaning_map.MapLine(10, 20, 13, 20),),
            forbidden_zones=(cleaning_map.MapZone(10, 20, 12, 18),),
        )
        payload = cleaning_map.cleaning_map_to_payload(source)
        self.assertEqual(payload["schema"], 1)
        self.assertEqual(
            (payload["width"], payload["height"], payload["left"], payload["top"]),
            (4, 3, 10, 20),
        )
        self.assertEqual(payload["floor_name"], "Второй этаж")
        self.assertEqual(
            payload["cells"],
            [[1, 2], [100, 1], [99, 1], [1, 1], [2, 2], [255, 1], [170, 1], [0, 1], [5, 2]],
        )
        expanded = b"".join(
            bytes([value]) * count for value, count in payload["cells"]
        )
        self.assertEqual(expanded, pixels)
        self.assertEqual([room["id"] for room in payload["rooms"]], [1, 2])
        self.assertEqual(payload["rooms"][0]["label"], "Комната 1")
        self.assertIsNone(payload["rooms"][0]["name"])
        self.assertEqual(payload["rooms"][0]["area"], 3)
        self.assertEqual(payload["rooms"][1]["name"], "Кухня")
        self.assertEqual(payload["rooms"][1]["area"], 2)
        self.assertEqual(payload["rooms"][1]["color"], "#53b5ff")
        self.assertEqual(
            payload["track"], [[10, 20, 0], [12, 19, 1]]
        )
        self.assertEqual(payload["virtual_walls"], [[10, 20, 13, 20]])
        self.assertEqual(payload["forbidden_zones"], [[10, 20, 12, 18]])
        self.assertEqual(json.loads(json.dumps(payload)), payload)

    def test_empty_pixel_grid_is_allowed(self) -> None:
        payload = cleaning_map.cleaning_map_to_payload(
            cleaning_map.CleaningMap(0, 0, 0, 0, b"")
        )
        self.assertEqual(payload["cells"], [])
        self.assertEqual(payload["rooms"], [])


class FakeResponse:
    def __init__(self, payload: object, status: int = 200) -> None:
        self._payload = payload
        self.status = status

    def raise_for_status(self) -> None:
        if self.status >= 400:
            raise RuntimeError(f"HTTP {self.status}")

    async def json(self, **kwargs: object) -> object:
        return self._payload


class FakeSession:
    def __init__(self, responses: dict[str, object]) -> None:
        self.responses = responses
        self.calls: list[dict[str, object]] = []

    async def post(
        self,
        url: str,
        *,
        json: dict[str, object],
        headers: dict[str, str],
        timeout: float,
    ) -> FakeResponse:
        self.calls.append(
            {"url": url, "json": json, "headers": headers, "timeout": timeout}
        )
        if url.endswith(cleaning_map.MAP_WHOLE_PATH):
            key = "m7/map/whole/get"
        elif url.endswith(cleaning_map.MAP_ROOMS_PATH):
            key = "m7/partition/room/get"
        elif url.endswith(cleaning_map.MAP_TRACK_PATH):
            key = "m7/track/whole/get"
        elif url.endswith(cleaning_map.MAP_VIRTUAL_PATH):
            key = "m7/virtual/get"
        elif url.endswith(cleaning_map.MAP_FORBIDDEN_PATH):
            key = "m7/forbidden/get"
        else:
            key = "m7/partition/get"
        response = self.responses[key]
        if isinstance(response, Exception):
            raise response
        if isinstance(response, FakeResponse):
            return response
        return FakeResponse(response)


class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_fetch_merges_optional_metadata(self) -> None:
        base = cleaning_map.get_cleaning_map_base_url("MSmartHome")
        session = FakeSession(
            {
                "m7/map/whole/get": {
                    "errorCode": "0",
                    "floorName": " First floor ",
                    "data": whole_payload([1, 100, 99, 2, 3, 4], 3, 2),
                },
                "m7/partition/get": {
                    "errorCode": "0",
                    "data": partition_payload([(1, 10, 20, 12, 21)]),
                },
                "m7/partition/room/get": {
                    "errorCode": "0",
                    "data": {"1": " Kitchen ", "2": "Hall"},
                },
                "m7/track/whole/get": {
                    "errorCode": "0",
                    "data": track_payload(
                        [(2, 0, 2400), (10, 21, 0), (11, 20, 10)]
                    ),
                },
                "m7/virtual/get": {
                    "errorCode": "0",
                    "data": "line 10 21 12 21 0",
                },
                "m7/forbidden/get": {
                    "errorCode": "0",
                    "data": "forbid_zone 10 20 12 20 0",
                },
            }
        )
        client = cleaning_map.MideaCleaningMapClient(
            session,
            device_id=31885837896298,
            sn8="510vr0w0",
            base_url=cleaning_map.get_cleaning_map_base_url("MSmartHome"),
        )
        result = await client.async_fetch()
        self.assertEqual(result.floor_name, "First floor")
        self.assertEqual(result.pixels, bytes([1, 100, 99, 2, 3, 4]))
        self.assertEqual(len(result.rooms), 1)
        self.assertEqual(result.rooms[0].name, "Kitchen")
        self.assertEqual(
            result.track,
            (
                cleaning_map.MapTrackPoint(10, 21, 0),
                cleaning_map.MapTrackPoint(11, 20, 10),
            ),
        )
        self.assertEqual(
            result.virtual_walls, (cleaning_map.MapLine(10, 21, 12, 21),)
        )
        self.assertEqual(
            result.forbidden_zones, (cleaning_map.MapZone(10, 20, 12, 20),)
        )
        self.assertEqual(len(session.calls), 6)
        self.assertEqual(session.calls[0]["url"], base + cleaning_map.MAP_WHOLE_PATH)
        self.assertEqual(
            session.calls[0]["json"], {"deviceId": "1D00000A8A6A", "index": 0}
        )
        for call in session.calls:
            headers = call["headers"]
            self.assertEqual(headers["X-DEVICE-ID"], "1D00000A8A6A")
            self.assertEqual(headers["X-SN8"], "510VR0W0")
            self.assertEqual(headers["X-Token"], cleaning_map.MAP_API_TOKEN)
            self.assertEqual(len(headers["nonce"]), 32)
            self.assertTrue(headers["X-Timestamp"].isdigit())
            self.assertEqual(call["timeout"], cleaning_map.REQUEST_TIMEOUT)
        for call in session.calls[1:]:
            self.assertEqual(call["json"], {"deviceId": "1D00000A8A6A"})

    async def test_optional_failures_keep_whole_map(self) -> None:
        session = FakeSession(
            {
                "m7/map/whole/get": {
                    "errorCode": "0",
                    "data": whole_payload([1, 2, 3, 4], 2, 2),
                },
                "m7/partition/get": FakeResponse({}, 503),
                "m7/partition/room/get": {
                    "errorCode": "0",
                    "data": {"1": "Kitchen"},
                },
                "m7/track/whole/get": {
                    "errorCode": "0",
                    "data": track_payload([(10, 21, 0), (11, 21, 0)]),
                },
                "m7/virtual/get": {"errorCode": "0"},
                "m7/forbidden/get": FakeResponse({}, 503),
            }
        )
        result = await cleaning_map.MideaCleaningMapClient(
            session,
            device_id=1,
            sn8="X",
            base_url=cleaning_map.get_cleaning_map_base_url("MSmartHome"),
        ).async_fetch()
        self.assertEqual(result.pixels, bytes([1, 2, 3, 4]))
        self.assertEqual(result.rooms, ())
        self.assertIsNone(result.floor_name)
        self.assertEqual(
            result.track,
            (
                cleaning_map.MapTrackPoint(10, 21, 0),
                cleaning_map.MapTrackPoint(11, 21, 0),
            ),
        )
        self.assertEqual(result.virtual_walls, ())
        self.assertEqual(result.forbidden_zones, ())
        self.assertEqual(len(session.calls), 6)

    async def test_whole_failure_is_fatal_and_skips_optional_calls(self) -> None:
        session = FakeSession(
            {
                "m7/map/whole/get": {
                    "errorCode": "401",
                    "msg": "expired",
                },
            }
        )
        with self.assertRaisesRegex(cleaning_map.MideaMapError, "expired"):
            await cleaning_map.MideaCleaningMapClient(
                session,
                device_id=1,
                sn8="X",
                base_url=cleaning_map.get_cleaning_map_base_url("MSmartHome"),
            ).async_fetch()
        self.assertEqual(len(session.calls), 1)

    def test_client_requires_explicit_base_url(self) -> None:
        with self.assertRaises(cleaning_map.MideaMapError):
            cleaning_map.MideaCleaningMapClient(
                FakeSession({}), device_id="1", sn8="X", base_url=""
            )

    def test_module_has_no_hardcoded_default_regional_endpoint(self) -> None:
        source = Path(cleaning_map.__file__).read_text(encoding="utf-8")
        # No hardcoded default regional endpoint constant / default arg.
        self.assertNotIn('API_BASE_URL = "https://api-ru.mzrobo.com"', source)
        self.assertNotIn("base_url: str = API_BASE_URL", source)
        self.assertNotIn("base_url=API_BASE_URL", source)
        # The only RU host appears as an explicit verified mapping value.
        self.assertIn('"MSmartHome": "https://api-ru.mzrobo.com"', source)
        self.assertIn("def get_cleaning_map_base_url(", source)



if __name__ == "__main__":
    unittest.main()
