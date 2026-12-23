"""Read-only cloud map support for Midea robot vacuums.

The map API is separate from the mSmart device protocol.  This module keeps
the protocol parsing, compact data model and PNG rendering independent from
Home Assistant so it can be tested without a running instance.
"""

from __future__ import annotations

import asyncio
import base64
import io
import logging
import math
import secrets
import time
import zlib
from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

_LOGGER = logging.getLogger(__name__)

# Map API is a separate mzrobo service (not the MAS proxy api_url used by the
# cloud session). Only the RU endpoint is verified so far; selection is based on
# the configured cloud type so unsupported regions fail explicitly instead of
# being routed to the wrong region.
CLEANING_MAP_BASE_URLS: dict[str, str] = {
    "MSmartHome": "https://api-ru.mzrobo.com",
    "美的美居": "https://api-ru.mzrobo.com",
}
MAP_API_TOKEN = "c040de61-fe4a-442b-ace2-dcf3ba032a12"
MAP_WHOLE_PATH = "/v1/app2pro/m7/map/whole/get"
MAP_PARTITION_PATH = "/v1/app2pro/m7/partition/get"
MAP_ROOMS_PATH = "/v1/app2pro/m7/partition/room/get"
MAP_TRACK_PATH = "/v1/app2pro/m7/track/whole/get"
MAP_VIRTUAL_PATH = "/v1/app2pro/m7/virtual/get"
MAP_FORBIDDEN_PATH = "/v1/app2pro/m7/forbidden/get"
REQUEST_TIMEOUT = 4.0


class MideaMapError(Exception):
    """Raised when the cloud returns an unusable map response."""


def get_cleaning_map_base_url(cloud_name: str | None) -> str:
    """Return the mzrobo map API base URL for a configured cloud type."""
    if cloud_name:
        base_url = CLEANING_MAP_BASE_URLS.get(cloud_name)
        if base_url:
            return base_url.rstrip("/")
    raise MideaMapError(
        "Cleaning map API endpoint is not configured for cloud type "
        f"{cloud_name!r}. Only verified cloud/region mappings are supported."
    )
MAX_MAP_SIDE = 4096
MAX_TRACK_POINTS = 200_000
TRACK_GAP_LIMIT = 25.0

CLEANING_MAP_IDLE_REFRESH_INTERVAL = timedelta(minutes=30)
CLEANING_MAP_ACTIVE_REFRESH_INTERVAL = timedelta(seconds=20)
CLEANING_MAP_PAUSED_REFRESH_INTERVAL = timedelta(seconds=60)
CLEANING_MAP_ACTIVE_WORK_STATUSES = frozenset({"work", "auto_clean", "charging"})
CLEANING_MAP_PAUSED_WORK_STATUSES = frozenset({"clean_pause", "charge_pause"})


def cleaning_map_refresh_interval(work_status: str | None) -> timedelta:
    """Return the map polling interval for a vacuum work status."""
    if work_status in CLEANING_MAP_ACTIVE_WORK_STATUSES:
        return CLEANING_MAP_ACTIVE_REFRESH_INTERVAL
    if work_status in CLEANING_MAP_PAUSED_WORK_STATUSES:
        return CLEANING_MAP_PAUSED_REFRESH_INTERVAL
    return CLEANING_MAP_IDLE_REFRESH_INTERVAL

# Pixel classes used by the cloud map.
PIXEL_BACKGROUND = 170
PIXEL_UNKNOWN = 0
PIXEL_FREE = 100
PIXEL_WALLS = frozenset({99, 255})
PIXEL_FREE_MAX = 199

ROOM_PALETTE = (
    (255, 122, 89),
    (83, 181, 255),
    (255, 202, 71),
    (126, 214, 130),
    (190, 147, 255),
    (255, 140, 199),
    (107, 221, 199),
    (255, 173, 102),
)

ROUTE_COLOR = (255, 226, 90)
ROUTE_SHADOW = (14, 18, 24)
FORBIDDEN_COLOR = (255, 155, 85)
FORBIDDEN_FILL = (255, 145, 77, 54)
VIRTUAL_WALL_COLOR = (255, 94, 133)
LEGEND_HEIGHT = 26


@dataclass(frozen=True, slots=True)
class MapRoom:
    """A room region from the partition payload (cloud map coordinates)."""

    room_id: int
    left: int
    bottom: int
    right: int
    top: int
    name: str | None = None


