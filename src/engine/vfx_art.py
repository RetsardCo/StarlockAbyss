"""AAA HDR Vector VFX, Visible Chamber Walls, Black Hole Warp Portals, Ships, Enemies & Pickups.

Built directly on V1's Renderer2D (solid + additive glow + 4-shape GPU SDF particles) in +Y UP space!
"""
from __future__ import annotations

import colorsys
import math
import random

from src import config
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.engine.renderer import Renderer2D


def _hsv_hdr(h: float, s: float = 0.88, v: float = 1.0, boost: float = 2.85) -> tuple[float, float, float]:
    rr, gg, bb = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return (rr * boost, gg * boost, bb * boost)


PLAYER_SLOT_COLORS: tuple[tuple[float, float, float], ...] = (
    (0.35, 2.35, 2.95),  # P1 Cyan
    (2.90, 2.20, 0.45),  # P2 Gold
    (0.45, 2.75, 1.75),  # P3 Mint
    (2.10, 0.75, 2.95),  # P4 Violet
)


def _xf(pts: list[tuple[float, float]], x: float, y: float, angle: float, scale: float = 1.0) -> list[tuple[float, float]]:
    c = math.cos(angle)
    s = math.sin(angle)
    return [(x + (px * c - py * s) * scale, y + (px * s + py * c) * scale) for px, py in pts]


# ===========================================================================
# 1. VISIBLE ARMORED CHAMBER WALLS & CORNER PYLONS (100% Exact Collision Bounds!)
# ===========================================================================
def draw_chamber_walls(
    r: Renderer2D,
    half_w: float,
    half_h: float,
    accent: tuple[float, float, float],
    time_sec: float,
    open_doors: dict[str, str] | None = None,  # dir -> room_type ("BOSS", "COMBAT", etc.)
    cleared: bool = True,
) -> None:
    """Draws thick, unmistakable armored energy walls right at the exact physical collision boundary."""
    open_doors = open_doors or {}
    span = config.DOOR_HALF_SPAN

    # Helper to draw a wall segment with solid dark steel backing + bright HDR inner energy rail + chevrons
    def _wall_seg(x0: float, y0: float, x1: float, y1: float) -> None:
        r.solid.add_line(x0, y0, x1, y1, 18.0, (0.07, 0.10, 0.16), 0.96)
        r.glow.add_line(x0, y0, x1, y1, 4.5, accent, 0.92)
        r.glow_line(x0, y0, x1, y1, 2.2, (accent[0] * 1.25, accent[1] * 1.25, accent[2] * 1.25), 0.95)

    # North wall (+half_h) & South wall (-half_h)
    for dname, wy in (("N", half_h), ("S", -half_h)):
        if dname in open_doors:
            _wall_seg(-half_w, wy, -span, wy)
            _wall_seg(span, wy, half_w, wy)
            # Door frame pillars
            for px in (-span, span):
                r.solid.add_circle_fill(px, wy, 13.0, (0.10, 0.14, 0.22), 1.0, 8)
                r.glow.add_ring(px, wy, 13.0, 2.8, accent, 0.95, 8)
            if not cleared:
                # Sealed Crimson Laser Gate
                r.glow_line(-span, wy, span, wy, 5.5, config.COL_ENEMY_BULLET, 0.95)
                r.glow_line(-span, wy + (6 if dname == "S" else -6), span, wy + (6 if dname == "S" else -6), 2.5, config.COL_ENEMY_ORB, 0.75)
        else:
            _wall_seg(-half_w, wy, half_w, wy)

    # East wall (+half_w) & West wall (-half_w)
    for dname, wx in (("E", half_w), ("W", -half_w)):
        if dname in open_doors:
            _wall_seg(wx, -half_h, wx, -span)
            _wall_seg(wx, span, wx, half_h)
            for py in (-span, span):
                r.solid.add_circle_fill(wx, py, 13.0, (0.10, 0.14, 0.22), 1.0, 8)
                r.glow.add_ring(wx, py, 13.0, 2.8, accent, 0.95, 8)
            if not cleared:
                r.glow_line(wx, -span, wx, span, 5.5, config.COL_ENEMY_BULLET, 0.95)
                r.glow_line(wx + (6 if dname == "W" else -6), -span, wx + (6 if dname == "W" else -6), span, 2.5, config.COL_ENEMY_ORB, 0.75)
        else:
            _wall_seg(wx, -half_h, wx, half_h)

    # Corner Armored Bunker Pylons with pulsing beacon cores
    pulse = 0.72 + 0.28 * math.sin(time_sec * 4.0)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx, cy = sx * half_w, sy * half_h
            r.solid.add_circle_fill(cx, cy, 22.0, (0.08, 0.11, 0.19), 1.0, 8)
            r.glow.add_ring(cx, cy, 22.0, 3.2, accent, 0.95, 8)
            r.glow.add_circle_fill(cx, cy, 7.5 * pulse, accent, 0.95, 10)


