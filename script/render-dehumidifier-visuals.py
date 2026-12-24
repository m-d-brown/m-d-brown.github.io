#!/usr/bin/env python3
"""Render the 1200px PNG visuals for home_assistant_dew_point_dehumidifier.md.

Generates SVGs in a temporary directory and rasterizes them with `rsvg-convert`
into `src/content/writeups/images/dehumidifier-dew-point/`.
"""

from __future__ import annotations

import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "src/content/writeups/images/dehumidifier-dew-point"

# Site palette from src/styles/global.scss
CERULEAN = "#2274a5"
CERULEAN_DARK = "#19587e"
CERULEAN_WASH = "#eaf3f9"
ORANGE = "#fca311"
AMBER_TEXT = "#b86b00"
AMBER_STROKE = "#d98200"
AMBER_WASH = "#fef6e7"
INK = "#131b23"
TAUPE = "#816c61"
TAUPE_LIGHT = "#d8d1cc"
GRID = "#e7e3df"
PLOT_BG = "#f8fbfd"
ALICE_BLUE = "#e9f1f7"
WHITE = "#ffffff"

# Alduchov & Eskridge (1996) Magnus constants
B_CONST = 17.625
C_CONST = 243.04


def dew_point_from_rh_f(temp_f: float, rh_pct: float) -> float:
    rh = max(1.0, min(100.0, rh_pct))
    tc = (temp_f - 32.0) / 1.8
    gamma = math.log(rh / 100.0) + (B_CONST * tc) / (C_CONST + tc)
    dc = (C_CONST * gamma) / (B_CONST - gamma)
    return dc * 1.8 + 32.0


def rh_from_dew_point_f(temp_f: float, dew_f: float) -> float:
    tc = (temp_f - 32.0) / 1.8
    dc = (dew_f - 32.0) / 1.8
    exponent = (B_CONST * dc) / (C_CONST + dc) - (B_CONST * tc) / (C_CONST + tc)
    return max(0.0, min(100.0, 100.0 * math.exp(exponent)))