@dataclass(frozen=True, slots=True)
class MapTrackPoint:
    """One point of the last cleaning track stored by the cloud."""

    x: int
    y: int
    kind: int


@dataclass(frozen=True, slots=True)
class MapLine:
    """A virtual wall segment in map coordinates."""

    x1: int
    y1: int
    x2: int
    y2: int


@dataclass(frozen=True, slots=True)
class MapZone:
    """A forbidden zone rectangle in map coordinates."""

    x1: int
    y1: int
    x2: int
    y2: int


@dataclass(frozen=True, slots=True)
class CleaningMap:
    """A decoded cleaning map, with pixels stored top-down."""

    width: int
    height: int
    left: int
    top: int
    pixels: bytes
    rooms: tuple[MapRoom, ...] = ()
    floor_name: str | None = None
    track: tuple[MapTrackPoint, ...] = ()
    virtual_walls: tuple[MapLine, ...] = ()
    forbidden_zones: tuple[MapZone, ...] = ()


def _extract_success_data(
    payload: Any, endpoint: str, *, allow_missing: bool = False
) -> Any:
    """Validate a cloud envelope and return its data field."""
    if not isinstance(payload, dict):
        raise MideaMapError(f"{endpoint}: response is not a JSON object")
    code = payload.get("errorCode", payload.get("code"))
    if code is not None and str(code) not in {"0", "OK"}:
        message = payload.get("msg") or payload.get("message") or "unknown error"
        raise MideaMapError(f"{endpoint}: cloud error {code}: {message}")
    data = payload.get("data")
    if data is None and not allow_missing:
        raise MideaMapError(f"{endpoint}: response has no map data")
    return data


def parse_whole_payload(data: Any) -> CleaningMap:
    """Decode ``info_map`` whole-map payload.

    The row order on the wire is bottom-up; ``CleaningMap.pixels`` is always
    top-down.  The dimensions in the header are inclusive coordinates.
    """
    if not isinstance(data, str) or not data.strip():
        raise MideaMapError("whole map: empty payload")
    parts = data.split()
    if len(parts) != 7 or parts[0] != "info_map":
        raise MideaMapError("whole map: unexpected header")
    try:
        left, bottom, right, top = (int(value) for value in parts[2:6])
    except ValueError as err:
        raise MideaMapError("whole map: invalid bounds") from err
    width = right - left + 1
    height = top - bottom + 1
    if width <= 0 or height <= 0:
        raise MideaMapError("whole map: invalid dimensions")
    if width > MAX_MAP_SIDE or height > MAX_MAP_SIDE:
        raise MideaMapError("whole map: dimensions are too large")
    try:
        compressed = base64.b64decode(parts[6], validate=True)
        raw = zlib.decompress(compressed)
    except (ValueError, zlib.error) as err:
        raise MideaMapError("whole map: cannot decode pixels") from err
    if len(raw) != width * height:
        raise MideaMapError(
            f"whole map: pixel count {len(raw)} does not match {width}x{height}"
        )
    pixels = b"".join(
        raw[row * width : (row + 1) * width] for row in range(height - 1, -1, -1)
    )
    return CleaningMap(width=width, height=height, left=left, top=top, pixels=pixels)


def parse_room_names(data: Any) -> dict[int, str]:
    """Parse the room-id to name mapping returned by the cloud."""
    if not isinstance(data, dict):
        return {}
    names: dict[int, str] = {}
    for key, value in data.items():
        if not isinstance(value, str) or not value.strip():
            continue
        try:
            room_id = int(key)
        except (TypeError, ValueError):
            continue
        names[room_id] = value.strip()
    return names