# ===========================================================================
# 2. SWIRLING ANIMATED WARP PORTALS (COLOR-CODED) + DISTINCT ECLIPSE ULT & PEDESTALS
# ===========================================================================
PORTAL_THEMES: dict[str, tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = {
    "normal":     ((0.32, 1.85, 2.75), (0.85, 2.45, 2.85), (2.30, 2.75, 2.95)),
    "treasure":   ((2.70, 1.95, 0.35), (2.85, 2.45, 0.95), (2.95, 2.75, 2.05)),
    "anomaly":    ((1.85, 0.45, 2.85), (1.25, 0.95, 2.75), (2.65, 2.15, 2.95)),
    "miniboss":   ((2.85, 1.05, 0.22), (2.85, 1.95, 0.48), (2.95, 2.55, 1.75)),
    "boss":       ((2.75, 0.25, 0.52), (2.75, 1.35, 0.35), (2.95, 2.35, 1.95)),
    "next_orbit": ((0.28, 2.75, 1.85), (2.85, 2.25, 0.55), (2.95, 2.95, 2.35)),
}


def draw_black_hole_portal(
    r: Renderer2D,
    x: float,
    y: float,
    radius: float,
    time_sec: float,
    is_boss: bool = False,
    emit_particles: bool = True,
    theme: str | None = None,
) -> None:
    """Renders a color-coded swirling Warp Portal with accretion spirals & event horizon."""
    tkey = theme if (theme in PORTAL_THEMES) else ("boss" if is_boss else "normal")
    outer_col, inner_col, photon_col = PORTAL_THEMES[tkey]

    # Outer gravitational lensing aura
    r.glow.add_ring(x, y, radius * 1.28, 7.5, outer_col, 0.28, 32)
    r.glow.add_ring(x, y, radius * 1.05, 3.6, outer_col, 0.65, 32)

    # Next-Orbit Center Warp Gate gets a rotating geometric star-gate frame!
    if tkey == "next_orbit":
        r.glow.add_ring(x, y, radius * 1.38 + 4.0 * math.sin(time_sec * 4.5), 3.4, inner_col, 0.92, 6, time_sec * 0.9, time_sec * 0.9 + math.tau)
        r.glow.add_ring(x, y, radius * 1.18, 2.6, outer_col, 0.85, 6, -time_sec * 1.2, -time_sec * 1.2 + math.tau)

    # 3 Counter-rotating glowing accretion spiral arcs
    for k in range(3):
        a0 = time_sec * 2.4 + k * (math.tau / 3.0)
        r.glow.add_ring(x, y, radius * 0.88, 4.2, inner_col, 0.88, 16, a0, a0 + 1.45)
        a1 = -time_sec * 3.4 + k * (math.tau / 3.0)
        r.glow.add_ring(x, y, radius * 0.64, 3.2, outer_col, 0.92, 14, a1, a1 + 1.35)

    # Jet-black Event Horizon core + blinding photon ring
    r.solid.add_circle_fill(x, y, radius * 0.50, (0.01, 0.01, 0.02), 1.0, 24)
    r.glow.add_ring(x, y, radius * 0.52, 3.2, photon_col, 0.98, 24)

    # Subtle continuous inward-pulling accretion streaks
    if emit_particles and random.random() < 0.45:
        ang = random.uniform(0.0, math.tau)
        dist = radius * random.uniform(1.15, 1.65)
        px = x + math.cos(ang) * dist
        py = y + math.sin(ang) * dist
        vx = (-math.cos(ang) * 95.0 - math.sin(ang) * 85.0)
        vy = (-math.sin(ang) * 95.0 + math.cos(ang) * 85.0)
        r.particles.spawn(px, py, vx, vy, 9.0, 2.8, inner_col, 0.48, shape=3.0, drag=1.2, alpha=0.88)


def draw_eclipse_singularity(
    r: Renderer2D,
    x: float,
    y: float,
    radius: float,
    time_sec: float,
    emit_particles: bool = True,
) -> None:
    """Distinct Shattered Eclipse Nova visual for Umbra IX's Ultimate (not a portal!)."""
    mag_col = (2.85, 0.32, 1.75)
    vio_col = (1.55, 0.42, 2.95)
    hot_col = (2.95, 2.15, 2.85)

    # Twin tilted diamond / star-burst eclipse blades rotating in opposite directions
    r.glow.add_ring(x, y, radius * 1.42, 2.8, vio_col, 0.55, 4, time_sec * 2.6, time_sec * 2.6 + math.tau)
    r.glow.add_ring(x, y, radius * 1.18, 3.6, mag_col, 0.85, 4, -time_sec * 3.4 + 0.78, -time_sec * 3.4 + 0.78 + math.tau)

    # 8 jagged gravitational shear spokes radiating from the eclipse rim
    for k in range(8):
        ang = time_sec * 1.8 + k * (math.tau / 8.0)
        r0 = radius * 0.48
        r1 = radius * (1.28 + 0.18 * math.sin(time_sec * 9.0 + k))
        r.glow_line(
            x + math.cos(ang) * r0, y + math.sin(ang) * r0,
            x + math.cos(ang) * r1, y + math.sin(ang) * r1,
            2.6, mag_col if k % 2 == 0 else vio_col, 0.82,
        )

    # Pulsing crimson-violet core (luminous nova core instead of black portal hole)
    pulse = 0.92 + 0.14 * math.sin(time_sec * 12.0)
    r.solid.add_circle_fill(x, y, radius * 0.42 * pulse, (0.28, 0.04, 0.22), 0.95, 16)
    r.glow.add_circle_fill(x, y, radius * 0.26 * pulse, hot_col, 0.95, 16)
    r.glow.add_ring(x, y, radius * 0.56 * pulse, 3.8, mag_col, 0.96, 20)

    if emit_particles and random.random() < 0.55:
        ang = random.uniform(0.0, math.tau)
        dist = radius * random.uniform(0.6, 1.55)
        px = x + math.cos(ang) * dist
        py = y + math.sin(ang) * dist
        vx = -math.sin(ang) * 145.0 - math.cos(ang) * 55.0
        vy = math.cos(ang) * 145.0 - math.sin(ang) * 55.0
        r.particles.spawn(px, py, vx, vy, 7.5, 2.2, mag_col if random.random() < 0.5 else hot_col, 0.36, shape=2.0, drag=1.4, alpha=0.92)


def draw_room_pedestal(
    r: Renderer2D,
    x: float,
    y: float,
    kind: str,
    time_sec: float,
    used: bool = False,
) -> None:
    """Renders an interactable Hull Evolution Mutator or Cosmic Anomaly pedestal inside the room."""
    if used:
        r.glow.add_ring(x, y, 26.0, 2.0, (0.35, 0.45, 0.60), 0.38, 6, 0.0, math.tau)
        return
    col = (2.85, 2.15, 0.45) if kind == "mutator" else (1.95, 0.55, 2.90)
    accent = (0.55, 2.55, 2.85) if kind == "mutator" else (2.75, 1.45, 2.95)
    pulse = 1.0 + 0.12 * math.sin(time_sec * 5.0)
    # Outer interaction range indicator
    r.glow.add_ring(x, y, 56.0 * pulse, 2.2, col, 0.45, 24)
    # Rotating geometric altar prism
    sides = 6 if kind == "mutator" else 5
    r.solid.add_circle_fill(x, y, 24.0, (0.08, 0.10, 0.18), 0.95, sides)
    r.glow.add_ring(x, y, 28.0, 3.6, col, 0.95, sides, time_sec * 1.4, time_sec * 1.4 + math.tau)
    r.glow.add_ring(x, y, 16.0, 2.8, accent, 0.92, 4, -time_sec * 2.2, -time_sec * 2.2 + math.tau)
    r.glow.add_circle_fill(x, y, 7.5 * pulse, (2.95, 2.85, 2.45), 0.96, 12)



# ===========================================================================
# 3. 12 PLAYABLE SHIPS + 5 HILL-CLIMB PART LAYERS + PAINTS & GEOMETRIC SKINS
# ===========================================================================
def draw_player_ship(
    r: Renderer2D,
    x: float,
    y: float,
    angle: float,
    ship_id: str,
    parts: dict[str, int],
    time_sec: float,
    trail_pts: list[tuple[float, float]] | None = None,
    shield_alpha: float = 0.0,
    invuln: bool = False,
    scale: float = 1.0,
    paint_id: str = "default",
    skin_id: str = "standard",
    player_slot: int = 0,
    ghost_alpha: float = 1.0,
) -> None:
    from ..game.data import SHIP_PAINTS

    thr_lv = parts.get("thrusters", 1)
    hull_lv = parts.get("hull", 1)
    core_lv = parts.get("core", 1)
    weap_lv = parts.get("weapons", 1)
    coll_lv = parts.get("collector", 1)

    themes = {
        "vex_09":       (config.COL_VEX_HULL, config.COL_VEX_GOLD, config.COL_VEX_CORE),
        "kestrel_iv":   ((0.20, 0.09, 0.14), (2.40, 0.45, 0.58), (2.50, 1.60, 0.45)),
        "bastion_vii":  ((0.12, 0.19, 0.22), (0.42, 2.15, 1.80), (2.25, 1.70, 0.42)),
        "seraph_xii":   ((0.16, 0.14, 0.26), (1.35, 1.85, 2.60), (2.25, 0.90, 2.60)),
        "solaris_00":   ((0.26, 0.22, 0.16), (2.60, 2.10, 0.68), (2.70, 2.50, 1.95)),
        "umbra_ix":     ((0.11, 0.08, 0.18), (1.80, 0.62, 2.70), (0.62, 2.30, 2.60)),
        "dart_02":      ((0.08, 0.15, 0.22), (0.42, 2.45, 2.85), (2.75, 2.85, 2.95)),
        "spark_04":     ((0.10, 0.14, 0.24), (0.65, 2.20, 2.95), (2.65, 2.40, 0.65)),
        "pulse_08":     ((0.22, 0.11, 0.08), (2.65, 0.82, 0.45), (2.85, 2.20, 0.85)),
        "hive_06":      ((0.08, 0.18, 0.13), (0.45, 2.55, 1.35), (1.95, 2.85, 0.65)),
        "mantis_03":    ((0.19, 0.06, 0.15), (2.75, 0.38, 1.25), (2.85, 0.95, 1.95)),
        "orrery_prime": ((0.18, 0.15, 0.24), (2.65, 2.05, 0.72), (0.72, 2.45, 2.95)),
        "glint_01":     ((0.10, 0.15, 0.24), (0.65, 2.15, 2.75), (2.70, 2.70, 2.95)),
        "anvil_05":     ((0.22, 0.14, 0.09), (2.35, 1.35, 0.42), (2.80, 1.95, 0.55)),
        "vector_07":    ((0.08, 0.18, 0.20), (0.38, 2.40, 2.15), (2.10, 2.85, 2.55)),
        "scout_10":     ((0.09, 0.18, 0.12), (0.55, 2.35, 1.25), (2.45, 2.65, 0.85)),
        "prism_11":     ((0.16, 0.10, 0.24), (1.95, 0.85, 2.85), (0.75, 2.45, 2.95)),
        "tempest_14":   ((0.08, 0.17, 0.22), (0.42, 2.55, 2.65), (2.45, 2.85, 2.95)),
        "warden_16":    ((0.08, 0.20, 0.18), (0.35, 2.45, 1.85), (2.65, 2.25, 0.65)),
        "hyperion_omega": ((0.26, 0.18, 0.09), (2.90, 1.85, 0.45), (2.95, 2.85, 2.55)),
        "aegis_prime":  ((0.10, 0.22, 0.24), (0.42, 2.80, 2.25), (2.85, 2.65, 0.95)),
        "chronos_zero": ((0.16, 0.10, 0.28), (1.95, 0.72, 2.95), (0.62, 2.85, 2.95)),
    }
    hull_col, trim_col, core_col = themes.get(ship_id, themes["vex_09"])
    paint = SHIP_PAINTS.get(paint_id)
    has_custom_paint = bool(paint and paint.get("trim_hdr") is not None)
    if has_custom_paint:
        hull_col = paint["hull_hdr"]
        trim_col = paint["trim_hdr"]
        core_col = paint["core_hdr"]

    # Tone down harsh HDR white-out bloom so each spacecraft's unique colors stay crisp & eye-friendly
    def _soft_hdr(c: tuple[float, float, float], cap: float = 1.48) -> tuple[float, float, float]:
        return (min(cap, c[0] * 0.64), min(cap, c[1] * 0.64), min(cap, c[2] * 0.64))

    trim_col = _soft_hdr(trim_col, 1.52)
    core_col = _soft_hdr(core_col, 1.42)

    base_alpha = 0.50 if (invuln and int(time_sec * 20) % 2 == 0) else 1.0
    alpha = base_alpha * max(0.05, min(1.0, ghost_alpha))
    is_wire = (skin_id == "wireframe")
    if not is_wire:
        # Distinct eye-friendly colored metallic hull per ship (never blinding solid white!)
        hull_col = (
            min(0.58, 0.14 + hull_col[0] * 1.45 + trim_col[0] * 0.12),
            min(0.58, 0.14 + hull_col[1] * 1.45 + trim_col[1] * 0.12),
            min(0.62, 0.16 + hull_col[2] * 1.45 + trim_col[2] * 0.12),
        )
    fill_alpha = 0.14 * alpha if is_wire else alpha

    # PLAYER VS ENEMY VISUAL DISTINCTION: Crisp P1-P4 Aura + Rotating Corner Brackets + Aim Chevron
    slot_col = _soft_hdr(PLAYER_SLOT_COLORS[player_slot % len(PLAYER_SLOT_COLORS)], 1.38)
    ring_r = 30.0 * scale
    pulse_a = 0.72 + 0.28 * math.sin(time_sec * 5.2 + player_slot)
    r.glow.add_ring(x, y, ring_r + 6.0 * scale, 2.6 * scale, slot_col, 0.18 * pulse_a * alpha, 28)
    r.glow.add_ring(x, y, ring_r, 1.9 * scale, slot_col, 0.58 * alpha, 24)
    for bk in range(4):
        ba = time_sec * 0.85 + bk * (math.pi * 0.5)
        r.glow.add_ring(x, y, ring_r + 5.0 * scale, 2.0 * scale, slot_col, 0.74 * alpha, 8, ba - 0.24, ba + 0.24)
    chev = _xf([(41.0, 0.0), (33.5, 5.8), (35.8, 0.0), (33.5, -5.8)], x, y, angle, scale)
    r.glow.add_poly_fill(chev, slot_col, 0.86 * alpha)

    # Flowing plasma ribbon trail with white-hot core
    if trail_pts and len(trail_pts) >= 2:
        n = len(trail_pts)
        for i in range(n - 1):
            frac = (i + 1) / n
            w = (2.6 + thr_lv * 0.75) * frac * scale
            r.glow.add_line(
                trail_pts[i][0], trail_pts[i][1],
                trail_pts[i + 1][0], trail_pts[i + 1][1],
                w, core_col if ship_id == "vex_09" else trim_col, 0.62 * frac * alpha,
            )
            if frac > 0.45:
                r.glow.add_line(
                    trail_pts[i][0], trail_pts[i][1],
                    trail_pts[i + 1][0], trail_pts[i + 1][1],
                    w * 0.36, (2.9, 2.9, 2.9), 0.52 * frac * alpha,
                )

    # PART 1: THRUSTERS (Lv1 single -> Lv2-3 twin -> Lv4-5 quad afterburners)
    pulse = 0.76 + 0.24 * math.sin(time_sec * 30.0)
    flame_len = (13.0 + thr_lv * 4.8) * pulse
    nozzles = [0.0] if thr_lv == 1 else ([-7.5, 7.5] if thr_lv <= 3 else [-11.5, -4.5, 4.5, 11.5])
    for ny in nozzles:
        noz = _xf([(-14, ny - 2.6), (-19 - thr_lv * 0.8, ny - 1.8), (-19 - thr_lv * 0.8, ny + 1.8), (-14, ny + 2.6)], x, y, angle, scale)
        r.solid.add_poly_fill(noz, (0.26, 0.30, 0.40), fill_alpha)
        flame = _xf([(-18, ny - 2.6), (-18 - flame_len, ny), (-18, ny + 2.6)], x, y, angle, scale)
        r.glow.add_poly_fill(flame, core_col, 0.92 * alpha)
        inner_fl = _xf([(-18, ny - 1.2), (-18 - flame_len * 0.58, ny), (-18, ny + 1.2)], x, y, angle, scale)
        r.glow.add_poly_fill(inner_fl, (2.95, 2.95, 2.95), 0.85 * alpha)

    # PART 5: GRAV-COLLECTOR ANTENNAE (Lv2+)
    if coll_lv >= 2:
        span = 16.0 + coll_lv * 3.0
        for side in (-1, 1):
            ant = _xf([(-8, side * 12), (-16, side * span), (-11, side * (span + 3))], x, y, angle, scale)
            r.glow.add_poly_stroke(ant, 1.9 * scale, config.COL_EXP_CRYSTAL, 0.82 * alpha, closed=False)
            tip = _xf([(-11, side * (span + 3))], x, y, angle, scale)[0]
            r.glow.add_circle_fill(tip[0], tip[1], (2.2 + coll_lv * 0.3) * scale, config.COL_EXP_CRYSTAL, 0.92 * alpha, 8)

    # PART 4: WEAPON RIG (Lv2+ outboard cannons; Lv4+ glowing rail muzzles)
    if weap_lv >= 2:
        blen = 14.0 + weap_lv * 2.8
        for side in (-1, 1):
            pod = _xf([(0, side * 14), (blen, side * 13), (blen, side * 16.5), (-4, side * 17.5)], x, y, angle, scale)
            r.solid.add_poly_fill(pod, hull_col, fill_alpha)
            r.glow.add_poly_stroke(pod, 1.6 * scale, trim_col, 0.95 * alpha)
            if weap_lv >= 4:
                mz = _xf([(blen + 2, side * 14.7)], x, y, angle, scale)[0]
                r.glow.add_circle_fill(mz[0], mz[1], 3.0 * scale, core_col, 0.95 * alpha, 8)

    # SKIN OVERLAY (BACK): VALKYRIE HALO WINGS / ARCHIVIST ASTROLABE
    if skin_id == "valkyrie":
        for side in (-1, 1):
            vw1 = _xf([(4, side * 13), (-8, side * 28), (-16, side * 20), (-5, side * 10)], x, y, angle, scale)
            r.glow.add_poly_fill(vw1, trim_col, 0.24 * alpha)
            r.glow.add_poly_stroke(vw1, 1.7 * scale, core_col, 0.92 * alpha)
    elif skin_id == "archivist":
        aa = time_sec * 1.4
        r.glow.add_ring(x, y, 27.5 * scale, 1.8 * scale, trim_col, 0.65 * alpha, 24, aa, aa + 2.4)
        r.glow.add_ring(x, y, 27.5 * scale, 1.8 * scale, core_col, 0.65 * alpha, 24, aa + math.pi, aa + math.pi + 2.4)

    # BASE CHASSIS SILHOUETTES (ALL 12 SHIPS) + ORIGAMI PLATE SEAMS
    if ship_id == "vex_09":
        hull = _xf([(25, 0), (6, 10), (-14, 15), (-18, 6), (-14, 0), (-18, -6), (-14, -15), (6, -10)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.3 * scale, trim_col, alpha)
        sp = _xf([(22, 0), (-12, 0)], x, y, angle, scale)
        r.glow_line(sp[0][0], sp[0][1], sp[1][0], sp[1][1], 2.2 * scale, trim_col, alpha)
        ha = angle + math.sin(time_sec * 2.2) * 0.25
        r.glow.add_ring(x, y, 22.0 * scale, 2.5 * scale, trim_col, 0.92 * alpha, 16, ha - 2.35, ha - 0.55)
        r.glow.add_ring(x, y, 22.0 * scale, 2.5 * scale, trim_col, 0.92 * alpha, 16, ha + 0.55, ha + 2.35)
    elif ship_id == "kestrel_iv":
        hull = _xf([(27, 0), (8, 6), (14, 16), (-14, 19), (-10, 6), (-18, 0), (-10, -6), (-14, -19), (14, -16), (8, -6)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.3 * scale, trim_col, alpha)
    elif ship_id == "bastion_vii":
        hull = _xf([(20, 7), (14, 18), (-12, 20), (-20, 10), (-20, -10), (-12, -20), (14, -18), (20, -7)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.6 * scale, trim_col, alpha)
        r.glow.add_ring(x, y, 24.0 * scale, 3.2 * scale, trim_col, 0.92 * alpha, 14, angle - 0.85, angle + 0.85)
    elif ship_id == "seraph_xii":
        hull = _xf([(24, 0), (0, 13), (-18, 0), (0, -13)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.2 * scale, trim_col, alpha)
        for side in (-1, 1):
            wob = math.sin(time_sec * 4.0 + side) * 2.2
            wg = _xf([(6, side * (16 + wob)), (-4, side * (24 + wob)), (-15, side * (17 + wob)), (-5, side * (12 + wob))], x, y, angle, scale)
            r.glow.add_poly_fill(wg, trim_col, 0.42 * alpha)
            r.glow.add_poly_stroke(wg, 1.8 * scale, core_col, 0.95 * alpha)
    elif ship_id == "solaris_00":
        hull = _xf([(27, 0), (8, 9), (-16, 13), (-12, 0), (-16, -13), (8, -9)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.4 * scale, trim_col, alpha)
        for side in (-1, 1):
            for ox, oy, wl in [(4, 14, 15), (-4, 18, 19), (-11, 15, 14)]:
                ft = _xf([(ox + 6, side * oy), (ox - wl, side * (oy + 8)), (ox - wl + 5, side * (oy + 1))], x, y, angle, scale)
                r.glow.add_poly_fill(ft, trim_col, 0.50 * alpha)
                r.glow.add_poly_stroke(ft, 1.5 * scale, core_col, 0.92 * alpha)
    elif ship_id == "dart_02":
        hull = _xf([(30, 0), (8, 5), (-16, 13), (-10, 4), (-20, 0), (-10, -4), (-16, -13), (8, -5)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.2 * scale, trim_col, alpha)
        for side in (-1, 1):
            fin = _xf([(14, side * 3), (-6, side * 16), (-12, side * 11)], x, y, angle, scale)
            r.glow.add_poly_stroke(fin, 1.6 * scale, core_col, 0.88 * alpha)
    elif ship_id == "spark_04":
        hull = _xf([(20, 5), (10, 12), (-14, 16), (-18, 7), (-18, -7), (-14, -16), (10, -12), (20, -5)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.2 * scale, trim_col, alpha)
        for side in (-1, 1):
            prong = _xf([(18, side * 5), (27, side * 8), (22, side * 12), (12, side * 9)], x, y, angle, scale)
            r.glow.add_poly_stroke(prong, 2.0 * scale, core_col, 0.95 * alpha)
    elif ship_id == "pulse_08":
        hull = _xf([(22, 6), (12, 17), (-10, 18), (-18, 9), (-15, 0), (-18, -9), (-10, -18), (12, -17), (22, -6)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.5 * scale, trim_col, alpha)
        pr = 18.0 + 3.0 * math.sin(time_sec * 8.0)
        r.glow.add_ring(x, y, pr * scale, 2.0 * scale, core_col, 0.72 * alpha, 16, angle - 1.1, angle + 1.1)
    elif ship_id == "hive_06":
        hull = [(x + math.cos(angle + i * math.tau / 6) * 19.0 * scale, y + math.sin(angle + i * math.tau / 6) * 19.0 * scale) for i in range(6)]
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.4 * scale, trim_col, alpha)
        for k in range(3):
            da = time_sec * 2.5 + k * (math.tau / 3)
            dx, dy = x + math.cos(da) * 23.0 * scale, y + math.sin(da) * 23.0 * scale
            r.glow.add_circle_fill(dx, dy, 2.8 * scale, core_col, 0.92 * alpha, 6)
    elif ship_id == "mantis_03":
        hull = _xf([(25, 0), (10, 6), (22, 18), (-4, 15), (-16, 8), (-12, 0), (-16, -8), (-4, -15), (22, -18), (10, -6)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.3 * scale, trim_col, alpha)
    elif ship_id == "orrery_prime":
        hull = _xf([(26, 0), (10, 9), (-10, 14), (-18, 0), (-10, -14), (10, -9)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.4 * scale, trim_col, alpha)
        oa = time_sec * 2.4
        r.glow.add_ring(x, y, 22.0 * scale, 2.0 * scale, trim_col, 0.88 * alpha, 20, oa, oa + 2.5)
        r.glow.add_ring(x, y, 22.0 * scale, 2.0 * scale, core_col, 0.88 * alpha, 20, oa + math.pi, oa + math.pi + 2.5)
        sx, sy = x + math.cos(-oa * 1.4) * 22.0 * scale, y + math.sin(-oa * 1.4) * 22.0 * scale
        r.glow.add_circle_fill(sx, sy, 3.4 * scale, (2.95, 2.95, 2.95), 0.95 * alpha, 8)
    elif ship_id == "hyperion_omega":
        hull = _xf([(29, 0), (12, 8), (18, 22), (-4, 18), (-18, 12), (-14, 0), (-18, -12), (-4, -18), (18, -22), (12, -8)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.7 * scale, trim_col, alpha)
        ha = time_sec * 2.8
        r.glow.add_ring(x, y, 25.0 * scale, 2.4 * scale, trim_col, 0.92 * alpha, 24, ha, ha + 2.2)
        r.glow.add_ring(x, y, 25.0 * scale, 2.4 * scale, core_col, 0.92 * alpha, 24, ha + math.pi, ha + math.pi + 2.2)
    elif ship_id == "aegis_prime":
        hull = _xf([(24, 9), (16, 20), (-12, 23), (-21, 13), (-18, 0), (-21, -13), (-12, -23), (16, -20), (24, -9)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.8 * scale, trim_col, alpha)
        r.glow.add_ring(x, y, 26.5 * scale, 3.0 * scale, core_col, 0.92 * alpha, 6, time_sec * 1.4, time_sec * 1.4 + math.tau)
    elif ship_id == "chronos_zero":
        hull = _xf([(30, 0), (12, 7), (4, 22), (-12, 16), (-18, 0), (-12, -16), (4, -22), (12, -7)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.5 * scale, trim_col, alpha)
        ca = time_sec * 3.1
        r.glow.add_ring(x, y, 23.0 * scale, 2.2 * scale, core_col, 0.92 * alpha, 12, ca, ca + 2.6)
        r.glow.add_ring(x, y, 23.0 * scale, 2.2 * scale, trim_col, 0.92 * alpha, 12, ca + math.pi, ca + math.pi + 2.6)
    elif ship_id in ("glint_01", "prism_11"):
        hull = _xf([(28, 0), (10, 7), (-14, 17), (-10, 0), (-14, -17), (10, -7)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.3 * scale, trim_col, alpha)
        if ship_id == "prism_11":
            r.glow.add_ring(x, y, 20.0 * scale, 1.8 * scale, core_col, 0.85 * alpha, 6, time_sec * 2.0, time_sec * 2.0 + math.tau)
    elif ship_id in ("anvil_05", "warden_16"):
        hull = _xf([(21, 9), (15, 19), (-14, 21), (-21, 12), (-21, -12), (-14, -21), (15, -19), (21, -9)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.6 * scale, trim_col, alpha)
        if ship_id == "warden_16":
            r.glow.add_ring(x, y, 24.5 * scale, 2.8 * scale, core_col, 0.88 * alpha, 8)
    elif ship_id in ("vector_07", "tempest_14", "scout_10"):
        hull = _xf([(26, 0), (8, 9), (-12, 20), (-16, 8), (-12, 0), (-16, -8), (-12, -20), (8, -9)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.2 * scale, trim_col, alpha)
    else:
        hull = _xf([(26, 0), (4, 8), (-16, 22), (-10, 6), (-20, 0), (-10, -6), (-16, -22), (4, -8)], x, y, angle, scale)
        r.solid.add_poly_fill(hull, hull_col, fill_alpha)
        r.glow.add_poly_stroke(hull, 2.3 * scale, trim_col, alpha)
        r.glow.add_ring(x, y, 25.0 * scale, 2.4 * scale, core_col, 0.85 * alpha, 14, angle - 1.1, angle + 1.1)

    # Nova Drift segmented origami inner plate seams (or wireframe lattice trusses)
    seam_col = trim_col if is_wire else (0.20, 0.26, 0.36)
    seam_a = 0.78 * alpha if is_wire else 0.85 * alpha
    for side in (-1, 1):
        s_pts = _xf([(14, 0), (4, side * 8), (-10, side * 11)], x, y, angle, scale)
        if is_wire:
            r.glow.add_poly_stroke(s_pts, 1.3 * scale, seam_col, seam_a, closed=False)
        else:
            r.solid.add_poly_stroke(s_pts, 1.4 * scale, seam_col, seam_a, closed=False)

    # PART 2: HULL PLATING (Lv2+)
    if hull_lv >= 2:
        for side in (-1, 1):
            pl = _xf([(10, side * 10), (2, side * (16 + hull_lv * 0.9)), (-10, side * (15 + hull_lv * 0.7)), (-5, side * 9)], x, y, angle, scale)
            r.glow.add_poly_stroke(pl, (1.6 + hull_lv * 0.25) * scale, trim_col, 0.9 * alpha)
    if hull_lv >= 4:
        pr = _xf([(28, 0), (19, 6), (22, 0), (19, -6)], x, y, angle, scale)
        r.glow.add_poly_fill(pr, trim_col, 0.88 * alpha)

    # PART 3: CORE REACTOR (Saturated halo + Nova Drift white-hot incandescent core!)
    r.glow.add_circle_fill(x, y, (5.2 + core_lv * 0.45) * scale, core_col, 0.94 * alpha, 14)
    r.glow.add_circle_fill(x, y, (2.6 + core_lv * 0.22) * scale, (2.95, 2.95, 2.95), 0.98 * alpha, 10)
    if core_lv >= 2:
        ra = time_sec * 3.4
        r.glow.add_ring(x, y, (9.0 + core_lv * 0.9) * scale, 1.8 * scale, core_col, 0.88 * alpha, 10, ra, ra + 2.2)
        r.glow.add_ring(x, y, (9.0 + core_lv * 0.9) * scale, 1.8 * scale, core_col, 0.88 * alpha, 10, ra + math.pi, ra + math.pi + 2.2)

    if shield_alpha > 0.02:
        r.glow.add_ring(x, y, 30.0 * scale, 2.6 * scale, config.COL_SHIELD, shield_alpha, 28)


# ===========================================================================
# 4. ENEMIES, BOSSES, UNMISTAKABLE PICKUPS & HOSTILE PROJECTILES
# ===========================================================================
def draw_enemy(
    r: Renderer2D, x: float, y: float, angle: float, radius: float, kind: str,
    time_sec: float, hit_flash: float = 0.0, mutations: list[str] | None = None,
    hp_ratio: float = 1.0, is_elite: bool = False,
) -> None:
    white = (2.8, 2.8, 2.8)
    s = radius / 20.0
    dark = (0.06, 0.03, 0.07)
    pal = {
        "swarmer": (2.35, 0.35, 0.42), "striker": (2.45, 0.55, 0.22),
        "sniper": (2.55, 0.20, 0.72), "carrier": (2.15, 0.35, 0.95),
        "aegis": (2.45, 1.05, 0.20), "stalker": (2.25, 0.25, 1.65),
        "mortar": (2.55, 0.72, 0.16), "splitter": (2.35, 0.28, 0.55),
        "suppressor": (2.05, 0.18, 0.88), "sentinel": (2.55, 0.25, 0.35),
        "artillery": (2.68, 0.86, 0.14), "phantom_blink": (2.15, 0.28, 2.75),
        "mine_layer": (2.55, 0.42, 0.88), "aegis_medic": (0.32, 2.55, 1.55),
    }
    accent = white if hit_flash > 0.0 else pal.get(kind, (2.4, 0.3, 0.4))

    if is_elite:
        r.glow.add_ring(x, y, radius * 1.42, 2.5, (2.50, 1.50, 0.30), 0.80, 6)

    if kind == "swarmer":
        flap = math.sin(time_sec * 18.0) * 3.5
        body = _xf([(20, 0), (4, 11 + flap), (-16, 13), (-9, 0), (-16, -13), (4, -11 - flap)], x, y, angle, s)
        r.solid.add_poly_fill(body, dark, 0.95)
        r.glow.add_poly_stroke(body, 2.1, accent, 1.0)
        r.glow.add_circle_fill(x, y, 4.0 * s, config.COL_ENEMY_CORE, 0.9, 8)
    elif kind == "striker":
        body = _xf([(22, 5), (8, 9), (16, 18), (-16, 14), (-11, 0), (-16, -14), (16, -18), (8, -9), (22, -5), (10, 0)], x, y, angle, s)
        r.solid.add_poly_fill(body, dark, 0.95)
        r.glow.add_poly_stroke(body, 2.2, accent, 1.0)
    elif kind == "sniper":
        body = _xf([(28, 0), (10, 4), (-6, 18), (-14, 7), (-22, 0), (-14, -7), (-6, -18), (10, -4)], x, y, angle, s)
        r.solid.add_poly_fill(body, dark, 0.95)
        r.glow.add_poly_stroke(body, 2.2, accent, 1.0)
        r.glow.add_circle_fill(x, y, 5.2 * s, accent, 0.95, 10)
    elif kind == "carrier":
        pts = [(x + math.cos(angle + i * math.tau / 8) * radius, y + math.sin(angle + i * math.tau / 8) * radius) for i in range(8)]
        r.solid.add_poly_fill(pts, dark, 0.95)
        r.glow.add_poly_stroke(pts, 2.8, accent, 1.0)
        r.glow.add_ring(x, y, radius * 0.56, 2.2, accent, 0.85, 6)
    elif kind == "aegis":
        body = _xf([(18, 0), (2, 18), (-18, 12), (-14, 0), (-18, -12), (2, -18)], x, y, angle, s)
        r.solid.add_poly_fill(body, dark, 0.95)
        r.glow.add_poly_stroke(body, 2.4, accent, 1.0)
        r.glow.add_ring(x, y, radius * 1.25, 4.2, (2.55, 1.65, 0.35), 0.95, 14, angle - 0.95, angle + 0.95)
    elif kind == "stalker":
        spin = angle + math.sin(time_sec * 7.0) * 0.25
        for k in range(3):
            blade = _xf([(22, 0), (4, 7), (-6, 0), (4, -4)], x, y, spin + k * math.tau / 3, s)
            r.solid.add_poly_fill(blade, dark, 0.92)
            r.glow.add_poly_stroke(blade, 2.0, accent, 1.0)
    elif kind == "mortar":
        for k in range(3):
            leg = _xf([(22, -5), (22, 5), (6, 8), (6, -8)], x, y, time_sec * 0.6 + k * math.tau / 3, s)
            r.solid.add_poly_fill(leg, dark, 0.95)
            r.glow.add_poly_stroke(leg, 2.2, accent, 0.95)
        r.solid.add_circle_fill(x, y, 10.5 * s, dark, 1.0, 14)
        r.glow.add_ring(x, y, 10.5 * s, 2.8, accent, 1.0, 14)
    elif kind == "splitter":
        off = 6.5 * s
        for side in (-1, 1):
            cx = x + math.cos(angle + math.pi * 0.5) * off * side
            cy = y + math.sin(angle + math.pi * 0.5) * off * side
            r.solid.add_circle_fill(cx, cy, 11.5 * s, dark, 0.95, 12)
            r.glow.add_ring(cx, cy, 11.5 * s, 2.2, accent, 1.0, 12)
    elif kind == "suppressor":
        pts = [(x + math.cos(angle + i * math.tau / 6) * radius, y + math.sin(angle + i * math.tau / 6) * radius) for i in range(6)]
        r.solid.add_poly_fill(pts, dark, 0.95)
        r.glow.add_poly_stroke(pts, 2.4, accent, 1.0)
        r.glow.add_ring(x, y, radius * 1.32, 2.2, accent, 0.85, 10, time_sec * 2.5, time_sec * 2.5 + 2.2)
    elif kind == "artillery":
        # Nova Bombardier: heavy twin-pod siege cruiser with glowing rear plasma furnace & recoil barrels
        hull = _xf([(14, 7), (4, 17), (-16, 15), (-20, 6), (-20, -6), (-16, -15), (4, -17), (14, -7)], x, y, angle, s)
        r.solid.add_poly_fill(hull, dark, 0.96)
        r.glow.add_poly_stroke(hull, 2.4, accent, 1.0)
        for side in (-1, 1):
            pod = _xf([(25, side * 12), (25, side * 7), (2, side * 7), (2, side * 13)], x, y, angle, s)
            r.solid.add_poly_fill(pod, (0.18, 0.08, 0.05), 0.96)
            r.glow.add_poly_stroke(pod, 2.2, (2.75, 1.35, 0.28), 1.0)
        furnace_p = 1.0 + 0.22 * math.sin(time_sec * 9.0)
        fx, fy = _xf([(-9, 0)], x, y, angle, s)[0]
        r.glow.add_circle_fill(fx, fy, 6.2 * s * furnace_p, (2.75, 1.15, 0.20), 0.95, 12)
        r.glow.add_ring(fx, fy, 9.2 * s * furnace_p, 1.8, accent, 0.72, 14)
    elif kind == "phantom_blink":
        # Void Stalker: sleek razor-crescent assassin with swept scythe wings & phase-ghost echo
        ghost_off = 6.5 * s + 2.5 * s * math.sin(time_sec * 14.0)
        gx = x - math.cos(angle) * ghost_off
        gy = y - math.sin(angle) * ghost_off
        ghost = _xf([(24, 0), (10, 14), (-6, 22), (-14, 10), (-6, 0), (-14, -10), (-6, -22), (10, -14)], gx, gy, angle, s)
        r.glow.add_poly_stroke(ghost, 1.5, accent, 0.42)
        body = _xf([(26, 0), (8, 8), (16, 20), (-8, 16), (-18, 4), (-10, 0), (-18, -4), (-8, -16), (16, -20), (8, -8)], x, y, angle, s)
        r.solid.add_poly_fill(body, (0.09, 0.04, 0.18), 0.95)
        r.glow.add_poly_stroke(body, 2.2, accent, 1.0)
        core_pts = _xf([(10, 0), (0, 4.5), (-7, 0), (0, -4.5)], x, y, angle, s)
        r.glow.add_poly_fill(core_pts, (2.6, 1.4, 2.9), 0.95)
    elif kind == "mine_layer":
        # Rift Trapper: tri-prong industrial minelayer with spinning hexagonal hazard core
        for k in range(3):
            a_arm = angle + k * (math.tau / 3.0) + math.sin(time_sec * 3.0) * 0.08
            prong = _xf([(23, -3.5), (23, 3.5), (14, 7.5), (7, 4.5), (7, -4.5), (14, -7.5)], x, y, a_arm, s)
            r.solid.add_poly_fill(prong, dark, 0.96)
            r.glow.add_poly_stroke(prong, 2.2, accent, 1.0)
            tip = _xf([(21, 0)], x, y, a_arm, s)[0]
            r.glow.add_circle_fill(tip[0], tip[1], 2.8 * s, (2.75, 1.45, 0.25), 0.95, 6)
        hex_pts = [(x + math.cos(-time_sec * 2.6 + i * math.tau / 6) * 9.5 * s,
                    y + math.sin(-time_sec * 2.6 + i * math.tau / 6) * 9.5 * s) for i in range(6)]
        r.solid.add_poly_fill(hex_pts, (0.16, 0.04, 0.14), 0.98)
        r.glow.add_poly_stroke(hex_pts, 2.4, (2.75, 1.25, 0.25), 1.0)
        r.glow.add_circle_fill(x, y, 4.2 * s, accent, 0.95, 8)
    elif kind == "aegis_medic":
        # Aegis Medic: halo-ringed support craft with glowing emerald cross core & counter-rotating stabilizer arcs
        oct_pts = [(x + math.cos(angle + i * math.tau / 8) * 15.5 * s,
                    y + math.sin(angle + i * math.tau / 8) * 15.5 * s) for i in range(8)]
        r.solid.add_poly_fill(oct_pts, (0.04, 0.14, 0.11), 0.96)
        r.glow.add_poly_stroke(oct_pts, 2.3, accent, 1.0)
        # Crisp glowing emerald medical cross in center
        r.glow.add_line(x - 7.5 * s, y, x + 7.5 * s, y, 3.8 * s, (0.55, 2.85, 1.85), 1.0)
        r.glow.add_line(x, y - 7.5 * s, x, y + 7.5 * s, 3.8 * s, (0.55, 2.85, 1.85), 1.0)
        # Counter-rotating stabilizer arcs
        a1 = time_sec * 2.2
        r.glow.add_ring(x, y, radius * 1.24, 2.6, accent, 0.90, 14, a1, a1 + 1.9)
        r.glow.add_ring(x, y, radius * 1.24, 2.6, accent, 0.90, 14, a1 + math.pi, a1 + math.pi + 1.9)
    else:
        pts = [(x + math.cos(angle + i * math.tau / 10) * radius * (1.05 if i % 2 == 0 else 0.52),
                y + math.sin(angle + i * math.tau / 10) * radius * (1.05 if i % 2 == 0 else 0.52)) for i in range(10)]
        r.solid.add_poly_fill(pts, dark, 0.95)
        r.glow.add_poly_stroke(pts, 2.2, accent, 1.0)

    # Visible Adaptive AI Counter-Mutations
    if mutations:
        if "chaff" in mutations:
            for k in range(2):
                ca = time_sec * 4.8 + k * math.pi
                r.glow.add_circle_fill(x + math.cos(ca) * (radius + 11.0), y + math.sin(ca) * (radius + 11.0), 3.8, config.COL_MUT_CHAFF, 0.95, 8)
            r.glow.add_ring(x, y, radius + 11.0, 1.2, config.COL_MUT_CHAFF, 0.35, 18)
        if "front_shield" in mutations:
            r.glow.add_ring(x, y, radius + 8.0, 4.0, config.COL_MUT_SHIELD, 0.95, 12, angle - 0.9, angle + 0.9)
        if "grounding" in mutations:
            for k in range(3):
                ga = -time_sec * 2.2 + k * math.tau / 3
                r.glow.add_circle_fill(x + math.cos(ga) * (radius + 7.5), y + math.sin(ga) * (radius + 7.5), 3.4, config.COL_MUT_GROUND, 0.92, 6)
        if "blink" in mutations:
            r.glow.add_ring(x, y, radius + 5.0, 1.6, config.COL_MUT_BLINK, 0.58, 16)

    if 0.0 < hp_ratio < 0.999:
        bw = max(24.0, radius * 1.9)
        bx0 = x - bw * 0.5
        by = y + radius + 12.0  # +Y UP: bar sits cleanly ABOVE enemy!
        r.solid.add_line(bx0, by, bx0 + bw, by, 4.2, (0.10, 0.12, 0.20), 0.88)
        r.glow.add_line(bx0, by, bx0 + bw * hp_ratio, by, 3.6, accent, 1.0)


def draw_boss(
    r: Renderer2D, x: float, y: float, angle: float, radius: float,
    boss_id: str, phase: int, time_sec: float, hit_flash: float = 0.0, counter_stance: str = "",
    rainbow_phase: bool = False,
) -> None:
    white = (2.95, 2.95, 2.95)
    dark = (0.07, 0.04, 0.10)
    seam = (0.03, 0.02, 0.06)
    rb1 = _hsv_hdr(time_sec * 0.45, 0.90, 1.0, 2.90)
    rb2 = _hsv_hdr(time_sec * 0.45 + 0.33, 0.90, 1.0, 2.90)
    rb3 = _hsv_hdr(time_sec * 0.45 + 0.66, 0.90, 1.0, 2.90)
    if rainbow_phase:
        # Prismatic Rainbow Final Phase Overdrive Aura!
        r.glow.add_ring(x, y, radius * (1.38 + 0.08 * math.sin(time_sec * 7.0)), 4.6, rb1, 0.92, 28)
        r.glow.add_ring(x, y, radius * 1.20, 3.4, rb2, 0.88, 24, time_sec * 2.1, time_sec * 2.1 + 4.4)
        r.glow.add_ring(x, y, radius * 1.06, 3.0, rb3, 0.85, 20, -time_sec * 2.8, -time_sec * 2.8 + 4.2)
    elif phase >= 2:
        r.glow.add_ring(x, y, radius * (1.26 + 0.05 * math.sin(time_sec * 6.0)), 3.2, (2.85, 0.35, 1.45), 0.72, 24)
    if boss_id == "helios_warden":
        accent = white if hit_flash > 0 else (rb1 if rainbow_phase else ((2.65, 0.82, 0.22) if phase == 1 else (2.80, 0.28, 0.35)))
        plate_col = (0.28, 0.12, 0.14) if phase == 1 else (0.34, 0.08, 0.16)
        pts = [(x + math.cos(time_sec * 0.55 + i * math.tau / 16) * radius * (1.12 if i % 2 == 0 else 0.78),
                y + math.sin(time_sec * 0.55 + i * math.tau / 16) * radius * (1.12 if i % 2 == 0 else 0.78)) for i in range(16)]
        r.solid.add_poly_fill(pts, dark, 0.96)
        # Segmented origami armor plates with crisp dark seams
        for k in range(8):
            pa = time_sec * 0.55 + k * (math.tau / 8)
            pl = _xf([(radius * 0.98, 0), (radius * 0.62, 13), (radius * 0.34, 6), (radius * 0.34, -6), (radius * 0.62, -13)], x, y, pa)
            r.solid.add_poly_fill(pl, plate_col, 0.92)
            r.solid.add_poly_stroke(pl, 1.8, seam, 0.95)
        r.glow.add_poly_stroke(pts, 3.2, accent, 1.0)
        r.glow.add_ring(x, y, radius * 0.58, 3.0, (2.65, 1.85, 0.45), 0.92, 24)
        r.glow.add_circle_fill(x, y, radius * 0.28, config.COL_ENEMY_CORE, 0.98, 16)
        r.glow.add_circle_fill(x, y, radius * 0.14, white, 0.98, 12)
    elif boss_id == "cryo_matriarch":
        accent = white if hit_flash > 0 else (rb1 if rainbow_phase else ((0.55, 1.95, 2.65) if phase == 1 else (2.45, 0.35, 1.45)))
        plate_col = (0.12, 0.22, 0.32) if phase == 1 else (0.26, 0.10, 0.28)
        for k in range(6):
            pa = time_sec * 0.45 + k * math.tau / 6
            pt = _xf([(radius * 1.25, 0), (radius * 0.55, 14), (0, 0), (radius * 0.55, -14)], x, y, pa)
            r.solid.add_poly_fill(pt, plate_col, 0.94)
            r.solid.add_line(x, y, x + math.cos(pa) * radius * 1.15, y + math.sin(pa) * radius * 1.15, 2.0, seam, 0.92)
            r.glow.add_poly_stroke(pt, 2.8, accent, 1.0)
        r.glow.add_ring(x, y, radius * 0.65, 2.8, accent, 0.9, 6)
        r.glow.add_circle_fill(x, y, radius * 0.26, config.COL_ENEMY_CORE, 1.0, 14)
        r.glow.add_circle_fill(x, y, radius * 0.13, white, 1.0, 10)
    elif boss_id == "kronos_titan":
        accent = white if hit_flash > 0 else (rb1 if rainbow_phase else ((2.65, 2.05, 0.42) if phase == 1 else (2.75, 0.65, 0.25)))
        r.solid.add_circle_fill(x, y, radius * 0.86, dark, 0.97, 24)
        for k in range(6):
            pa = time_sec * 0.35 + k * (math.tau / 6)
            pl = _xf([(radius * 0.82, 0), (radius * 0.56, 15), (radius * 0.32, 0), (radius * 0.56, -15)], x, y, pa)
            r.solid.add_poly_fill(pl, (0.26, 0.20, 0.10), 0.88)
            r.solid.add_poly_stroke(pl, 1.8, seam, 0.95)
        r.glow.add_ring(x, y, radius * 0.92, 3.6, accent, 1.0, 24)
        r.glow.add_ring(x, y, radius * 0.56, 2.4, accent, 0.85, 12)
        for k in range(12):
            ca = time_sec * 0.35 + k * (math.tau / 12)
            r.glow.add_line(x + math.cos(ca) * radius * 0.72, y + math.sin(ca) * radius * 0.72,
                            x + math.cos(ca) * radius * 1.14, y + math.sin(ca) * radius * 1.14, 3.2, accent, 0.92)
        # Sweeping chrono-hands with white-hot core
        h1, h2 = time_sec * 1.4, -time_sec * 2.8
        r.glow.add_line(x, y, x + math.cos(h1) * radius * 0.84, y + math.sin(h1) * radius * 0.84, 4.5, (2.9, 2.5, 1.2), 1.0)
        r.glow.add_line(x, y, x + math.cos(h2) * radius * 0.62, y + math.sin(h2) * radius * 0.62, 3.2, config.COL_ENEMY_CORE, 1.0)
        r.glow.add_circle_fill(x, y, radius * 0.14, white, 1.0, 10)
    elif boss_id == "seraph_sovereign":
        accent = white if hit_flash > 0 else (rb1 if rainbow_phase else ((0.72, 2.45, 2.75) if phase == 1 else (2.65, 0.45, 2.45)))
        plate_col = (0.14, 0.22, 0.30) if phase == 1 else (0.28, 0.10, 0.28)
        for k in range(6):
            wa = angle + (k - 2.5) * 0.52 + math.sin(time_sec * 4.5 + k) * 0.08
            wing = _xf([(radius * 1.38, 0), (radius * 0.65, 11), (radius * 0.15, 0), (radius * 0.65, -11)], x, y, wa)
            r.solid.add_poly_fill(wing, plate_col, 0.94)
            r.solid.add_poly_stroke(wing, 1.6, seam, 0.90)
            r.glow.add_poly_stroke(wing, 2.6, accent, 1.0)
        r.glow.add_ring(x, y, radius * 0.46, 3.4, (2.75, 2.35, 0.85), 0.98, 20)
        r.glow.add_circle_fill(x, y, radius * 0.24, config.COL_ENEMY_CORE, 1.0, 14)
        r.glow.add_circle_fill(x, y, radius * 0.12, white, 1.0, 10)
    else:
        accent = white if hit_flash > 0 else (rb1 if rainbow_phase else ((2.45, 1.85, 0.45) if phase == 1 else (2.75, 0.25, 0.68)))
        r.solid.add_circle_fill(x, y, radius * 0.85, dark, 0.97, 24)
        for k in range(8):
            pa = time_sec * 0.4 + k * (math.tau / 8)
            pl = _xf([(radius * 0.82, 0), (radius * 0.52, 12), (radius * 0.28, 0), (radius * 0.52, -12)], x, y, pa)
            r.solid.add_poly_fill(pl, (0.26, 0.12, 0.24), 0.86)
            r.solid.add_poly_stroke(pl, 1.6, seam, 0.92)
        r.glow.add_ring(x, y, radius * 0.88, 3.5, accent, 1.0, 24)
        r.glow.add_ring(x, y, radius * 1.18, 3.6, accent, 0.95, 18, time_sec * 1.1, time_sec * 1.1 + 2.4)
        r.glow.add_ring(x, y, radius * 1.18, 3.6, accent, 0.95, 18, time_sec * 1.1 + math.pi, time_sec * 1.1 + math.pi + 2.4)
        r.glow.add_circle_fill(x, y, radius * 0.14, white, 1.0, 10)
        eye = _xf([(radius * 0.48, 0), (0, radius * 0.26), (-radius * 0.48, 0), (0, -radius * 0.26)], x, y, angle)
        r.glow.add_poly_fill(eye, (2.6, 0.25, 0.45), 0.92)
        r.glow.add_circle_fill(x, y, radius * 0.16, config.COL_ENEMY_CORE, 1.0, 12)

    if counter_stance == "mirror_shield":
        r.glow.add_ring(x, y, radius * 1.48, 6.0, config.COL_MUT_SHIELD, 0.98, 18, angle - 1.15, angle + 1.15)
    elif counter_stance == "chaff_storm":
        for k in range(5):
            ca = time_sec * 4.2 + k * math.tau / 5
            r.glow.add_circle_fill(x + math.cos(ca) * radius * 1.45, y + math.sin(ca) * radius * 1.45, 6.2, config.COL_MUT_CHAFF, 0.95, 10)
    elif counter_stance == "gravity_crush":
        r.glow.add_ring(x, y, radius * (1.35 + 0.15 * math.sin(time_sec * 9.0)), 3.2, config.COL_MUT_GROUND, 0.9, 24)


def draw_pickup(r: Renderer2D, x: float, y: float, kind: str, time_sec: float, phase: float = 0.0) -> None:
    bob = math.sin(time_sec * 5.0 + phase) * 3.2
    py = y + bob
    if kind == "exp":
        r.glow.add_ring(x, py, 10.5, 1.4, config.COL_EXP_HALO, 0.44, 12)
        cr = [(x, py + 8.5), (x + 5.5, py + 2.5), (x + 5.5, py - 2.5), (x, py - 8.5), (x - 5.5, py - 2.5), (x - 5.5, py + 2.5)]
        r.solid.add_poly_fill(cr, (0.06, 0.40, 0.26), 0.95)
        r.glow.add_poly_stroke(cr, 2.0, config.COL_EXP_CRYSTAL, 1.0)
        r.glow.add_circle_fill(x, py, 2.5, (1.50, 2.70, 2.15), 0.95, 6)
    elif kind == "aetherium":
        pts = [(x + math.cos(i * math.tau / 6) * 8.5, py + math.sin(i * math.tau / 6) * 8.5) for i in range(6)]
        r.solid.add_poly_fill(pts, (0.34, 0.23, 0.05), 0.95)
        r.glow.add_poly_stroke(pts, 2.2, config.COL_AETHERIUM, 1.0)
        inn = _xf([(4.2, 0), (0, 4.2), (-4.2, 0), (0, -4.2)], x, py, time_sec * 3.0 + phase)
        r.glow.add_poly_fill(inn, config.COL_AETHERIUM, 0.9)
    elif kind == "starlight":
        a = time_sec * 2.2 + phase
        pts = [(x + math.cos(a + i * math.tau / 16) * (12.5 if i % 2 == 0 else 4.8),
                py + math.sin(a + i * math.tau / 16) * (12.5 if i % 2 == 0 else 4.8)) for i in range(16)]
        r.glow.add_poly_fill(pts, config.COL_STARLIGHT, 0.88)
        r.glow.add_circle_fill(x, py, 4.0, (2.6, 2.5, 2.9), 1.0, 8)
    elif kind == "med":
        r.glow.add_ring(x, py, 11.5, 1.8, config.COL_MED_NANITE, 0.80, 16)
        r.glow.add_line(x - 6.0, py, x + 6.0, py, 3.6, config.COL_MED_NANITE, 1.0)
        r.glow.add_line(x, py - 6.0, x, py + 6.0, 3.6, config.COL_MED_NANITE, 1.0)


def draw_enemy_projectile(r: Renderer2D, x: float, y: float, vx: float, vy: float,
                          radius: float, style: str, time_sec: float) -> None:
    ang = math.atan2(vy, vx)
    if style == "star":
        a = time_sec * 9.0
        pts = [(x + math.cos(a + i * math.tau / 8) * radius * (1.45 if i % 2 == 0 else 0.55),
                y + math.sin(a + i * math.tau / 8) * radius * (1.45 if i % 2 == 0 else 0.55)) for i in range(8)]
        r.solid.add_poly_fill(pts, (0.14, 0.02, 0.05), 0.95)
        r.glow.add_poly_stroke(pts, 2.4, config.COL_ENEMY_BULLET, 1.0)
        r.glow.add_circle_fill(x, y, radius * 0.45, config.COL_ENEMY_CORE, 1.0, 8)
    elif style == "orb":
        r.solid.add_circle_fill(x, y, radius * 1.25, (0.14, 0.03, 0.02), 0.92, 12)
        r.glow.add_ring(x, y, radius * 1.15, 2.6, config.COL_ENEMY_ORB, 1.0, 12)
        r.glow.add_circle_fill(x, y, radius * 0.62, config.COL_ENEMY_CORE, 1.0, 10)
    else:
        dart = _xf([(radius * 1.9, 0), (-radius * 1.1, radius * 0.95), (-radius * 0.5, 0), (-radius * 1.1, -radius * 0.95)], x, y, ang)
        r.solid.add_poly_fill(dart, (0.14, 0.02, 0.05), 0.95)
        r.glow.add_poly_stroke(dart, 2.2, config.COL_ENEMY_BULLET, 1.0)
        r.glow.add_circle_fill(x, y, radius * 0.45, config.COL_ENEMY_CORE, 1.0, 6)


def draw_bullet(
    r: Renderer2D,
    x: float,
    y: float,
    vx: float,
    vy: float,
    radius: float,
    color: tuple[float, float, float],
    friendly: bool = True,
    kind: str = "bolt",
) -> None:
    """Crisp HDR neon plasma bolt / homing missile / rail slug renderer for Firing Range & PVP Arena."""
    ang = math.atan2(vy, vx)
    if kind == "rail":
        tail_x = x - math.cos(ang) * (radius * 4.8)
        tail_y = y - math.sin(ang) * (radius * 4.8)
        r.glow.add_line(tail_x, tail_y, x, y, radius * 1.25, color, 0.95)
        r.glow.add_line(tail_x, tail_y, x, y, radius * 0.45, (2.95, 2.95, 2.95), 0.95)
    elif kind == "missile":
        dart = _xf([(radius * 2.1, 0), (-radius * 1.3, radius * 0.95), (-radius * 0.7, 0), (-radius * 1.3, -radius * 0.95)], x, y, ang)
        r.glow.add_poly_fill(dart, color, 0.92)
        r.glow.add_circle_fill(x, y, radius * 0.45, (2.95, 2.95, 2.95), 0.95, 6)
    else:
        tail_x = x - math.cos(ang) * (radius * 2.8)
        tail_y = y - math.sin(ang) * (radius * 2.8)
        r.glow.add_line(tail_x, tail_y, x, y, radius * 1.1, color, 0.92)
        r.glow.add_circle_fill(x, y, radius * 0.65, (2.95, 2.95, 2.95), 0.95, 8)


def draw_exo_rig_frame(
    r: Renderer2D,
    x: float,
    y: float,
    angle: float,
    time_sec: float,
    integrity_ratio: float = 1.0,
    frame_id: str = "hollow_aegis",
    wing_id: str = "arc_pylons",
    scale: float = 1.0,
    ghost_alpha: float = 1.0,
) -> None:
    """Sleek hollow/holographic neon-vector Exo-Rig armor frame around ANY docked ship.

    Purely visual outer halo + articulated hollow shoulder pylons & thruster shroud;
    NEVER enlarges player.radius hitbox and preserves P1-P4 aura visibility.
    """
    ratio = max(0.0, min(1.0, integrity_ratio))
    if ratio <= 0.0:
        return
    frame_cols = {
        "hollow_aegis":   ((0.38, 2.55, 2.95), (2.75, 2.15, 0.55)),
        "hollow_striker": ((2.90, 1.90, 0.42), (2.95, 0.72, 0.42)),
        "hollow_phantom": ((2.05, 0.78, 2.95), (0.45, 2.65, 2.95)),
    }
    prim, sec = frame_cols.get(frame_id, frame_cols["hollow_aegis"])
    if ratio < 0.35:
        # Flickering crimson damage alert when structural integrity is critical
        flick = 0.55 + 0.45 * math.sin(time_sec * 24.0)
        prim = (2.95 * flick + prim[0] * (1.0 - flick), 0.38, 0.52)
    alpha = max(0.10, min(1.0, ghost_alpha)) * (0.78 + 0.14 * math.sin(time_sec * 4.2))

    # 1. Outer hollow hexagonal holographic rib-cage (translucent stroke only, never fills over ship!)
    ring_r = 39.0 * scale
    r.glow.add_ring(x, y, ring_r, 2.2 * scale, prim, 0.52 * alpha, 6, angle, angle + math.tau)
    # Structural Integrity radial arc around outer rim
    arc_span = max(0.18, math.tau * ratio)
    r.glow.add_ring(x, y, ring_r + 4.5 * scale, 2.8 * scale, sec if ratio > 0.35 else (2.95, 0.38, 0.52), 0.82 * alpha, 20, angle - arc_span * 0.5, angle + arc_span * 0.5)

    # 2. Twin Hollow Articulated Shoulder / Wing Pylons (open wireframe brackets)
    if wing_id == "nova_rails":
        left_pylon = [(22.0, 24.0), (4.0, 34.0), (-24.0, 29.0), (-14.0, 21.0), (14.0, 20.0)]
        right_pylon = [(px, -py) for px, py in left_pylon]
    elif wing_id == "aegis_vanes":
        left_pylon = [(18.0, 26.0), (-4.0, 37.0), (-26.0, 25.0), (-18.0, 19.0), (8.0, 22.0)]
        right_pylon = [(px, -py) for px, py in left_pylon]
    else:
        left_pylon = [(20.0, 22.0), (0.0, 33.0), (-22.0, 26.0), (-12.0, 18.0), (10.0, 18.0)]
        right_pylon = [(px, -py) for px, py in left_pylon]

    lp = _xf(left_pylon, x, y, angle, scale)
    rp = _xf(right_pylon, x, y, angle, scale)
    r.glow.add_poly_stroke(lp, 2.2 * scale, prim, 0.88 * alpha)
    r.glow.add_poly_stroke(rp, 2.2 * scale, prim, 0.88 * alpha)

    # 3. Rear Twin Hollow Thruster Shrouds + Energy Nodes
    for sy in (-17.0, 17.0):
        nx, ny = _xf([(-24.0, sy)], x, y, angle, scale)[0]
        r.glow.add_circle_fill(nx, ny, 3.6 * scale, sec, 0.90 * alpha, 6)
        tx, ty = _xf([(-34.0 - 4.0 * math.sin(time_sec * 16.0), sy)], x, y, angle, scale)[0]
        r.glow.add_line(nx, ny, tx, ty, 2.8 * scale, prim, 0.72 * alpha)
