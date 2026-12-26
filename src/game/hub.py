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
from src.engine.renderer import Renderer2D
from src.engine.vfx_art import draw_black_hole_portal, draw_chamber_walls, draw_player_ship
from src.game.data import SHIP_ORDER, compute_meta_bonuses
from src.game.entities import Player

# Expanded Grand Anchorage Stations: 3 Mode Portals + Pilot Profile + 4 Specialist Wings + Codex!
HUB_STATIONS: list[dict] = [
    {"id": "warp_gate",      "label": "CAMPAIGN GATE",  "room": "CAMPAIGN CONCOURSE", "x": 0.0,    "y": 600.0,  "r": 84.0, "hdr": (1.55, 0.65, 2.65), "ui": config.UI_VIOLET,  "is_portal": True,  "portal_theme": "anomaly"},
    {"id": "sovereign_hunt", "label": "SOVEREIGN HUNT", "room": "BOSS HUNT PORTAL",   "x": -310.0, "y": 540.0,  "r": 82.0, "hdr": (2.75, 1.85, 0.35), "ui": config.UI_GOLD,    "is_portal": True,  "portal_theme": "treasure"},
    {"id": "endless_abyss",  "label": "ENDLESS ABYSS",  "room": "INFINITE LOOP GATE", "x": 310.0,  "y": 540.0,  "r": 82.0, "hdr": (2.75, 0.28, 0.62), "ui": config.UI_CRIMSON, "is_portal": True,  "portal_theme": "boss"},
    {"id": "hangar",         "label": "HANGAR BAY",     "room": "HANGAR WING",        "x": -960.0, "y": 260.0,  "r": 72.0, "hdr": (2.30, 1.72, 0.42), "ui": config.UI_GOLD,    "is_portal": False},
    {"id": "engineering",    "label": "FOUNDRY",        "room": "ROBOTICS BAY",       "x": -960.0, "y": -280.0, "r": 74.0, "hdr": (0.45, 2.15, 2.55), "ui": config.UI_CYAN,    "is_portal": False},
    {"id": "skills",         "label": "CONSTELLATION",  "room": "OBSERVATORY",        "x": 960.0,  "y": 260.0,  "r": 74.0, "hdr": (1.80, 0.80, 2.65), "ui": config.UI_VIOLET,  "is_portal": False},
    {"id": "armory",         "label": "RELIC VAULT",    "room": "ARMORY WING",        "x": 960.0,  "y": -280.0, "r": 72.0, "hdr": (0.35, 2.35, 1.48), "ui": config.UI_MINT,    "is_portal": False},
    {"id": "profile",        "label": "PILOT PROFILE",  "room": "COMMAND DOSSIER",    "x": -260.0, "y": -540.0, "r": 68.0, "hdr": (0.38, 2.25, 2.65), "ui": config.UI_CYAN,    "is_portal": False},
    {"id": "codex",          "label": "ARCHIVIST AI",   "room": "CODEX TERMINAL",     "x": 260.0,  "y": -540.0, "r": 68.0, "hdr": (2.50, 1.38, 0.42), "ui": config.UI_ORANGE,  "is_portal": False},
]

# Architectural room frames (spacious multi-wing orbital station)
HUB_ROOMS: list[dict] = [
    {"cx": -960.0, "cy": 260.0,  "hw": 380.0, "hh": 220.0, "col": (2.15, 1.58, 0.42), "door_side": "E"},
    {"cx": -960.0, "cy": -280.0, "hw": 380.0, "hh": 220.0, "col": (0.45, 2.05, 2.45), "door_side": "E"},
    {"cx": 960.0,  "cy": 260.0,  "hw": 380.0, "hh": 220.0, "col": (1.75, 0.78, 2.55), "door_side": "W"},
    {"cx": 960.0,  "cy": -280.0, "hw": 380.0, "hh": 220.0, "col": (0.35, 2.25, 1.45), "door_side": "W"},
]


class AnchorageHub:
    def __init__(self, save_data: dict) -> None:
        self.save_data = save_data
        self.time_sec = 0.0
        self.player = Player(x=0.0, y=0.0, angle=math.pi * 0.5)
        self.nearby_station: dict | None = None
        self.spark_timer = 0.0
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

    def reset_position(self) -> None:
        self.player.x = 0.0
        self.player.y = 0.0
        self.player.vx = 0.0
        self.player.vy = 0.0
        self.player.angle = math.pi * 0.5
        self.player.trail.clear()

    def update(
        self,
        dt: float,
        move_x: float,
        move_y: float,
        mouse_world: tuple[float, float],
        r: Renderer2D,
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
        # Top & Bottom bulkheads
        r.glow.add_line(x0, y1, x1, y1, 3.2, col, 0.55)
        r.glow.add_line(x0, y0, x1, y0, 3.2, col, 0.55)
        # Left & Right bulkheads (with wide open doorway facing central corridor)
        if rm["door_side"] == "E":
            r.glow.add_line(x0, y0, x0, y1, 3.2, col, 0.55)
            r.glow.add_line(x1, y0, x1, cy - gap, 3.2, col, 0.55)
            r.glow.add_line(x1, cy + gap, x1, y1, 3.2, col, 0.55)
            # Corridor floor chevrons leading into room
            r.glow.add_line(x1, cy - gap, 0.0, cy - gap * 0.45, 1.5, col, 0.22)
            r.glow.add_line(x1, cy + gap, 0.0, cy + gap * 0.45, 1.5, col, 0.22)
        else:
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
        """Rotating holographic constellation dome & orbiting star nodes."""
        cx, cy = 960.0, 260.0
        col = (1.80, 0.80, 2.65)
        r.glow.add_ring(cx, cy, 165.0, 1.8, col, 0.32, 48, t * 0.25, t * 0.25 + 5.6)
        r.glow.add_ring(cx, cy, 120.0, 1.6, config.COL_VEX_CORE, 0.38, 36, -t * 0.45, -t * 0.45 + 4.8)
        for k in range(6):
            a = t * 0.35 + k * (math.tau / 6)
            nx, ny = cx + math.cos(a) * 145.0, cy + math.sin(a) * 145.0
            r.glow.add_line(cx, cy, nx, ny, 1.4, col, 0.28)
            r.glow.add_circle_fill(nx, ny, 6.5, config.COL_VEX_GOLD if k % 2 == 0 else col, 0.88, 10)

    def _render_relic_vault_room(self, r: Renderer2D, t: float) -> None:
        """3 floating crystalline relic pedestals around the Armory altar."""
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

        # 3. Central Atrium medallion & illuminated walkways
        r.glow.add_ring(0.0, 0.0, 108.0, 2.2, (0.45, 1.25, 1.85), 0.34, 40)
        r.glow.add_ring(0.0, 0.0, 72.0, 1.8, config.COL_VEX_GOLD, 0.40, 28, t * 0.5, t * 0.5 + 4.4)
        for st in HUB_STATIONS:
            active = self.nearby_station is not None and self.nearby_station["id"] == st["id"]
            col = st["hdr"]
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

        # 4. Player Ship with live Hill-Climb visual parts
        draw_player_ship(
            r, self.player.x, self.player.y, self.player.angle,
            self.player.ship_id, self.player.parts,
            t, trail_pts=self.player.trail, shield_alpha=0.0, invuln=False,
            paint_id=self.player.paint_id, skin_id=self.player.skin_id,
        )
