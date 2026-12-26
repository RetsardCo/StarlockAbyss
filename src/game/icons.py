"""AAA Custom Geometric Vector Icon & Live Ship Preview Library for pygame-ce HUD.

Renders crisp procedural vector art (zero emojis, zero broken unicode):
- All 6 Playable Ships (including live Hill-Climb part previews)
- 5 Hardware Parts, 6 Anchorage Stations, Settings Gear
- 20 Modules + 10 Evolutions
- 24 Distinct Relic Item Icons
- Gold Aetherium Coins, Violet Starlight Cores, 5-Point Vector Stars, Stat Bars
"""
from __future__ import annotations

import math
import pygame

from src import config


def draw_star5(surf: pygame.Surface, cx: int, cy: int, r: int, col: tuple[int, int, int], filled: bool = True) -> None:
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.44
        a = -math.pi * 0.5 + i * math.tau / 10
        pts.append((cx + int(math.cos(a) * rr), cy + int(math.sin(a) * rr)))
    if filled:
        pygame.draw.polygon(surf, col, pts)
    else:
        pygame.draw.polygon(surf, col, pts, 1)


def draw_gear_icon(surf: pygame.Surface, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
    pts = []
    for i in range(16):
        rr = r if i % 2 == 0 else r * 0.72
        a = i * math.tau / 16
        pts.append((cx + int(math.cos(a) * rr), cy + int(math.sin(a) * rr)))
    pygame.draw.polygon(surf, col, pts, 2)
    pygame.draw.circle(surf, col, (cx, cy), max(2, int(r * 0.36)), 2)


def draw_aether_icon(surf: pygame.Surface, cx: int, cy: int, r: int = 9) -> None:
    pts = [(cx + int(math.cos(i * math.tau / 6) * r), cy + int(math.sin(i * math.tau / 6) * r)) for i in range(6)]
    pygame.draw.polygon(surf, (78, 56, 16), pts)
    pygame.draw.polygon(surf, config.UI_GOLD, pts, 2)
    pygame.draw.polygon(surf, config.UI_GOLD, [(cx, cy - r // 2), (cx + r // 2, cy), (cx, cy + r // 2), (cx - r // 2, cy)])


def draw_core_icon(surf: pygame.Surface, cx: int, cy: int, r: int = 10) -> None:
    pts = []
    for i in range(16):
        rr = r if i % 2 == 0 else r * 0.42
        a = i * math.tau / 16
        pts.append((cx + int(math.cos(a) * rr), cy + int(math.sin(a) * rr)))
    pygame.draw.polygon(surf, config.UI_VIOLET, pts)
    pygame.draw.circle(surf, (245, 240, 255), (cx, cy), max(2, r // 3))


def draw_stat_bar(surf: pygame.Surface, x: int, y: int, w: int, h: int, frac: float, col: tuple[int, int, int]) -> None:
    pygame.draw.rect(surf, (24, 30, 48), (x, y, w, h), border_radius=3)
    fw = int(w * max(0.0, min(1.0, frac)))
    if fw > 0:
        pygame.draw.rect(surf, col, (x, y, fw, h), border_radius=3)


def draw_ship_preview(
    surf: pygame.Surface, cx: int, cy: int, scale: float, ship_id: str,
    parts: dict[str, int] | None = None, locked: bool = False,
    paint_id: str = "default", skin_id: str = "standard",
) -> None:
    """Draws a crisp top-down ship silhouette preview (pointing UP) inside UI cards with paint & skin."""
    from .data import SHIP_PAINTS

    parts = parts or {"thrusters": 1, "hull": 1, "core": 1, "weapons": 1, "collector": 1}
    pal = {
        "vex_09": (config.UI_GOLD, config.UI_CYAN),
        "kestrel_iv": (config.UI_CRIMSON, config.UI_ORANGE),
        "bastion_vii": (config.UI_MINT, config.UI_GOLD),
        "seraph_xii": (config.UI_CYAN, config.UI_VIOLET),
        "solaris_00": (config.UI_GOLD, (255, 248, 220)),
        "umbra_ix": (config.UI_VIOLET, config.UI_CYAN),
        "dart_02": ((72, 232, 255), (242, 248, 255)),
        "spark_04": ((96, 205, 255), (255, 224, 92)),
        "pulse_08": ((255, 128, 72), (255, 220, 118)),
        "hive_06": ((74, 242, 148), (210, 255, 108)),
        "mantis_03": ((255, 76, 152), (255, 165, 225)),
        "orrery_prime": ((255, 212, 92), (98, 238, 255)),
        "glint_01": ((110, 218, 255), (242, 248, 255)),
        "anvil_05": ((255, 158, 72), (255, 222, 118)),
        "vector_07": ((72, 242, 215), (210, 255, 240)),
        "scout_10": ((98, 238, 138), (245, 255, 128)),
        "prism_11": ((212, 118, 255), (112, 242, 255)),
        "tempest_14": ((82, 245, 255), (242, 250, 255)),
        "warden_16": ((74, 245, 185), (255, 225, 118)),
        "hyperion_omega": ((255, 198, 68), (255, 250, 235)),
        "aegis_prime": ((84, 240, 178), (255, 228, 112)),
        "chronos_zero": ((190, 118, 255), (72, 232, 255)),
    }
    if locked:
        trim, core = ((90, 102, 124), (72, 84, 105))
    else:
        paint = SHIP_PAINTS.get(paint_id)
        if paint and paint_id != "default":
            trim, core = paint["trim_ui"], paint["core_ui"]
        else:
            trim, core = pal.get(ship_id, (config.UI_GOLD, config.UI_CYAN))
    is_wire = (skin_id == "wireframe")
    if locked:
        hull_fill = (18, 21, 30)
    elif is_wire:
        hull_fill = (14, 18, 30, 65)
    else:
        # Distinct colored armor hull per spacecraft (no blinding white!)
        hull_fill = (
            min(165, 38 + int(trim[0] * 0.42)),
            min(165, 38 + int(trim[1] * 0.42)),
            min(175, 46 + int(trim[2] * 0.42)),
        )

    def p(lx: float, ly: float) -> tuple[int, int]:
        return (cx + int(ly * scale), cy - int(lx * scale))

    thr_lv = parts.get("thrusters", 1)
    weap_lv = parts.get("weapons", 1)
    hull_lv = parts.get("hull", 1)
    core_lv = parts.get("core", 1)
    coll_lv = parts.get("collector", 1)

    nozzles = [0.0] if thr_lv == 1 else ([-7.5, 7.5] if thr_lv <= 3 else [-11.5, -4.5, 4.5, 11.5])
    for ny in nozzles:
        pygame.draw.polygon(surf, core, [p(-16, ny - 2.4), p(-22 - thr_lv * 2.5, ny), p(-16, ny + 2.4)])

    if coll_lv >= 2:
        sp = 15 + coll_lv * 2.5
        for side in (-1, 1):
            pygame.draw.lines(surf, config.UI_MINT if not locked else trim, False, [p(-8, side * 11), p(-15, side * sp), p(-10, side * (sp + 3))], 2)

    if weap_lv >= 2:
        bl = 12 + weap_lv * 2.5
        for side in (-1, 1):
            pts = [p(0, side * 13), p(bl, side * 12), p(bl, side * 15.5), p(-4, side * 16.5)]
            if not is_wire:
                pygame.draw.polygon(surf, hull_fill, pts)
            pygame.draw.polygon(surf, trim, pts, 2)

    if not locked and skin_id == "valkyrie":
        for side in (-1, 1):
            vw = [p(4, side * 13), p(-8, side * 27), p(-16, side * 19), p(-5, side * 10)]
            pygame.draw.polygon(surf, (*trim[:3], 48), vw)
            pygame.draw.polygon(surf, core, vw, 2)
    elif not locked and skin_id == "archivist":
        pygame.draw.circle(surf, trim, (cx, cy), int(26 * scale), 1)
        pygame.draw.circle(surf, core, (cx, cy), int(23 * scale), 1)

    if ship_id == "vex_09":
        pts = [p(24, 0), p(6, 10), p(-14, 15), p(-17, 6), p(-13, 0), p(-17, -6), p(-14, -15), p(6, -10)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
        pygame.draw.circle(surf, trim, (cx, cy), int(21 * scale), 2)
    elif ship_id == "kestrel_iv":
        pts = [p(26, 0), p(8, 6), p(14, 16), p(-14, 18), p(-10, 6), p(-17, 0), p(-10, -6), p(-14, -18), p(14, -16), p(8, -6)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
    elif ship_id == "bastion_vii":
        pts = [p(19, 7), p(13, 18), p(-12, 19), p(-19, 10), p(-19, -10), p(-12, -19), p(13, -18), p(19, -7)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
    elif ship_id == "seraph_xii":
        pts = [p(24, 0), p(0, 12), p(-18, 0), p(0, -12)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
        for side in (-1, 1):
            wg = [p(6, side * 15), p(-4, side * 22), p(-14, side * 16), p(-5, side * 11)]
            pygame.draw.polygon(surf, trim, wg, 2)
    elif ship_id == "solaris_00":
        pts = [p(26, 0), p(8, 9), p(-15, 13), p(-11, 0), p(-15, -13), p(8, -9)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
        for side in (-1, 1):
            for ox, oy, wl in [(4, 13, 14), (-4, 17, 17), (-11, 14, 13)]:
                pygame.draw.polygon(surf, trim, [p(ox + 5, side * oy), p(ox - wl, side * (oy + 7)), p(ox - wl + 4, side * (oy + 1))], 2)
    elif ship_id == "dart_02":
        pts = [p(29, 0), p(8, 5), p(-15, 13), p(-10, 4), p(-19, 0), p(-10, -4), p(-15, -13), p(8, -5)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
        for side in (-1, 1):
            pygame.draw.polygon(surf, core, [p(13, side * 3), p(-6, side * 15), p(-11, side * 10)], 2)
    elif ship_id == "spark_04":
        pts = [p(19, 5), p(10, 12), p(-14, 15), p(-17, 7), p(-17, -7), p(-14, -15), p(10, -12), p(19, -5)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
        for side in (-1, 1):
            pygame.draw.polygon(surf, core, [p(17, side * 5), p(26, side * 8), p(21, side * 12), p(12, side * 9)], 2)
    elif ship_id == "pulse_08":
        pts = [p(21, 6), p(12, 16), p(-10, 17), p(-17, 9), p(-14, 0), p(-17, -9), p(-10, -17), p(12, -16), p(21, -6)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
        pygame.draw.circle(surf, core, (cx, cy), int(18 * scale), 1)
    elif ship_id == "hive_06":
        pts = [p(math.cos(i * math.tau / 6) * 18, math.sin(i * math.tau / 6) * 18) for i in range(6)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
        for k in range(3):
            a = k * (math.tau / 3)
            pygame.draw.circle(surf, core, p(math.cos(a) * 21, math.sin(a) * 21), max(2, int(2.6 * scale)))
    elif ship_id == "mantis_03":
        pts = [p(24, 0), p(10, 6), p(21, 17), p(-4, 14), p(-15, 8), p(-11, 0), p(-15, -8), p(-4, -14), p(21, -17), p(10, -6)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
    elif ship_id == "orrery_prime":
        pts = [p(25, 0), p(10, 9), p(-10, 14), p(-17, 0), p(-10, -14), p(10, -9)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
        pygame.draw.circle(surf, trim, (cx, cy), int(21 * scale), 2)
        pygame.draw.circle(surf, core, p(0, 21), max(2, int(3.0 * scale)))
    elif ship_id == "hyperion_omega":
        pts = [p(28, 0), p(11, 8), p(17, 21), p(-4, 17), p(-17, 11), p(-13, 0), p(-17, -11), p(-4, -17), p(17, -21), p(11, -8)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
        pygame.draw.circle(surf, core, (cx, cy), int(23 * scale), 2)
    elif ship_id in ("glint_01", "prism_11"):
        pts = [p(27, 0), p(10, 7), p(-14, 16), p(-10, 0), p(-14, -16), p(10, -7)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
    elif ship_id in ("anvil_05", "warden_16"):
        pts = [p(20, 8), p(14, 18), p(-13, 20), p(-20, 11), p(-20, -11), p(-13, -20), p(14, -18), p(20, -8)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
    elif ship_id in ("vector_07", "tempest_14", "scout_10"):
        pts = [p(25, 0), p(8, 9), p(-12, 19), p(-15, 8), p(-11, 0), p(-15, -8), p(-12, -19), p(8, -9)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)
    else:
        pts = [p(25, 0), p(4, 8), p(-15, 21), p(-10, 6), p(-19, 0), p(-10, -6), p(-15, -21), p(4, -8)]
        if not is_wire: pygame.draw.polygon(surf, hull_fill, pts)
        pygame.draw.polygon(surf, trim, pts, 2)

    if is_wire and not locked:
        for side in (-1, 1):
            pygame.draw.lines(surf, trim, False, [p(14, 0), p(4, side * 8), p(-10, side * 11)], 1)

    if hull_lv >= 2:
        for side in (-1, 1):
            pygame.draw.polygon(surf, trim, [p(10, side * 10), p(2, side * (15 + hull_lv)), p(-10, side * (14 + hull_lv * 0.7)), p(-5, side * 9)], 2)

    pygame.draw.circle(surf, core, (cx, cy), max(3, int((4.6 + core_lv * 0.5) * scale)))
    if not locked:
        pygame.draw.circle(surf, (255, 255, 255), (cx, cy), max(2, int((2.2 + core_lv * 0.2) * scale)))
    if core_lv >= 2:
        pygame.draw.circle(surf, core, (cx, cy), int((9 + core_lv) * scale), 1)


def draw_part_icon(surf: pygame.Surface, part_id: str, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
    pygame.draw.circle(surf, (*col, 32), (cx, cy), r)
    pygame.draw.circle(surf, col, (cx, cy), r, 2)
    s = int(r * 0.55)
    if part_id == "thrusters":
        pygame.draw.polygon(surf, col, [(cx - s // 2, cy - s // 2), (cx + s // 2, cy - s // 2), (cx + s, cy + s // 3), (cx - s, cy + s // 3)], 2)
        pygame.draw.polygon(surf, config.UI_CYAN, [(cx - s // 2, cy + s // 3), (cx, cy + s + 3), (cx + s // 2, cy + s // 3)])
    elif part_id == "hull":
        pts = [(cx, cy - s), (cx + s, cy - s // 3), (cx + s * 3 // 4, cy + s // 2), (cx, cy + s), (cx - s * 3 // 4, cy + s // 2), (cx - s, cy - s // 3)]
        pygame.draw.polygon(surf, col, pts, 2)
    elif part_id == "core":
        pygame.draw.circle(surf, col, (cx, cy), s, 2)
        pygame.draw.circle(surf, config.UI_CYAN, (cx, cy), s // 2)
    elif part_id == "weapons":
        for dx in (-s // 2, s // 2):
            pygame.draw.line(surf, col, (cx + dx, cy + s), (cx + dx, cy - s), 3)
        pygame.draw.line(surf, col, (cx - s, cy + s // 3), (cx + s, cy + s // 3), 2)
    else:
        pygame.draw.arc(surf, col, (cx - s, cy - s, s * 2, s * 2), 0.3, math.pi - 0.3, 3)
        pygame.draw.circle(surf, config.UI_MINT, (cx, cy + s // 3), 4)


def draw_station_icon(surf: pygame.Surface, st_id: str, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
    if st_id in ("starchart", "warp_gate"):
        pygame.draw.circle(surf, col, (cx, cy), r, 2)
        pygame.draw.circle(surf, (10, 10, 16), (cx, cy), r // 2)
        pygame.draw.circle(surf, config.UI_CYAN, (cx, cy), r // 2, 2)
    elif st_id == "hangar":
        draw_core_icon(surf, cx, cy, r)
    elif st_id in ("parts", "engineering"):
        draw_part_icon(surf, "weapons", cx, cy, r, col)
    elif st_id == "skills":
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        pygame.draw.polygon(surf, col, pts, 2)
        for px, py in pts:
            pygame.draw.circle(surf, col, (px, py), 3)
    elif st_id == "armory":
        draw_part_icon(surf, "hull", cx, cy, r, col)
    elif st_id == "settings":
        draw_gear_icon(surf, cx, cy, r, col)
    else:
        pygame.draw.ellipse(surf, col, (cx - r, cy - r // 2, r * 2, r), 2)
        pygame.draw.circle(surf, config.UI_CRIMSON, (cx, cy), r // 3)


def draw_relic_icon(surf: pygame.Surface, rid: str, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
    """Draws bespoke geometric item icons for all 24 Relics."""
    # Outer diamond/hex item frame
    pts_bg = [(cx + int(math.cos(math.radians(60 * i - 30)) * r), cy + int(math.sin(math.radians(60 * i - 30)) * r)) for i in range(6)]
    pygame.draw.polygon(surf, (18, 24, 40), pts_bg)
    pygame.draw.polygon(surf, col, pts_bg, 2)
    s = max(4, int(r * 0.56))

    if rid == "chrono_lens":
        pygame.draw.circle(surf, col, (cx, cy), s, 2)
        pygame.draw.line(surf, config.UI_TEXT, (cx, cy), (cx, cy - s + 3), 2)
        pygame.draw.line(surf, config.UI_CYAN, (cx, cy), (cx + s - 4, cy + 2), 2)
    elif rid == "ember_capacitor":
        pygame.draw.polygon(surf, col, [(cx, cy - s), (cx + s // 2, cy), (cx, cy + s), (cx - s // 2, cy)])
        pygame.draw.circle(surf, (255, 240, 180), (cx, cy), max(2, s // 3))
    elif rid == "solar_heart":
        draw_star5(surf, cx, cy, s, col, True)
        pygame.draw.circle(surf, (255, 250, 220), (cx, cy), max(2, s // 3))
    elif rid == "void_prism":
        pygame.draw.polygon(surf, col, [(cx, cy - s), (cx + s, cy + s * 3 // 4), (cx - s, cy + s * 3 // 4)], 2)
        pygame.draw.line(surf, config.UI_CYAN, (cx - s, cy), (cx + s, cy - 3), 2)
    elif rid == "crimson_fang":
        pygame.draw.polygon(surf, config.UI_CRIMSON, [(cx - s // 2, cy - s), (cx + s // 2, cy - s // 2), (cx, cy + s), (cx - s // 2, cy)])
    elif rid == "pulsar_dynamo":
        pygame.draw.circle(surf, col, (cx, cy), s, 2)
        pygame.draw.lines(surf, config.UI_CYAN, False, [(cx - s, cy), (cx - 2, cy - s // 2), (cx + 2, cy + s // 2), (cx + s, cy)], 2)
    elif rid == "boss_crown":
        pts = [(cx - s, cy + s // 2), (cx - s, cy - s // 2), (cx - s // 3, cy), (cx, cy - s), (cx + s // 3, cy), (cx + s, cy - s // 2), (cx + s, cy + s // 2)]
        pygame.draw.polygon(surf, config.UI_GOLD, pts)
    elif rid == "astral_singul":
        pygame.draw.circle(surf, (10, 10, 18), (cx, cy), s // 2 + 2)
        pygame.draw.circle(surf, config.UI_VIOLET, (cx, cy), s, 2)
        pygame.draw.ellipse(surf, config.UI_GOLD, (cx - s - 2, cy - s // 3, (s + 2) * 2, s * 2 // 3), 2)
    elif rid == "ion_gyro":
        pygame.draw.ellipse(surf, col, (cx - s, cy - s // 2, s * 2, s), 2)
        pygame.draw.ellipse(surf, col, (cx - s // 2, cy - s, s, s * 2), 2)
    elif rid == "phase_coil":
        for dy in (-s // 2, 0, s // 2):
            pygame.draw.line(surf, col, (cx - s + 2, cy + dy), (cx + s - 2, cy + dy - 2), 2)
    elif rid == "aegis_matrix":
        pts = [(cx, cy - s), (cx + s, cy - s // 3), (cx + s * 3 // 4, cy + s // 2), (cx, cy + s), (cx - s * 3 // 4, cy + s // 2), (cx - s, cy - s // 3)]
        pygame.draw.polygon(surf, col, pts, 2)
        pygame.draw.line(surf, config.UI_MINT, (cx, cy - s + 3), (cx, cy + s - 3), 2)
    elif rid == "overclock_chip":
        pygame.draw.rect(surf, col, (cx - s // 2, cy - s // 2, s, s), 2)
        for d in (-s // 3, s // 3):
            pygame.draw.line(surf, col, (cx + d, cy - s), (cx + d, cy - s // 2), 2)
            pygame.draw.line(surf, col, (cx + d, cy + s // 2), (cx + d, cy + s), 2)
            pygame.draw.line(surf, col, (cx - s, cy + d), (cx - s // 2, cy + d), 2)
            pygame.draw.line(surf, col, (cx + s // 2, cy + d), (cx + s, cy + d), 2)
    elif rid == "reactive_plate":
        pygame.draw.polygon(surf, col, [(cx - s, cy - s // 2), (cx, cy - s), (cx + s, cy - s // 2), (cx + s, cy + s // 2), (cx, cy + s), (cx - s, cy + s // 2)], 2)
        pygame.draw.circle(surf, col, (cx, cy), s // 3)
    elif rid == "mirage_cloak":
        pygame.draw.polygon(surf, col, [(cx, cy - s), (cx + s, cy + s), (cx, cy + s // 2), (cx - s, cy + s)], 2)
    elif rid == "valkyrie_wing":
        pygame.draw.polygon(surf, col, [(cx - s, cy + s // 2), (cx, cy - s), (cx + s, cy - s // 3), (cx + s // 2, cy + s // 2)], 2)
        pygame.draw.line(surf, config.UI_GOLD, (cx - s // 2, cy), (cx + s // 2, cy - s // 2), 2)
    elif rid == "aegis_citadel":
        pygame.draw.rect(surf, col, (cx - s, cy - s // 2, s * 2, s), 2)
        pygame.draw.rect(surf, col, (cx - s // 2, cy - s, s, s // 2), 2)
    elif rid == "aether_magnet":
        pygame.draw.arc(surf, col, (cx - s, cy - s, s * 2, s * 2), 0.2, math.pi - 0.2, 3)
        pygame.draw.line(surf, config.UI_CRIMSON, (cx - s + 1, cy), (cx - s + 1, cy + s // 2), 3)
        pygame.draw.line(surf, config.UI_CYAN, (cx + s - 1, cy), (cx + s - 1, cy + s // 2), 3)
    elif rid == "nanite_vial":
        pygame.draw.rect(surf, col, (cx - s // 2, cy - s // 2, s, s + 2), 2, border_radius=3)
        pygame.draw.rect(surf, config.UI_MINT, (cx - s // 2 + 2, cy, s - 4, s // 2))
        pygame.draw.line(surf, config.UI_TEXT, (cx - s // 3, cy - s // 2 - 2), (cx + s // 3, cy - s // 2 - 2), 2)
    elif rid == "star_compass":
        pygame.draw.circle(surf, col, (cx, cy), s, 1)
        pygame.draw.polygon(surf, config.UI_GOLD, [(cx, cy - s), (cx + 3, cy), (cx, cy + s), (cx - 3, cy)])
        pygame.draw.polygon(surf, config.UI_CYAN, [(cx - s, cy), (cx, cy - 3), (cx + s, cy), (cx, cy + 3)])
    elif rid == "siphon_chalice":
        pygame.draw.polygon(surf, col, [(cx - s + 2, cy - s + 2), (cx + s - 2, cy - s + 2), (cx, cy + 2)], 2)
        pygame.draw.line(surf, col, (cx, cy + 2), (cx, cy + s), 2)
        pygame.draw.line(surf, col, (cx - s // 2, cy + s), (cx + s // 2, cy + s), 2)
    elif rid == "void_hourglass":
        pygame.draw.polygon(surf, col, [(cx - s + 2, cy - s), (cx + s - 2, cy - s), (cx, cy), (cx + s - 2, cy + s), (cx - s + 2, cy + s), (cx, cy)], 2)
    elif rid == "gilded_orrery":
        pygame.draw.circle(surf, config.UI_GOLD, (cx, cy), s, 1)
        pygame.draw.circle(surf, config.UI_GOLD, (cx, cy), s // 2, 1)
        pygame.draw.circle(surf, config.UI_CYAN, (cx + s, cy), 3)
        pygame.draw.circle(surf, config.UI_GOLD, (cx, cy), 3)
    elif rid == "phoenix_seed":
        pygame.draw.polygon(surf, config.UI_ORANGE, [(cx, cy - s), (cx + s * 2 // 3, cy), (cx, cy + s), (cx - s * 2 // 3, cy)])
        pygame.draw.circle(surf, (255, 245, 200), (cx, cy - 2), max(2, s // 3))
    else:  # archivist_eye
        pygame.draw.ellipse(surf, col, (cx - s, cy - s // 2, s * 2, s), 2)
        pygame.draw.circle(surf, config.UI_CRIMSON, (cx, cy), max(3, s // 3))


def draw_upgrade_icon(surf: pygame.Surface, uid: str, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
    # Distinct emblem frame by category (Octagon for Dual Fusion / Boss Sig, Diamond-Hex for Pact, Hex for standard)
    if uid.startswith("fusion_") or uid.startswith("sig_"):
        pts = [(cx + int(math.cos(math.radians(45 * i - 22.5)) * r), cy + int(math.sin(math.radians(45 * i - 22.5)) * r)) for i in range(8)]
    elif uid.startswith("pact_"):
        pts = [(cx, cy - r), (cx + int(r * 0.85), cy - int(r * 0.35)), (cx + int(r * 0.65), cy + r), (cx - int(r * 0.65), cy + r), (cx - int(r * 0.85), cy - int(r * 0.35))]
    else:
        pts = [(cx + int(math.cos(math.radians(60 * i - 30)) * r), cy + int(math.sin(math.radians(60 * i - 30)) * r)) for i in range(6)]
    pygame.draw.polygon(surf, (*col, 42), pts)
    pygame.draw.polygon(surf, col, pts, 2)
    s = int(r * 0.56)

    if "flamer" in uid or "thermal" in uid or "inferno" in uid:
        # Layered solar plasma flame
        pygame.draw.polygon(surf, col, [(cx, cy - s), (cx + s // 2, cy), (cx + s // 3, cy + s), (cx, cy + s // 2), (cx - s // 3, cy + s), (cx - s // 2, cy)], 2)
        pygame.draw.circle(surf, config.UI_GOLD, (cx, cy + 2), max(2, s // 3))
    elif "flak" in uid or "kinetic" in uid or "shrapnel" in uid:
        # Wide scattergun pellet cone
        for ang in (-0.42, -0.14, 0.14, 0.42):
            pygame.draw.line(surf, col, (cx - s // 2, cy), (cx + int(math.cos(ang) * s), cy + int(math.sin(ang) * s)), 2)
            pygame.draw.circle(surf, col, (cx + int(math.cos(ang) * s), cy + int(math.sin(ang) * s)), 2)
    elif "chakram" in uid or "vector" in uid:
        # Bladed ricochet energy ring
        pygame.draw.circle(surf, col, (cx, cy), s, 2)
        pygame.draw.circle(surf, col, (cx, cy), max(2, s // 2), 1)
        for k in range(4):
            a = k * math.pi * 0.5 + 0.4
            pygame.draw.line(surf, col, (cx + int(math.cos(a) * s * 0.55), cy + int(math.sin(a) * s * 0.55)),
                             (cx + int(math.cos(a) * s * 1.15), cy + int(math.sin(a) * s * 1.15)), 2)
    elif "tether" in uid or "singularity_lens" in uid:
        # Twin locked gravity nodes with tether beam
        pygame.draw.circle(surf, col, (cx - s // 2, cy + s // 3), max(3, s // 3), 2)
        pygame.draw.circle(surf, col, (cx + s // 2, cy - s // 3), max(3, s // 3), 2)
        pygame.draw.line(surf, col, (cx - s // 3, cy + s // 5), (cx + s // 3, cy - s // 5), 3)
    elif "orbital" in uid or "targeting" in uid or "exterminatus" in uid:
        # Vertical orbital laser pillar + crosshair ring
        pygame.draw.line(surf, col, (cx, cy - s), (cx, cy + s), 3)
        pygame.draw.circle(surf, col, (cx, cy + s // 4), max(4, int(s * 0.65)), 2)
    elif "nanite" in uid or "hive" in uid or "grey_goo" in uid:
        # Contagious micro-drone swarm cluster
        for dx, dy in ((0, -s // 2), (-s // 2, s // 3), (s // 2, s // 3), (0, 0)):
            pygame.draw.polygon(surf, col, [(cx + dx, cy + dy - 3), (cx + dx + 3, cy + dy + 2), (cx + dx - 3, cy + dy + 2)], 2)
    elif "graze" in uid:
        # Near-miss grazing arc around shield core
        pygame.draw.circle(surf, col, (cx, cy), max(3, s // 3))
        pygame.draw.arc(surf, col, (cx - s, cy - s, s * 2, s * 2), 0.2, 2.7, 3)
        pygame.draw.arc(surf, col, (cx - s, cy - s, s * 2, s * 2), 3.3, 5.8, 3)
    elif "phase_siphon" in uid:
        # Dash-eat vortex chevron
        pygame.draw.polygon(surf, col, [(cx - s, cy - s // 2), (cx, cy), (cx - s, cy + s // 2)], 2)
        pygame.draw.circle(surf, col, (cx + s // 2, cy), max(3, s // 2), 2)
    elif "glass_overdrive" in uid:
        # Fractured radiant prism shard
        pygame.draw.polygon(surf, col, [(cx, cy - s), (cx + s // 2, cy), (cx, cy + s), (cx - s // 2, cy)], 2)
        pygame.draw.line(surf, config.UI_CRIMSON, (cx - s // 2, cy - 2), (cx + s // 2, cy + 4), 2)
    elif "blood_forge" in uid:
        # Crimson overdrive heart-diamond
        pygame.draw.polygon(surf, col, [(cx, cy - s), (cx + s, cy - s // 4), (cx, cy + s), (cx - s, cy - s // 4)], 2)
        pygame.draw.circle(surf, config.UI_GOLD, (cx, cy - 1), max(2, s // 4))
    elif "sig_helios" in uid:
        pygame.draw.circle(surf, config.UI_GOLD, (cx, cy), max(4, s // 2), 2)
        for k in range(8):
            a = k * math.pi / 4
            pygame.draw.line(surf, col, (cx + int(math.cos(a) * s * 0.55), cy + int(math.sin(a) * s * 0.55)),
                             (cx + int(math.cos(a) * s), cy + int(math.sin(a) * s)), 2)
    elif "sig_leviathan" in uid:
        draw_star5(surf, cx, cy, s, col, filled=False)
        pygame.draw.circle(surf, config.UI_CYAN, (cx, cy), max(2, s // 3))
    elif "sig_kronos" in uid:
        pygame.draw.circle(surf, col, (cx, cy), s, 2)
        pygame.draw.line(surf, config.UI_GOLD, (cx, cy), (cx, cy - int(s * 0.75)), 2)
        pygame.draw.line(surf, col, (cx, cy), (cx + int(s * 0.65), cy + 2), 2)
    elif "sig_seraph" in uid:
        for dx in (-s // 2, 0, s // 2):
            pygame.draw.line(surf, col, (cx + dx, cy + s), (cx, cy - s), 2)
    elif "sig_archivist" in uid:
        pygame.draw.ellipse(surf, col, (cx - s, cy - s // 2, s * 2, s), 2)
        pygame.draw.circle(surf, config.UI_CRIMSON, (cx, cy), max(3, s // 3))
    elif "fusion_" in uid:
        draw_star5(surf, cx, cy, s, config.UI_GOLD, filled=False)
        pygame.draw.circle(surf, col, (cx, cy), max(3, s // 2), 2)
    elif "cannon" in uid or "gatling" in uid:
        for dx in (-s // 2, 0, s // 2):
            pygame.draw.line(surf, col, (cx + dx, cy + s), (cx + dx, cy - s), 3)
    elif "missile" in uid or "tempest" in uid:
        pygame.draw.polygon(surf, col, [(cx, cy - s), (cx + s // 2, cy + s // 2), (cx, cy + s // 5), (cx - s // 2, cy + s // 2)], 2)
    elif "rail" in uid or "hyper" in uid or "prism" in uid:
        pygame.draw.line(surf, col, (cx - s, cy + s // 2), (cx + s, cy - s // 2), 3)
        pygame.draw.circle(surf, col, (cx, cy), s // 2, 2)
    elif "lightning" in uid:
        pygame.draw.lines(surf, col, False, [(cx + 4, cy - s), (cx - 6, cy), (cx + 4, cy), (cx - 5, cy + s)], 3)
    elif "drone" in uid or "seraph" in uid:
        pygame.draw.circle(surf, col, (cx, cy), s, 2)
        for k in range(3):
            a = k * math.tau / 3
            pygame.draw.circle(surf, col, (cx + int(math.cos(a) * s), cy + int(math.sin(a) * s)), 4)
    elif "saw" in uid or "vortex" in uid:
        draw_star5(surf, cx, cy, s, col, filled=False)
    elif "mortar" in uid or "nova" in uid or "gravity" in uid or "mine" in uid or "cataclysm" in uid:
        pygame.draw.circle(surf, col, (cx, cy), s, 2)
        pygame.draw.circle(surf, col, (cx, cy), s // 3)
    elif "scythe" in uid or "reaper" in uid or "vampiric" in uid:
        pygame.draw.arc(surf, col, (cx - s, cy - s, s * 2, s * 2), -0.4, 2.5, 3)
        pygame.draw.line(surf, col, (cx - s // 2, cy + s), (cx + s // 2, cy - s // 2), 2)
    elif "cryo" in uid or "glacier" in uid or "chrono" in uid:
        for k in range(3):
            a = k * math.pi / 3
            pygame.draw.line(surf, col, (cx - int(math.cos(a) * s), cy - int(math.sin(a) * s)), (cx + int(math.cos(a) * s), cy + int(math.sin(a) * s)), 2)
    elif "berserk" in uid:
        pygame.draw.polygon(surf, config.UI_CRIMSON, [(cx, cy - s), (cx + s, cy + s // 2), (cx, cy + s // 5), (cx - s, cy + s // 2)], 2)
    else:
        pygame.draw.polygon(surf, col, [(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)], 2)


def draw_enemy_asset(surf: pygame.Surface, kind: str, cx: int, cy: int, r: int, status: str = "defeated") -> None:
    """Draw the enemy's actual vector ship silhouette on the Codex HUD.
    status: 'unseen' (dark redacted), 'seen' (registered wireframe), 'defeated' (full-color asset)."""
    if status == "unseen":
        col = (56, 66, 88)
        fill = (16, 20, 32)
        pygame.draw.circle(surf, fill, (cx, cy), r)
        pygame.draw.circle(surf, col, (cx, cy), r, 1)
        pygame.draw.line(surf, col, (cx - r // 3, cy - r // 3), (cx + r // 3, cy + r // 3), 2)
        pygame.draw.line(surf, col, (cx + r // 3, cy - r // 3), (cx - r // 3, cy + r // 3), 2)
        return

    pal = {
        "chaser": (250, 88, 108), "shooter": (255, 138, 62), "sniper": (255, 72, 188),
        "carrier": (195, 96, 255), "bulwark": (255, 188, 62), "orbit": (215, 88, 255),
        "charger": (255, 152, 52), "splitter": (245, 78, 148), "siphon": (182, 76, 245),
        "sentinel": (255, 72, 92), "artillery": (255, 168, 42), "phantom_blink": (196, 86, 255),
        "mine_layer": (255, 98, 204), "aegis_medic": (68, 248, 168),
    }
    col = (128, 168, 210) if status == "seen" else pal.get(kind, (240, 92, 118))
    fill = (18, 24, 38) if status == "seen" else (24, 14, 30)
    s = r / 22.0

    def _p(pts: list[tuple[float, float]]) -> list[tuple[int, int]]:
        return [(int(cx + px * s), int(cy - py * s)) for px, py in pts]

    if kind == "chaser":
        pts = _p([(20, 0), (4, 12), (-16, 13), (-9, 0), (-16, -13), (4, -12)])
        pygame.draw.polygon(surf, fill, pts)
        pygame.draw.polygon(surf, col, pts, 2)
        if status == "defeated":
            pygame.draw.circle(surf, (255, 220, 180), (cx, cy), max(2, int(3.5 * s)))
    elif kind == "shooter":
        pts = _p([(22, 5), (8, 9), (16, 18), (-16, 14), (-11, 0), (-16, -14), (16, -18), (8, -9), (22, -5), (10, 0)])
        pygame.draw.polygon(surf, fill, pts)
        pygame.draw.polygon(surf, col, pts, 2)
    elif kind == "sniper":
        pts = _p([(24, 0), (8, 4), (-6, 17), (-13, 6), (-20, 0), (-13, -6), (-6, -17), (8, -4)])
        pygame.draw.polygon(surf, fill, pts)
        pygame.draw.polygon(surf, col, pts, 2)
        pygame.draw.circle(surf, col, (cx, cy), max(2, int(4.5 * s)))
    elif kind == "carrier":
        pts = [(int(cx + math.cos(i * math.tau / 8) * r * 0.88), int(cy + math.sin(i * math.tau / 8) * r * 0.88)) for i in range(8)]
        pygame.draw.polygon(surf, fill, pts)
        pygame.draw.polygon(surf, col, pts, 2)
        pygame.draw.circle(surf, col, (cx, cy), max(3, int(r * 0.45)), 2)
    elif kind == "bulwark":
        pts = _p([(18, 0), (2, 18), (-18, 12), (-14, 0), (-18, -12), (2, -18)])
        pygame.draw.polygon(surf, fill, pts)
        pygame.draw.polygon(surf, col, pts, 2)
        pygame.draw.arc(surf, (255, 208, 86) if status == "defeated" else col, (cx - r, cy - r, r * 2, r * 2), -0.9, 0.9, 3)
    elif kind == "orbit":
        for k in range(3):
            a = k * math.tau / 3
            ca, sa = math.cos(a), math.sin(a)
            pts = [(int(cx + (px * ca - py * sa) * s), int(cy - (px * sa + py * ca) * s)) for px, py in [(20, 0), (4, 7), (-6, 0), (4, -4)]]
            pygame.draw.polygon(surf, fill, pts)
            pygame.draw.polygon(surf, col, pts, 2)
    elif kind == "charger":
        for k in range(3):
            a = k * math.tau / 3
            ca, sa = math.cos(a), math.sin(a)
            pts = [(int(cx + (px * ca - py * sa) * s), int(cy - (px * sa + py * ca) * s)) for px, py in [(20, -4), (20, 4), (6, 7), (6, -7)]]
            pygame.draw.polygon(surf, fill, pts)
            pygame.draw.polygon(surf, col, pts, 2)
        pygame.draw.circle(surf, fill, (cx, cy), max(3, int(9 * s)))
        pygame.draw.circle(surf, col, (cx, cy), max(3, int(9 * s)), 2)
    elif kind == "splitter":
        off = max(4, int(6.5 * s))
        rad = max(4, int(10 * s))
        pygame.draw.circle(surf, fill, (cx, cy - off), rad)
        pygame.draw.circle(surf, col, (cx, cy - off), rad, 2)
        pygame.draw.circle(surf, fill, (cx, cy + off), rad)
        pygame.draw.circle(surf, col, (cx, cy + off), rad, 2)
    elif kind == "siphon":
        pts = [(int(cx + math.cos(i * math.tau / 6) * r * 0.85), int(cy + math.sin(i * math.tau / 6) * r * 0.85)) for i in range(6)]
        pygame.draw.polygon(surf, fill, pts)
        pygame.draw.polygon(surf, col, pts, 2)
        pygame.draw.arc(surf, col, (cx - r, cy - r, r * 2, r * 2), 0.3, 2.6, 2)
    elif kind == "artillery":
        hull = _p([(14, 7), (4, 16), (-16, 14), (-19, 6), (-19, -6), (-16, -14), (4, -16), (14, -7)])
        pygame.draw.polygon(surf, fill, hull)
        pygame.draw.polygon(surf, col, hull, 2)
        for side in (-1, 1):
            pod = _p([(23, side * 12), (23, side * 7), (2, side * 7), (2, side * 13)])
            pygame.draw.polygon(surf, (38, 18, 12), pod)
            pygame.draw.polygon(surf, (255, 198, 72) if status == "defeated" else col, pod, 2)
        pygame.draw.circle(surf, col, (int(cx - 8 * s), cy), max(3, int(5.5 * s)))
    elif kind == "phantom_blink":
        body = _p([(23, 0), (7, 8), (15, 19), (-8, 15), (-17, 4), (-9, 0), (-17, -4), (-8, -15), (15, -19), (7, -8)])
        pygame.draw.polygon(surf, (20, 10, 38), body)
        pygame.draw.polygon(surf, col, body, 2)
        core = _p([(9, 0), (0, 4), (-6, 0), (0, -4)])
        pygame.draw.polygon(surf, (238, 180, 255) if status == "defeated" else col, core)
    elif kind == "mine_layer":
        for k in range(3):
            a = k * math.tau / 3
            ca, sa = math.cos(a), math.sin(a)
            pts = [(int(cx + (px * ca - py * sa) * s), int(cy - (px * sa + py * ca) * s)) for px, py in [(21, -3.5), (21, 3.5), (13, 7), (7, 4), (7, -4), (13, -7)]]
            pygame.draw.polygon(surf, fill, pts)
            pygame.draw.polygon(surf, col, pts, 2)
        hpts = [(int(cx + math.cos(i * math.tau / 6) * 9 * s), int(cy + math.sin(i * math.tau / 6) * 9 * s)) for i in range(6)]
        pygame.draw.polygon(surf, fill, hpts)
        pygame.draw.polygon(surf, (255, 188, 68) if status == "defeated" else col, hpts, 2)
    elif kind == "aegis_medic":
        pts = [(int(cx + math.cos(i * math.tau / 8) * 15 * s), int(cy + math.sin(i * math.tau / 8) * 15 * s)) for i in range(8)]
        pygame.draw.polygon(surf, (10, 30, 24), pts)
        pygame.draw.polygon(surf, col, pts, 2)
        cs = max(4, int(7.5 * s))
        pygame.draw.line(surf, col, (cx - cs, cy), (cx + cs, cy), 3)
        pygame.draw.line(surf, col, (cx, cy - cs), (cx, cy + cs), 3)
        pygame.draw.arc(surf, col, (cx - r, cy - r, r * 2, r * 2), 0.2, 2.0, 2)
        pygame.draw.arc(surf, col, (cx - r, cy - r, r * 2, r * 2), 3.3, 5.1, 2)
    else:  # sentinel
        pts = [(int(cx + math.cos(i * math.tau / 10) * r * (0.95 if i % 2 == 0 else 0.48)),
                int(cy + math.sin(i * math.tau / 10) * r * (0.95 if i % 2 == 0 else 0.48))) for i in range(10)]
        pygame.draw.polygon(surf, fill, pts)
        pygame.draw.polygon(surf, col, pts, 2)


def draw_boss_asset(surf: pygame.Surface, boss_id: str, cx: int, cy: int, r: int, status: str = "defeated") -> None:
    """Draw a Grand Boss's vector silhouette on the Codex HUD."""
    if status == "unseen":
        col = (68, 56, 78)
        pygame.draw.circle(surf, (18, 14, 26), (cx, cy), r)
        pygame.draw.circle(surf, col, (cx, cy), r, 2)
        pygame.draw.circle(surf, col, (cx, cy), r // 3, 1)
        return
    pal = {
        "boss_helios": (255, 168, 58),
        "boss_leviathan": (82, 218, 255),
        "boss_kronos": (255, 218, 86),
        "boss_seraph": (122, 248, 248),
        "boss_archivist": (255, 86, 188),
    }
    col = (145, 168, 210) if status == "seen" else pal.get(boss_id, (255, 86, 128))
    fill = (18, 14, 28)
    if boss_id == "boss_helios":
        pts = [(int(cx + math.cos(i * math.tau / 16) * r * (1.0 if i % 2 == 0 else 0.72)),
                int(cy + math.sin(i * math.tau / 16) * r * (1.0 if i % 2 == 0 else 0.72))) for i in range(16)]
        pygame.draw.polygon(surf, fill, pts)
        pygame.draw.polygon(surf, col, pts, 2)
        pygame.draw.circle(surf, col, (cx, cy), int(r * 0.48), 2)
    elif boss_id == "boss_leviathan":
        for k in range(6):
            a = k * math.tau / 6
            ca, sa = math.cos(a), math.sin(a)
            pts = [(int(cx + (px * ca - py * sa) * (r / 40.0)), int(cy - (px * sa + py * ca) * (r / 40.0))) for px, py in [(40, 0), (18, 9), (0, 0), (18, -9)]]
            pygame.draw.polygon(surf, fill, pts)
            pygame.draw.polygon(surf, col, pts, 2)
        pygame.draw.circle(surf, col, (cx, cy), int(r * 0.3), 2)
    elif boss_id == "boss_kronos":
        pygame.draw.circle(surf, fill, (cx, cy), int(r * 0.85))
        pygame.draw.circle(surf, col, (cx, cy), int(r * 0.85), 2)
        for k in range(12):
            a = k * math.tau / 12
            pygame.draw.line(surf, col, (int(cx + math.cos(a) * r * 0.65), int(cy + math.sin(a) * r * 0.65)),
                             (int(cx + math.cos(a) * r), int(cy + math.sin(a) * r)), 2)
        pygame.draw.line(surf, (255, 245, 190), (cx, cy), (cx, cy - int(r * 0.72)), 3)
        pygame.draw.line(surf, col, (cx, cy), (cx + int(r * 0.5), cy + int(r * 0.25)), 2)
    elif boss_id == "boss_seraph":
        for k in range(6):
            a = (k - 2.5) * 0.52
            ca, sa = math.cos(a), math.sin(a)
            pts = [(int(cx + (px * ca - py * sa) * (r / 38.0)), int(cy - (px * sa + py * ca) * (r / 38.0))) for px, py in [(38, 0), (18, 7), (4, 0), (18, -7)]]
            pygame.draw.polygon(surf, fill, pts)
            pygame.draw.polygon(surf, col, pts, 2)
        pygame.draw.circle(surf, (255, 232, 128), (cx, cy), int(r * 0.34), 2)
    else:
        pygame.draw.circle(surf, fill, (cx, cy), int(r * 0.82))
        pygame.draw.circle(surf, col, (cx, cy), int(r * 0.82), 2)
        pygame.draw.arc(surf, col, (cx - r, cy - r, r * 2, r * 2), 0.2, 2.6, 2)
        pygame.draw.arc(surf, col, (cx - r, cy - r, r * 2, r * 2), 3.3, 5.7, 2)
        eye = [(cx + int(r * 0.45), cy), (cx, cy - int(r * 0.24)), (cx - int(r * 0.45), cy), (cx, cy + int(r * 0.24))]
        pygame.draw.polygon(surf, (255, 72, 118) if status == "defeated" else col, eye)


# ===========================================================================
# HD ANTI-ALIASED (SSAA) CACHED VECTOR RENDERING LAYER + HD NEON PLANETS
# ===========================================================================
_SSAA_CACHE: dict[tuple, pygame.Surface] = {}


def _ssaa_blit(
    surf: pygame.Surface,
    key: tuple,
    half_w: int,
    half_h: int,
    draw_fn,
    cx: int,
    cy: int,
    factor: int = 2,
) -> None:
    cached = _SSAA_CACHE.get(key)
    if cached is None:
        if len(_SSAA_CACHE) > 900:
            _SSAA_CACHE.clear()
        bw = max(8, half_w * 2 + 4)
        bh = max(8, half_h * 2 + 4)
        hi = pygame.Surface((bw * factor, bh * factor), pygame.SRCALPHA)
        draw_fn(hi, (bw * factor) // 2, (bh * factor) // 2, factor)
        cached = pygame.transform.smoothscale(hi, (bw, bh))
        _SSAA_CACHE[key] = cached
    surf.blit(cached, (cx - cached.get_width() // 2, cy - cached.get_height() // 2))


# Wrap core HUD icons with 2x SSAA smoothscale caching for razor-sharp HD edges
_raw_draw_star5 = draw_star5
_raw_draw_gear_icon = draw_gear_icon
_raw_draw_aether_icon = draw_aether_icon
_raw_draw_core_icon = draw_core_icon
_raw_draw_ship_preview = draw_ship_preview
_raw_draw_part_icon = draw_part_icon
_raw_draw_station_icon = draw_station_icon
_raw_draw_relic_icon = draw_relic_icon
_raw_draw_upgrade_icon = draw_upgrade_icon
_raw_draw_enemy_asset = draw_enemy_asset
_raw_draw_boss_asset = draw_boss_asset


def draw_ship_preview(
    surf: pygame.Surface, cx: int, cy: int, scale: float, ship_id: str,
    parts: dict[str, int] | None = None, locked: bool = False,
    paint_id: str = "default", skin_id: str = "standard",
) -> None:
    pdict = parts or {"thrusters": 1, "hull": 1, "core": 1, "weapons": 1, "collector": 1}
    pkey = tuple(sorted(pdict.items()))
    half = max(26, int(36 * scale))
    _ssaa_blit(
        surf, ("ship_prev", round(scale, 2), ship_id, pkey, locked, paint_id, skin_id), half, half,
        lambda hi, hx, hy, s: _raw_draw_ship_preview(hi, hx, hy, scale * s, ship_id, pdict, locked, paint_id, skin_id),
        cx, cy, factor=2,
    )


def draw_star5(surf: pygame.Surface, cx: int, cy: int, r: int, col: tuple[int, int, int], filled: bool = True) -> None:
    _ssaa_blit(surf, ("star5", r, col[:3], filled), r + 3, r + 3,
               lambda hi, hx, hy, s: _raw_draw_star5(hi, hx, hy, r * s, col, filled), cx, cy, factor=2)


def draw_gear_icon(surf: pygame.Surface, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
    _ssaa_blit(surf, ("gear", r, col[:3]), r + 4, r + 4,
               lambda hi, hx, hy, s: _raw_draw_gear_icon(hi, hx, hy, r * s, col), cx, cy, factor=2)


def draw_aether_icon(surf: pygame.Surface, cx: int, cy: int, r: int = 9) -> None:
    _ssaa_blit(surf, ("aether", r), r + 4, r + 4,
               lambda hi, hx, hy, s: _raw_draw_aether_icon(hi, hx, hy, r * s), cx, cy, factor=2)


def draw_core_icon(surf: pygame.Surface, cx: int, cy: int, r: int = 10) -> None:
    _ssaa_blit(surf, ("core", r), r + 4, r + 4,
               lambda hi, hx, hy, s: _raw_draw_core_icon(hi, hx, hy, r * s), cx, cy, factor=2)


def draw_part_icon(surf: pygame.Surface, part_id: str, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
    _ssaa_blit(surf, ("part", part_id, r, col[:3]), r + 6, r + 6,
               lambda hi, hx, hy, s: _raw_draw_part_icon(hi, part_id, hx, hy, r * s, col), cx, cy, factor=2)


def draw_station_icon(surf: pygame.Surface, st_id: str, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
    _ssaa_blit(surf, ("station", st_id, r, col[:3]), r + 6, r + 6,
               lambda hi, hx, hy, s: _raw_draw_station_icon(hi, st_id, hx, hy, r * s, col), cx, cy, factor=2)


def draw_relic_icon(surf: pygame.Surface, rid: str, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
    _ssaa_blit(surf, ("relic", rid, r, col[:3]), r + 6, r + 6,
               lambda hi, hx, hy, s: _raw_draw_relic_icon(hi, rid, hx, hy, r * s, col), cx, cy, factor=2)


def draw_upgrade_icon(surf: pygame.Surface, uid: str, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
    _ssaa_blit(surf, ("upg", uid, r, col[:3]), r + 6, r + 6,
               lambda hi, hx, hy, s: _raw_draw_upgrade_icon(hi, uid, hx, hy, r * s, col), cx, cy, factor=2)


def draw_enemy_asset(surf: pygame.Surface, kind: str, cx: int, cy: int, r: int, status: str = "defeated") -> None:
    _ssaa_blit(surf, ("enemy", kind, r, status), r + 8, r + 8,
               lambda hi, hx, hy, s: _raw_draw_enemy_asset(hi, kind, hx, hy, r * s, status), cx, cy, factor=2)


def draw_boss_asset(surf: pygame.Surface, boss_id: str, cx: int, cy: int, r: int, status: str = "defeated") -> None:
    _ssaa_blit(surf, ("boss", boss_id, r, status), r + 8, r + 8,
               lambda hi, hx, hy, s: _raw_draw_boss_asset(hi, boss_id, hx, hy, r * s, status), cx, cy, factor=2)


def draw_planet_hd(
    surf: pygame.Surface,
    cx: int,
    cy: int,
    r: int,
    style: str,
    col: tuple[int, int, int],
    unlocked: bool,
    cleared: bool,
    selected: bool,
) -> None:
    """4x SSAA HD Neon Planet emblem for the Star-Chart Planet-Path level selector."""
    c3 = col[:3] if unlocked else (82, 92, 116)
    key = ("planet_hd_v1", r, style, c3, unlocked, cleared, selected)

    def _render(hi: pygame.Surface, hx: int, hy: int, s: int) -> None:
        R = r * s
        # 1. Soft neon atmospheric halo rings
        glow_mult = 1.38 if selected else 1.24
        for mult, alpha in ((glow_mult + 0.14, 20), (glow_mult, 40), (1.12, 65)):
            pygame.draw.circle(hi, (*c3, alpha), (hx, hy), int(R * mult))

        # 2. Outer orbital halo ring
        halo_r = int(R * (1.30 if selected else 1.20))
        pygame.draw.circle(hi, (*c3, 210 if selected else 115), (hx, hy), halo_r, max(2, int(s * (2.2 if selected else 1.4))))

        # 3. Planet base sphere + inner highlight gradient
        dark_fill = (max(10, c3[0] // 5), max(12, c3[1] // 5), max(22, c3[2] // 4 + 8)) if unlocked else (24, 28, 42)
        mid_fill = (max(18, c3[0] // 2), max(20, c3[1] // 2), max(32, c3[2] // 2 + 12)) if unlocked else (36, 40, 56)
        hi_fill = (min(255, c3[0] + 55), min(255, c3[1] + 55), min(255, c3[2] + 55)) if unlocked else (68, 76, 98)

        pygame.draw.circle(hi, dark_fill, (hx, hy), R)
        pygame.draw.circle(hi, mid_fill, (hx - int(R * 0.14), hy - int(R * 0.14)), int(R * 0.82))
        pygame.draw.circle(hi, (*hi_fill, 95), (hx - int(R * 0.28), hy - int(R * 0.28)), int(R * 0.42))

        # 4. Style-specific geometric neon surface details (only when unlocked)
        if unlocked:
            if style in ("ringed", "omega", "chrono"):
                # Equatorial bands
                pygame.draw.arc(hi, (*hi_fill, 150), (hx - int(R * 0.85), hy - int(R * 0.35), int(R * 1.7), int(R * 0.7)), 0.15, math.pi - 0.15, max(2, int(s * 1.8)))
            if style in ("ice", "prism"):
                # Crystalline facets
                pts = [(hx, hy - int(R * 0.62)), (hx + int(R * 0.52), hy), (hx, hy + int(R * 0.62)), (hx - int(R * 0.52), hy)]
                pygame.draw.polygon(hi, (*hi_fill, 140), pts, max(2, int(s * 1.6)))
            elif style in ("magma", "crimson"):
                # Glowing lava fissures
                pygame.draw.lines(hi, (255, 224, 128, 195), False, [
                    (hx - int(R * 0.55), hy - int(R * 0.18)), (hx - int(R * 0.12), hy + int(R * 0.16)),
                    (hx + int(R * 0.22), hy - int(R * 0.22)), (hx + int(R * 0.58), hy + int(R * 0.12)),
                ], max(2, int(s * 2.0)))
            elif style in ("void", "maw"):
                # Singularity core
                pygame.draw.circle(hi, (8, 8, 18), (hx, hy), int(R * 0.45))
                pygame.draw.circle(hi, (*hi_fill, 210), (hx, hy), int(R * 0.48), max(2, int(s * 1.6)))
            elif style in ("nebula", "storm"):
                # Swirl craters / storm eddies
                pygame.draw.circle(hi, (*hi_fill, 110), (hx + int(R * 0.26), hy + int(R * 0.20)), int(R * 0.24), max(2, int(s * 1.5)))
                pygame.draw.circle(hi, (*hi_fill, 130), (hx - int(R * 0.28), hy + int(R * 0.10)), int(R * 0.18))
            elif style == "bastion":
                # Hex armor plating
                hpts = [(hx + int(math.cos(i * math.tau / 6) * R * 0.58), hy + int(math.sin(i * math.tau / 6) * R * 0.58)) for i in range(6)]
                pygame.draw.polygon(hi, (*hi_fill, 145), hpts, max(2, int(s * 1.6)))
            if style == "chrono":
                pygame.draw.line(hi, (255, 248, 200), (hx, hy), (hx, hy - int(R * 0.55)), max(2, int(s * 1.8)))
                pygame.draw.line(hi, (255, 248, 200), (hx, hy), (hx + int(R * 0.42), hy + int(R * 0.14)), max(2, int(s * 1.6)))

        # 5. Crisp neon rim
        pygame.draw.circle(hi, c3, (hx, hy), R, max(2, int(s * 2.2)))

        # 6. Tilted planetary ring for ringed/void/omega/prism planets
        if style in ("ringed", "void", "omega", "prism", "chrono"):
            rw, rh = int(R * 1.58), int(R * 0.42)
            pygame.draw.ellipse(hi, (*hi_fill, 210), (hx - rw, hy - rh, rw * 2, rh * 2), max(2, int(s * 2.0)))

        # 7. Locked padlock emblem
        if not unlocked:
            pw, ph = int(R * 0.54), int(R * 0.44)
            pygame.draw.arc(hi, (185, 198, 224), (hx - int(pw * 0.36), hy - int(ph * 0.95), int(pw * 0.72), int(ph * 0.9)), 0.0, math.pi, max(2, int(s * 2.2)))
            pygame.draw.rect(hi, (185, 198, 224), (hx - pw // 2, hy - int(ph * 0.25), pw, ph), border_radius=max(2, s * 2))
            pygame.draw.circle(hi, (24, 28, 42), (hx, hy + int(ph * 0.18)), max(2, int(s * 2.0)))

        # 8. Cleared golden crown at top of planet halo
        if cleared:
            cy_top = hy - halo_r - int(s * 2)
            cw, ch = int(R * 0.46), int(R * 0.28)
            crown_pts = [
                (hx - cw, cy_top + ch), (hx - cw, cy_top - ch // 3),
                (hx - cw // 3, cy_top + ch // 3), (hx, cy_top - ch),
                (hx + cw // 3, cy_top + ch // 3), (hx + cw, cy_top - ch // 3),
                (hx + cw, cy_top + ch),
            ]
            pygame.draw.polygon(hi, config.UI_GOLD, crown_pts)
            pygame.draw.polygon(hi, (255, 250, 210), crown_pts, max(1, s))

    _ssaa_blit(surf, key, int(r * 1.72), int(r * 1.72), _render, cx, cy, factor=4)


def draw_skill_node_icon(
    surf: pygame.Surface,
    node: dict,
    cx: int,
    cy: int,
    r: int,
    col: tuple[int, int, int],
    unlocked: bool,
    can_buy: bool,
    hovered: bool,
) -> None:
    """4x SSAA HD Skill Tree Node with ornate ring/octagon frame + bespoke stat glyph."""
    branch = node["branch"]
    bon = node.get("bonus", {})

    if branch == "core":
        glyph = "origin"
    elif branch == "merge":
        glyph = "keystone"
    elif "luck" in bon:
        glyph = "luck"
    elif "multishot" in bon:
        glyph = "multishot"
    elif "pierce" in bon:
        glyph = "pierce"
    elif "boss_dmg_mul" in bon:
        glyph = "boss"
    elif "crit" in bon:
        glyph = "crit"
    elif "fire_rate_mul" in bon:
        glyph = "rof"
    elif "damage_mul" in bon:
        glyph = "dmg"
    elif "dash_cd_mul" in bon:
        glyph = "dash"
    elif "speed_mul" in bon:
        glyph = "speed"
    elif "start_shield" in bon:
        glyph = "shield"
    elif "armor" in bon:
        glyph = "armor"
    elif "room_heal" in bon or "life_steal" in bon:
        glyph = "heal"
    elif "max_hp" in bon:
        glyph = "hp"
    elif "gold_mul" in bon:
        glyph = "gold"
    elif "exp_mul" in bon:
        glyph = "exp"
    elif "ult_charge" in bon:
        glyph = "ult"
    else:
        glyph = "magnet"

    c3 = col[:3]
    key = ("skill_node_v1", glyph, branch, r, c3, unlocked, can_buy, hovered)

    def _render(hi: pygame.Surface, hx: int, hy: int, s: int) -> None:
        R = r * s
        if unlocked or hovered:
            glow_c = (255, 255, 255) if hovered else c3
            pygame.draw.circle(hi, (*glow_c, 42), (hx, hy), int(R * 1.46))
            pygame.draw.circle(hi, (*glow_c, 78), (hx, hy), int(R * 1.24))
        elif can_buy:
            pygame.draw.circle(hi, (*c3, 45), (hx, hy), int(R * 1.32))

        bg_fill = (max(14, c3[0] // 4), max(16, c3[1] // 4), max(24, c3[2] // 4 + 10)) if unlocked else (14, 18, 32)
        rim_col = (255, 255, 255) if hovered else (c3 if (unlocked or can_buy) else (64, 76, 102))
        icon_col = (255, 252, 240) if unlocked else (c3 if can_buy else (102, 116, 146))
        lw = max(2, int(s * (2.0 if (unlocked or hovered) else 1.4)))

        if branch == "merge":
            pts = [(hx + int(math.cos(math.radians(45 * i - 22.5)) * R), hy + int(math.sin(math.radians(45 * i - 22.5)) * R)) for i in range(8)]
            pygame.draw.polygon(hi, bg_fill, pts)
            pygame.draw.polygon(hi, rim_col, pts, lw)
            pts_in = [(hx + int(math.cos(math.radians(45 * i - 22.5)) * R * 0.80), hy + int(math.sin(math.radians(45 * i - 22.5)) * R * 0.80)) for i in range(8)]
            pygame.draw.polygon(hi, (*c3, 140), pts_in, max(1, s))
        else:
            pygame.draw.circle(hi, bg_fill, (hx, hy), R)
            pygame.draw.circle(hi, rim_col, (hx, hy), R, lw)
            if branch == "core":
                pygame.draw.circle(hi, (*c3, 180), (hx, hy), int(R * 0.78), max(1, s))
            elif can_buy and not unlocked:
                pygame.draw.circle(hi, (*c3, 190), (hx, hy), int(R * 1.22), max(1, s))

        g = int(R * 0.52)
        glw = max(2, int(s * 1.6))

        if glyph == "origin":
            tri = [(hx, hy - g), (hx + int(g * 0.88), hy + int(g * 0.56)), (hx - int(g * 0.88), hy + int(g * 0.56))]
            pygame.draw.polygon(hi, icon_col, tri, glw)
            pygame.draw.circle(hi, c3, (hx, hy + int(g * 0.08)), max(3, int(g * 0.34)), glw)
        elif glyph == "keystone":
            pts = []
            for i in range(16):
                rr = g * (1.05 if i % 2 == 0 else 0.48)
                a = -math.pi * 0.5 + i * math.tau / 16
                pts.append((hx + int(math.cos(a) * rr), hy + int(math.sin(a) * rr)))
            pygame.draw.polygon(hi, icon_col, pts)
        elif glyph == "luck":
            pts = []
            for i in range(8):
                rr = g * (1.12 if i % 2 == 0 else 0.36)
                a = -math.pi * 0.5 + i * math.tau / 8
                pts.append((hx + int(math.cos(a) * rr), hy + int(math.sin(a) * rr)))
            pygame.draw.polygon(hi, icon_col, pts)
        elif glyph == "dmg":
            pygame.draw.polygon(hi, icon_col, [(hx, hy - g), (hx + int(g * 0.45), hy + int(g * 0.35)), (hx, hy + int(g * 0.12)), (hx - int(g * 0.45), hy + int(g * 0.35))])
            pygame.draw.line(hi, icon_col, (hx, hy + int(g * 0.15)), (hx, hy + g), glw)
        elif glyph == "crit":
            pygame.draw.circle(hi, icon_col, (hx, hy), int(g * 0.68), glw)
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                pygame.draw.line(hi, icon_col, (hx + int(dx * g * 0.45), hy + int(dy * g * 0.45)), (hx + int(dx * g * 1.05), hy + int(dy * g * 1.05)), glw)
        elif glyph == "rof":
            for off in (-int(g * 0.42), 0, int(g * 0.42)):
                pygame.draw.lines(hi, icon_col, False, [(hx - int(g * 0.55), hy + off + int(g * 0.2)), (hx, hy + off - int(g * 0.25)), (hx + int(g * 0.55), hy + off + int(g * 0.2))], glw)
        elif glyph == "pierce":
            pygame.draw.line(hi, icon_col, (hx - g, hy + g // 2), (hx + g, hy - g // 2), glw)
            pygame.draw.polygon(hi, icon_col, [(hx + g, hy - g // 2), (hx + int(g * 0.35), hy - int(g * 0.55)), (hx + int(g * 0.55), hy)])
            pygame.draw.line(hi, c3, (hx - int(g * 0.15), hy - g), (hx + int(g * 0.15), hy + g), max(1, s))
        elif glyph == "multishot":
            for ang in (-0.48, 0.0, 0.48):
                ex = hx + int(math.sin(ang) * g * 1.05)
                ey = hy - int(math.cos(ang) * g * 1.05)
                pygame.draw.line(hi, icon_col, (hx, hy + int(g * 0.7)), (ex, ey), glw)
                pygame.draw.circle(hi, icon_col, (ex, ey), max(2, int(s * 1.6)))
        elif glyph == "boss":
            cpts = [(hx - g, hy + int(g * 0.5)), (hx - g, hy - int(g * 0.35)), (hx - g // 3, hy + int(g * 0.1)),
                    (hx, hy - g), (hx + g // 3, hy + int(g * 0.1)), (hx + g, hy - int(g * 0.35)), (hx + g, hy + int(g * 0.5))]
            pygame.draw.polygon(hi, icon_col, cpts)
        elif glyph == "speed":
            pygame.draw.lines(hi, icon_col, False, [(hx - g, hy + int(g * 0.4)), (hx, hy - int(g * 0.75)), (hx + g, hy + int(g * 0.4))], glw)
            pygame.draw.lines(hi, icon_col, False, [(hx - int(g * 0.65), hy + int(g * 0.85)), (hx, hy + int(g * 0.1)), (hx + int(g * 0.65), hy + int(g * 0.85))], glw)
        elif glyph == "dash":
            for ox in (-int(g * 0.35), int(g * 0.25)):
                pygame.draw.lines(hi, icon_col, False, [(hx + ox - int(g * 0.35), hy - int(g * 0.65)), (hx + ox + int(g * 0.35), hy), (hx + ox - int(g * 0.35), hy + int(g * 0.65))], glw)
        elif glyph == "hp":
            pygame.draw.polygon(hi, icon_col, [(hx, hy + g), (hx - g, hy - int(g * 0.15)), (hx - int(g * 0.45), hy - int(g * 0.75)), (hx, hy - int(g * 0.3)), (hx + int(g * 0.45), hy - int(g * 0.75)), (hx + g, hy - int(g * 0.15))])
        elif glyph == "armor":
            apts = [(hx, hy - g), (hx + int(g * 0.85), hy - int(g * 0.4)), (hx + int(g * 0.68), hy + int(g * 0.45)), (hx, hy + g), (hx - int(g * 0.68), hy + int(g * 0.45)), (hx - int(g * 0.85), hy - int(g * 0.4))]
            pygame.draw.polygon(hi, icon_col, apts, glw)
        elif glyph == "shield":
            pygame.draw.circle(hi, icon_col, (hx, hy), int(g * 0.88), glw)
            pygame.draw.circle(hi, icon_col, (hx, hy), max(2, int(g * 0.36)))
        elif glyph == "heal":
            pygame.draw.line(hi, icon_col, (hx - int(g * 0.75), hy), (hx + int(g * 0.75), hy), max(2, int(s * 2.4)))
            pygame.draw.line(hi, icon_col, (hx, hy - int(g * 0.75)), (hx, hy + int(g * 0.75)), max(2, int(s * 2.4)))
        elif glyph == "gold":
            hpts = [(hx + int(math.cos(i * math.tau / 6) * g), hy + int(math.sin(i * math.tau / 6) * g)) for i in range(6)]
            pygame.draw.polygon(hi, icon_col, hpts, glw)
            pygame.draw.circle(hi, icon_col, (hx, hy), max(2, int(g * 0.32)))
        elif glyph == "exp":
            pygame.draw.polygon(hi, icon_col, [(hx, hy - g), (hx + int(g * 0.75), hy + int(g * 0.25)), (hx, hy - int(g * 0.1)), (hx - int(g * 0.75), hy + int(g * 0.25))])
            pygame.draw.line(hi, icon_col, (hx - int(g * 0.55), hy + int(g * 0.75)), (hx + int(g * 0.55), hy + int(g * 0.75)), glw)
        elif glyph == "ult":
            pygame.draw.lines(hi, icon_col, False, [(hx + int(g * 0.3), hy - g), (hx - int(g * 0.4), hy), (hx + int(g * 0.35), hy), (hx - int(g * 0.3), hy + g)], glw)
        else:
            pygame.draw.arc(hi, icon_col, (hx - g, hy - g, g * 2, g * 2), 0.15, math.pi - 0.15, glw)
            pygame.draw.line(hi, icon_col, (hx - int(g * 0.9), hy), (hx - int(g * 0.9), hy + int(g * 0.55)), glw)
            pygame.draw.line(hi, icon_col, (hx + int(g * 0.9), hy), (hx + int(g * 0.9), hy + int(g * 0.55)), glw)

    _ssaa_blit(surf, key, int(r * 1.65), int(r * 1.65), _render, cx, cy, factor=4)
