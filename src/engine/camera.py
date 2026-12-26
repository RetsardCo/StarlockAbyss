"""Camera system preserving V1's exact +Y UP coordinate system with zero mouse-movement drift."""
from __future__ import annotations

import math
import random

from src.config import ARENA_HALF_H, ARENA_HALF_W, CAMERA_VIEW_H


class Camera:
    def __init__(self, width: int, height: int) -> None:
        self.width = max(1, width)
        self.height = max(1, height)
        self.x = 0.0
        self.y = 0.0
        self.zoom = 1.0
        self.target_zoom = 1.0

        self.trauma = 0.0
        self.shake_x = 0.0
        self.shake_y = 0.0
        self.shake_enabled = True
        self.aberration = 0.0
        self.damage_flash = 0.0

        self.hitstop_timer = 0.0
        self.slowmo_timer = 0.0
        self.slowmo_scale = 0.38
        self.shockwaves: list[list[float]] = []

    @property
    def aspect(self) -> float:
        return self.width / max(1, self.height)

    @property
    def render_x(self) -> float:
        return self.x + self.shake_x

    @property
    def render_y(self) -> float:
        return self.y + self.shake_y

    def resize(self, width: int, height: int) -> None:
        self.width = max(1, width)
        self.height = max(1, height)

    def reset(self, x: float = 0.0, y: float = 0.0, zoom: float = 1.0) -> None:
        self.x = x
        self.y = y
        self.zoom = zoom
        self.target_zoom = zoom
        self.trauma = 0.0
        self.shake_x = 0.0
        self.shake_y = 0.0
        self.aberration = 0.0
        self.damage_flash = 0.0
        self.hitstop_timer = 0.0
        self.slowmo_timer = 0.0
        self.shockwaves.clear()

    def add_trauma(self, amount: float, aberration: float = 0.0) -> None:
        if self.shake_enabled:
            self.trauma = min(1.0, self.trauma + amount)
        if aberration > 0.0:
            self.aberration = min(0.022, max(self.aberration, aberration))

    def add_shake(self, px_strength: float) -> None:
        self.add_trauma(min(0.85, px_strength / 18.0), aberration=min(0.012, px_strength * 0.0006))

    def trigger_hitstop(self, duration: float) -> None:
        self.hitstop_timer = max(self.hitstop_timer, duration)

    def trigger_slowmo(self, duration: float, scale: float = 0.38) -> None:
        self.slowmo_timer = max(self.slowmo_timer, duration)
        self.slowmo_scale = min(self.slowmo_scale, scale)

    def trigger_damage_flash(self, intensity: float = 0.85) -> None:
        self.damage_flash = min(1.0, max(self.damage_flash, intensity))

    def add_shockwave(
        self,
        wx: float,
        wy: float,
        max_radius: float = 0.55,
        speed: float = 1.45,
        strength: float = 0.032,
    ) -> None:
        if len(self.shockwaves) >= 6:
            self.shockwaves.pop(0)
        self.shockwaves.append([wx, wy, 0.01, max_radius, speed, strength])

    def step_time(self, real_dt: float) -> float:
        if self.damage_flash > 0.0:
            self.damage_flash = max(0.0, self.damage_flash - real_dt * 2.6)
        if self.aberration > 0.0:
            self.aberration = max(0.0, self.aberration - real_dt * 0.055)
        if self.trauma > 0.0:
            self.trauma = max(0.0, self.trauma - real_dt * 1.95)
            mag = (self.trauma * self.trauma) * 24.0
            ang = random.uniform(0.0, math.tau)
            self.shake_x = math.cos(ang) * mag
            self.shake_y = math.sin(ang) * mag
        else:
            self.shake_x = 0.0
            self.shake_y = 0.0

        alive = []
        for w in self.shockwaves:
            w[2] += w[4] * real_dt
            if w[2] < w[3]:
                alive.append(w)
        self.shockwaves = alive

        if self.hitstop_timer > 0.0:
            self.hitstop_timer = max(0.0, self.hitstop_timer - real_dt)
            return 0.0

        if self.slowmo_timer > 0.0:
            self.slowmo_timer = max(0.0, self.slowmo_timer - real_dt)
            if self.slowmo_timer <= 0.0:
                self.slowmo_scale = 1.0
            return real_dt * self.slowmo_scale

        return real_dt

    def follow(
        self,
        target_x: float,
        target_y: float,
        aim_x: float,
        aim_y: float,
        dt: float,
        half_w_bound: float | None = ARENA_HALF_W,
        half_h_bound: float | None = ARENA_HALF_H,
        lookahead: float = 0.035,
    ) -> None:
        """Directly tracks player ship with minimal lookahead so mouse movement never feels like ship movement."""
        lx = (aim_x - target_x) * lookahead
        ly = (aim_y - target_y) * lookahead
        ll = math.hypot(lx, ly)
        if ll > 32.0:
            lx *= 32.0 / ll
            ly *= 32.0 / ll

        tx = target_x + lx
        ty = target_y + ly

        half_h = (CAMERA_VIEW_H * 0.5) / self.zoom
        half_w = half_h * self.aspect
        if half_w_bound is not None:
            max_cx = max(0.0, half_w_bound - half_w + 135.0)
            tx = max(-max_cx, min(max_cx, tx))
        if half_h_bound is not None:
            max_cy = max(0.0, half_h_bound - half_h + 115.0)
            ty = max(-max_cy, min(max_cy, ty))

        smooth = 1.0 - math.exp(-9.5 * dt)
        self.x += (tx - self.x) * smooth
        self.y += (ty - self.y) * smooth
        self.zoom += (self.target_zoom - self.zoom) * (1.0 - math.exp(-5.5 * dt))

    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        ndc_x = (sx / self.width) * 2.0 - 1.0
        ndc_y = 1.0 - (sy / self.height) * 2.0
        half_h = (CAMERA_VIEW_H * 0.5) / self.zoom
        half_w = half_h * self.aspect
        return self.render_x + ndc_x * half_w, self.render_y + ndc_y * half_h

    def world_to_uv(self, wx: float, wy: float) -> tuple[float, float]:
        half_h = (CAMERA_VIEW_H * 0.5) / self.zoom
        half_w = half_h * self.aspect
        ndc_x = (wx - self.render_x) / half_w
        ndc_y = (wy - self.render_y) / half_h
        return ndc_x * 0.5 + 0.5, ndc_y * 0.5 + 0.5

    def world_to_screen(self, wx: float, wy: float) -> tuple[int, int]:
        u, v = self.world_to_uv(wx, wy)
        return int(u * self.width), int((1.0 - v) * self.height)

    def get_shader_shockwaves(self) -> tuple[int, list[tuple[float, float, float, float]]]:
        out: list[tuple[float, float, float, float]] = []
        for wx, wy, r, max_r, _spd, strength in self.shockwaves[:6]:
            u, v = self.world_to_uv(wx, wy)
            fade = max(0.0, 1.0 - (r / max_r))
            out.append((u, v, r, strength * fade))
        count = len(out)
        while len(out) < 6:
            out.append((0.0, 0.0, 0.0, 0.0))
        return count, out
