/**
 * Midea Cleaning Map Card for Home Assistant.
 *
 * A dependency-free Lit-free custom element: the pixel grid is drawn on a
 * canvas, rooms stay accessible as real buttons, and all geometry is rendered
 * from the structured `midea_auto_cloud.get_cleaning_map` service response.
 */

const CARD_TAG = "midea-cleaning-map-card";
const CARD_VERSION = "1.1.0";
const MIN_ZOOM = 1;
const MAX_ZOOM = 6;
const TRACK_GAP_LIMIT = 25;
const ROOM_FALLBACK = [
  "#ff7a59",
  "#53b5ff",
  "#ffca47",
  "#7ed682",
  "#be93ff",
  "#ff8cc7",
  "#6bddc7",
  "#ffad66",
];

const MAP_COLORS = {
  background: [20, 24, 31],
  floor: [50, 56, 66],
  wall: [93, 102, 116],
  free: [58, 65, 77],
  other: [90, 90, 90],
  neutralRoom: [83, 94, 108],
  route: "#ffe25a",
  routeShadow: "rgba(14, 18, 24, 0.9)",
  forbiddenFill: "rgba(255, 145, 77, 0.21)",
  forbidden: "#ff9b55",
  walls: "#ff5e85",
  wallShadow: "rgba(14, 18, 24, 0.82)",
};

const VACUUM_STATES = {
  cleaning: "Убирает",
  docked: "На базе",
  paused: "Пауза",
  idle: "Ожидает",
  returning: "Возвращается",
  error: "Ошибка",
  unavailable: "Недоступен",
  unknown: "Нет данных",
};

const ROBOT_MARKER_TONES = {
  cleaning: "cleaning",
  returning: "returning",
  paused: "paused",
  docked: "docked",
  error: "error",
};

const NUMBER_FORMAT = new Intl.NumberFormat("ru-RU");

function plural(n, one, few, many) {
  const mod10 = n % 10;
  const mod100 = n % 100;
  if (mod10 === 1 && mod100 !== 11) return one;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few;
  return many;
}

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function parseHexColor(value, fallback = [128, 128, 128]) {
  if (typeof value !== "string") return fallback;
  const match = /^#?([0-9a-f]{6})$/i.exec(value.trim());
  if (!match) return fallback;
  const number = Number.parseInt(match[1], 16);
  return [(number >> 16) & 255, (number >> 8) & 255, number & 255];
}

function roomShare(room, totalArea) {
  if (!totalArea || !room.area) return 0;
  return (room.area / totalArea) * 100;
}

function formatShare(share) {
  if (share > 0 && share < 1) return "<1%";
  if (share > 99 && share < 100) return "99%";
  return `${Math.round(share)}%`;
}

function formatRoomCount(count) {
  return `${count} ${plural(count, "комната", "комнаты", "комнат")}`;
}

function formatCellCount(count) {
  return `${NUMBER_FORMAT.format(count)} ${plural(
    count,
    "клетка",
    "клетки",
    "клеток"
  )}`;
}

function formatUpdated(iso, now = new Date()) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const time = date.toLocaleTimeString("ru-RU", {
    hour: "2-digit",
    minute: "2-digit",
  });
  if (date.toDateString() === now.toDateString()) {
    return `Обновлено в ${time}`;
  }
  const day = date.toLocaleDateString("ru-RU", {
    day: "numeric",
    month: "short",
  });
  return `Обновлено ${day} в ${time}`;
}

function vacuumStatus(state) {
  if (!state) return "Нет данных";
  return VACUUM_STATES[state] || state;
}

function robotMarkerInfo(state) {
  const tone = ROBOT_MARKER_TONES[state] || "idle";
  return {
    tone,
    status: vacuumStatus(state),
    moving: tone === "cleaning" || tone === "returning",
  };
}

function lastTrackPoint(map) {
  const track = Array.isArray(map?.track) ? map.track : [];
  for (let index = track.length - 1; index >= 0; index -= 1) {
    const point = track[index];
    if (
      Array.isArray(point) &&
      point.length >= 2 &&
      Number.isFinite(Number(point[0])) &&
      Number.isFinite(Number(point[1]))
    ) {
      return [Number(point[0]), Number(point[1])];
    }
  }
  return null;
}