def parse_partition_payload(data: Any) -> tuple[MapRoom, ...]:
    """Parse the room bounds from a ``map_zone`` partition payload.

    Partition data is optional metadata: callers may treat an empty value as
    "no rooms".  A present but malformed value is reported as an error.
    """
    if data is None or (isinstance(data, str) and not data.strip()):
        return ()
    if not isinstance(data, str):
        raise MideaMapError("partition: payload is not text")
    parts = data.split()
    if len(parts) < 8 or parts[0] != "map_zone":
        raise MideaMapError("partition: unexpected header")
    try:
        room_count = int(parts[7])
    except ValueError as err:
        raise MideaMapError("partition: invalid room count") from err
    if room_count < 0 or len(parts) < 8 + room_count * 5:
        raise MideaMapError("partition: room count does not match payload")
    # Current firmware appends an extra compressed mask after the room tuples.
    # It is not needed for labels, so tolerate any trailing token(s).
    rooms: list[MapRoom] = []
    for index in range(room_count):
        start = 8 + index * 5
        try:
            room_id, left, bottom, right, top = (
                int(value) for value in parts[start : start + 5]
            )
        except ValueError as err:
            raise MideaMapError("partition: invalid room bounds") from err
        rooms.append(
            MapRoom(
                room_id=room_id,
                left=left,
                bottom=bottom,
                right=right,
                top=top,
            )
        )
    return tuple(rooms)


