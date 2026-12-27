"""THE ANCHORAGE — Soul Knight-Style Multi-Room Orbital Hub Base (+Y UP).

Five interconnected architectural chambers inside the orbital station:
- CENTRAL ATRIUM: Grand Swirling Black Hole Warp Gate (North) & Archivist Codex (South)
- HANGAR BAY (North-West): Physically displays all 6 ships parked on landing pads!
- ENGINEERING FOUNDRY (South-West): Animated articulated robotic arms welding around center bay!
- CONSTELLATION OBSERVATORY (North-East): Rotating holographic star-chart dome!
- RELIC VAULT (South-East): Floating crystalline display pedestals showing equipped relics!
"""
from __future__ import annotations

import math
import random

from src import config
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.engine.renderer import Renderer2D
from src.engine.vfx_art import draw_black_hole_portal, draw_bullet, draw_chamber_walls, draw_exo_rig_frame, draw_player_ship
from src.game.data import SHIP_ORDER, compute_exo_rig_stats, compute_meta_bonuses, is_exo_rig_unlocked
from src.game.entities import Bullet, FloatingText, Player

# Expanded Grand Anchorage Stations: 4 Mode Portals + Exo-Rig Dry Dock + Firing Range + 4 Wings!
HUB_STATIONS: list[dict] = [
    {"id": "sovereign_hunt", "label": "SOVEREIGN HUNT", "room": "BOSS HUNT PORTAL",   "x": -440.0, "y": 540.0,  "r": 80.0, "hdr": (2.75, 1.85, 0.35), "ui": config.UI_GOLD,    "is_portal": True,  "portal_theme": "treasure"},
    {"id": "warp_gate",      "label": "CAMPAIGN GATE",  "room": "CAMPAIGN CONCOURSE", "x": -150.0, "y": 590.0,  "r": 82.0, "hdr": (1.55, 0.65, 2.65), "ui": config.UI_VIOLET,  "is_portal": True,  "portal_theme": "anomaly"},
    {"id": "endless_abyss",  "label": "ENDLESS ABYSS",  "room": "INFINITE LOOP GATE", "x": 150.0,  "y": 590.0,  "r": 82.0, "hdr": (2.75, 0.28, 0.62), "ui": config.UI_CRIMSON, "is_portal": True,  "portal_theme": "boss"},
    {"id": "pvp_arena",      "label": "PVP ARENA",      "room": "LAN / HOTSPOT DUEL", "x": 440.0,  "y": 540.0,  "r": 80.0, "hdr": (0.38, 2.45, 2.95), "ui": config.UI_CYAN,    "is_portal": True,  "portal_theme": "anomaly"},
    {"id": "exo_rig",        "label": "EXO-RIG BAY",    "room": "HOLLOW DRY DOCK",    "x": 0.0,    "y": 230.0,  "r": 70.0, "hdr": (0.42, 2.65, 2.95), "ui": config.UI_CYAN,    "is_portal": False},
    {"id": "hangar",         "label": "HANGAR BAY",     "room": "HANGAR WING",        "x": -960.0, "y": 260.0,  "r": 72.0, "hdr": (2.30, 1.72, 0.42), "ui": config.UI_GOLD,    "is_portal": False},
    {"id": "engineering",    "label": "FOUNDRY",        "room": "ROBOTICS BAY",       "x": -960.0, "y": -280.0, "r": 74.0, "hdr": (0.45, 2.15, 2.55), "ui": config.UI_CYAN,    "is_portal": False},
    {"id": "skills",         "label": "CONSTELLATION",  "room": "OBSERVATORY",        "x": 960.0,  "y": 260.0,  "r": 74.0, "hdr": (1.80, 0.80, 2.65), "ui": config.UI_VIOLET,  "is_portal": False},
    {"id": "armory",         "label": "RELIC VAULT",    "room": "ARMORY WING",        "x": 960.0,  "y": -280.0, "r": 72.0, "hdr": (0.35, 2.35, 1.48), "ui": config.UI_MINT,    "is_portal": False},
    {"id": "profile",        "label": "PILOT PROFILE",  "room": "COMMAND DOSSIER",    "x": -430.0, "y": -540.0, "r": 66.0, "hdr": (0.38, 2.25, 2.65), "ui": config.UI_CYAN,    "is_portal": False},
    {"id": "codex",          "label": "ARCHIVIST AI",   "room": "CODEX TERMINAL",     "x": 430.0,  "y": -540.0, "r": 66.0, "hdr": (2.50, 1.38, 0.42), "ui": config.UI_ORANGE,  "is_portal": False},
]