const TEMPLATE = `
  <style>
    :host {
      display: block;
      --cm-accent: var(--primary-color, #4da3ff);
      --cm-line: var(--divider-color, rgba(127, 127, 127, 0.24));
      --cm-muted: var(--secondary-text-color, #9aa2ae);
      --cm-text: var(--primary-text-color, #e8ecf2);
    }

    * { box-sizing: border-box; }
    [hidden] { display: none !important; }
    button { font-family: inherit; }
    button:focus-visible {
      outline: 2px solid var(--cm-accent);
      outline-offset: 2px;
    }

    ha-card {
      overflow: hidden;
      color: var(--cm-text);
      border-radius: var(--ha-card-border-radius, 20px);
    }

    .shell {
      position: relative;
      display: flex;
      flex-direction: column;
      gap: 16px;
      width: 100%;
      max-width: 1240px;
      margin: 0 auto;
      padding: 21px clamp(14px, 2.2vw, 26px) 16px;
    }

    .shell::before {
      content: "";
      position: absolute;
      inset: 0 0 auto 0;
      height: 3px;
      pointer-events: none;
      background: linear-gradient(90deg, var(--cm-accent), transparent 55%);
      opacity: 0.65;
    }

    .head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      flex-wrap: wrap;
    }

    .head-left {
      display: flex;
      align-items: center;
      gap: 13px;
      min-width: 0;
    }

    .logo {
      display: grid;
      place-items: center;
      width: 47px;
      height: 47px;
      flex: none;
      border-radius: 14px;
      border: 1px solid color-mix(in srgb, var(--cm-accent) 24%, transparent);
      background: color-mix(in srgb, var(--cm-accent) 18%, transparent);
      color: var(--cm-accent);
    }

    .logo svg { width: 26px; height: 26px; }

    .headings { min-width: 0; }

    .title {
      margin: 0;
      font-size: 20px;
      font-weight: 650;
      line-height: 1.15;
      letter-spacing: -0.01em;
    }

    .subtitle {
      margin: 4px 0 0;
      font-size: 13px;
      line-height: 1.35;
      color: var(--cm-muted);
    }

    .head-right {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      min-width: 0;
    }

    .robot-tabs {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }

    .robot-tab {
      display: flex;
      align-items: center;
      gap: 9px;
      min-width: 0;
      padding: 7px 13px 7px 9px;
      border: 1px solid var(--cm-line);
      border-radius: 14px;
      background: transparent;
      color: var(--cm-text);
      text-align: left;
      cursor: pointer;
      transition: background 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease;
    }

    .robot-tab:hover { background: rgba(127, 127, 127, 0.09); }

    .robot-tab.active {
      border-color: var(--cm-accent);
      background: color-mix(in srgb, var(--cm-accent) 13%, transparent);
      box-shadow: 0 0 0 1px var(--cm-accent);
    }

    .bot-glyph {
      display: grid;
      place-items: center;
      width: 30px;
      height: 30px;
      flex: none;
      border-radius: 10px;
      background: rgba(127, 127, 127, 0.12);
      color: var(--cm-muted);
    }

    .robot-tab.active .bot-glyph {
      background: color-mix(in srgb, var(--cm-accent) 23%, transparent);
      color: var(--cm-accent);
    }

    .bot-glyph svg { width: 20px; height: 20px; }

    .bot-copy { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
    .bot-name { font-size: 14px; font-weight: 600; line-height: 1.25; }

    .bot-meta {
      display: flex;
      align-items: center;
      gap: 5px;
      font-size: 11px;
      line-height: 1.25;
      color: var(--cm-muted);
      white-space: nowrap;
    }

    .bot-meta .dot-sep { opacity: 0.5; }
    .bot-battery.low { color: #ff9b55; }

    .icon-btn {
      display: grid;
      place-items: center;
      width: 40px;
      height: 40px;
      padding: 0;
      flex: none;
      border: 1px solid var(--cm-line);
      border-radius: 12px;
      background: transparent;
      color: var(--cm-muted);
      cursor: pointer;
      transition: background 0.15s ease, color 0.15s ease;
    }

    .icon-btn:hover:not(:disabled) {
      background: rgba(127, 127, 127, 0.1);
      color: var(--cm-text);
    }

    .icon-btn:disabled { opacity: 0.55; cursor: default; }
    .icon-btn svg { width: 20px; height: 20px; }
    .icon-btn.loading svg { animation: cm-spin 1s linear infinite; }

    .content {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 244px;
      gap: 16px;
      align-items: start;
    }

    .map-panel { display: flex; flex-direction: column; gap: 11px; min-width: 0; }

    .viewport {
      position: relative;
      height: clamp(340px, 56vh, 610px);
      overflow: hidden;
      border-radius: 18px;
      border: 1px solid rgba(255, 255, 255, 0.06);
      background:
        radial-gradient(circle at 1px 1px, rgba(255, 255, 255, 0.07) 1px, transparent 0) 0 0 / 19px 19px,
        radial-gradient(circle at 50% 20%, #1e2835 0, #14181f 64%);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
      user-select: none;
      -webkit-user-select: none;
    }

    .map-canvas {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      display: block;
      touch-action: pan-y;
      outline: none;
    }

    .labels {
      position: absolute;
      inset: 0;
      overflow: hidden;
      pointer-events: none;
      z-index: 1;
    }

    .rooms-off .labels { display: none; }

    /* Last known position: a compact beacon above the room labels. */
    .robot-marker {
      --robot-accent: #a9b8ca;
      position: absolute;
      left: 0;
      top: 0;
      z-index: 2;
      width: 0;
      height: 0;
      pointer-events: none;
      will-change: transform;
    }

    .robot-marker[data-tone="cleaning"] { --robot-accent: #5ce1ff; }
    .robot-marker[data-tone="returning"] { --robot-accent: #ffb454; }
    .robot-marker[data-tone="paused"] { --robot-accent: #ffd166; }
    .robot-marker[data-tone="docked"] { --robot-accent: #7ee39a; }
    .robot-marker[data-tone="error"] { --robot-accent: #ff8484; }

    .robot-beacon {
      position: absolute;
      left: 0;
      top: 0;
      display: grid;
      place-items: center;
      width: 34px;
      height: 34px;
      border: 2px solid var(--robot-accent);
      border-radius: 50%;
      background: #0b121c;
      color: #f6fbff;
      box-shadow:
        0 0 0 4px rgba(8, 13, 21, 0.66),
        0 0 0 5.5px var(--robot-accent),
        0 8px 20px rgba(0, 0, 0, 0.56);
      transform: translate(-50%, -50%);
    }

    .robot-beacon svg {
      display: block;
      width: 22px;
      height: 22px;
    }

    .robot-marker.is-moving .robot-beacon::after {
      content: "";
      position: absolute;
      inset: -11px;
      border: 2px solid var(--robot-accent);
      border-radius: 50%;
      animation: cm-robot-ping 1.8s ease-out infinite;
    }

    @keyframes cm-robot-ping {
      0% { transform: scale(0.76); opacity: 0.82; }
      75% { opacity: 0.1; }
      100% { transform: scale(1.62); opacity: 0; }
    }

    .robot-tag {
      position: absolute;
      left: 0;
      top: 0;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 5px 9px;
      border: 1px solid var(--robot-accent);
      border-radius: 9px;
      background: rgba(8, 13, 21, 0.94);
      color: #f7fbff;
      font-size: 12px;
      font-weight: 650;
      line-height: 1.25;
      white-space: nowrap;
      box-shadow: 0 5px 16px rgba(0, 0, 0, 0.44);
      transform: translate(-50%, calc(-100% - 26px));
      will-change: transform;
    }

    .robot-marker.below .robot-tag {
      transform: translate(-50%, 26px);
    }

    .robot-tag .robot-status { color: var(--robot-accent); }
    .robot-tag .robot-dot-sep { opacity: 0.5; }

    .room-label {
      position: absolute;
      left: 0;
      top: 0;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      max-width: min(210px, 56vw);
      padding: 4px 9px;
      border-radius: 8px;
      border: 1px solid rgba(255, 255, 255, 0.13);
      background: rgba(12, 16, 23, 0.82);
      color: #f4f7fb;
      font-size: 12.5px;
      font-weight: 550;
      line-height: 1.25;
      white-space: nowrap;
      overflow: hidden;
      pointer-events: auto;
      cursor: pointer;
      will-change: transform;
      transition: background 0.14s ease, border-color 0.14s ease, color 0.14s ease, opacity 0.14s ease;
      backdrop-filter: blur(6px);
      box-shadow: 0 2px 9px rgba(0, 0, 0, 0.32);
    }

    .room-label .label-text {
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .room-label .room-dot { width: 7px; height: 7px; }

    .room-label:hover,
    .room-label.hover {
      border-color: rgba(255, 255, 255, 0.55);
      background: rgba(27, 34, 46, 0.95);
    }

    .room-label.selected {
      border-color: #ffffff;
      background: #f5f8fc;
      color: #14181f;
      box-shadow: 0 3px 14px rgba(0, 0, 0, 0.45);
    }

    .has-selection .room-label:not(.selected):not(.hover):not(:focus-visible) {
      opacity: 0.66;
    }

    .tooltip {
      position: absolute;
      left: 0;
      top: 0;
      z-index: 3;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      max-width: min(250px, 80%);
      padding: 6px 10px;
      border-radius: 9px;
      border: 1px solid rgba(255, 255, 255, 0.13);
      background: rgba(10, 14, 21, 0.94);
      color: #f5f7fb;
      font-size: 12px;
      font-weight: 500;
      line-height: 1.25;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      pointer-events: none;
      box-shadow: 0 6px 18px rgba(0, 0, 0, 0.38);
    }

    .tooltip .room-dot { width: 7px; height: 7px; }
    .tooltip-text { overflow: hidden; text-overflow: ellipsis; }

    .map-state {
      position: absolute;
      inset: 0;
      z-index: 4;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 10px;
      padding: 26px;
      text-align: center;
      background: rgba(20, 24, 31, 0.78);
      color: #ecf2f9;
      backdrop-filter: blur(3px);
    }

    .spinner {
      width: 27px;
      height: 27px;
      border-radius: 50%;
      border: 3px solid rgba(255, 255, 255, 0.17);
      border-top-color: #7cc4ff;
      animation: cm-spin 0.9s linear infinite;
    }

    .state-title { font-size: 15px; font-weight: 600; }
    .state-detail {
      max-width: 440px;
      color: #a9b4c4;
      font-size: 12.5px;
      line-height: 1.45;
      overflow-wrap: anywhere;
    }

    .retry-btn {
      margin-top: 4px;
      padding: 7px 16px;
      border: 1px solid rgba(255, 255, 255, 0.22);
      border-radius: 10px;
      background: rgba(255, 255, 255, 0.1);
      color: #f5f8fc;
      font-size: 13px;
      cursor: pointer;
    }

    .retry-btn:hover { background: rgba(255, 255, 255, 0.17); }

    .zoom-tools {
      position: absolute;
      right: 12px;
      bottom: 12px;
      z-index: 2;
      display: flex;
      align-items: center;
      gap: 1px;
      padding: 3px;
      border-radius: 12px;
      border: 1px solid rgba(255, 255, 255, 0.1);
      background: rgba(15, 19, 27, 0.8);
      backdrop-filter: blur(8px);
      box-shadow: 0 3px 14px rgba(0, 0, 0, 0.24);
    }

    .zoom-btn {
      display: grid;
      place-items: center;
      width: 31px;
      height: 31px;
      padding: 0;
      border: 0;
      border-radius: 9px;
      background: transparent;
      color: #dbe4f0;
      font-size: 19px;
      line-height: 1;
      cursor: pointer;
    }

    .zoom-btn:hover:not(:disabled) { background: rgba(255, 255, 255, 0.1); color: #fff; }
    .zoom-btn:disabled { opacity: 0.3; cursor: default; }

    .zoom-readout {
      min-width: 44px;
      padding: 0 2px;
      border: 0;
      border-radius: 8px;
      background: transparent;
      color: #b9c5d6;
      font-size: 11px;
      font-variant-numeric: tabular-nums;
      cursor: pointer;
    }

    .zoom-readout:hover { background: rgba(255, 255, 255, 0.07); color: #fff; }
    .zoom-readout:disabled { cursor: default; opacity: 0.65; }

    .layers { display: flex; flex-wrap: wrap; gap: 8px; }

    .layer-toggle {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 7px 11px;
      border: 1px solid var(--cm-line);
      border-radius: 999px;
      background: transparent;
      color: var(--cm-text);
      font-size: 12.5px;
      line-height: 1.2;
      cursor: pointer;
      transition: opacity 0.14s ease, background 0.14s ease, border-color 0.14s ease;
    }

    .layer-toggle:hover:not(:disabled) { background: rgba(127, 127, 127, 0.09); }

    .layer-toggle[aria-pressed="false"] { opacity: 0.55; }
    .layer-toggle[aria-pressed="false"] .layer-glyph { filter: grayscale(1); opacity: 0.55; }
    .layer-toggle:disabled { opacity: 0.35; cursor: default; }

    .layer-count {
      color: var(--cm-muted);
      font-size: 11.5px;
      font-variant-numeric: tabular-nums;
    }

    .layer-glyph { display: inline-block; flex: none; }

    .route-glyph {
      width: 18px;
      height: 3px;
      border-radius: 2px;
      background: #ffe25a;
      box-shadow: 0 0 0 2px rgba(14, 18, 24, 0.85);
    }

    .rooms-glyph {
      display: grid;
      grid-template-columns: repeat(2, 5px);
      grid-template-rows: repeat(2, 5px);
      gap: 2px;
      width: 12px;
      height: 12px;
    }

    .rooms-glyph i { display: block; border-radius: 1px; }
    .rooms-glyph i:nth-child(1) { background: #ff7a59; }
    .rooms-glyph i:nth-child(2) { background: #53b5ff; }
    .rooms-glyph i:nth-child(3) { background: #ffca47; }
    .rooms-glyph i:nth-child(4) { background: #7ed682; }

    .zone-glyph {
      width: 14px;
      height: 10px;
      border: 1.5px solid #ff9b55;
      border-radius: 2px;
      background: rgba(255, 155, 85, 0.2);
    }

    .wall-glyph {
      width: 18px;
      height: 3px;
      border-radius: 2px;
      background: #ff5e85;
      box-shadow: 0 0 0 2px rgba(14, 18, 24, 0.72);
    }

    .sidebar {
      display: flex;
      flex-direction: column;
      gap: 8px;
      min-width: 0;
      padding: 12px;
      border: 1px solid var(--cm-line);
      border-radius: 16px;
      background: color-mix(in srgb, var(--cm-text) 4%, transparent);
    }

    .side-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 2px 5px 4px;
      color: var(--cm-muted);
      font-size: 12px;
      font-weight: 600;
      letter-spacing: 0.02em;
    }

    .room-count { font-weight: 500; opacity: 0.85; }

    .rooms-list { display: flex; flex-direction: column; gap: 2px; }

    .room-row {
      display: flex;
      align-items: center;
      gap: 9px;
      width: 100%;
      min-width: 0;
      padding: 8px 8px;
      border: 0;
      border-radius: 10px;
      background: transparent;
      color: var(--cm-text);
      font-size: 13.5px;
      line-height: 1.25;
      text-align: left;
      cursor: pointer;
      transition: background 0.14s ease, box-shadow 0.14s ease;
    }

    .room-row:hover,
    .room-row.hover { background: rgba(127, 127, 127, 0.11); }

    .room-row.selected {
      background: color-mix(in srgb, var(--cm-accent) 15%, transparent);
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--cm-accent) 48%, transparent);
      font-weight: 600;
    }

    .room-dot {
      display: inline-block;
      width: 10px;
      height: 10px;
      flex: none;
      border-radius: 4px;
      box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.1);
    }

    .room-name {
      flex: 1;
      min-width: 0;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .room-share {
      flex: none;
      min-width: 32px;
      color: var(--cm-muted);
      font-size: 11.5px;
      font-variant-numeric: tabular-nums;
      text-align: right;
    }

    .room-row.selected .room-share { color: var(--cm-text); }

    .side-empty {
      padding: 10px 6px;
      color: var(--cm-muted);
      font-size: 12.5px;
      line-height: 1.45;
    }

    .foot {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      min-height: 24px;
      color: var(--cm-muted);
      font-size: 12px;
      line-height: 1.4;
    }

    .foot-left { flex: 1 1 260px; min-width: 0; }
    .hint { color: var(--cm-muted); }

    .selection-banner {
      display: flex;
      align-items: center;
      gap: 8px;
      min-width: 0;
      color: var(--cm-text);
      font-size: 12.5px;
    }

    .selection-banner .room-dot { width: 10px; height: 10px; border-radius: 3px; }
    .sel-text { min-width: 0; overflow-wrap: anywhere; }

    .sel-clear {
      display: grid;
      place-items: center;
      width: 24px;
      height: 24px;
      flex: none;
      padding: 0;
      border: 0;
      border-radius: 50%;
      background: transparent;
      color: var(--cm-muted);
      font-size: 18px;
      line-height: 1;
      cursor: pointer;
    }

    .sel-clear:hover { background: rgba(127, 127, 127, 0.15); color: var(--cm-text); }

    .updated {
      flex: none;
      color: var(--cm-muted);
      font-size: 11.5px;
      font-variant-numeric: tabular-nums;
      opacity: 0.92;
    }

    @keyframes cm-spin { to { transform: rotate(360deg); } }

    @media (max-width: 840px) {
      .content { grid-template-columns: minmax(0, 1fr); }
      .sidebar { max-width: none; }
      .rooms-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }

    @media (max-width: 640px) {
      .shell { padding-top: 18px; gap: 13px; }
      .head-left { width: 100%; }
      .head-right { width: 100%; }
      .robot-tabs { flex: 1 1 auto; }
      .robot-tab { flex: 1 1 0; }
      .viewport { height: clamp(310px, 52vh, 470px); border-radius: 15px; }
      .room-label { font-size: 11.5px; padding: 4px 7px; }
      .title { font-size: 19px; }
      .robot-tab { padding-right: 9px; }
      .bot-meta { font-size: 10.5px; }
    }

    @media (max-width: 380px) {
      .rooms-list { grid-template-columns: minmax(0, 1fr); }
      .bot-glyph { display: none; }
      .robot-tab { padding-left: 11px; }
    }

    @media (prefers-reduced-motion: reduce) {
      .icon-btn.loading svg, .spinner { animation-duration: 2.5s; }
      .robot-marker .robot-beacon::after { display: none; }
    }
  </style>

  <ha-card>
    <div class="shell">
      <header class="head">
        <div class="head-left">
          <div class="logo" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
              <path d="M3 6.5 9 4l6 2.5L21 4v13.5L15 20l-6-2.5L3 20V6.5Z"/>
              <path d="M9 4v13.5M15 6.5V20"/>
            </svg>
          </div>
          <div class="headings">
            <h2 class="title"></h2>
            <p class="subtitle"></p>
          </div>
        </div>
        <div class="head-right">
          <div class="robot-tabs" role="tablist" aria-label="Выбор пылесоса"></div>
          <button type="button" class="icon-btn refresh-btn" title="Обновить карту с облака" aria-label="Обновить карту с облака">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M20 11a8 8 0 0 0-14.9-4M4 4v4h4"/>
              <path d="M4 13a8 8 0 0 0 14.9 4M20 20v-4h-4"/>
            </svg>
          </button>
        </div>
      </header>

      <div class="content">
        <section class="map-panel">
          <div class="viewport">
            <canvas class="map-canvas" role="img" aria-label="Карта уборки"></canvas>
            <div class="labels"></div>
            <div class="robot-marker" role="img" hidden>
              <span class="robot-beacon" aria-hidden="true">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <circle cx="12" cy="12" r="8.5" fill="currentColor"/>
                  <path d="M4.6 9.1h14.8" fill="none" stroke="#0b121c" stroke-width="1.15" stroke-linecap="round"/>
                  <circle cx="12" cy="12" r="3.5" fill="#0b121c"/>
                  <circle cx="12" cy="12" r="1.25" fill="currentColor"/>
                </svg>
              </span>
              <span class="robot-tag">
                <span class="robot-marker-name"></span><span class="robot-dot-sep" aria-hidden="true">·</span><span class="robot-status"></span>
              </span>
            </div>
            <div class="tooltip" hidden><span class="room-dot"></span><span class="tooltip-text"></span></div>
            <div class="map-state" hidden>
              <div class="spinner"></div>
              <div class="state-title"></div>
              <div class="state-detail"></div>
              <button type="button" class="retry-btn" hidden>Повторить</button>
            </div>
            <div class="zoom-tools" role="group" aria-label="Масштаб карты">
              <button type="button" class="zoom-btn zoom-out" aria-label="Уменьшить карту">−</button>
              <button type="button" class="zoom-readout" title="Сбросить масштаб">100%</button>
              <button type="button" class="zoom-btn zoom-in" aria-label="Увеличить карту">+</button>
            </div>
          </div>

          <div class="layers" role="group" aria-label="Слои карты">
            <button type="button" class="layer-toggle" data-layer="track" aria-pressed="true">
              <span class="layer-glyph route-glyph" aria-hidden="true"></span>
              <span>Маршрут</span><span class="layer-count"></span>
            </button>
            <button type="button" class="layer-toggle" data-layer="rooms" aria-pressed="true">
              <span class="layer-glyph rooms-glyph" aria-hidden="true"><i></i><i></i><i></i><i></i></span>
              <span>Комнаты</span><span class="layer-count"></span>
            </button>
            <button type="button" class="layer-toggle" data-layer="forbidden" aria-pressed="true">
              <span class="layer-glyph zone-glyph" aria-hidden="true"></span>
              <span>Запретные зоны</span><span class="layer-count"></span>
            </button>
            <button type="button" class="layer-toggle" data-layer="walls" aria-pressed="true">
              <span class="layer-glyph wall-glyph" aria-hidden="true"></span>
              <span>Виртуальные стены</span><span class="layer-count"></span>
            </button>
          </div>
        </section>

        <aside class="sidebar" aria-label="Комнаты на карте">
          <div class="side-head"><span>Комнаты</span><span class="room-count"></span></div>
          <div class="rooms-list"></div>
          <div class="side-empty" hidden></div>
        </aside>
      </div>

      <footer class="foot">
        <div class="foot-left">
          <div class="hint">Нажмите на комнату, чтобы увидеть её долю площади</div>
          <div class="selection-banner" hidden>
            <span class="room-dot sel-dot"></span>
            <span class="sel-text"></span>
            <button type="button" class="sel-clear" title="Снять выбор" aria-label="Снять выбор комнаты">×</button>
          </div>
        </div>
        <div class="updated"></div>
      </footer>
    </div>
  </ha-card>
`;

