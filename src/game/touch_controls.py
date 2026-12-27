"""Multi-Touch Virtual Twin-Stick & Neon Action Controls for Android (Landscape).

Supports independent multi-touch fingers (left thumb movement + right thumb aiming/skills),
auto-aim assist when Auto-Fire is active, and pure geometric neon vector icons (zero emoji).
"""
from __future__ import annotations

import math
import pygame

from src import config


class TouchControls:
    """Responsive multi-touch controller for Combat and Anchorage Hub."""

    def __init__(self, width: int, height: int) -> None:
        self.width = max(1, width)
        self.height = max(1, height)
        # Left movement joystick state
        self.move_finger: int | None = None
        self.move_origin: tuple[float, float] = (140.0, height - 140.0)
        self.move_pos: tuple[float, float] = self.move_origin
        self.move_vec: tuple[float, float] = (0.0, 0.0)
        # Right aim/fire stick state
        self.aim_finger: int | None = None
        self.aim_origin: tuple[float, float] = (width - 170.0, height - 155.0)
        self.aim_pos: tuple[float, float] = self.aim_origin
        self.aim_angle: float | None = None
        self.aim_firing: bool = False
        # One-shot button triggers consumed each frame
        self.dash_pressed: bool = False
        self.ult_pressed: bool = False
        self.vent_pressed: bool = False
        self.interact_pressed: bool = False
        self.btn_fingers: dict[int, str] = {}
        self.resize(width, height)

    def resize(self, width: int, height: int) -> None:
        self.width = max(1, width)
        self.height = max(1, height)
        safe_x = config.compute_safe_inset_x(self.width, self.height)
        # Keep controls ergonomic on both phones (720h) and 4:3 tablets (900h)
        s = max(0.85, min(1.12, min(width / 1280.0, height / 720.0)))
        self.joy_r = max(56.0, 74.0 * s)
        self.knob_r = max(22.0, 28.0 * s)
        self.default_move_origin = (
            max(safe_x + self.joy_r + 22.0, width * 0.11 + safe_x * 0.5),
            height - max(105.0, min(145.0, height * 0.19)),
        )
        if self.move_finger is None:
            self.move_origin = self.default_move_origin
            self.move_pos = self.default_move_origin

        # Visible right-side twin-stick Aim & Shoot joystick (mirrored ergonomically)
        self.default_aim_origin = (
            width - max(safe_x + self.joy_r + 126.0 * s, width * 0.19 + safe_x * 0.5),
            height - max(105.0, min(145.0, height * 0.19)),
        )
        if self.aim_finger is None:
            self.aim_origin = self.default_aim_origin
            self.aim_pos = self.default_aim_origin

        # Right-side action buttons in clean outer arc around the aim stick
        bx = width - max(safe_x + 60.0 * s, width * 0.062 + safe_x * 0.5)
        by = height - max(92.0, min(132.0, height * 0.155))
        r_main = max(32.0, 40.0 * s)
        r_sub = max(24.0, 31.0 * s)
        ax, ay = self.default_aim_origin
        self.buttons: dict[str, tuple[float, float, float]] = {
            "dash":     (bx, by, r_main),
            "interact": (bx, by - r_main * 2.30, r_sub),
            "vent":     (ax + self.joy_r * 0.72, ay - self.joy_r * 1.48, r_sub),
            "ult":      (ax - self.joy_r * 0.85, ay - self.joy_r * 1.42, r_sub),
        }

    def reset_frame_triggers(self) -> None:
        self.dash_pressed = False
        self.ult_pressed = False
        self.vent_pressed = False
        self.interact_pressed = False

    def clear_all_touches(self) -> None:
        self.move_finger = None
        self.aim_finger = None
        self.move_vec = (0.0, 0.0)
        self.aim_firing = False
        self.btn_fingers.clear()
        self.move_origin = self.default_move_origin
        self.move_pos = self.default_move_origin
        self.aim_origin = self.default_aim_origin
        self.aim_pos = self.default_aim_origin

    def _hit_button(self, px: float, py: float) -> str | None:
        for name, (bx, by, br) in self.buttons.items():
            if math.hypot(px - bx, py - by) <= br * 1.25:
                return name
        return None

    def handle_finger_down(self, finger_id: int, nx: float, ny: float, active_gameplay: bool) -> bool:
        """Returns True if consumed by virtual controls (so UI doesn't double-click)."""
        if not active_gameplay:
            return False
        px = nx * self.width
        py = ny * self.height

        # Ignore top HUD strip (pause gear / minimap)
        if py < self.height * 0.14:
            return False

        # 1. Check right-side action buttons first
        btn = self._hit_button(px, py)
        if btn is not None:
            self.btn_fingers[finger_id] = btn
            if btn == "dash":
                self.dash_pressed = True
            elif btn == "ult":
                self.ult_pressed = True
            elif btn == "vent":
                self.vent_pressed = True
            elif btn == "interact":
                self.interact_pressed = True
            return True

        # 2. Left half of screen -> floating virtual movement joystick
        if px < self.width * 0.46 and self.move_finger is None:
            self.move_finger = finger_id
            self.move_origin = (
                max(self.joy_r + 16.0, min(self.width * 0.36, px)),
                max(self.height * 0.35, min(self.height - self.joy_r - 16.0, py)),
            )
            self.move_pos = self.move_origin
            self.move_vec = (0.0, 0.0)
            return True

        # 3. Right half of screen -> floating manual aim & fire stick
        if px >= self.width * 0.46 and self.aim_finger is None:
            self.aim_finger = finger_id
            # If tapped directly on the resting aim stick, keep its anchor so dragging aims immediately
            if math.hypot(px - self.default_aim_origin[0], py - self.default_aim_origin[1]) <= self.joy_r * 1.25:
                self.aim_origin = self.default_aim_origin
                dx = px - self.aim_origin[0]
                dy = py - self.aim_origin[1]
                dist = math.hypot(dx, dy)
                if dist > self.joy_r:
                    dx = dx / dist * self.joy_r
                    dy = dy / dist * self.joy_r
                self.aim_pos = (self.aim_origin[0] + dx, self.aim_origin[1] + dy)
                if dist > 8.0:
                    self.aim_angle = math.atan2(-dy, dx)
            else:
                self.aim_origin = (
                    max(self.width * 0.52, min(self.width - self.joy_r - 16.0, px)),
                    max(self.height * 0.30, min(self.height - self.joy_r - 16.0, py)),
                )
                self.aim_pos = self.aim_origin
            self.aim_firing = True
            return True

        return False

    def handle_finger_motion(self, finger_id: int, nx: float, ny: float) -> bool:
        px = nx * self.width
        py = ny * self.height
        if finger_id == self.move_finger:
            dx = px - self.move_origin[0]
            dy = py - self.move_origin[1]
            dist = math.hypot(dx, dy)
            if dist > self.joy_r:
                dx = dx / dist * self.joy_r
                dy = dy / dist * self.joy_r
            self.move_pos = (self.move_origin[0] + dx, self.move_origin[1] + dy)
            # Screen +Y is DOWN, World +Y is UP -> invert dy!
            mag = min(1.0, dist / max(1.0, self.joy_r))
            if mag > 0.10:
                ang = math.atan2(-dy, dx)
                self.move_vec = (math.cos(ang) * mag, math.sin(ang) * mag)
            else:
                self.move_vec = (0.0, 0.0)
            return True

        if finger_id == self.aim_finger:
            dx = px - self.aim_origin[0]
            dy = py - self.aim_origin[1]
            dist = math.hypot(dx, dy)
            if dist > self.joy_r:
                dx_c = dx / dist * self.joy_r
                dy_c = dy / dist * self.joy_r
            else:
                dx_c, dy_c = dx, dy
            self.aim_pos = (self.aim_origin[0] + dx_c, self.aim_origin[1] + dy_c)
            if dist > 8.0:
                self.aim_angle = math.atan2(-dy, dx)
            self.aim_firing = True
            return True

        return finger_id in self.btn_fingers

    def handle_finger_up(self, finger_id: int) -> bool:
        if finger_id == self.move_finger:
            self.move_finger = None
            self.move_origin = self.default_move_origin
            self.move_pos = self.default_move_origin
            self.move_vec = (0.0, 0.0)
            return True
        if finger_id == self.aim_finger:
            self.aim_finger = None
            self.aim_firing = False
            self.aim_origin = self.default_aim_origin
            self.aim_pos = self.default_aim_origin
            return True
        if finger_id in self.btn_fingers:
            del self.btn_fingers[finger_id]
            return True
        return False

    def draw(self, surf: pygame.Surface, state: str, world: object | None, hub: object | None, font: pygame.font.Font) -> None:
        if state not in ("COMBAT", "HUB"):
            return

        # 1. Left Virtual Joystick
        ox, oy = int(self.move_origin[0]), int(self.move_origin[1])
        kx, ky = int(self.move_pos[0]), int(self.move_pos[1])
        jr = int(self.joy_r)
        kr = int(self.knob_r)
        active = self.move_finger is not None
        ring_col = (*config.UI_CYAN, 170 if active else 95)
        fill_col = (14, 24, 44, 110 if active else 65)
        pygame.draw.circle(surf, fill_col, (ox, oy), jr)
        pygame.draw.circle(surf, ring_col, (ox, oy), jr, 2)
        pygame.draw.circle(surf, (*config.UI_CYAN, 210 if active else 135), (kx, ky), kr)
        pygame.draw.circle(surf, (235, 248, 255, 220), (kx, ky), max(4, kr // 3))

        # 1b. Right Virtual Aim & Shoot Joystick (gold/orange reticle stick)
        aox, aoy = int(self.aim_origin[0]), int(self.aim_origin[1])
        akx, aky = int(self.aim_pos[0]), int(self.aim_pos[1])
        aim_active = self.aim_finger is not None
        aim_col = config.UI_GOLD if aim_active else config.UI_ORANGE
        aim_ring = (*aim_col[:3], 185 if aim_active else 105)
        aim_fill = (32, 20, 14, 115 if aim_active else 65)
        pygame.draw.circle(surf, aim_fill, (aox, aoy), jr)
        pygame.draw.circle(surf, aim_ring, (aox, aoy), jr, 2)
        # Geometric crosshair ticks on aim ring (icons > text)
        tick = max(6, jr // 7)
        for tx, ty in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p1 = (aox + tx * (jr - tick), aoy + ty * (jr - tick))
            p2 = (aox + tx * (jr + 2), aoy + ty * (jr + 2))
            pygame.draw.line(surf, aim_ring, p1, p2, 2)
        pygame.draw.circle(surf, (*aim_col[:3], 220 if aim_active else 140), (akx, aky), kr)
        pygame.draw.circle(surf, (255, 246, 220, 230), (akx, aky), max(4, kr // 3))

        # 2. Right Action Buttons
        p = getattr(world, "player", None) if (state == "COMBAT" and world is not None) else None
        for name, (bx, by, br) in self.buttons.items():
            if state == "HUB" and name in ("ult", "vent"):
                continue
            cx, cy, r = int(bx), int(by), int(br)
            pressed = name in self.btn_fingers.values()
            if name == "dash":
                col = config.UI_CYAN
                lbl = "DASH"
                ready = (p is None) or (p.dash_cd <= 0.0)
            elif name == "ult":
                ready = (p is not None) and (p.ult_charge >= 100.0)
                col = config.UI_GOLD if ready else config.UI_MUTED
                lbl = "ULT"
            elif name == "vent":
                heat = getattr(p, "heat", 0.0) if p is not None else 0.0
                sweet = 55.0 <= heat <= 94.0
                ready = heat >= 15.0
                col = config.UI_GOLD if sweet else (config.UI_ORANGE if ready else config.UI_MUTED)
                lbl = "VENT"
            else:  # interact / exo
                if state == "HUB":
                    col = config.UI_MINT
                    lbl = "USE"
                    ready = True
                else:
                    exo_on = bool(getattr(p, "exo_active", False) and not getattr(p, "exo_broken", False))
                    if not exo_on:
                        continue
                    ready = getattr(p, "exo_chip_cd", 0.0) <= 0.0
                    col = config.UI_VIOLET if ready else config.UI_MUTED
                    lbl = "EXO"

            alpha_bg = 155 if pressed else (115 if ready else 65)
            alpha_bd = 240 if (pressed or ready) else 105
            pygame.draw.circle(surf, (12, 18, 34, alpha_bg), (cx, cy), r)
            pygame.draw.circle(surf, (*col[:3], alpha_bd), (cx, cy), r, 3 if (pressed or ready) else 2)
            ts = font.render(lbl, True, col if ready else config.UI_MUTED)
            surf.blit(ts, ts.get_rect(center=(cx, cy)))