def parse_floor_name(value: Any) -> str | None:
    """Normalize the optional floor name returned with the whole map."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None


def parse_track_payload(data: Any) -> tuple[MapTrackPoint, ...]:
    """Decode the cloud track: base64(zlib(CSV triples of x,y,type))."""
    if data is None or (isinstance(data, str) and not data.strip()):
        return ()
    if not isinstance(data, str):
        raise MideaMapError("track: payload is not text")
    try:
        raw = zlib.decompress(base64.b64decode(data.strip(), validate=True))
    except (ValueError, zlib.error) as err:
        raise MideaMapError("track: cannot decode points") from err
    if len(raw) > MAX_TRACK_POINTS * 24:
        raise MideaMapError("track: payload is too large")
    try:
        text = raw.decode("ascii").strip()
    except UnicodeDecodeError as err:
        raise MideaMapError("track: payload is not ASCII text") from err
    if not text:
        return ()
    if text.endswith(","):
        text = text[:-1].rstrip()
    tokens = text.split(",")
    if len(tokens) % 3:
        raise MideaMapError("track: expected x,y,type triples")
    if len(tokens) // 3 > MAX_TRACK_POINTS:
        raise MideaMapError("track: too many points")
    try:
        values = [int(token) for token in tokens]
    except ValueError as err:
        raise MideaMapError("track: point coordinates are not integers") from err
    return tuple(
        MapTrackPoint(x=values[index], y=values[index + 1], kind=values[index + 2])
        for index in range(0, len(values), 3)
    )


def _parse_geometry_prefix(data: Any, prefix: str, label: str) -> list[int]:
    """Return integer geometry values, dropping the trailing map id."""
    if data is None or (isinstance(data, str) and not data.strip()):
        return []
    if not isinstance(data, str):
        raise MideaMapError(f"{label}: payload is not text")
    parts = data.split()
    if not parts or parts[0] != prefix:
        raise MideaMapError(f"{label}: unexpected header")
    try:
        values = [int(token) for token in parts[1:]]
    except ValueError as err:
        raise MideaMapError(f"{label}: geometry values are not integers") from err
    if len(values) % 4 == 1:
        values = values[:-1]  # final token is the map index, not geometry
    elif len(values) % 4 != 0:
        raise MideaMapError(f"{label}: geometry must be x,y pairs")
    return values


def parse_virtual_walls(data: Any) -> tuple[MapLine, ...]:
    """Decode ``line x1 y1 x2 y2 ... <map-id>`` virtual wall segments."""
    values = _parse_geometry_prefix(data, "line", "virtual walls")
    return tuple(
        MapLine(
            x1=values[index],
            y1=values[index + 1],
            x2=values[index + 2],
            y2=values[index + 3],
        )
        for index in range(0, len(values), 4)
    )


def parse_forbidden_zones(data: Any) -> tuple[MapZone, ...]:
    """Decode ``forbid_zone x1 y1 x2 y2 ... <map-id>`` rectangles."""
    values = _parse_geometry_prefix(data, "forbid_zone", "forbidden zones")
    return tuple(
        MapZone(
            x1=values[index],
            y1=values[index + 1],
            x2=values[index + 2],
            y2=values[index + 3],
        )
        for index in range(0, len(values), 4)
    )


class MideaCleaningMapClient:
    """Small read-only client for the Midea robot-vacuum map endpoints."""

    def __init__(
        self,
        session: Any,
        *,
        device_id: int | str,
        sn8: str,
        base_url: str,
        timeout: float = REQUEST_TIMEOUT,
    ) -> None:
        if not base_url:
            raise MideaMapError(
                "Cleaning map API base URL is required (resolved from cloud type)."
            )
        self._session = session
        self._device_id = self._format_device_id(device_id)
        self._sn8 = str(sn8 or "").upper()
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    @property
    def base_url(self) -> str:
        """Configured mzrobo map API base URL."""
        return self._base_url

    @staticmethod
    def _format_device_id(device_id: int | str) -> str:
        try:
            return f"{int(device_id):X}"
        except (TypeError, ValueError):
            return str(device_id).strip().upper()

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Cache-Control": "no-cache",
            "X-Timestamp": str(int(time.time() * 1000)),
            "X-Token": MAP_API_TOKEN,
            "X-DEVICE-ID": self._device_id,
            "X-SN8": self._sn8,
            "x-obm": "true",
            "nonce": secrets.token_hex(16),
            "User-Agent": "Mozilla/5.0",
        }

    async def _post(self, path: str, body: dict[str, Any]) -> Any:
        async with asyncio.timeout(self._timeout):
            response = await self._session.post(
                self._base_url + path,
                json=body,
                headers=self._headers(),
                timeout=self._timeout,
            )
            response.raise_for_status()
            return await response.json(content_type=None)

    async def _fetch_whole(self) -> CleaningMap:
        payload = await self._post(
            MAP_WHOLE_PATH, {"deviceId": self._device_id, "index": 0}
        )
        data = _extract_success_data(payload, "whole map")
        result = parse_whole_payload(data)
        floor_name = parse_floor_name(payload.get("floorName"))
        return CleaningMap(
            width=result.width,
            height=result.height,
            left=result.left,
            top=result.top,
            pixels=result.pixels,
            floor_name=floor_name,
        )

    async def _fetch_partition(self) -> tuple[MapRoom, ...]:
        payload = await self._post(
            MAP_PARTITION_PATH, {"deviceId": self._device_id}
        )
        data = _extract_success_data(payload, "partition")
        return parse_partition_payload(data)

    async def _fetch_room_names(self) -> dict[int, str]:
        payload = await self._post(MAP_ROOMS_PATH, {"deviceId": self._device_id})
        data = _extract_success_data(payload, "rooms")
        return parse_room_names(data)

    async def _fetch_track(self) -> tuple[MapTrackPoint, ...]:
        payload = await self._post(MAP_TRACK_PATH, {"deviceId": self._device_id})
        data = _extract_success_data(payload, "track", allow_missing=True)
        return parse_track_payload(data)

    async def _fetch_virtual_walls(self) -> tuple[MapLine, ...]:
        payload = await self._post(MAP_VIRTUAL_PATH, {"deviceId": self._device_id})
        data = _extract_success_data(payload, "virtual walls", allow_missing=True)
        return parse_virtual_walls(data)

    async def _fetch_forbidden_zones(self) -> tuple[MapZone, ...]:
        payload = await self._post(MAP_FORBIDDEN_PATH, {"deviceId": self._device_id})
        data = _extract_success_data(payload, "forbidden zones", allow_missing=True)
        return parse_forbidden_zones(data)

    async def async_fetch(self) -> CleaningMap:
        """Fetch a map; failures of optional layers only drop those layers."""
        whole = await self._fetch_whole()
        results = await asyncio.gather(
            self._fetch_partition(),
            self._fetch_room_names(),
            self._fetch_track(),
            self._fetch_virtual_walls(),
            self._fetch_forbidden_zones(),
            return_exceptions=True,
        )
        optional: list[Any] = []
        labels = (
            "partition",
            "room names",
            "track",
            "virtual walls",
            "forbidden zones",
        )
        for label, result in zip(labels, results):
            if isinstance(result, BaseException):
                if isinstance(result, asyncio.CancelledError):
                    raise result
                _LOGGER.debug("Midea cleaning map: optional %s unavailable: %s", label, result)
                optional.append(None)
                continue
            optional.append(result)
        rooms: tuple[MapRoom, ...] = optional[0] or ()
        names: dict[int, str] = optional[1] or {}
        track: tuple[MapTrackPoint, ...] = optional[2] or ()
        virtual_walls: tuple[MapLine, ...] = optional[3] or ()
        forbidden_zones: tuple[MapZone, ...] = optional[4] or ()
        if rooms and names:
            rooms = tuple(
                MapRoom(
                    room_id=room.room_id,
                    left=room.left,
                    bottom=room.bottom,
                    right=room.right,
                    top=room.top,
                    name=names.get(room.room_id),
                )
                for room in rooms
            )
        right = whole.left + whole.width - 1
        bottom = whole.top - whole.height + 1
        track = tuple(
            point
            for point in track
            if whole.left <= point.x <= right and bottom <= point.y <= whole.top
        )
        return CleaningMap(
            width=whole.width,
            height=whole.height,
            left=whole.left,
            top=whole.top,
            pixels=whole.pixels,
            rooms=rooms,
            floor_name=whole.floor_name,
            track=track,
            virtual_walls=virtual_walls,
            forbidden_zones=forbidden_zones,
        )


@lru_cache(maxsize=1)
def _bundled_font_bytes() -> bytes | None:
    """Decode the bundled Cyrillic-capable font shipped with the integration."""
    path = Path(__file__).resolve().parent.parent / "fonts" / "DejaVuSans.ttf.gz.b64"
    try:
        return zlib.decompress(base64.b64decode(path.read_bytes()))
    except Exception as err:  # Missing/corrupt asset must not break map rendering.
        _LOGGER.warning("Midea cleaning map: bundled font unavailable: %s", err)
        return None


def _load_font(size: int):
    """Load the bundled TrueType font, falling back to system/Pillow fonts."""
    from PIL import ImageFont

    data = _bundled_font_bytes()
    if data:
        try:
            return ImageFont.truetype(io.BytesIO(data), size)
        except OSError as err:
            _LOGGER.warning("Midea cleaning map: bundled font unusable: %s", err)
    for candidate in (
        "DejaVuSans.ttf",
        "arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    ):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def _fit_label(draw: Any, text: str, font: Any, max_width: int) -> str:
    if draw.textlength(text, font=font) <= max_width:
        return text
    shortened = text
    while len(shortened) > 1 and draw.textlength(shortened + "…", font=font) > max_width:
        shortened = shortened[:-1]
    return shortened.rstrip() + "…"


def track_points_in_bounds(map_data: CleaningMap) -> tuple[MapTrackPoint, ...]:
    """Drop service points outside the map area from the cloud track."""
    right = map_data.left + map_data.width - 1
    bottom = map_data.top - map_data.height + 1
    return tuple(
        point
        for point in map_data.track
        if map_data.left <= point.x <= right and bottom <= point.y <= map_data.top
    )


def split_track_segments(
    points: tuple[MapTrackPoint, ...], max_gap: float = TRACK_GAP_LIMIT
) -> tuple[tuple[MapTrackPoint, ...], ...]:
    """Split the saved track at jumps to avoid drawing a line across the map."""
    segments: list[tuple[MapTrackPoint, ...]] = []
    current: list[MapTrackPoint] = []
    for point in points:
        if current and math.hypot(
            point.x - current[-1].x, point.y - current[-1].y
        ) > max_gap:
            if len(current) > 1:
                segments.append(tuple(current))
            current = []
        current.append(point)
    if len(current) > 1:
        segments.append(tuple(current))
    return tuple(segments)


def cleaning_map_to_payload(map_data: CleaningMap) -> dict[str, Any]:
    """Serialize a decoded map for the interactive Home Assistant card.

    The pixel grid is run-length encoded; the frontend expands it back to a
    one-byte-per-cell mask and uses the room ids for hit-testing.  Geometry is
    kept in cloud map coordinates so the card can share one transform for the
    map, room labels and overlay layers.
    """
    runs: list[list[int]] = []
    if map_data.pixels:
        previous = map_data.pixels[0]
        count = 0
        for value in map_data.pixels:
            if value == previous:
                count += 1
                continue
            runs.append([previous, count])
            previous = value
            count = 1
        runs.append([previous, count])

    areas = [0] * 99
    for value in map_data.pixels:
        if 1 <= value <= 98:
            areas[value] += 1

    rooms = []
    for room in sorted(map_data.rooms, key=lambda item: item.room_id):
        color = ROOM_PALETTE[(room.room_id - 1) % len(ROOM_PALETTE)]
        rooms.append(
            {
                "id": room.room_id,
                "name": room.name,
                "label": room.name or f"Комната {room.room_id}",
                "color": "#%02x%02x%02x" % color,
                "left": room.left,
                "bottom": room.bottom,
                "right": room.right,
                "top": room.top,
                "area": areas[room.room_id] if 1 <= room.room_id <= 98 else 0,
            }
        )

    return {
        "schema": 1,
        "width": map_data.width,
        "height": map_data.height,
        "left": map_data.left,
        "top": map_data.top,
        "floor_name": map_data.floor_name,
        "cells": runs,
        "rooms": rooms,
        "track": [
            [point.x, point.y, point.kind]
            for point in track_points_in_bounds(map_data)
        ],
        "virtual_walls": [
            [wall.x1, wall.y1, wall.x2, wall.y2]
            for wall in map_data.virtual_walls
        ],
        "forbidden_zones": [
            [zone.x1, zone.y1, zone.x2, zone.y2]
            for zone in map_data.forbidden_zones
        ],
    }


def render_cleaning_map_png(map_data: CleaningMap) -> bytes:
    """Render a decoded map as a deterministic PNG for Home Assistant."""
    from PIL import Image, ImageDraw

    scale = 4
    padding = 24
    footer_height = 26
    width, height = map_data.width, map_data.height
    background = (20, 24, 31)
    track_points = track_points_in_bounds(map_data)
    has_legend = bool(
        track_points or map_data.virtual_walls or map_data.forbidden_zones
    )
    legend_height = LEGEND_HEIGHT if has_legend else 0
    canvas_width = width * scale + padding * 2
    canvas_height = (
        height * scale + padding * 2 + footer_height + legend_height
    )

    # Build the one-pixel-per-cell image first, then scale it without blur.
    cells = bytearray(width * height * 3)
    background_bytes = bytes(background)
    wall_color = bytes((93, 102, 116))
    free_color = bytes((58, 65, 77))
    other_color = bytes((90, 90, 90))
    for index, value in enumerate(map_data.pixels):
        if value == PIXEL_UNKNOWN:
            color = background_bytes
        elif value == PIXEL_BACKGROUND:
            color = bytes((50, 56, 66))
        elif value in PIXEL_WALLS:
            color = wall_color
        elif 1 <= value <= 98:
            color = bytes(ROOM_PALETTE[(value - 1) % len(ROOM_PALETTE)])
        elif PIXEL_FREE <= value <= PIXEL_FREE_MAX:
            color = free_color
        else:
            color = other_color
        offset = index * 3
        cells[offset : offset + 3] = color

    base = Image.frombytes("RGB", (width, height), bytes(cells))
    base = base.resize((width * scale, height * scale), Image.Resampling.NEAREST)
    image = Image.new("RGB", (canvas_width, canvas_height), background)
    image.paste(base, (padding, padding))
    draw = ImageDraw.Draw(image)
    font = _load_font(18)

    def to_pixel(world_x: float, world_y: float) -> tuple[float, float]:
        return (
            padding + (world_x - map_data.left + 0.5) * scale,
            padding + (map_data.top - world_y + 0.5) * scale,
        )

    if has_legend:
        overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        for zone in map_data.forbidden_zones:
            left_x, top_y = to_pixel(
                min(zone.x1, zone.x2), max(zone.y1, zone.y2)
            )
            right_x, bottom_y = to_pixel(
                max(zone.x1, zone.x2), min(zone.y1, zone.y2)
            )
            overlay_draw.rectangle(
                (left_x, top_y, right_x, bottom_y),
                fill=FORBIDDEN_FILL,
                outline=FORBIDDEN_COLOR,
                width=3,
            )

        segments = split_track_segments(track_points)
        for segment in segments:
            points = [to_pixel(point.x, point.y) for point in segment]
            overlay_draw.line(
                points, fill=(*ROUTE_SHADOW, 230), width=7, joint="curve"
            )
        for segment in segments:
            points = [to_pixel(point.x, point.y) for point in segment]
            overlay_draw.line(
                points, fill=(*ROUTE_COLOR, 255), width=3, joint="curve"
            )
        if track_points and not segments:
            for point in track_points:
                x, y = to_pixel(point.x, point.y)
                overlay_draw.ellipse(
                    (x - 3, y - 3, x + 3, y + 3), fill=ROUTE_COLOR
                )

        for wall in map_data.virtual_walls:
            points = [
                to_pixel(wall.x1, wall.y1),
                to_pixel(wall.x2, wall.y2),
            ]
            overlay_draw.line(
                points, fill=(*ROUTE_SHADOW, 230), width=7
            )
        for wall in map_data.virtual_walls:
            points = [
                to_pixel(wall.x1, wall.y1),
                to_pixel(wall.x2, wall.y2),
            ]
            overlay_draw.line(
                points, fill=(*VIRTUAL_WALL_COLOR, 255), width=3
            )
        image = Image.alpha_composite(
            image.convert("RGBA"), overlay
        ).convert("RGB")
        draw = ImageDraw.Draw(image)

    map_bottom = padding + height * scale
    for room in map_data.rooms:
        if not room.name:
            continue
        center_x, center_y = to_pixel(
            (room.left + room.right) / 2, (room.bottom + room.top) / 2
        )
        if not (padding <= center_x <= padding + width * scale):
            continue
        if not (padding <= center_y <= map_bottom):
            continue
        room_width = max(1, room.right - room.left + 1) * scale
        label = _fit_label(draw, room.name, font, max(40, room_width - 14))
        box = draw.textbbox((0, 0), label, font=font)
        text_width, text_height = box[2] - box[0], box[3] - box[1]
        draw.rounded_rectangle(
            (
                center_x - text_width / 2 - 5,
                center_y - text_height / 2 - 3,
                center_x + text_width / 2 + 5,
                center_y + text_height / 2 + 3,
            ),
            radius=6,
            fill=background,
        )
        draw.text(
            (center_x - text_width / 2 - box[0], center_y - text_height / 2 - box[1]),
            label,
            font=font,
            fill=(245, 247, 250),
        )

    if has_legend:
        legend_font = _load_font(12)
        legend_y = map_bottom + 4
        legend_mid = legend_y + 9
        cursor = padding
        if track_points:
            draw.line(
                [(cursor, legend_mid), (cursor + 24, legend_mid)],
                fill=ROUTE_SHADOW,
                width=7,
            )
            draw.line(
                [(cursor, legend_mid), (cursor + 24, legend_mid)],
                fill=ROUTE_COLOR,
                width=3,
            )
            cursor += 32
            label = "Маршрут (последний сохранённый)"
            draw.text(
                (cursor, legend_y),
                label,
                font=legend_font,
                fill=(210, 218, 228),
            )
            cursor += int(draw.textlength(label, font=legend_font)) + 20
        if map_data.forbidden_zones:
            draw.rounded_rectangle(
                (cursor, legend_mid - 6, cursor + 24, legend_mid + 6),
                radius=3,
                fill=(*FORBIDDEN_COLOR, 150),
                outline=FORBIDDEN_COLOR,
                width=2,
            )
            cursor += 32
            label = "Запретные зоны"
            draw.text(
                (cursor, legend_y),
                label,
                font=legend_font,
                fill=(210, 218, 228),
            )
            cursor += int(draw.textlength(label, font=legend_font)) + 20
        if map_data.virtual_walls:
            draw.line(
                [(cursor, legend_mid), (cursor + 24, legend_mid)],
                fill=ROUTE_SHADOW,
                width=7,
            )
            draw.line(
                [(cursor, legend_mid), (cursor + 24, legend_mid)],
                fill=VIRTUAL_WALL_COLOR,
                width=3,
            )
            cursor += 32
            label = "Виртуальные стены"
            draw.text(
                (cursor, legend_y),
                label,
                font=legend_font,
                fill=(210, 218, 228),
            )

    footer_parts: list[str] = []
    if map_data.floor_name:
        footer_parts.append(map_data.floor_name)
    if track_points:
        footer_parts.append(f"точек маршрута: {len(track_points)}")
    if map_data.forbidden_zones:
        footer_parts.append(f"запретных зон: {len(map_data.forbidden_zones)}")
    if map_data.virtual_walls:
        footer_parts.append(f"виртуальных стен: {len(map_data.virtual_walls)}")
    if footer_parts:
        footer_font = _load_font(11)
        draw.text(
            (padding, map_bottom + legend_height + 5),
            " · ".join(footer_parts),
            font=footer_font,
            fill=(170, 181, 196),
        )

    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()