if (!customElements.get(CARD_TAG)) {
  class MideaCleaningMapCard extends HTMLElement {
    static getStubConfig(hass) {
      const entities = Object.keys(hass?.states || {}).filter((id) =>
        /^image\..+_cleaning_map$/.test(id)
      );
      if (entities.length === 1) return { entities };
      return { entities };
    }

    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = TEMPLATE;
      this._hass = null;
      this._config = null;
      this._entries = [];
      this._activeId = null;
      this._maps = new Map();
      this._map = null;
      this._cells = null;
      this._roomsById = new Map();
      this._preparedId = null;
      this._labelsById = new Map();
      this._rowsById = new Map();
      this._labelNodesById = new Map();
      this._hasAttemptedLoad = false;
      this._loading = false;
      this._error = null;
      this._loadGeneration = 0;
      this._knownStates = new Map();
      this._layers = { track: true, rooms: true, forbidden: true, walls: true };
      this._zoom = 1;
      this._offsetX = 0;
      this._offsetY = 0;
      this._selectedRoom = null;
      this._hoverRoom = null;
      this._view = null;
      this._cache = null;
      this._drag = null;
      this._renderQueued = false;
      this._toastTimer = null;
      this._ro = null;

      this._canvas = this._$(".map-canvas");
      this._viewport = this._$(".viewport");
      this._labelsEl = this._$(".labels");
      this._tooltip = this._$(".tooltip");
      this._tooltipText = this._$(".tooltip-text");
      this._robotMarker = this._$(".robot-marker");
      this._robotMarkerNameEl = this._$(".robot-marker-name");
      this._robotStatusEl = this._$(".robot-tag .robot-status");
      this._robotTag = this._$(".robot-tag");
      this._markerMetaKey = "";
      this._stateOverlay = this._$(".map-state");
      this._stateTitle = this._$(".state-title");
      this._stateDetail = this._$(".state-detail");
      this._stateSpinner = this._$(".spinner");
      this._retryBtn = this._$(".retry-btn");
      this._refreshBtn = this._$(".refresh-btn");
      this._tabsEl = this._$(".robot-tabs");
      this._zoomReadout = this._$(".zoom-readout");
      this._zoomIn = this._$(".zoom-in");
      this._zoomOut = this._$(".zoom-out");
      this._titleEl = this._$(".title");
      this._subtitleEl = this._$(".subtitle");
      this._updatedEl = this._$(".updated");

      this._bindStaticEvents();
      this._ro = new ResizeObserver(() => this._handleResize());
      this._ro.observe(this._viewport);
    }

    connectedCallback() {
      if (this._ro) this._ro.observe(this._viewport);
      if (
        this._hass &&
        this._config &&
        (!this._hasAttemptedLoad || (!this._maps.size && !this._loading))
      ) {
        this._fetchMaps(false);
      }
    }

    disconnectedCallback() {
      if (this._ro) this._ro.disconnect();
      if (this._renderQueued) cancelAnimationFrame(this._renderQueued);
      this._renderQueued = false;
      if (this._loading) {
        this._loading = false;
        this._loadGeneration += 1;
      }
    }

    setConfig(config) {
      if (!config || typeof config !== "object") {
        throw new Error("Для карты уборки нужен entity или список entities");
      }
      const raw = [];
      if (Array.isArray(config.entities)) raw.push(...config.entities);
      if (typeof config.entity === "string") raw.unshift({ entity: config.entity });

      const entries = [];
      const seen = new Set();
      for (const item of raw) {
        let entity;
        let name;
        if (typeof item === "string") {
          entity = item;
        } else if (item && typeof item === "object") {
          entity = item.entity;
          name = typeof item.name === "string" ? item.name : undefined;
        }
        if (typeof entity !== "string" || !entity.startsWith("image.")) {
          throw new Error("Укажите entity карты уборки, например image.valera_cleaning_map");
        }
        if (seen.has(entity)) continue;
        seen.add(entity);
        entries.push({ entity, name });
      }
      if (!entries.length) {
        throw new Error("Добавьте хотя бы одну карту уборки в entities");
      }

      this._config = config;
      this._entries = entries;
      this._maps.clear();
      this._knownStates.clear();
      this._preparedId = null;
      this._map = null;
      this._cache = null;
      this._selectedRoom = null;
      this._hoverRoom = null;
      this._zoom = 1;
      this._offsetX = 0;
      this._offsetY = 0;
      this._error = null;
      this._hasAttemptedLoad = false;
      this._loading = false;
      this._loadGeneration += 1;

      if (!entries.some((entry) => entry.entity === this._activeId)) {
        this._activeId =
          typeof config.default_entity === "string" &&
          entries.some((entry) => entry.entity === config.default_entity)
            ? config.default_entity
            : entries[0].entity;
      }
      this._titleEl.textContent =
        typeof config.title === "string" && config.title.trim()
          ? config.title.trim()
          : "Карта уборки";
      this._buildRobotTabs();
      this._applyActiveMap();
      if (this._hass?.callWS && this.isConnected) this._fetchMaps(false);
    }

    set hass(hass) {
      this._hass = hass;
      if (!this._config) return;
      const stateChanges = [];
      for (const entry of this._entries) {
        const state = hass.states?.[entry.entity];
        const value = state ? `${state.state}|${state.attributes?.track_point_count ?? ""}` : "missing";
        const previous = this._knownStates.get(entry.entity);
        if (previous === undefined) {
          this._knownStates.set(entry.entity, value);
        } else if (previous !== value) {
          this._knownStates.set(entry.entity, value);
          stateChanges.push(entry.entity);
        }
      }
      this._updateLiveUI();
      if (!this.isConnected) return;
      if (!this._hasAttemptedLoad && hass.callWS) {
        this._fetchMaps(false);
      } else if (stateChanges.length && !this._loading && hass.callWS) {
        // The image entity got a new timestamp (for example during cleaning):
        // pull the already cached structured payload without forcing cloud I/O.
        this._fetchMaps(false);
      }
    }

    getCardSize() {
      return 12;
    }

    _$(selector) {
      return this.shadowRoot.querySelector(selector);
    }

    _bindStaticEvents() {
      this._refreshBtn.addEventListener("click", () => this._fetchMaps(true));
      this._retryBtn.addEventListener("click", () => this._fetchMaps(false));
      this._$(".sel-clear").addEventListener("click", () => this._selectRoom(null));
      this._tabsEl.addEventListener("click", (event) => {
        const button = event.target.closest(".robot-tab");
        if (!button) return;
        this._chooseRobot(button.dataset.entity);
      });
      this._tabsEl.addEventListener("keydown", (event) => {
        if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
        const tabs = [...this._tabsEl.querySelectorAll(".robot-tab")];
        const current = tabs.indexOf(event.target.closest(".robot-tab"));
        if (current < 0) return;
        event.preventDefault();
        const direction = event.key === "ArrowRight" ? 1 : -1;
        const next = tabs[(current + direction + tabs.length) % tabs.length];
        if (next) {
          this._chooseRobot(next.dataset.entity);
          next.focus();
        }
      });
      this._$(".layers").addEventListener("click", (event) => {
        const button = event.target.closest(".layer-toggle");
        if (!button || button.disabled) return;
        this._toggleLayer(button.dataset.layer);
      });
      this._zoomIn.addEventListener("click", () => this._zoomAt(1.35, null));
      this._zoomOut.addEventListener("click", () => this._zoomAt(1 / 1.35, null));
      this._zoomReadout.addEventListener("click", () => {
        if (this._zoom !== 1 || this._offsetX || this._offsetY) this._resetZoom();
      });
      this.shadowRoot.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && this._selectedRoom !== null) {
          this._selectRoom(null);
        }
      });

      this._canvas.addEventListener("pointerdown", (event) => this._onPointerDown(event));
      this._canvas.addEventListener("pointermove", (event) => this._onPointerMove(event));
      this._canvas.addEventListener("pointerup", (event) => this._onPointerUp(event));
      this._canvas.addEventListener("pointercancel", (event) => this._onPointerCancel(event));
      this._canvas.addEventListener("pointerleave", () => {
        if (!this._drag) {
          this._setHover(null);
          this._hideTooltip();
        }
      });
      this._canvas.addEventListener(
        "wheel",
        (event) => {
          if (!event.ctrlKey && !event.metaKey) return;
          if (!this._view || !this._map) return;
          event.preventDefault();
          const rect = this._canvas.getBoundingClientRect();
          const delta = clamp(event.deltaY, -70, 70);
          this._zoomAt(Math.exp(-delta * 0.0027), {
            x: event.clientX - rect.left,
            y: event.clientY - rect.top,
          });
        },
        { passive: false }
      );
      this._labelsEl.addEventListener("pointerover", (event) => {
        const button = event.target.closest(".room-label");
        if (button) this._setHover(Number(button.dataset.roomId));
      });
      this._labelsEl.addEventListener("pointerout", (event) => {
        const button = event.target.closest(".room-label");
        if (button && !button.contains(event.relatedTarget)) this._setHover(null);
      });
      this._labelsEl.addEventListener("focusin", (event) => {
        const button = event.target.closest(".room-label");
        if (button) this._setHover(Number(button.dataset.roomId));
      });
      this._labelsEl.addEventListener("focusout", (event) => {
        const button = event.target.closest(".room-label");
        if (button) this._setHover(null);
      });
      this._$(".rooms-list").addEventListener("pointerover", (event) => {
        const row = event.target.closest(".room-row");
        if (row) this._setHover(Number(row.dataset.roomId));
      });
      this._$(".rooms-list").addEventListener("pointerout", (event) => {
        const row = event.target.closest(".room-row");
        if (row && !row.contains(event.relatedTarget)) this._setHover(null);
      });
    }

    _handleResize() {
      if (!this._map) return;
      this._clampOffsets();
      this._requestRender();
    }

    _buildRobotTabs() {
      this._tabsEl.replaceChildren();
      this._tabNodes = new Map();
      for (const entry of this._entries) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "robot-tab";
        button.dataset.entity = entry.entity;
        button.setAttribute("role", "tab");
        button.innerHTML = `
          <span class="bot-glyph" aria-hidden="true">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2Zm0 18a8 8 0 1 1 8-8 8 8 0 0 1-8 8Zm0-13a5 5 0 1 0 5 5 5 5 0 0 0-5-5Zm0 8a3 3 0 1 1 3-3 3 3 0 0 1-3 3Z"/></svg>
          </span>
          <span class="bot-copy">
            <span class="bot-name"></span>
            <span class="bot-meta"><span class="bot-status"></span><span class="dot-sep">·</span><span class="bot-battery"></span></span>
          </span>
        `;
        button.addEventListener("click", () => this._chooseRobot(entry.entity));
        this._tabsEl.append(button);
        this._tabNodes.set(entry.entity, {
          button,
          name: button.querySelector(".bot-name"),
          status: button.querySelector(".bot-status"),
          battery: button.querySelector(".bot-battery"),
        });
      }
      this._updateRobotTabs();
    }

    _entryFor(entityId) {
      return this._entries.find((entry) => entry.entity === entityId);
    }

    _robotName(entityId) {
      const entry = this._entryFor(entityId);
      if (entry?.name) return entry.name;
      const friendly = this._hass?.states?.[entityId]?.attributes?.friendly_name;
      if (typeof friendly === "string") {
        const cleaned = friendly.replace(/\s+Карта уборки\s*$/i, "").trim();
        if (cleaned) return cleaned;
      }
      const suffix = entityId.split(".").slice(1).join(".");
      return suffix.replace(/_cleaning_map$/, "").replace(/^[a-z0-9]+_/, "") || entityId;
    }

    _updateRobotTabs() {
      if (!this._tabNodes) return;
      for (const entry of this._entries) {
        const nodes = this._tabNodes.get(entry.entity);
        if (!nodes) continue;
        const active = entry.entity === this._activeId;
        nodes.button.classList.toggle("active", active);
        nodes.button.setAttribute("aria-selected", active ? "true" : "false");
        nodes.button.tabIndex = active ? 0 : -1;
        nodes.name.textContent = this._robotName(entry.entity);
        const map = this._maps.get(entry.entity);
        const status = map ? vacuumStatus(this._hass?.states?.[map.vacuum_entity_id]?.state) : "Загрузка…";
        nodes.status.textContent = status;
        const batteryRaw = map
          ? this._hass?.states?.[map.battery_entity_id]?.state
          : undefined;
        const battery = Number(batteryRaw);
        const hasBattery = Number.isFinite(battery) && batteryRaw !== undefined;
        nodes.battery.textContent = hasBattery ? `${Math.round(battery)}%` : "";
        nodes.battery.hidden = !hasBattery;
        nodes.battery.classList.toggle("low", hasBattery && battery <= 20);
        const dot = nodes.button.querySelector(".dot-sep");
        if (dot) dot.hidden = !hasBattery;
      }
    }

    _chooseRobot(entityId) {
      if (!entityId || entityId === this._activeId) return;
      this._activeId = entityId;
      this._selectedRoom = null;
      this._hoverRoom = null;
      this._zoom = 1;
      this._offsetX = 0;
      this._offsetY = 0;
      this._hideTooltip();
      this._applyActiveMap();
      this._updateRobotTabs();
      if (!this._maps.has(entityId) && this._hass?.callWS && !this._loading) {
        this._fetchMaps(false);
      }
    }

    _updateLiveUI() {
      this._updateRobotTabs();
      this._updateRobotMarkerMeta();
    }

    _robotMarkerInfo(map = this._map) {
      const state = map ? this._hass?.states?.[map.vacuum_entity_id]?.state : undefined;
      return robotMarkerInfo(state);
    }

    _updateRobotMarkerMeta() {
      const map = this._map;
      const info = this._robotMarkerInfo(map);
      const name = this._activeId ? this._robotName(this._activeId) : "";
      const key = `${this._activeId}|${map?.updated || ""}|${info.tone}|${info.status}|${name}`;
      if (key === this._markerMetaKey) return info;
      this._markerMetaKey = key;
      this._robotMarkerNameEl.textContent = name;
      this._robotStatusEl.textContent = info.status;
      this._robotMarker.dataset.tone = info.tone;
      this._robotMarker.classList.toggle("is-moving", info.moving);
      this._robotMarker.setAttribute(
        "aria-label",
        `Последняя точка маршрута: ${name}, ${info.status}.`
      );
      return info;
    }

    async _fetchMaps(refresh) {
      if (!this._hass?.callWS || !this._config || this._loading) return;
      const generation = ++this._loadGeneration;
      this._loading = true;
      this._hasAttemptedLoad = true;
      this._error = null;
      this._updateLoadingUI();
      try {
        const result = await this._hass.callWS({
          type: "call_service",
          domain: "midea_auto_cloud",
          service: "get_cleaning_map",
          service_data: {
            entity_id: this._entries.map((entry) => entry.entity),
            refresh: Boolean(refresh),
          },
          return_response: true,
        });
        if (generation !== this._loadGeneration) return;
        const response = result?.response ?? result;
        const maps = response?.maps;
        if (!Array.isArray(maps)) {
          throw new Error("Home Assistant вернул неожиданный ответ без maps");
        }
        for (const map of maps) {
          if (map && typeof map.entity_id === "string") {
            this._maps.set(map.entity_id, map);
          }
        }
        this._error = null;
        this._applyActiveMap();
      } catch (err) {
        if (generation !== this._loadGeneration) return;
        this._error = this._friendlyError(err);
        this._updateLoadingUI();
      } finally {
        if (generation === this._loadGeneration) {
          this._loading = false;
          this._updateLoadingUI();
        }
      }
    }

    _friendlyError(err) {
      const raw = err?.message || String(err);
      if (/not found|unknown command|unknown service|Service not found/i.test(raw)) {
        return "Сервис карты уборки ещё не зарегистрирован. Перезагрузите Home Assistant.";
      }
      if (/timeout|network|websocket|connection|fetch/i.test(raw)) {
        return "Не удалось связаться с Home Assistant. Проверьте соединение и попробуйте ещё раз.";
      }
      if (/Не удалось обновить карту уборки/.test(raw)) {
        return raw;
      }
      return raw.length > 420 ? `${raw.slice(0, 420)}…` : raw;
    }

    _updateLoadingUI() {
      const map = this._activeMap();
      const loading = this._loading;
      this._refreshBtn.disabled = loading;
      this._refreshBtn.classList.toggle("loading", loading);
      if (!map) {
        this._stateOverlay.hidden = false;
        this._stateSpinner.hidden = false;
        this._retryBtn.hidden = true;
        if (loading) {
          this._stateTitle.textContent = "Загружаю карту…";
          this._stateDetail.textContent = "Получаю структуру комнат и последний маршрут из Home Assistant";
        } else if (this._error) {
          this._stateSpinner.hidden = true;
          this._stateTitle.textContent = "Не удалось загрузить карту";
          this._stateDetail.textContent = this._error;
          this._retryBtn.hidden = false;
        } else {
          this._stateTitle.textContent = "Карта пока не готова";
          this._stateDetail.textContent = "Нажмите «Повторить», чтобы запросить данные ещё раз.";
          this._retryBtn.hidden = false;
        }
      } else {
        this._stateOverlay.hidden = true;
      }
      if (!this._loading && this._error && map) {
        this._showToast(`Не удалось обновить карту: ${this._error}`);
      }
    }

    _showToast(text) {
      if (!text) return;
      clearTimeout(this._toastTimer);
      this._stateOverlay.hidden = false;
      this._stateSpinner.hidden = true;
      this._stateTitle.textContent = "Не удалось обновить карту";
      this._stateDetail.textContent = text;
      this._retryBtn.hidden = true;
      this._stateOverlay.style.background = "rgba(20,24,31,.32)";
      this._toastTimer = setTimeout(() => {
        this._stateOverlay.hidden = true;
        this._stateOverlay.style.background = "";
        this._retryBtn.hidden = false;
      }, 3500);
    }

    _activeMap() {
      return this._activeId ? this._maps.get(this._activeId) || null : null;
    }

    _applyActiveMap() {
      const map = this._activeMap();
      if (!map) {
        this._map = null;
        this._robotMarker.hidden = true;
        this._cells = null;
        this._roomsById.clear();
        this._labelsById.clear();
        this._rowsById.clear();
        this._labelsEl.replaceChildren();
        this._$(".rooms-list").replaceChildren();
        this._$(".room-count").textContent = "";
        this._$(".side-empty").hidden = true;
        this._canvas.width = 0;
        this._canvas.height = 0;
        this._canvas.style.cursor = "default";
        this._subtitleEl.textContent = this._loading ? "Загрузка…" : "";
        this._updatedEl.textContent = "";
        this._updateLayerUI();
        this._updateZoomUI();
        this._updateLoadingUI();
        return;
      }

      const changedRobot = this._preparedId !== this._activeId;
      if (changedRobot) {
        this._robotMarker.hidden = true;
        this._selectedRoom = null;
        this._hoverRoom = null;
        this._zoom = 1;
        this._offsetX = 0;
        this._offsetY = 0;
        this._view = null;
      }
      this._preparedId = this._activeId;
      this._map = map;
      this._decodeCells(map);
      if (this._selectedRoom !== null && !this._roomsById.has(this._selectedRoom)) {
        this._selectedRoom = null;
      }
      if (this._hoverRoom !== null && !this._roomsById.has(this._hoverRoom)) {
        this._hoverRoom = null;
      }
      this._buildRoomsUI(map);
      this._cache = null;
      this._updateHeaderText();
      this._updateLayerUI();
      this._updateZoomUI();
      this._updateSelectionUI(false);
      this._updateLoadingUI();
      this._requestRender();
    }

    _decodeCells(map) {
      const total = map.width * map.height;
      const cells = new Uint8Array(total);
      let index = 0;
      for (const run of map.cells || []) {
        const value = Number(run[0]);
        const count = Number(run[1]);
        if (!Number.isInteger(value) || !Number.isInteger(count) || count < 0) continue;
        const end = Math.min(total, index + count);
        cells.fill(value & 255, index, end);
        index = end;
        if (index >= total) break;
      }
      this._cells = cells;
      this._roomsById = new Map();
      for (const room of map.rooms || []) this._roomsById.set(Number(room.id), room);
    }

    _buildRoomsUI(map) {
      this._labelsEl.replaceChildren();
      const list = this._$(".rooms-list");
      list.replaceChildren();
      this._labelsById = new Map();
      this._rowsById = new Map();
      const rooms = Array.isArray(map.rooms) ? map.rooms : [];
      const totalArea = rooms.reduce((sum, room) => sum + (Number(room.area) || 0), 0);
      this._totalArea = totalArea;

      for (const room of rooms) {
        const id = Number(room.id);
        const color = room.color || ROOM_FALLBACK[(id - 1) % ROOM_FALLBACK.length];
        const share = roomShare(room, totalArea);

        const label = document.createElement("button");
        label.type = "button";
        label.className = "room-label";
        label.dataset.roomId = String(id);
        label.style.setProperty("--room-color", color);
        label.setAttribute("aria-label", `${room.label || `Комната ${id}`}, ${formatShare(share)} площади карты`);
        const labelDot = document.createElement("span");
        labelDot.className = "room-dot";
        labelDot.style.background = color;
        const labelText = document.createElement("span");
        labelText.className = "label-text";
        labelText.textContent = room.label || `Комната ${id}`;
        label.append(labelDot, labelText);
        label.addEventListener("click", (event) => {
          event.stopPropagation();
          this._selectRoom(id);
        });
        this._labelsEl.append(label);
        this._labelsById.set(id, label);

        const row = document.createElement("button");
        row.type = "button";
        row.className = "room-row";
        row.dataset.roomId = String(id);
        row.setAttribute("aria-pressed", "false");
        row.setAttribute(
          "aria-label",
          `${room.label || `Комната ${id}`}, ${formatShare(share)} площади карты`
        );
        const rowDot = document.createElement("span");
        rowDot.className = "room-dot";
        rowDot.style.background = color;
        const rowName = document.createElement("span");
        rowName.className = "room-name";
        rowName.textContent = room.label || `Комната ${id}`;
        const rowShare = document.createElement("span");
        rowShare.className = "room-share";
        rowShare.textContent = formatShare(share);
        row.title = `${formatCellCount(Number(room.area) || 0)} на карте`;
        row.append(rowDot, rowName, rowShare);
        row.addEventListener("click", () => this._selectRoom(id));
        list.append(row);
        this._rowsById.set(id, row);
      }

      const hasRooms = rooms.length > 0;
      this._$(".room-count").textContent = hasRooms ? formatRoomCount(rooms.length) : "";
      this._$(".side-empty").hidden = hasRooms;
      this._$(".side-empty").textContent = hasRooms
        ? ""
        : "Комнаты на этой карте пока не распознаны. Цветную сетку и маршрут всё равно можно смотреть.";
      this._viewport.classList.toggle("rooms-off", !this._layers.rooms);
    }

    _updateHeaderText() {
      const map = this._map;
      if (!map) {
        this._subtitleEl.textContent = "";
        return;
      }
      const parts = [];
      if (map.floor_name) parts.push(map.floor_name);
      if (Array.isArray(map.rooms) && map.rooms.length) {
        parts.push(formatRoomCount(map.rooms.length));
      } else {
        parts.push("комнаты не распознаны");
      }
      this._subtitleEl.textContent = parts.join(" · ");
      this._canvas.setAttribute(
        "aria-label",
        `Карта уборки: ${this._robotName(this._activeId)}, ${parts.join(", ")}. ` +
          "Комнаты можно выбирать в списке или нажатием на подписи."
      );
      this._updatedEl.textContent = map.updated ? formatUpdated(map.updated) : "";
    }

    _updateLayerUI() {
      const map = this._map;
      const counts = {
        track: map?.track?.length || 0,
        rooms: map?.rooms?.length || 0,
        forbidden: map?.forbidden_zones?.length || 0,
        walls: map?.virtual_walls?.length || 0,
      };
      for (const button of this.shadowRoot.querySelectorAll(".layer-toggle")) {
        const layer = button.dataset.layer;
        const count = counts[layer] || 0;
        const enabled = Boolean(map) && (layer === "rooms" ? true : count > 0);
        const active = enabled && this._layers[layer] !== false;
        button.disabled = !enabled;
        button.setAttribute("aria-pressed", active ? "true" : "false");
        button.querySelector(".layer-count").textContent = layer === "rooms" && count === 0 ? "" : String(count);
      }
      if (this._viewport) this._viewport.classList.toggle("rooms-off", !this._layers.rooms);
    }

    _toggleLayer(layer) {
      if (!(layer in this._layers) || !this._map) return;
      if (layer === "rooms" && !(this._map.rooms || []).length) return;
      this._layers[layer] = !this._layers[layer];
      if (layer === "rooms") this._cache = null;
      this._updateLayerUI();
      this._hideTooltip();
      this._requestRender();
    }

    _selectRoom(id) {
      if (id !== null && id !== undefined && !this._roomsById.has(Number(id))) return;
      const next = id === null || id === undefined ? null : Number(id);
      this._selectedRoom = this._selectedRoom === next ? null : next;
      this._updateSelectionUI(true);
    }

    _setHover(id) {
      const next = id !== null && id !== undefined && this._roomsById.has(Number(id)) ? Number(id) : null;
      if (this._hoverRoom === next) return;
      this._hoverRoom = next;
      this._syncRoomClasses();
      this._requestRender();
    }

    _syncRoomClasses() {
      for (const [id, label] of this._labelsById) {
        const hover = id === this._hoverRoom;
        const selected = id === this._selectedRoom;
        label.classList.toggle("hover", hover);
        label.classList.toggle("selected", selected);
        label.setAttribute("aria-pressed", selected ? "true" : "false");
      }
      for (const [id, row] of this._rowsById) {
        const hover = id === this._hoverRoom;
        const selected = id === this._selectedRoom;
        row.classList.toggle("hover", hover);
        row.classList.toggle("selected", selected);
        row.setAttribute("aria-pressed", selected ? "true" : "false");
      }
      this._viewport.classList.toggle("has-selection", this._selectedRoom !== null);
    }

    _updateSelectionUI(render) {
      this._syncRoomClasses();
      const hint = this._$(".hint");
      const banner = this._$(".selection-banner");
      const room = this._selectedRoom !== null ? this._roomsById.get(this._selectedRoom) : null;
      if (!room) {
        hint.hidden = false;
        banner.hidden = true;
      } else {
        hint.hidden = true;
        banner.hidden = false;
        const share = roomShare(room, this._totalArea);
        banner.querySelector(".sel-dot").style.background =
          room.color || ROOM_FALLBACK[(Number(room.id) - 1) % ROOM_FALLBACK.length];
        banner.querySelector(".sel-text").textContent =
          `${room.label || `Комната ${room.id}`} — ${formatShare(share)} площади карты · ` +
          formatCellCount(Number(room.area) || 0);
      }
      this._updateHeaderText();
      if (render) this._requestRender();
    }

    _zoomAt(factor, anchor) {
      if (!this._map || !this._view) return;
      const oldZoom = this._zoom;
      const newZoom = clamp(oldZoom * factor, MIN_ZOOM, MAX_ZOOM);
      if (Math.abs(newZoom - oldZoom) < 0.0001) return;
      const { vw, vh, fit } = this._view;
      const scaleOld = fit * oldZoom;
      const scaleNew = fit * newZoom;
      const ax = anchor ? anchor.x : vw / 2;
      const ay = anchor ? anchor.y : vh / 2;
      const oldOriginX = vw / 2 + this._offsetX - (this._map.width * scaleOld) / 2;
      const oldOriginY = vh / 2 + this._offsetY - (this._map.height * scaleOld) / 2;
      const gridX = (ax - oldOriginX) / scaleOld;
      const gridY = (ay - oldOriginY) / scaleOld;
      const newOriginX = ax - gridX * scaleNew;
      const newOriginY = ay - gridY * scaleNew;
      this._zoom = newZoom;
      this._offsetX = newOriginX - vw / 2 + (this._map.width * scaleNew) / 2;
      this._offsetY = newOriginY - vh / 2 + (this._map.height * scaleNew) / 2;
      this._clampOffsets();
      this._updateZoomUI();
      this._hideTooltip();
      this._canvas.style.touchAction = this._zoom > 1 ? "none" : "pan-y";
      this._canvas.style.cursor = this._zoom > 1 ? "grab" : "default";
      this._requestRender();
    }

    _resetZoom() {
      this._zoom = 1;
      this._offsetX = 0;
      this._offsetY = 0;
      this._updateZoomUI();
      if (this._canvas) {
        this._canvas.style.touchAction = "pan-y";
        this._canvas.style.cursor = "default";
      }
      this._requestRender();
    }

    _clampOffsets() {
      if (!this._map || !this._view) return;
      const scale = this._view.fit * this._zoom;
      const allowedX = Math.max(0, (this._map.width * scale - this._view.vw) / 2);
      const allowedY = Math.max(0, (this._map.height * scale - this._view.vh) / 2);
      this._offsetX = clamp(this._offsetX, -allowedX, allowedX);
      this._offsetY = clamp(this._offsetY, -allowedY, allowedY);
    }

    _updateZoomUI() {
      const percent = Math.round(this._zoom * 100);
      this._zoomReadout.textContent = `${percent}%`;
      this._zoomReadout.disabled = this._zoom === 1 && !this._offsetX && !this._offsetY;
      this._zoomIn.disabled = this._zoom >= MAX_ZOOM - 0.0001;
      this._zoomOut.disabled = this._zoom <= MIN_ZOOM + 0.0001;
    }

    _onPointerDown(event) {
      if (!this._map) return;
      if (event.pointerType === "mouse" && event.button !== 0) return;
      this._drag = {
        id: event.pointerId,
        startX: event.clientX,
        startY: event.clientY,
        offsetX: this._offsetX,
        offsetY: this._offsetY,
        moved: false,
      };
      try {
        this._canvas.setPointerCapture(event.pointerId);
      } catch (err) {
        // Pointer capture is a convenience; pointerup still works without it.
      }
      if (this._zoom > 1) {
        this._canvas.style.cursor = "grabbing";
        event.preventDefault();
      }
    }

    _onPointerMove(event) {
      if (!this._map || !this._view) return;
      const drag = this._drag;
      if (drag && drag.id === event.pointerId) {
        const dx = event.clientX - drag.startX;
        const dy = event.clientY - drag.startY;
        if (!drag.moved && Math.hypot(dx, dy) > 3) {
          drag.moved = true;
          this._setHover(null);
          this._hideTooltip();
        }
        if (drag.moved && this._zoom > 1) {
          this._offsetX = drag.offsetX + dx;
          this._offsetY = drag.offsetY + dy;
          this._clampOffsets();
          this._requestRender();
        }
        return;
      }

      const rect = this._canvas.getBoundingClientRect();
      const x = event.clientX - rect.left;
      const y = event.clientY - rect.top;
      const id = this._roomAt(x, y);
      this._setHover(id);
      if (id !== null) {
        this._showTooltip(id, x, y);
        this._canvas.style.cursor = this._zoom > 1 ? "grab" : "pointer";
      } else {
        this._hideTooltip();
        this._canvas.style.cursor = this._zoom > 1 ? "grab" : "default";
      }
    }

    _onPointerUp(event) {
      const drag = this._drag;
      if (!drag || drag.id !== event.pointerId) return;
      this._drag = null;
      try {
        this._canvas.releasePointerCapture(event.pointerId);
      } catch (err) {
        // Capture may already be released by the browser.
      }
      if (!drag.moved) {
        const rect = this._canvas.getBoundingClientRect();
        const id = this._roomAt(event.clientX - rect.left, event.clientY - rect.top);
        if (id !== null) {
          this._selectRoom(id);
        } else {
          this._selectRoom(null);
          this._hideTooltip();
        }
      }
      if (this._zoom > 1) this._canvas.style.cursor = "grab";
    }

    _onPointerCancel(event) {
      if (this._drag?.id === event.pointerId) {
        this._drag = null;
        if (this._zoom > 1) this._canvas.style.cursor = "grab";
      }
    }

    _roomAt(x, y) {
      if (!this._view || !this._cells || !this._map) return null;
      const { originX, originY, scale } = this._view;
      const col = Math.floor((x - originX) / scale);
      const row = Math.floor((y - originY) / scale);
      if (col < 0 || row < 0 || col >= this._map.width || row >= this._map.height) return null;
      const value = this._cells[row * this._map.width + col];
      const id = Number(value);
      return id >= 1 && id <= 98 && this._roomsById.has(id) ? id : null;
    }

    _showTooltip(roomId, x, y) {
      const room = this._roomsById.get(roomId);
      if (!room) return;
      const share = roomShare(room, this._totalArea);
      const viewport = this._viewport;
      const dot = this._tooltip.querySelector(".room-dot");
      if (dot) {
        dot.style.background =
          room.color || ROOM_FALLBACK[(Number(room.id) - 1) % ROOM_FALLBACK.length];
      }
      this._tooltipText.textContent = `${room.label || `Комната ${room.id}`} · ${formatShare(share)}`;
      this._tooltip.hidden = false;
      const vw = viewport.clientWidth;
      const vh = viewport.clientHeight;
      const tw = this._tooltip.offsetWidth;
      const th = this._tooltip.offsetHeight;
      let left = x + 13;
      let top = y + 13;
      if (left + tw > vw - 8) left = x - tw - 13;
      if (top + th > vh - 8) top = y - th - 13;
      this._tooltip.style.transform = `translate(${Math.max(7, left)}px, ${Math.max(7, top)}px)`;
    }

    _hideTooltip() {
      if (this._tooltip) this._tooltip.hidden = true;
    }

    _positionRobotMarker(map, toScreen, vw, vh) {
      const point = lastTrackPoint(map);
      if (!point) {
        this._robotMarker.hidden = true;
        return;
      }
      this._updateRobotMarkerMeta();
      const screen = toScreen(point[0], point[1]);
      this._robotMarker.hidden = false;
      this._robotMarker.style.transform = `translate(${screen.x}px, ${screen.y}px)`;
      this._robotMarker.classList.toggle("below", screen.y < 86);
      const tagWidth = this._robotTag.offsetWidth;
      const minCenter = Math.min(tagWidth / 2 + 8, vw / 2);
      const maxCenter = Math.max(minCenter, vw - tagWidth / 2 - 8);
      const center = clamp(screen.x, minCenter, maxCenter);
      this._robotTag.style.left = `${center - screen.x}px`;
    }

    _requestRender() {
      if (this._renderQueued) return;
      this._renderQueued = requestAnimationFrame(() => {
        this._renderQueued = false;
        this._render();
      });
    }

    _ensureCache(map) {
      const key = `${map.entity_id}|${map.updated}|${this._layers.rooms ? "rooms" : "plain"}|${map.width}|${map.height}`;
      if (this._cache && this._cache.key === key) return this._cache;
      const width = map.width;
      const height = map.height;
      const cells = this._cells;
      const withRooms = this._layers.rooms;
      const roomColors = new Map();
      for (const room of map.rooms || []) {
        roomColors.set(
          Number(room.id),
          parseHexColor(
            room.color || ROOM_FALLBACK[(Number(room.id) - 1) % ROOM_FALLBACK.length]
          )
        );
      }

      const base = document.createElement("canvas");
      base.width = width;
      base.height = height;
      const baseCtx = base.getContext("2d");
      const image = baseCtx.createImageData(width, height);
      const data = image.data;
      for (let i = 0; i < cells.length; i += 1) {
        const value = cells[i];
        let color = null;
        if (value === 0) {
          color = null;
        } else if (value === 170) {
          color = MAP_COLORS.floor;
        } else if (value === 99 || value === 255) {
          color = MAP_COLORS.wall;
        } else if (value >= 1 && value <= 98) {
          if (!withRooms) {
            color = MAP_COLORS.neutralRoom;
          } else {
            color = roomColors.get(value) || parseHexColor(
              ROOM_FALLBACK[(value - 1) % ROOM_FALLBACK.length]
            );
          }
        } else if (value >= 100 && value <= 199) {
          color = MAP_COLORS.free;
        } else {
          color = MAP_COLORS.other;
        }
        if (!color) continue;
        const offset = i * 4;
        data[offset] = color[0];
        data[offset + 1] = color[1];
        data[offset + 2] = color[2];
        data[offset + 3] = 255;
      }
      baseCtx.putImageData(image, 0, 0);

      const dim = document.createElement("canvas");
      dim.width = width;
      dim.height = height;
      const dimCtx = dim.getContext("2d");
      dimCtx.drawImage(base, 0, 0);
      const dimImage = dimCtx.getImageData(0, 0, width, height);
      const dimData = dimImage.data;
      for (let i = 0; i < dimData.length; i += 4) {
        if (dimData[i + 3] === 0) continue;
        dimData[i] = Math.round(dimData[i] * 0.38);
        dimData[i + 1] = Math.round(dimData[i + 1] * 0.38);
        dimData[i + 2] = Math.round(dimData[i + 2] * 0.38);
        dimData[i + 3] = 210;
      }
      dimCtx.putImageData(dimImage, 0, 0);

      this._cache = {
        key,
        base,
        dim,
        withRooms,
        masks: new Map(),
        segments: this._segmentsFor(map.track || []),
        width,
        height,
      };
      return this._cache;
    }

    _segmentsFor(track) {
      const segments = [];
      let current = [];
      for (const point of track) {
        if (!Array.isArray(point) || point.length < 2) continue;
        if (
          current.length &&
          Math.hypot(point[0] - current[current.length - 1][0], point[1] - current[current.length - 1][1]) >
            TRACK_GAP_LIMIT
        ) {
          if (current.length > 1) segments.push(current);
          current = [];
        }
        current.push(point);
      }
      if (current.length > 1) segments.push(current);
      return segments;
    }

    _roomMask(map, roomId) {
      if (!this._cache) return null;
      if (this._cache.masks.has(roomId)) return this._cache.masks.get(roomId);
      const canvas = document.createElement("canvas");
      canvas.width = map.width;
      canvas.height = map.height;
      const ctx = canvas.getContext("2d");
      const image = ctx.createImageData(map.width, map.height);
      const data = image.data;
      const room = this._roomsById.get(roomId);
      const color = parseHexColor(
        room?.color || ROOM_FALLBACK[(roomId - 1) % ROOM_FALLBACK.length]
      );
      for (let i = 0; i < this._cells.length; i += 1) {
        if (this._cells[i] !== roomId) continue;
        const offset = i * 4;
        data[offset] = color[0];
        data[offset + 1] = color[1];
        data[offset + 2] = color[2];
        data[offset + 3] = 255;
      }
      ctx.putImageData(image, 0, 0);
      this._cache.masks.set(roomId, canvas);
      return canvas;
    }

    _render() {
      const map = this._map;
      if (!map || !map.width || !map.height) return;
      const canvas = this._canvas;
      const vw = this._viewport.clientWidth;
      const vh = this._viewport.clientHeight;
      if (vw < 2 || vh < 2) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const pixelWidth = Math.round(vw * dpr);
      const pixelHeight = Math.round(vh * dpr);
      if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
        canvas.width = pixelWidth;
        canvas.height = pixelHeight;
      }
      const ctx = canvas.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, vw, vh);

      const pad = Math.max(18, Math.min(36, Math.min(vw, vh) * 0.055));
      const fit = Math.min((vw - pad * 2) / map.width, (vh - pad * 2) / map.height);
      const scale = fit * this._zoom;
      const originX = vw / 2 + this._offsetX - (map.width * scale) / 2;
      const originY = vh / 2 + this._offsetY - (map.height * scale) / 2;
      this._view = { vw, vh, fit, scale, originX, originY };

      const cache = this._ensureCache(map);
      const showRooms = Boolean(this._layers.rooms) && cache.withRooms;
      const active = showRooms ? this._selectedRoom : null;
      const hover = showRooms ? this._hoverRoom : null;
      const hasHighlight = active !== null || hover !== null;

      ctx.imageSmoothingEnabled = false;
      if (hasHighlight) {
        ctx.drawImage(cache.dim, originX, originY, map.width * scale, map.height * scale);
        if (active !== null) {
          const mask = this._roomMask(map, active);
          if (mask) ctx.drawImage(mask, originX, originY, map.width * scale, map.height * scale);
        }
        if (hover !== null && hover !== active) {
          const mask = this._roomMask(map, hover);
          if (mask) ctx.drawImage(mask, originX, originY, map.width * scale, map.height * scale);
        }
      } else {
        ctx.drawImage(cache.base, originX, originY, map.width * scale, map.height * scale);
      }

      const toScreen = (worldX, worldY) => ({
        x: originX + (worldX - map.left + 0.5) * scale,
        y: originY + (map.top - worldY + 0.5) * scale,
      });

      if (this._layers.forbidden && (map.forbidden_zones || []).length) {
        for (const zone of map.forbidden_zones) {
          const left = originX + (Math.min(zone[0], zone[2]) - map.left + 0.5) * scale;
          const top = originY + (map.top - Math.max(zone[1], zone[3]) + 0.5) * scale;
          const right = originX + (Math.max(zone[0], zone[2]) - map.left + 0.5) * scale;
          const bottom = originY + (map.top - Math.min(zone[1], zone[3]) + 0.5) * scale;
          ctx.fillStyle = MAP_COLORS.forbiddenFill;
          ctx.fillRect(left, top, right - left, bottom - top);
          ctx.strokeStyle = MAP_COLORS.forbidden;
          ctx.lineWidth = Math.max(1.2, Math.min(2.6, scale * 0.68));
          ctx.strokeRect(left, top, right - left, bottom - top);
        }
      }

      if (this._layers.track && (map.track || []).length) {
        ctx.save();
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        ctx.strokeStyle = MAP_COLORS.routeShadow;
        ctx.lineWidth = Math.max(2.7, scale * 1.75);
        for (const segment of cache.segments) {
          ctx.beginPath();
          segment.forEach((point, index) => {
            const screen = toScreen(point[0], point[1]);
            if (index === 0) ctx.moveTo(screen.x, screen.y);
            else ctx.lineTo(screen.x, screen.y);
          });
          ctx.stroke();
        }
        ctx.strokeStyle = MAP_COLORS.route;
        ctx.lineWidth = Math.max(1.15, scale * 0.75);
        for (const segment of cache.segments) {
          ctx.beginPath();
          segment.forEach((point, index) => {
            const screen = toScreen(point[0], point[1]);
            if (index === 0) ctx.moveTo(screen.x, screen.y);
            else ctx.lineTo(screen.x, screen.y);
          });
          ctx.stroke();
        }
        ctx.restore();
      }

      if (this._layers.walls && (map.virtual_walls || []).length) {
        ctx.save();
        ctx.lineCap = "round";
        const segments = map.virtual_walls || [];
        for (const pass of [0, 1]) {
          ctx.strokeStyle = pass === 0 ? MAP_COLORS.wallShadow : MAP_COLORS.walls;
          ctx.lineWidth = pass === 0 ? Math.max(3.3, scale * 1.75) : Math.max(1.2, scale * 0.72);
          for (const wall of segments) {
            const start = toScreen(wall[0], wall[1]);
            const end = toScreen(wall[2], wall[3]);
            ctx.beginPath();
            ctx.moveTo(start.x, start.y);
            ctx.lineTo(end.x, end.y);
            ctx.stroke();
          }
        }
        ctx.restore();
      }

      for (const room of map.rooms || []) {
        const button = this._labelsById.get(Number(room.id));
        if (!button) continue;
        const center = toScreen(
          (Number(room.left) + Number(room.right)) / 2,
          (Number(room.bottom) + Number(room.top)) / 2
        );
        button.style.transform = `translate(${center.x}px, ${center.y}px) translate(-50%, -50%)`;
      }
      this._positionRobotMarker(map, toScreen, vw, vh);
    }
  }

  customElements.define(CARD_TAG, MideaCleaningMapCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD_TAG,
    name: "Midea Cleaning Map",
    description: "Интерактивная карта уборки Midea: комнаты, маршрут, зоны и стены",
    preview: false,
  });
  console.info(`%c ${CARD_TAG} %c v${CARD_VERSION} `, "color: #14181f; background: #ffe25a; font-weight: 700;", "color: #14181f; background: #7ed682;");
}