# Architectural room frames (4 specialist wings + South Firing Range testing room!)
HUB_ROOMS: list[dict] = [
    {"cx": -960.0, "cy": 260.0,  "hw": 380.0, "hh": 220.0, "col": (2.15, 1.58, 0.42), "door_side": "E"},
    {"cx": -960.0, "cy": -280.0, "hw": 380.0, "hh": 220.0, "col": (0.45, 2.05, 2.45), "door_side": "E"},
    {"cx": 960.0,  "cy": 260.0,  "hw": 380.0, "hh": 220.0, "col": (1.75, 0.78, 2.55), "door_side": "W"},
    {"cx": 960.0,  "cy": -280.0, "hw": 380.0, "hh": 220.0, "col": (0.35, 2.25, 1.45), "door_side": "W"},
    {"cx": 0.0,    "cy": -560.0, "hw": 260.0, "hh": 185.0, "col": (2.75, 0.88, 0.35), "door_side": "N"},
]


class AnchorageHub:
    def __init__(self, save_data: dict) -> None:
        self.save_data = save_data
        self.time_sec = 0.0
        self.player = Player(x=0.0, y=0.0, angle=math.pi * 0.5)
        self.nearby_station: dict | None = None
        self.spark_timer = 0.0
        # South Firing Range Testing Dummy & Live DPS Telemetry
        self.dummy_x: float = 0.0
        self.dummy_y: float = -620.0
        self.dummy_radius: float = 30.0
        self.dummy_flash: float = 0.0
        self.dummy_recoil_x: float = 0.0
        self.dummy_recoil_y: float = 0.0
        self.dummy_total_dmg: float = 0.0
        self.dummy_last_hit: float = 0.0
        self.dummy_dps: float = 0.0
        self.dummy_hits: list[tuple[float, float]] = []
        self.dummy_idle_t: float = 0.0
        self.fire_cd: float = 0.0
        self.bullets: list[Bullet] = []
        self.texts: list[FloatingText] = []
        # Soul Knight-Style Lively Roaming Station NPCs, Lab Drones & Wingmates
        self.npcs: list[dict] = [
            {
                "id": "mech_07", "name": "WRENCH-07", "role": "welder",
                "x": -760.0, "y": -180.0, "ang": 0.0, "speed": 84.0,
                "hdr": (2.65, 1.85, 0.42), "ui": config.UI_GOLD,
                "waypoints": [(-760.0, -180.0), (-910.0, -210.0), (-910.0, -350.0), (-720.0, 140.0)],
                "wp_idx": 0, "pause": 1.4, "work_t": 0.0,
                "barks": ["HULL SEAMS TIGHT!", "FOUND A LOOSE THRUSTER", "CALIBRATING TURNTABLES"],
                "bark": "HULL SEAMS TIGHT!", "bark_idx": 0,
            },
            {
                "id": "lab_09", "name": "ASTRAL-9", "role": "scientist",
                "x": 760.0, "y": 190.0, "ang": 0.0, "speed": 76.0,
                "hdr": (1.75, 0.78, 2.75), "ui": config.UI_VIOLET,
                "waypoints": [(760.0, 190.0), (880.0, 340.0), (1080.0, 260.0), (840.0, -180.0)],
                "wp_idx": 0, "pause": 1.8, "work_t": 0.0,
                "barks": ["ABYSS FLUX SPIKING", "SCANNING CRYO-SPECIMEN", "STAR-CHART SYNCED"],
                "bark": "ABYSS FLUX SPIKING", "bark_idx": 0,
            },
            {
                "id": "cargo_03", "name": "CARGO-3", "role": "courier",
                "x": -260.0, "y": 90.0, "ang": 0.0, "speed": 105.0,
                "hdr": (0.38, 2.35, 1.55), "ui": config.UI_MINT,
                "waypoints": [(-260.0, 90.0), (-620.0, 220.0), (260.0, 90.0), (620.0, -220.0)],
                "wp_idx": 0, "pause": 1.0, "work_t": 0.0,
                "barks": ["AETHERIUM DELIVERY!", "CLEAR THE CONCOURSE", "RELIC VAULT RESTOCKED"],
                "bark": "AETHERIUM DELIVERY!", "bark_idx": 0,
            },
            {
                "id": "range_01", "name": "RANGE-01", "role": "range_master",
                "x": -175.0, "y": -520.0, "ang": 0.0, "speed": 72.0,
                "hdr": (2.85, 0.92, 0.35), "ui": config.UI_ORANGE,
                "waypoints": [(-175.0, -520.0), (175.0, -520.0), (165.0, -645.0), (-165.0, -645.0)],
                "wp_idx": 0, "pause": 1.6, "work_t": 0.0,
                "barks": ["TEST YOUR DPS [LMB]", "DUMMY ARMOR RESET", "NICE CRIT CLUSTER!"],
                "bark": "TEST YOUR DPS [LMB]", "bark_idx": 0,
            },
            {
                "id": "wing_02", "name": "ACE-WING", "role": "pilot",
                "x": -220.0, "y": -120.0, "ang": 0.5, "speed": 68.0,
                "hdr": (0.42, 2.45, 2.95), "ui": config.UI_CYAN,
                "waypoints": [(-220.0, -120.0), (-190.0, 260.0), (220.0, 260.0), (220.0, -120.0)],
                "wp_idx": 0, "pause": 2.2, "work_t": 0.0,
                "barks": ["READY FOR PVP DUEL?", "ENDLESS LOOP 3 WAS WILD", "SEE YOU IN THE ABYSS"],
                "bark": "READY FOR PVP DUEL?", "bark_idx": 0,
            },
        ]
        self.sync_player_from_save()

    def sync_player_from_save(self) -> None:
        bon = compute_meta_bonuses(self.save_data)
        self.player.ship_id = bon["ship_id"]
        self.player.paint_id = bon.get("paint", "default")
        self.player.skin_id = bon.get("skin", "standard")
        self.player.parts = dict(bon["parts"])
        self.player.speed = max(360.0, bon["speed"] * 1.25)
        self.player.max_hp = bon["max_hp"]
        self.player.hp = bon["max_hp"]
        self.player.damage = bon["damage"]
        self.player.fire_rate = bon["fire_rate"]
        self.player.crit_chance = bon["crit"]
        self.player.multishot = bon.get("multishot", 0)

    def reset_position(self) -> None:
        self.player.x = 0.0
        self.player.y = 0.0
        self.player.vx = 0.0
        self.player.vy = 0.0
        self.player.angle = math.pi * 0.5
        self.player.trail.clear()

    def in_firing_range(self) -> bool:
        return abs(self.player.x) <= 265.0 and self.player.y <= -365.0

    def update(
        self,
        dt: float,
        move_x: float,
        move_y: float,
        mouse_world: tuple[float, float],
        r: Renderer2D,
        firing: bool = False,
    ) -> None:
        self.time_sec += dt
        p = self.player

        # Pure responsive +Y UP twin-stick movement (mouse NEVER moves ship)
        mag = math.hypot(move_x, move_y)
        if mag > 0.01:
            nx, ny = move_x / mag, move_y / mag
            target_vx = nx * p.speed
            target_vy = ny * p.speed
            p.vx += (target_vx - p.vx) * min(1.0, dt * 14.0)
            p.vy += (target_vy - p.vy) * min(1.0, dt * 14.0)
        else:
            damp = math.exp(-10.0 * dt)
            p.vx *= damp
            p.vy *= damp

        p.x += p.vx * dt
        p.y += p.vy * dt

        # Clamp strictly inside outer Anchorage station walls
        pad = p.radius + 16.0
        p.x = max(-config.HUB_HALF_W + pad, min(config.HUB_HALF_W - pad, p.x))
        p.y = max(-config.HUB_HALF_H + pad, min(config.HUB_HALF_H - pad, p.y))

        p.angle = math.atan2(mouse_world[1] - p.y, mouse_world[0] - p.x)

        p.trail.append((p.x, p.y))
        if len(p.trail) > 14:
            p.trail.pop(0)
        if mag > 0.15:
            bx = p.x - math.cos(p.angle) * 18.0
            by = p.y - math.sin(p.angle) * 18.0
            r.particles.spawn(
                bx, by,
                -math.cos(p.angle) * 110.0 + (p.vx * -0.2),
                -math.sin(p.angle) * 110.0 + (p.vy * -0.2),
                7.0, 2.8, config.COL_VEX_CORE, 0.22, shape=3.0, drag=4.0,
            )

        # Robotic arm welding sparks in the Engineering Foundry (-720, -260)
        self.spark_timer -= dt
        if self.spark_timer <= 0.0:
            self.spark_timer = 0.14
            for k in range(2):
                ang = self.time_sec * 1.4 + k * math.pi
                sx = -960.0 + math.cos(ang) * 44.0
                sy = -260.0 + math.sin(ang) * 44.0
                r.particles.spawn(
                    sx, sy,
                    random.uniform(-90, 90), random.uniform(-90, 90),
                    5.0, 1.8, config.COL_VEX_GOLD, 0.35, shape=3.0, drag=3.5,
                )

        # Firing Range Live Weapon Testing & Dummy DPS Simulation
        if self.fire_cd > 0.0:
            self.fire_cd -= dt
        if self.dummy_flash > 0.0:
            self.dummy_flash = max(0.0, self.dummy_flash - dt)
        self.dummy_recoil_x *= math.exp(-14.0 * dt)
        self.dummy_recoil_y *= math.exp(-14.0 * dt)
        if firing and self.in_firing_range() and self.fire_cd <= 0.0:
            self.fire_cd = 1.0 / max(1.0, p.fire_rate)
            shots = 1 + max(0, int(p.multishot))
            spread = 0.08 if shots > 1 else 0.0
            for i in range(shots):
                ang = p.angle + (i - (shots - 1) * 0.5) * spread
                crit = (random.random() < p.crit_chance)
                dmg = p.damage * (1.75 if crit else 1.0)
                self.bullets.append(Bullet(
                    x=p.x + math.cos(ang) * 24.0, y=p.y + math.sin(ang) * 24.0,
                    vx=math.cos(ang) * 920.0, vy=math.sin(ang) * 920.0,
                    damage=dmg, radius=6.0, life=0.85, friendly=True, col=config.COL_VEX_CORE,
                    crit=crit, kind="bolt",
                ))
        for bl in self.bullets:
            bl.life -= dt
            bl.x += bl.vx * dt
            bl.y += bl.vy * dt
            if bl.life <= 0.0 or abs(bl.x) > 265.0 or bl.y < -745.0 or bl.y > -375.0:
                bl.alive = False
                continue
            if math.hypot(bl.x - self.dummy_x, bl.y - self.dummy_y) < self.dummy_radius + bl.radius:
                bl.alive = False
                self.dummy_flash = 0.14
                ang = math.atan2(bl.vy, bl.vx)
                self.dummy_recoil_x += math.cos(ang) * 5.0
                self.dummy_recoil_y += math.sin(ang) * 5.0
                self.dummy_last_hit = bl.damage
                self.dummy_total_dmg += bl.damage
                self.dummy_idle_t = 0.0
                self.dummy_hits.append((self.time_sec, bl.damage))
                r.particles.burst(bl.x, bl.y, (2.95, 1.85, 0.45) if bl.crit else config.COL_VEX_CORE, count=7, speed_min=50, speed_max=190, size=6.0, life=0.24, shape=3.0)
                self.texts.append(FloatingText(self.dummy_x + random.uniform(-16, 16), self.dummy_y + 34, f"{int(bl.damage)}{'!' if bl.crit else ''}", config.UI_GOLD if bl.crit else config.UI_TEXT, 0.55, 0.55))
        self.bullets = [b for b in self.bullets if b.alive]
        self.dummy_hits = [(ts, dv) for (ts, dv) in self.dummy_hits if self.time_sec - ts <= 3.0]
        if self.dummy_hits:
            span = max(0.35, self.time_sec - self.dummy_hits[0][0])
            self.dummy_dps = sum(dv for _, dv in self.dummy_hits) / min(3.0, span)
        else:
            self.dummy_idle_t += dt
            self.dummy_dps = 0.0
            if self.dummy_idle_t >= 4.0:
                self.dummy_total_dmg = 0.0
        for ft in self.texts:
            ft.y += 42.0 * dt
            ft.life -= dt
        self.texts = [ft for ft in self.texts if ft.life > 0.0]

        # Update Soul Knight-style roaming station NPCs & lab drones
        for npc in self.npcs:
            wps = npc["waypoints"]
            tx, ty = wps[npc["wp_idx"]]
            dx, dy = tx - npc["x"], ty - npc["y"]
            dist = math.hypot(dx, dy)
            if npc["pause"] > 0.0:
                npc["pause"] -= dt
                npc["work_t"] += dt
                # Emit occasional welding/scanning sparks while paused at a workstation
                if npc["role"] in ("welder", "scientist", "range_master") and random.random() < dt * 7.0:
                    fx = npc["x"] + math.cos(npc["ang"]) * 24.0
                    fy = npc["y"] + math.sin(npc["ang"]) * 24.0
                    r.particles.spawn(
                        fx, fy, random.uniform(-65, 65), random.uniform(-65, 65),
                        4.2, 1.5, npc["hdr"], 0.28, shape=3.0, drag=4.0,
                    )
                if npc["pause"] <= 0.0:
                    npc["wp_idx"] = (npc["wp_idx"] + 1) % len(wps)
                    npc["bark_idx"] = (npc["bark_idx"] + 1) % len(npc["barks"])
                    npc["bark"] = npc["barks"][npc["bark_idx"]]
            elif dist < 12.0:
                npc["pause"] = random.uniform(1.6, 3.2)
                npc["work_t"] = 0.0
            else:
                spd = npc["speed"]
                npc["x"] += (dx / dist) * spd * dt
                npc["y"] += (dy / dist) * spd * dt
                npc["ang"] = math.atan2(dy, dx)

        # Detect nearest station terminal
        self.nearby_station = None
        best_d = 9999.0
        for st in HUB_STATIONS:
            d = math.hypot(p.x - st["x"], p.y - st["y"])
            if d < st["r"] + 42.0 and d < best_d:
                best_d = d
                self.nearby_station = st

    def get_gravity_wells(self) -> list[tuple[float, float, float, float]]:
        return [
            (0.0, 440.0, 1.45, 310.0),
            (720.0, 250.0, 0.45, 220.0),
            (-720.0, -260.0, 0.35, 200.0),
        ]

    # -----------------------------------------------------------------------
    # ROOM ARCHITECTURE & ANIMATED PROPS
    # -----------------------------------------------------------------------
    def _draw_room_frame(self, r: Renderer2D, rm: dict) -> None:
        cx, cy, hw, hh = rm["cx"], rm["cy"], rm["hw"], rm["hh"]
        col = rm["col"]
        gap = 88.0
        x0, x1 = cx - hw, cx + hw
        y0, y1 = cy - hh, cy + hh

        # Subtle deck floor fill
        r.solid.add_rect_fill(cx, cy, hw * 2.0, hh * 2.0, (0.04, 0.06, 0.11), 0.55)
        if rm["door_side"] == "N":
            # South Firing Range chamber with wide North doorway facing Central Atrium
            r.glow.add_line(x0, y0, x1, y0, 3.2, col, 0.55)
            r.glow.add_line(x0, y0, x0, y1, 3.2, col, 0.55)
            r.glow.add_line(x1, y0, x1, y1, 3.2, col, 0.55)
            r.glow.add_line(x0, y1, cx - gap, y1, 3.2, col, 0.55)
            r.glow.add_line(cx + gap, y1, x1, y1, 3.2, col, 0.55)
            r.glow.add_line(cx - gap, y1, cx - gap * 0.5, 0.0, 1.5, col, 0.22)
            r.glow.add_line(cx + gap, y1, cx + gap * 0.5, 0.0, 1.5, col, 0.22)
        elif rm["door_side"] == "E":
            r.glow.add_line(x0, y1, x1, y1, 3.2, col, 0.55)
            r.glow.add_line(x0, y0, x1, y0, 3.2, col, 0.55)
            r.glow.add_line(x0, y0, x0, y1, 3.2, col, 0.55)
            r.glow.add_line(x1, y0, x1, cy - gap, 3.2, col, 0.55)
            r.glow.add_line(x1, cy + gap, x1, y1, 3.2, col, 0.55)
            r.glow.add_line(x1, cy - gap, 0.0, cy - gap * 0.45, 1.5, col, 0.22)
            r.glow.add_line(x1, cy + gap, 0.0, cy + gap * 0.45, 1.5, col, 0.22)
        else:
            r.glow.add_line(x0, y1, x1, y1, 3.2, col, 0.55)
            r.glow.add_line(x0, y0, x1, y0, 3.2, col, 0.55)
            r.glow.add_line(x1, y0, x1, y1, 3.2, col, 0.55)
            r.glow.add_line(x0, y0, x0, cy - gap, 3.2, col, 0.55)
            r.glow.add_line(x0, cy + gap, x0, y1, 3.2, col, 0.55)
            r.glow.add_line(x0, cy - gap, 0.0, cy - gap * 0.45, 1.5, col, 0.22)
            r.glow.add_line(x0, cy + gap, 0.0, cy + gap * 0.45, 1.5, col, 0.22)

    def _render_hangar_room(self, r: Renderer2D, t: float) -> None:
        """Display the player's 6 pinned Squadron Showcase ships on glowing hexagonal bays!"""
        cx, cy = -960.0, 260.0
        owned = self.save_data.get("owned_ships", {})
        disp = [s for s in self.save_data.get("display_ships", []) if s in owned][:6]
        if not disp:
            disp = list(owned.keys())[:6]
        slots = [
            (-235.0, 115.0), (0.0, 138.0), (235.0, 115.0),
            (-235.0, -115.0), (0.0, -138.0), (235.0, -115.0),
        ]
        for idx, (ox, oy) in enumerate(slots):
            px, py = cx + ox, cy + oy
            sid = disp[idx] if idx < len(disp) else None
            is_own = sid is not None and sid in owned
            col = (2.15, 1.65, 0.45) if is_own else (0.35, 0.45, 0.65)
            r.solid.add_circle_fill(px, py, 44.0, (0.05, 0.07, 0.12), 0.85, 6)
            r.glow.add_ring(px, py, 44.0, 2.2 if is_own else 1.2, col, 0.72 if is_own else 0.28, 6)
            if is_own:
                sdata = owned[sid]
                parts = sdata.get("parts", {})
                ang = math.atan2(cy - py, cx - px)
                draw_player_ship(
                    r, px, py, ang, sid, parts, t,
                    trail_pts=None, shield_alpha=0.0, invuln=False,
                    paint_id=sdata.get("paint", "default"), skin_id=sdata.get("skin", "standard"),
                )
            else:
                # Empty showcase bay holographic standby ring
                r.glow.add_ring(px, py, 20.0, 1.4, (0.45, 0.55, 0.78), 0.35, 3, t * 0.5, t * 0.5 + math.tau)

    def _render_foundry_room(self, r: Renderer2D, t: float) -> None:
        """Animated 4-arm articulated robotic gantry welding around the central upgrade turntable!"""
        cx, cy = -960.0, -280.0
        col = (0.45, 2.15, 2.55)
        # Rotating central assembly turntable
        r.glow.add_ring(cx, cy, 86.0, 2.0, col, 0.42, 24, t * 0.6, t * 0.6 + 5.2)
        r.glow.add_ring(cx, cy, 52.0, 1.8, config.COL_VEX_GOLD, 0.52, 16, -t * 0.9, -t * 0.9 + 4.4)

        # 4 Articulated 2-joint Robotic Arms mounted at the 4 corners of the bay
        bases = [(-220.0, 130.0), (220.0, 130.0), (-220.0, -130.0), (220.0, -130.0)]
        for i, (bx, by) in enumerate(bases):
            ax, ay = cx + bx, cy + by
            # Target point oscillates along the turntable rim as if welding!
            ang_t = t * (1.2 + (i % 2) * 0.35) + i * 1.57
            tx = cx + math.cos(ang_t) * 56.0
            ty = cy + math.sin(ang_t) * 56.0

            # Elbow midpoint with mechanical bend
            mx = (ax + tx) * 0.5 + math.sin(t * 1.8 + i) * 26.0
            my = (ay + ty) * 0.5 + math.cos(t * 1.6 + i) * 26.0

            # Base pedestal
            r.solid.add_circle_fill(ax, ay, 18.0, (0.09, 0.12, 0.18), 0.95, 8)
            r.glow.add_ring(ax, ay, 18.0, 2.4, col, 0.80, 8)
            # Upper arm & forearm struts
            r.glow.add_line(ax, ay, mx, my, 5.5, (0.35, 1.35, 1.85), 0.85)
            r.glow.add_line(mx, my, tx, ty, 3.6, (0.65, 2.05, 2.45), 0.92)
            # Servo elbow joint & plasma welder tip
            r.glow.add_circle_fill(mx, my, 7.5, config.COL_VEX_GOLD, 0.95, 10)
            r.glow.add_circle_fill(tx, ty, 5.0 + 2.0 * abs(math.sin(t * 18.0 + i)), (2.75, 2.15, 0.65), 0.95, 8)

    def _render_observatory_room(self, r: Renderer2D, t: float) -> None:
        """Rotating holographic constellation dome, cryo-specimen lab pods & waveform consoles."""
        cx, cy = 960.0, 260.0
        col = (1.80, 0.80, 2.65)
        r.glow.add_ring(cx, cy, 165.0, 1.8, col, 0.32, 48, t * 0.25, t * 0.25 + 5.6)
        r.glow.add_ring(cx, cy, 120.0, 1.6, config.COL_VEX_CORE, 0.38, 36, -t * 0.45, -t * 0.45 + 4.8)
        for k in range(6):
            a = t * 0.35 + k * (math.tau / 6)
            nx, ny = cx + math.cos(a) * 145.0, cy + math.sin(a) * 145.0
            r.glow.add_line(cx, cy, nx, ny, 1.4, col, 0.28)
            r.glow.add_circle_fill(nx, ny, 6.5, config.COL_VEX_GOLD if k % 2 == 0 else col, 0.88, 10)
        # 4 Sci-Fi Cryo-Specimen Lab Tubes along the Observatory walls
        pod_coords = [(-270.0, 145.0), (270.0, 145.0), (-270.0, -145.0), (270.0, -145.0)]
        for pi, (ox, oy) in enumerate(pod_coords):
            px, py = cx + ox, cy + oy
            pcol = (0.38, 2.35, 2.85) if pi % 2 == 0 else (1.95, 0.72, 2.75)
            r.solid.add_circle_fill(px, py, 24.0, (0.04, 0.11, 0.18), 0.92, 12)
            r.glow.add_ring(px, py, 24.0, 2.2, pcol, 0.78, 12)
            bob = math.sin(t * 2.6 + pi * 1.4) * 4.5
            r.glow.add_circle_fill(px, py + bob, 7.5, pcol, 0.88, 6)
            # Holographic data console desk beside each pod
            r.solid.add_rect_fill(px, py - 34.0, 42.0, 10.0, (0.07, 0.10, 0.17), 0.90)
            r.glow.add_line(px - 16.0, py - 34.0, px + 16.0, py - 34.0 + math.sin(t * 6.0 + pi) * 3.0, 1.8, pcol, 0.85)

    def _render_relic_vault_room(self, r: Renderer2D, t: float) -> None:
        """3 floating crystalline relic pedestals + glowing Aetherium cargo pallets."""
        cx, cy = 960.0, -280.0
        eq = self.save_data.get("equipped_relics", {})
        peds = [("core", -185.0, 85.0, config.COL_VEX_GOLD), ("tactical", 185.0, 85.0, config.COL_VEX_CORE), ("aux", 0.0, -145.0, (0.35, 2.35, 1.48))]
        for slot, ox, oy, pcol in peds:
            px, py = cx + ox, cy + oy
            has_rel = bool(eq.get(slot))
            r.solid.add_circle_fill(px, py, 34.0, (0.06, 0.10, 0.14), 0.90, 6)
            r.glow.add_ring(px, py, 34.0, 2.2, pcol, 0.78 if has_rel else 0.28, 6)
            if has_rel:
                bob = math.sin(t * 3.0 + ox) * 5.0
                r.glow.add_ring(px, py + bob, 14.0, 2.4, pcol, 0.95, 4, t * 1.8, t * 1.8 + math.tau)
                r.glow.add_circle_fill(px, py + bob, 5.5, (2.6, 2.5, 2.3), 0.95, 8)
        # Cargo canister racks in the corners
        for ox, oy in ((-290.0, -145.0), (290.0, -145.0), (290.0, 145.0)):
            px, py = cx + ox, cy + oy
            r.solid.add_rect_fill(px, py, 46.0, 24.0, (0.06, 0.09, 0.14), 0.90)
            r.glow.add_line(px - 20.0, py, px + 20.0, py, 2.2, (0.35, 2.25, 1.45), 0.65)

    def _render_station_props_and_npcs(self, r: Renderer2D, t: float) -> None:
        """Soul Knight-style Central Reactor, animated runway chevrons, Firing Range lanes & roaming NPCs."""
        # 1. Central Atrium Glass-Floor Aether Reactor Core
        pulse = 0.55 + 0.35 * math.sin(t * 2.8)
        r.solid.add_circle_fill(0.0, 0.0, 56.0, (0.04, 0.08, 0.15), 0.92, 16)
        r.glow.add_ring(0.0, 0.0, 56.0, 2.4, (0.42, 2.15, 2.75), 0.68, 16)
        r.glow.add_ring(0.0, 0.0, 32.0, 2.2, config.COL_VEX_GOLD, 0.75 * pulse, 8, -t * 1.1, -t * 1.1 + math.tau)
        r.glow.add_circle_fill(0.0, 0.0, 12.0 + 3.0 * pulse, (0.55, 2.55, 2.95), 0.90, 12)
        # Animated runway chevrons leading North to Mode Portals & South to Firing Range
        for i in range(4):
            cy_n = 155.0 + i * 76.0
            a_n = 0.22 + 0.45 * max(0.0, math.sin(t * 4.2 - i * 0.9))
            r.glow.add_line(-24.0, cy_n - 10.0, 0.0, cy_n + 10.0, 2.0, (0.45, 2.15, 2.65), a_n)
            r.glow.add_line(24.0, cy_n - 10.0, 0.0, cy_n + 10.0, 2.0, (0.45, 2.15, 2.65), a_n)
        for i in range(3):
            cy_s = -165.0 - i * 68.0
            a_s = 0.22 + 0.45 * max(0.0, math.sin(t * 4.2 - i * 0.9))
            r.glow.add_line(-20.0, cy_s + 8.0, 0.0, cy_s - 8.0, 2.0, (2.75, 0.92, 0.35), a_s)
            r.glow.add_line(20.0, cy_s + 8.0, 0.0, cy_s - 8.0, 2.0, (2.75, 0.92, 0.35), a_s)

        # 2. Firing Range distance lane lines & backstop energy barrier
        for ly in (-430.0, -500.0, -570.0):
            r.glow.add_line(-220.0, ly, 220.0, ly, 1.2, (2.45, 0.85, 0.32), 0.20)
        r.glow.add_line(-215.0, -695.0, 215.0, -695.0, 3.2, (2.85, 0.55, 0.35), 0.62)

        # 3. Roaming Station NPCs, Lab Drones & Wingmates
        for npc in self.npcs:
            nx, ny, ang = npc["x"], npc["y"], npc["ang"]
            col = npc["hdr"]
            if npc["role"] == "pilot":
                # Ambient unlocked wingmate ship patrolling the concourse
                draw_player_ship(
                    r, nx, ny, ang, "kestrel_iv",
                    {"hull": 2, "thrusters": 2, "weapons": 2, "core": 2}, t,
                    trail_pts=None, shield_alpha=0.0, invuln=False,
                    paint_id="solar_ace", skin_id="standard", player_slot=1,
                )
            else:
                # Custom Neon Geometric Utility / Lab Drone sprite
                r.solid.add_circle_fill(nx, ny, 14.0, (0.07, 0.10, 0.16), 0.95, 6)
                r.glow.add_ring(nx, ny, 14.0, 2.2, col, 0.90, 6, ang, ang + math.tau)
                # Directional visor / sensor eye
                vx = nx + math.cos(ang) * 9.0
                vy = ny + math.sin(ang) * 9.0
                r.glow.add_circle_fill(vx, vy, 4.2, (2.9, 2.9, 2.9), 0.95, 8)
                # Role-specific active tool beam while paused at workstation
                if npc["pause"] > 0.0:
                    bx = nx + math.cos(ang) * 32.0
                    by = ny + math.sin(ang) * 32.0
                    r.glow.add_line(vx, vy, bx, by, 2.4, col, 0.72 + 0.25 * math.sin(t * 22.0))
                elif npc["role"] == "courier":
                    # Glowing Aetherium crate towed behind Cargo-3
                    cx2 = nx - math.cos(ang) * 22.0
                    cy2 = ny - math.sin(ang) * 22.0
                    r.solid.add_rect_fill(cx2, cy2, 14.0, 14.0, (0.06, 0.16, 0.14), 0.95)
                    r.glow.add_ring(cx2, cy2, 9.0, 1.8, col, 0.85, 4)

    def render(self, r: Renderer2D) -> None:
        t = self.time_sec
        # 1. Outer station armored boundary walls
        draw_chamber_walls(r, config.HUB_HALF_W, config.HUB_HALF_H, (0.55, 1.85, 2.35), t, open_doors={}, cleared=True)

        # 2. Four themed Soul Knight-style side chambers + live animated props
        for rm in HUB_ROOMS:
            self._draw_room_frame(r, rm)
        self._render_hangar_room(r, t)
        self._render_foundry_room(r, t)
        self._render_observatory_room(r, t)
        self._render_relic_vault_room(r, t)
        self._render_station_props_and_npcs(r, t)

        # 2B. South Firing Range Target Dummy + Live Test Bullets
        dx = self.dummy_x + self.dummy_recoil_x
        dy = self.dummy_y + self.dummy_recoil_y
        dcol = (2.95, 2.95, 2.95) if self.dummy_flash > 0.0 else (2.75, 0.92, 0.35)
        r.glow.add_ring(self.dummy_x, self.dummy_y, 72.0, 1.5, (2.45, 0.85, 0.32), 0.25, 24)
        r.solid.add_circle_fill(dx, dy, self.dummy_radius, (0.14, 0.08, 0.08) if self.dummy_flash <= 0.0 else (0.95, 0.95, 0.95), 0.96, 6)
        r.glow.add_ring(dx, dy, self.dummy_radius, 3.0, dcol, 0.95, 6)
        r.glow.add_ring(dx, dy, self.dummy_radius * 0.55, 2.0, (2.95, 2.25, 0.55), 0.88, 12, t * 1.6, t * 1.6 + math.tau)
        r.glow.add_circle_fill(dx, dy, 6.5, (2.95, 0.42, 0.42), 0.95, 8)
        for bl in self.bullets:
            draw_bullet(r, bl.x, bl.y, bl.vx, bl.vy, bl.radius, bl.col, True, bl.kind)

        # 3. Central Atrium medallion & illuminated walkways
        r.glow.add_ring(0.0, 0.0, 108.0, 2.2, (0.45, 1.25, 1.85), 0.34, 40)
        r.glow.add_ring(0.0, 0.0, 72.0, 1.8, config.COL_VEX_GOLD, 0.40, 28, t * 0.5, t * 0.5 + 4.4)
        exo_unlocked = is_exo_rig_unlocked(self.save_data)
        exo_stats = compute_exo_rig_stats(self.save_data)
        for st in HUB_STATIONS:
            active = self.nearby_station is not None and self.nearby_station["id"] == st["id"]
            col = st["hdr"]
            if st["id"] == "exo_rig" and not exo_unlocked:
                col = (2.65, 0.42, 0.55)
            r.glow.add_line(0.0, 0.0, st["x"], st["y"], 2.4 if active else 1.2, col, 0.48 if active else 0.16)

            if st["is_portal"]:
                draw_black_hole_portal(r, st["x"], st["y"], 68.0 if active else 58.0, t, theme=st.get("portal_theme", "anomaly"), emit_particles=True)
            else:
                rad = st["r"] * (1.06 if active else 1.0)
                r.solid.add_circle_fill(st["x"], st["y"], rad, (0.06, 0.08, 0.14), 0.90, 6)
                r.glow.add_ring(st["x"], st["y"], rad, 3.8 if active else 2.4, col, 0.95 if active else 0.58, 6)
                r.glow.add_ring(
                    st["x"], st["y"], rad * 0.72, 2.0, col, 0.72 if active else 0.32, 16,
                    t * 1.4, t * 1.4 + 3.4,
                )
                if st["id"] == "exo_rig" and exo_unlocked:
                    # Holographic Hollow Exo-Rig Dry Dock preview rotating on the bay pad
                    draw_exo_rig_frame(
                        r, st["x"], st["y"], t * 0.75, t,
                        integrity_ratio=1.0,
                        frame_id=exo_stats["frame_id"],
                        wing_id=exo_stats["wing_id"],
                        scale=0.88,
                    )

        # 4. Player Ship with live Hill-Climb visual parts (+ Auto-Repaired Hollow Exo-Rig if equipped!)
        draw_player_ship(
            r, self.player.x, self.player.y, self.player.angle,
            self.player.ship_id, self.player.parts,
            t, trail_pts=self.player.trail, shield_alpha=0.0, invuln=False,
            paint_id=self.player.paint_id, skin_id=self.player.skin_id,
        )
        if exo_stats["active"]:
            draw_exo_rig_frame(
                r, self.player.x, self.player.y, self.player.angle, t,
                integrity_ratio=1.0,
                frame_id=exo_stats["frame_id"],
                wing_id=exo_stats["wing_id"],
                scale=1.0,
            )