def build_crossover_svg() -> str:
    w, h = 1200, 680
    left, right, top, bottom = 96, 110, 116, 118
    pw = w - left - right  # 994
    ph = h - top - bottom  # 446

    room_f = 68.0
    factor = 0.4
    margin = 1.0
    max_rh = 55.0
    stop_gap = 1.0

    x_min, x_max = 20.0, 65.0
    y_min, y_max = 25.0, 85.0

    def px(t_out: float) -> float:
        return left + (t_out - x_min) / (x_max - x_min) * pw

    def py(rh: float) -> float:
        return top + (y_max - rh) / (y_max - y_min) * ph

    def frame_dp(t_out: float) -> float:
        return t_out + factor * (room_f - t_out) - margin

    max_rh_dp = dew_point_from_rh_f(room_f, max_rh)
    x_cross = (max_rh_dp - (factor * room_f - margin)) / (1.0 - factor)

    xs_left = [x_min + i * 0.25 for i in range(int((x_cross - x_min) / 0.25) + 1)]
    if xs_left[-1] < x_cross:
        xs_left.append(x_cross)
    xs_right = [x_cross] + [
        x_cross + i * 0.25
        for i in range(1, int((x_max - x_cross) / 0.25) + 1)
    ]
    if xs_right[-1] < x_max:
        xs_right.append(x_max)

    def polyline_pts(pairs: list[tuple[float, float]]) -> str:
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in pairs)

    frame_pts_all = [
        (px(t), py(rh_from_dew_point_f(room_f, frame_dp(t))))
        for t in [x_min + i * 0.25 for i in range(int((x_max - x_min) / 0.25) + 1)]
    ]

    active_left = [
        (px(t), py(rh_from_dew_point_f(room_f, frame_dp(t)))) for t in xs_left
    ]
    shutoff_left = [
        (px(t), py(rh_from_dew_point_f(room_f, frame_dp(t) - stop_gap)))
        for t in xs_left
    ]
    band_left = active_left + list(reversed(shutoff_left))

    shutoff_right_rh = rh_from_dew_point_f(room_f, max_rh_dp - stop_gap)
    active_right = [(px(x_cross), py(max_rh)), (px(x_max), py(max_rh))]
    shutoff_right = [
        (px(x_cross), py(shutoff_right_rh)),
        (px(x_max), py(shutoff_right_rh)),
    ]
    band_right = active_right + list(reversed(shutoff_right))

    cold_x = 38.0
    cold_dp = frame_dp(cold_x)
    cold_rh = rh_from_dew_point_f(room_f, cold_dp)
    mild_x = 58.0
    mild_rh = max_rh
    mild_frame_rh = rh_from_dew_point_f(room_f, frame_dp(mild_x))

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
    )
    parts.append(
        """  <defs>
    <clipPath id="plot-clip">
      <rect x="96" y="150" width="994" height="412"/>
    </clipPath>
    <style>
      .sans { font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; }
      .mono { font-family: Menlo, Monaco, 'Courier New', monospace; }
    </style>
  </defs>"""
    )

    parts.append(f'  <rect width="{w}" height="{h}" fill="{WHITE}"/>')

    parts.append(
        f'  <text x="{left}" y="46" class="sans" font-size="24" font-weight="700" fill="{INK}">Active dehumidifier ceiling across outdoor temperatures</text>'
    )
    parts.append(
        f'  <text x="{left}" y="74" class="sans" font-size="14.5" fill="{TAUPE}">68 °F room · 0.4 window-frame factor · 1.0 °F margin · 55% max RH · 1.0 °F stop gap</text>'
    )

    parts.append(
        f'  <rect x="{left}" y="{top}" width="{pw}" height="{ph}" fill="{PLOT_BG}" stroke="{TAUPE_LIGHT}" stroke-width="1"/>'
    )
    cx = px(x_cross)
    banner_h = 34
    parts.append(
        f'  <rect x="{left}" y="{top}" width="{cx - left:.1f}" height="{banner_h}" fill="{CERULEAN_WASH}"/>'
    )
    parts.append(
        f'  <rect x="{cx:.1f}" y="{top}" width="{left + pw - cx:.1f}" height="{banner_h}" fill="{AMBER_WASH}"/>'
    )
    parts.append(
        f'  <line x1="{left}" y1="{top + banner_h}" x2="{left + pw}" y2="{top + banner_h}" stroke="{TAUPE_LIGHT}" stroke-width="1"/>'
    )
    parts.append(
        f'  <text x="{(left + cx) / 2:.1f}" y="{top + 22}" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="{CERULEAN_DARK}">← Window frame governs</text>'
    )
    parts.append(
        f'  <text x="{(cx + left + pw) / 2:.1f}" y="{top + 22}" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="{AMBER_TEXT}">Max RH (55%) governs →</text>'
    )

    for rh in range(30, 85, 10):
        yy = py(rh)
        parts.append(
            f'  <line x1="{left}" y1="{yy:.1f}" x2="{left + pw}" y2="{yy:.1f}" stroke="{GRID}" stroke-width="1"/>'
        )
        parts.append(
            f'  <text x="{left - 12}" y="{yy + 5:.1f}" text-anchor="end" class="sans" font-size="13" fill="{TAUPE}">{rh}%</text>'
        )

    for t in range(20, 66, 5):
        xx = px(t)
        parts.append(
            f'  <line x1="{xx:.1f}" y1="{top + banner_h}" x2="{xx:.1f}" y2="{top + ph}" stroke="{GRID}" stroke-width="1"/>'
        )
        parts.append(
            f'  <text x="{xx:.1f}" y="{top + ph + 24}" text-anchor="middle" class="sans" font-size="13" fill="{TAUPE}">{t}°</text>'
        )

    for dp in [35, 40, 45, 50, 55, 60]:
        rh_eq = rh_from_dew_point_f(room_f, float(dp))
        if y_min <= rh_eq <= y_max - 4:
            yy = py(rh_eq)
            parts.append(
                f'  <line x1="{left + pw}" y1="{yy:.1f}" x2="{left + pw + 6}" y2="{yy:.1f}" stroke="{TAUPE}" stroke-width="1"/>'
            )
            parts.append(
                f'  <text x="{left + pw + 12}" y="{yy + 4.5:.1f}" text-anchor="start" class="sans" font-size="13" fill="{TAUPE}">{dp} °F</text>'
            )

    parts.append(
        f'  <text x="{left + pw / 2:.1f}" y="{top + ph + 54}" text-anchor="middle" class="sans" font-size="14.5" font-weight="600" fill="{INK}">Outdoor temperature (°F)</text>'
    )
    parts.append(
        f'  <text x="30" y="{top + ph / 2:.1f}" text-anchor="middle" transform="rotate(-90 30 {top + ph / 2:.1f})" class="sans" font-size="14.5" font-weight="600" fill="{INK}">Indoor relative humidity (% RH)</text>'
    )
    parts.append(
        f'  <text x="{w - 26}" y="{top + ph / 2:.1f}" text-anchor="middle" transform="rotate(90 {w - 26} {top + ph / 2:.1f})" class="sans" font-size="14.5" font-weight="600" fill="{TAUPE}">Equivalent indoor dew point (°F at 68 °F)</text>'
    )

    parts.append(
        f'  <line x1="{cx:.1f}" y1="{top + banner_h}" x2="{cx:.1f}" y2="{top + ph}" stroke="{TAUPE}" stroke-width="1.5" stroke-dasharray="6,5" opacity="0.7"/>'
    )
    parts.append(
        f'  <rect x="{cx - 66:.1f}" y="{top + ph - 30}" width="132" height="22" rx="4" fill="{WHITE}" stroke="{TAUPE_LIGHT}" stroke-width="1"/>'
    )
    parts.append(
        f'  <text x="{cx:.1f}" y="{top + ph - 14.5}" text-anchor="middle" class="sans" font-size="12" font-weight="600" fill="{TAUPE}">Crossover ({x_cross:.1f} °F)</text>'
    )

    parts.append('  <g clip-path="url(#plot-clip)">')
    parts.append(
        f'    <polygon points="{polyline_pts(band_left)}" fill="{CERULEAN}" fill-opacity="0.14"/>'
    )
    parts.append(
        f'    <polygon points="{polyline_pts(band_right)}" fill="{ORANGE}" fill-opacity="0.16"/>'
    )
    parts.append(
        f'    <polyline points="{polyline_pts(frame_pts_all)}" fill="none" stroke="{CERULEAN}" stroke-width="2" stroke-dasharray="7,5" opacity="0.55"/>'
    )
    parts.append(
        f'    <line x1="{left}" y1="{py(max_rh):.1f}" x2="{cx:.1f}" y2="{py(max_rh):.1f}" stroke="{AMBER_STROKE}" stroke-width="2" stroke-dasharray="7,5" opacity="0.55"/>'
    )
    parts.append(
        f'    <polyline points="{polyline_pts(shutoff_left)}" fill="none" stroke="{CERULEAN}" stroke-width="1.6" stroke-dasharray="3,4" opacity="0.85"/>'
    )
    parts.append(
        f'    <polyline points="{polyline_pts(shutoff_right)}" fill="none" stroke="{AMBER_STROKE}" stroke-width="1.6" stroke-dasharray="3,4" opacity="0.85"/>'
    )
    parts.append(
        f'    <polyline points="{polyline_pts(active_left)}" fill="none" stroke="{CERULEAN}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
    )
    parts.append(
        f'    <polyline points="{polyline_pts(active_right)}" fill="none" stroke="{AMBER_STROKE}" stroke-width="4" stroke-linecap="round"/>'
    )
    parts.append("  </g>")

    parts.append(
        f'  <circle cx="{cx:.1f}" cy="{py(max_rh):.1f}" r="4.5" fill="{WHITE}" stroke="{INK}" stroke-width="2"/>'
    )

    ax1, ay1 = px(cold_x), py(cold_rh)
    parts.append(
        f'  <line x1="{ax1 - 6:.1f}" y1="{ay1 - 8:.1f}" x2="{ax1 - 76:.1f}" y2="{ay1 - 74:.1f}" stroke="{CERULEAN_DARK}" stroke-width="1.5"/>'
    )
    parts.append(
        f'  <circle cx="{ax1:.1f}" cy="{ay1:.1f}" r="6.5" fill="{CERULEAN}" stroke="{WHITE}" stroke-width="2.5"/>'
    )
    bx1, by1 = ax1 - 266, ay1 - 122
    parts.append(
        f'  <rect x="{bx1:.1f}" y="{by1:.1f}" width="218" height="52" rx="6" fill="{WHITE}" stroke="{CERULEAN}" stroke-width="1.4"/>'
    )
    parts.append(
        f'  <text x="{bx1 + 12:.1f}" y="{by1 + 21:.1f}" class="sans" font-size="13" font-weight="700" fill="{CERULEAN_DARK}">Cold night (38 °F outside)</text>'
    )
    parts.append(
        f'  <text x="{bx1 + 12:.1f}" y="{by1 + 40:.1f}" class="sans" font-size="12.5" fill="{INK}">Start &gt; 50.6% RH (49.0 °F DP)</text>'
    )

    ax2, ay2 = px(mild_x), py(mild_rh)
    parts.append(
        f'  <line x1="{ax2:.1f}" y1="{ay2 + 8:.1f}" x2="{ax2:.1f}" y2="{ay2 + 64:.1f}" stroke="{AMBER_TEXT}" stroke-width="1.5"/>'
    )
    parts.append(
        f'  <circle cx="{ax2:.1f}" cy="{ay2:.1f}" r="6.5" fill="{AMBER_STROKE}" stroke="{WHITE}" stroke-width="2.5"/>'
    )
    bx2, by2 = ax2 - 128, ay2 + 64
    parts.append(
        f'  <rect x="{bx2:.1f}" y="{by2:.1f}" width="236" height="52" rx="6" fill="{WHITE}" stroke="{AMBER_STROKE}" stroke-width="1.4"/>'
    )
    parts.append(
        f'  <text x="{bx2 + 12:.1f}" y="{by2 + 21:.1f}" class="sans" font-size="13" font-weight="700" fill="{AMBER_TEXT}">Mild damp day (58 °F outside)</text>'
    )
    parts.append(
        f'  <text x="{bx2 + 12:.1f}" y="{by2 + 40:.1f}" class="sans" font-size="12.5" fill="{INK}">Start &gt; 55.0% RH (51.2 °F DP)</text>'
    )

    ax3, ay3 = px(mild_x), py(mild_frame_rh)
    parts.append(
        f'  <line x1="{ax3 - 8:.1f}" y1="{ay3:.1f}" x2="{ax3 - 56:.1f}" y2="{ay3:.1f}" stroke="{CERULEAN}" stroke-width="1.4" stroke-dasharray="4,3"/>'
    )
    parts.append(
        f'  <circle cx="{ax3:.1f}" cy="{ay3:.1f}" r="5.5" fill="{WHITE}" stroke="{CERULEAN}" stroke-width="2.2"/>'
    )
    parts.append(
        f'  <rect x="{ax3 - 268:.1f}" y="{ay3 - 15:.1f}" width="212" height="30" rx="5" fill="{WHITE}" stroke="{TAUPE_LIGHT}" stroke-width="1"/>'
    )
    parts.append(
        f'  <text x="{ax3 - 162:.1f}" y="{ay3 + 4.5:.1f}" text-anchor="middle" class="sans" font-size="12.5" fill="{CERULEAN_DARK}">Frame alone: 78.3% RH</text>'
    )

    sg_x = 29.0
    sg_y = py(rh_from_dew_point_f(room_f, frame_dp(sg_x) - stop_gap))
    parts.append(
        f'  <line x1="{px(sg_x) + 4:.1f}" y1="{sg_y + 4:.1f}" x2="{px(sg_x) + 42:.1f}" y2="{sg_y + 38:.1f}" stroke="{TAUPE}" stroke-width="1.3"/>'
    )
    parts.append(
        f'  <text x="{px(sg_x) + 48:.1f}" y="{sg_y + 42:.1f}" class="sans" font-size="12.5" fill="{TAUPE}">1.0 °F stop-gap band (shuts off below)</text>'
    )

    ly = h - 22
    legend_items = [
        (left + 120, CERULEAN, "4", "", "Active limit (window frame)"),
        (left + 370, AMBER_STROKE, "4", "", "Active limit (55% max RH)"),
        (left + 615, TAUPE, "1.8", "3,4", "Shutoff threshold (−1.0 °F DP)"),
    ]
    for lx, color, sw, dash, label in legend_items:
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'  <line x1="{lx}" y1="{ly - 4}" x2="{lx + 28}" y2="{ly - 4}" stroke="{color}" stroke-width="{sw}"{dash_attr}/>'
        )
        parts.append(
            f'  <text x="{lx + 36}" y="{ly}" class="sans" font-size="13" fill="{INK}">{label}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def build_data_flow_svg() -> str:
    w, h = 1200, 510
    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
    )
    parts.append(
        """  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8.5 5 L 0 8.5 z" fill="#816c61"/>
    </marker>
    <marker id="arrow-sm" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8.5 5 L 0 8.5 z" fill="#816c61"/>
    </marker>
    <style>
      .sans { font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; }
      .mono { font-family: Menlo, Monaco, 'Courier New', monospace; }
    </style>
  </defs>"""
    )

    parts.append(f'  <rect width="{w}" height="{h}" fill="{WHITE}"/>')

    parts.append(
        f'  <text x="44" y="46" class="sans" font-size="24" font-weight="700" fill="{INK}">Home Assistant dehumidifier control pipeline</text>'
    )
    parts.append(
        f'  <text x="44" y="72" class="sans" font-size="14.5" fill="{TAUPE}">Four stages from external room and outdoor sensors to continuous-mode control</text>'
    )

    card_y = 98
    card_h = 330
    card_w = 252
    gap = 34
    xs = [44 + i * (card_w + gap) for i in range(4)]
    headers = [
        ("1. Inputs", TAUPE, "#f7f5f3"),
        ("2. Limits", CERULEAN, CERULEAN_WASH),
        ("3. Decision", AMBER_STROKE, AMBER_WASH),
        ("4. Control", INK, "#f2f5f7"),
    ]

    for x, (title, hdr_color, body_tint) in zip(xs, headers):
        parts.append(
            f'  <rect x="{x}" y="{card_y}" width="{card_w}" height="{card_h}" rx="10" fill="{body_tint}" stroke="{TAUPE_LIGHT}" stroke-width="1.2"/>'
        )
        parts.append(
            f'  <path d="M {x + 10} {card_y} H {x + card_w - 10} Q {x + card_w} {card_y} {x + card_w} {card_y + 10} V {card_y + 40} H {x} V {card_y + 10} Q {x} {card_y} {x + 10} {card_y} Z" fill="{hdr_color}"/>'
        )
        parts.append(
            f'  <text x="{x + 16}" y="{card_y + 26}" class="sans" font-size="15.5" font-weight="700" fill="{WHITE}">{title}</text>'
        )

    arrow_y = card_y + 175
    for i in range(3):
        x1 = xs[i] + card_w + 3
        x2 = xs[i + 1] - 5
        parts.append(
            f'  <line x1="{x1}" y1="{arrow_y}" x2="{x2}" y2="{arrow_y}" stroke="{TAUPE}" stroke-width="2.4" marker-end="url(#arrow)"/>'
        )

    # Card 1: Inputs
    x = xs[0]
    parts.append(
        f'  <text x="{x + 16}" y="{card_y + 66}" class="sans" font-size="12.5" font-weight="700" fill="{TAUPE}">EXTERNAL SENSORS</text>'
    )
    sensors = [
        "sensor.room_temperature",
        "sensor.room_dew_point",
        "sensor.outdoor_temperature",
    ]
    for idx, name in enumerate(sensors):
        by = card_y + 78 + idx * 42
        parts.append(
            f'  <rect x="{x + 14}" y="{by}" width="{card_w - 28}" height="32" rx="6" fill="{WHITE}" stroke="{TAUPE_LIGHT}" stroke-width="1"/>'
        )
        parts.append(
            f'  <text x="{x + 24}" y="{by + 20.5}" class="mono" font-size="11.5" fill="{INK}">{name}</text>'
        )

    sy = card_y + 216
    parts.append(
        f'  <rect x="{x + 14}" y="{sy}" width="{card_w - 28}" height="96" rx="8" fill="{WHITE}" stroke="{TAUPE}" stroke-width="1.2" stroke-dasharray="5,4"/>'
    )
    parts.append(
        f'  <text x="{x + 26}" y="{sy + 22}" class="sans" font-size="12.5" font-weight="700" fill="{INK}">4 tuning sliders (shared)</text>'
    )
    parts.append(
        f'  <text x="{x + 26}" y="{sy + 44}" class="sans" font-size="12" fill="{TAUPE}">• Max RH: 55%</text>'
    )
    parts.append(
        f'  <text x="{x + 26}" y="{sy + 63}" class="sans" font-size="12" fill="{TAUPE}">• Frame factor: 0.4</text>'
    )
    parts.append(
        f'  <text x="{x + 26}" y="{sy + 82}" class="sans" font-size="12" fill="{TAUPE}">• Margin &amp; stop gap: 1.0 °F</text>'
    )

    # Card 2: Limits
    x = xs[1]
    b1y = card_y + 58
    parts.append(
        f'  <rect x="{x + 14}" y="{b1y}" width="{card_w - 28}" height="64" rx="7" fill="{WHITE}" stroke="{TAUPE_LIGHT}" stroke-width="1"/>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{b1y + 23}" class="mono" font-size="11" font-weight="700" fill="{INK}">window_frame_temperature</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{b1y + 44}" class="sans" font-size="12" fill="{TAUPE}">outdoor + factor × (room − out)</text>'
    )
    parts.append(
        f'  <line x1="{x + card_w / 2:.1f}" y1="{b1y + 64}" x2="{x + card_w / 2:.1f}" y2="{b1y + 84}" stroke="{TAUPE}" stroke-width="1.8" marker-end="url(#arrow-sm)"/>'
    )
    b2y = b1y + 88
    parts.append(
        f'  <rect x="{x + 14}" y="{b2y}" width="{card_w - 28}" height="80" rx="8" fill="{WHITE}" stroke="{CERULEAN}" stroke-width="2"/>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{b2y + 23}" class="mono" font-size="12" font-weight="700" fill="{CERULEAN_DARK}">humidity.jinja (shared)</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{b2y + 45}" class="sans" font-size="12" fill="{INK}">dew_point_limit() picks the</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{b2y + 63}" class="sans" font-size="12" fill="{INK}">lower of frame vs. 55% RH</text>'
    )
    parts.append(
        f'  <line x1="{x + card_w / 2:.1f}" y1="{b2y + 80}" x2="{x + card_w / 2:.1f}" y2="{b2y + 100}" stroke="{TAUPE}" stroke-width="1.8" marker-end="url(#arrow-sm)"/>'
    )
    b3y = b2y + 104
    parts.append(
        f'  <rect x="{x + 14}" y="{b3y}" width="{card_w - 28}" height="62" rx="7" fill="{WHITE}" stroke="{TAUPE_LIGHT}" stroke-width="1"/>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{b3y + 24}" class="mono" font-size="11" font-weight="700" fill="{INK}">dehumidifier_dew_point_limit</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{b3y + 45}" class="sans" font-size="12" fill="{TAUPE}">Active start threshold (°F)</text>'
    )

    # Card 3: Decision
    x = xs[2]
    d1y = card_y + 58
    parts.append(
        f'  <rect x="{x + 14}" y="{d1y}" width="{card_w - 28}" height="140" rx="8" fill="{WHITE}" stroke="{AMBER_STROKE}" stroke-width="1.8"/>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{d1y + 24}" class="mono" font-size="11.5" font-weight="700" fill="{AMBER_TEXT}">room_dehumidifier_needed</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{d1y + 50}" class="sans" font-size="12.5" fill="{INK}">• On when dew &gt; limit</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{d1y + 74}" class="sans" font-size="12.5" fill="{INK}">• Off when dew &lt; limit − gap</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{d1y + 98}" class="sans" font-size="12.5" fill="{INK}">• Holds this.state in band</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{d1y + 122}" class="sans" font-size="11.5" fill="{TAUPE}">Startup fallback: live unit state</text>'
    )

    d2y = card_y + 216
    parts.append(
        f'  <rect x="{x + 14}" y="{d2y}" width="{card_w - 28}" height="96" rx="8" fill="{WHITE}" stroke="{TAUPE}" stroke-width="1.2" stroke-dasharray="5,4"/>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{d2y + 22}" class="sans" font-size="12.5" font-weight="700" fill="{INK}">Optional gates &amp; alerts</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{d2y + 45}" class="mono" font-size="11" fill="{TAUPE}">peak_electricity_hours</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{d2y + 62}" class="sans" font-size="11.5" fill="{TAUPE}">Pauses drying during peak rates</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{d2y + 84}" class="mono" font-size="11" fill="{TAUPE}">tank_full_latch (1m hold)</text>'
    )

    # Card 4: Control
    x = xs[3]
    c1y = card_y + 58
    parts.append(
        f'  <rect x="{x + 14}" y="{c1y}" width="{card_w - 28}" height="64" rx="7" fill="{WHITE}" stroke="{TAUPE_LIGHT}" stroke-width="1"/>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{c1y + 23}" class="mono" font-size="11" font-weight="700" fill="{INK}">room_dehumidifier_control</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{c1y + 44}" class="sans" font-size="12" fill="{TAUPE}">Automation (mode: queued)</text>'
    )
    parts.append(
        f'  <line x1="{x + card_w / 2:.1f}" y1="{c1y + 64}" x2="{x + card_w / 2:.1f}" y2="{c1y + 84}" stroke="{TAUPE}" stroke-width="1.8" marker-end="url(#arrow-sm)"/>'
    )
    c2y = c1y + 88
    parts.append(
        f'  <rect x="{x + 14}" y="{c2y}" width="{card_w - 28}" height="68" rx="8" fill="{WHITE}" stroke="{INK}" stroke-width="1.8"/>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{c2y + 23}" class="mono" font-size="11.5" font-weight="700" fill="{INK}">reconcile_dehumidifier</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{c2y + 43}" class="sans" font-size="12" fill="{TAUPE}">Shared script (mode: parallel)</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{c2y + 60}" class="sans" font-size="11.5" fill="{TAUPE}">wait_template packet barriers</text>'
    )
    parts.append(
        f'  <line x1="{x + card_w / 2:.1f}" y1="{c2y + 68}" x2="{x + card_w / 2:.1f}" y2="{c2y + 88}" stroke="{TAUPE}" stroke-width="1.8" marker-end="url(#arrow-sm)"/>'
    )
    c3y = c2y + 92
    parts.append(
        f'  <rect x="{x + 14}" y="{c3y}" width="{card_w - 28}" height="74" rx="7" fill="{WHITE}" stroke="{TAUPE_LIGHT}" stroke-width="1"/>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{c3y + 23}" class="mono" font-size="11.5" font-weight="700" fill="{INK}">humidifier.dehumidifier</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{c3y + 44}" class="sans" font-size="12" fill="{INK}">turn_on → continuous → low</text>'
    )
    parts.append(
        f'  <text x="{x + 24}" y="{c3y + 62}" class="sans" font-size="11.5" fill="{TAUPE}">(or turn_off when dry / peak)</text>'
    )

    fy = 448
    parts.append(
        f'  <rect x="44" y="{fy}" width="{w - 88}" height="40" rx="8" fill="{ALICE_BLUE}" stroke="{TAUPE_LIGHT}" stroke-width="1"/>'
    )
    parts.append(
        f'  <text x="{w / 2:.1f}" y="{fy + 25}" text-anchor="middle" class="sans" font-size="13.5" fill="{INK}"><tspan font-weight="700">Shared across rooms:</tspan>   humidity.jinja   ·   4 tuning sliders   ·   reconcile_dehumidifier script</text>'
    )

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    rsvg = shutil.which("rsvg-convert")
    if not rsvg:
        print(
            "Error: rsvg-convert not found on PATH (install librsvg).",
            file=sys.stderr,
        )
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        ("ceilings-crossover", build_crossover_svg()),
        ("ha-data-flow", build_data_flow_svg()),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for name, svg in specs:
            svg_path = tmp_dir / f"{name}.svg"
            png_path = OUT_DIR / f"{name}.png"
            svg_path.write_text(svg, encoding="utf-8")
            subprocess.run(
                [rsvg, "-w", "1200", "-o", str(png_path), str(svg_path)],
                check=True,
            )
            print(f"Wrote {png_path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
