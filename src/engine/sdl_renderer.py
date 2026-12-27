"""SDL2 / Pygame 2D Fallback Renderer for Android (API 29+) & Low-Spec GPUs.

Implements the exact same public interface as `GLPipeline` + `Renderer2D` + `ParticleSystem`
so Starlock Abyss runs 100% natively on Android via python-for-android (SDL2) without
requiring desktop ModernGL / OpenGL 3.3 Core.
"""
from __future__ import annotations

import math
import random

import numpy as np
import pygame

from src.config import ARENA_HALF_H, ARENA_HALF_W, CAMERA_VIEW_H
from src.engine.camera import Camera


def _hdr_to_rgb(col: tuple[float, float, float], gain: float = 1.0) -> tuple[int, int, int]:
    """Reinhard-like HDR-to-sRGB tone map preserving vivid neon hues without harsh clipping."""
    r = max(0.0, col[0] * gain)
    g = max(0.0, col[1] * gain)
    b = max(0.0, col[2] * gain)
    # Soft roll-off above 1.0 so 2.5 HDR values stay rich & saturated
    r = r / (1.0 + r * 0.42)
    g = g / (1.0 + g * 0.42)
    b = b / (1.0 + b * 0.42)
    return (
        min(255, int(r * 255.0)),
        min(255, int(g * 255.0)),
        min(255, int(b * 255.0)),
    )


class SDLPipeline:
    """Drop-in replacement for GLPipeline using native SDL2 Pygame surfaces with logical-to-physical scaling."""

    def __init__(self, width: int, height: int, screen: pygame.Surface | None = None) -> None:
        self.width = max(1, width)
        self.height = max(1, height)
        self.bloom_strength: float = 0.78
        self.display_surf = screen if screen is not None else pygame.display.get_surface()
        self.screen = self._alloc_scene_surface()
        self.glow_surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        self._bloom_small = pygame.Surface((max(1, self.width // 6), max(1, self.height // 6)))
        self._bloom_blur = pygame.Surface((self.width, self.height))
        self._cam: Camera | None = None
        self._time_sec: float = 0.0
        self._arena_half: tuple[float, float] = (ARENA_HALF_W, ARENA_HALF_H)
        # Deterministic starfield in world-parallax space
        rng = random.Random(202607)
        self._stars: list[tuple[float, float, float, float, tuple[int, int, int]]] = []
        star_cols = [(210, 228, 255), (175, 215, 255), (255, 236, 200), (218, 190, 255)]
        for _ in range(120):
            self._stars.append((
                rng.uniform(0.0, 1.0),
                rng.uniform(0.0, 1.0),
                rng.uniform(0.08, 0.35),
                rng.uniform(0.0, math.tau),
                rng.choice(star_cols),
            ))

    def _alloc_scene_surface(self) -> pygame.Surface | None:
        if self.display_surf is None:
            self.display_surf = pygame.display.get_surface()
        if self.display_surf is not None and self.display_surf.get_size() == (self.width, self.height):
            return self.display_surf
        return pygame.Surface((self.width, self.height))

    def refresh_display_surface(self) -> None:
        """Re-acquire SDL2 display surface after Android background/foreground lifecycle resume."""
        self.display_surf = pygame.display.get_surface()
        self.screen = self._alloc_scene_surface()

    def resize(self, width: int, height: int) -> None:
        if width > 0 and height > 0:
            self.width = width
            self.height = height
            self.display_surf = pygame.display.get_surface()
            self.screen = self._alloc_scene_surface()
            self.glow_surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            self._bloom_small = pygame.Surface((max(1, self.width // 6), max(1, self.height // 6)))
            self._bloom_blur = pygame.Surface((self.width, self.height))

    def world_to_screen(self, wx: float, wy: float) -> tuple[int, int]:
        cam = self._cam
        if cam is None:
            return (self.width // 2, self.height // 2)
        scale = (self.height * cam.zoom) / CAMERA_VIEW_H
        sx = (wx - cam.render_x) * scale + self.width * 0.5
        sy = self.height * 0.5 - (wy - cam.render_y) * scale
        return (int(sx), int(sy))

    def world_scale(self) -> float:
        cam = self._cam
        if cam is None:
            return 1.0
        return (self.height * cam.zoom) / CAMERA_VIEW_H

    def begin_scene(
        self,
        cam: Camera,
        time_sec: float,
        hyperflux: float,
        gravity_wells: list[tuple[float, float, float, float]],
        arena_half: tuple[float, float] = (ARENA_HALF_W, ARENA_HALF_H),
    ) -> None:
        self._cam = cam
        self._time_sec = time_sec
        self._arena_half = arena_half
        if self.screen is None:
            self.screen = pygame.display.get_surface()
        surf = self.screen
        if surf is None:
            return

        # Deep cosmic indigo-void background (no red planet!)
        surf.fill((8, 11, 24))
        self.glow_surf.fill((0, 0, 0, 0))

        # Twinkling parallax starfield
        w, h = self.width, self.height
        for u, v, par, phase, scol in self._stars:
            sx = int((u * w - cam.render_x * par * 0.35) % w)
            sy = int((v * h + cam.render_y * par * 0.35) % h)
            tw = 0.55 + 0.45 * math.sin(time_sec * (1.8 + par * 4.0) + phase)
            c = (int(scol[0] * tw), int(scol[1] * tw), int(scol[2] * tw))
            r = 2 if par > 0.26 else 1
            if r == 1:
                surf.set_at((sx, sy), c)
            else:
                pygame.draw.circle(surf, c, (sx, sy), r)

        # Subtle tactical world grid
        step = 120.0
        scale = self.world_scale()
        if scale > 0.15:
            half_w_vis = (w * 0.5) / scale + step
            half_h_vis = (h * 0.5) / scale + step
            x0 = math.floor((cam.render_x - half_w_vis) / step) * step
            x1 = cam.render_x + half_w_vis
            y0 = math.floor((cam.render_y - half_h_vis) / step) * step
            y1 = cam.render_y + half_h_vis
            grid_col = (18, 28, 52)
            gx = x0
            while gx <= x1:
                px, _ = self.world_to_screen(gx, 0.0)
                if 0 <= px < w:
                    pygame.draw.line(surf, grid_col, (px, 0), (px, h), 1)
                gx += step
            gy = y0
            while gy <= y1:
                _, py = self.world_to_screen(0.0, gy)
                if 0 <= py < h:
                    pygame.draw.line(surf, grid_col, (0, py), (w, py), 1)
                gy += step

        # Arena boundary glow frame (when bounded)
        ahw, ahh = arena_half
        if ahw < 50000.0 and ahh < 50000.0:
            tl = self.world_to_screen(-ahw, ahh)
            br = self.world_to_screen(ahw, -ahh)
            rect = pygame.Rect(tl[0], tl[1], max(1, br[0] - tl[0]), max(1, br[1] - tl[1]))
            pygame.draw.rect(surf, (44, 156, 220), rect, 2)

    def finish_and_present(self, cam: Camera, hud_surface: pygame.Surface | None) -> None:
        surf = self.screen
        if surf is None:
            return
        # Composite additive glow core + fast 3-step pure-SDL2 thresholded neon bloom halo
        if self.bloom_strength > 0.01:
            surf.blit(self.glow_surf, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
            try:
                pygame.transform.smoothscale(surf, self._bloom_small.get_size(), self._bloom_small)
                # High-pass threshold so deep space background stays crisp dark while neon pops
                self._bloom_small.fill((28, 32, 48), special_flags=pygame.BLEND_RGB_SUB)
                gain = max(0, min(255, int(self.bloom_strength * 215.0)))
                self._bloom_small.fill((gain, gain, gain), special_flags=pygame.BLEND_RGB_MULT)
                pygame.transform.smoothscale(self._bloom_small, (self.width, self.height), self._bloom_blur)
                surf.blit(self._bloom_blur, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
            except Exception:
                pass
        # Damage flash border
        if cam.damage_flash > 0.02:
            a = min(140, int(cam.damage_flash * 140))
            fl = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            pygame.draw.rect(fl, (255, 42, 72, a), (0, 0, self.width, self.height), 14)
            surf.blit(fl, (0, 0))
        # Crisp HUD overlay
        if hud_surface is not None:
            surf.blit(hud_surface, (0, 0))
        # Present logical canvas edge-to-edge onto physical display surface (zero black bars, zero stretching)
        if self.display_surf is None:
            self.display_surf = pygame.display.get_surface()
        if self.display_surf is not None and surf is not self.display_surf:
            pygame.transform.scale(surf, self.display_surf.get_size(), self.display_surf)

    def release(self) -> None:
        pass


class SDLGeometryBatch:
    """Drop-in replacement for GeometryBatch rendering directly via Pygame primitives."""

    def __init__(self, pipeline: SDLPipeline, is_glow: bool = False) -> None:
        self.pipeline = pipeline
        self.is_glow = is_glow
        self._cmds: list[tuple] = []

    def clear(self) -> None:
        self._cmds.clear()

    def add_tri(self, x0: float, y0: float, x1: float, y1: float, x2: float, y2: float, r: float, g: float, b: float, a: float = 1.0) -> None:
        self._cmds.append(("poly", [(x0, y0), (x1, y1), (x2, y2)], (r, g, b), a))

    def add_quad(self, x0: float, y0: float, x1: float, y1: float, x2: float, y2: float, x3: float, y3: float, r: float, g: float, b: float, a: float = 1.0) -> None:
        self._cmds.append(("poly", [(x0, y0), (x1, y1), (x2, y2), (x3, y3)], (r, g, b), a))

    def add_line(self, x0: float, y0: float, x1: float, y1: float, width: float, col: tuple[float, float, float], a: float = 1.0) -> None:
        self._cmds.append(("line", x0, y0, x1, y1, width, col, a))

    def add_poly_fill(self, pts: list[tuple[float, float]], col: tuple[float, float, float], a: float = 1.0) -> None:
        if len(pts) >= 3:
            self._cmds.append(("poly", pts, col, a))

    def add_poly_stroke(self, pts: list[tuple[float, float]], width: float, col: tuple[float, float, float], a: float = 1.0, closed: bool = True) -> None:
        if len(pts) >= 2:
            self._cmds.append(("lines", pts, width, col, a, closed))

    def add_circle_fill(self, cx: float, cy: float, radius: float, col: tuple[float, float, float], a: float = 1.0, segments: int = 16) -> None:
        self._cmds.append(("circle", cx, cy, radius, col, a, 0))

    def add_ring(self, cx: float, cy: float, radius: float, thickness: float, col: tuple[float, float, float], a: float = 1.0, segments: int = 28, start_angle: float = 0.0, end_angle: float = math.tau) -> None:
        if end_angle <= start_angle:
            return
        if end_angle - start_angle >= math.tau - 0.05:
            self._cmds.append(("circle", cx, cy, radius, col, a, max(1.0, thickness)))
        else:
            pts = []
            segs = max(4, min(18, segments))
            span = end_angle - start_angle
            for i in range(segs + 1):
                ang = start_angle + (i / segs) * span
                pts.append((cx + math.cos(ang) * radius, cy + math.sin(ang) * radius))
            self._cmds.append(("lines", pts, thickness, col, a, False))

    def add_rect_fill(self, cx: float, cy: float, w: float, h: float, col: tuple[float, float, float], a: float = 1.0) -> None:
        hw, hh = w * 0.5, h * 0.5
        self._cmds.append(("poly", [(cx - hw, cy - hh), (cx + hw, cy - hh), (cx + hw, cy + hh), (cx - hw, cy + hh)], col, a))

    def flush(self) -> None:
        if not self._cmds:
            return
        p = self.pipeline
        surf = p.glow_surf if self.is_glow else p.screen
        if surf is None:
            self._cmds.clear()
            return
        w2s = p.world_to_screen
        sc = p.world_scale()
        w_lim, h_lim = p.width + 180, p.height + 180

        for cmd in self._cmds:
            kind = cmd[0]
            if kind == "line":
                _, x0, y0, x1, y1, lw, col, a = cmd
                p0 = w2s(x0, y0)
                p1 = w2s(x1, y1)
                if (p0[0] < -180 and p1[0] < -180) or (p0[0] > w_lim and p1[0] > w_lim):
                    continue
                if (p0[1] < -180 and p1[1] < -180) or (p0[1] > h_lim and p1[1] > h_lim):
                    continue
                rgb = _hdr_to_rgb(col)
                rgba = (*rgb, max(0, min(255, int(a * (195 if self.is_glow else 255)))))
                pygame.draw.line(surf, rgba if self.is_glow else rgb, p0, p1, max(1, int(round(lw * sc))))
            elif kind == "circle":
                _, cx, cy, rad, col, a, thick = cmd
                scx, scy = w2s(cx, cy)
                srad = max(1, int(round(rad * sc)))
                if scx + srad < -60 or scx - srad > w_lim or scy + srad < -60 or scy - srad > h_lim:
                    continue
                rgb = _hdr_to_rgb(col)
                rgba = (*rgb, max(0, min(255, int(a * (190 if self.is_glow else 255)))))
                w_px = 0 if thick <= 0 else max(1, int(round(thick * sc)))
                pygame.draw.circle(surf, rgba if self.is_glow else rgb, (scx, scy), srad, w_px)
            elif kind == "poly":
                _, pts, col, a = cmd
                spts = [w2s(x, y) for x, y in pts]
                rgb = _hdr_to_rgb(col)
                rgba = (*rgb, max(0, min(255, int(a * (195 if self.is_glow else 255)))))
                pygame.draw.polygon(surf, rgba if self.is_glow else rgb, spts)
            elif kind == "lines":
                _, pts, lw, col, a, closed = cmd
                spts = [w2s(x, y) for x, y in pts]
                rgb = _hdr_to_rgb(col)
                rgba = (*rgb, max(0, min(255, int(a * (195 if self.is_glow else 255)))))
                pygame.draw.lines(surf, rgba if self.is_glow else rgb, closed, spts, max(1, int(round(lw * sc))))
        self._cmds.clear()


class SDLParticleSystem:
    """Lightweight vectorized numpy particle simulation rendered onto SDL2 glow surface."""

    MAX_PARTICLES = 720  # Tuned for silky 60 FPS on mobile ARM CPUs

    def __init__(self, pipeline: SDLPipeline) -> None:
        self.pipeline = pipeline
        self.n = 0
        m = self.MAX_PARTICLES
        self.pos = np.zeros((m, 2), dtype=np.float32)
        self.vel = np.zeros((m, 2), dtype=np.float32)
        self.size = np.zeros((m, 2), dtype=np.float32)
        self.grow = np.zeros(m, dtype=np.float32)
        self.drag = np.zeros(m, dtype=np.float32)
        self.shape = np.zeros(m, dtype=np.float32)
        self.col = np.zeros((m, 4), dtype=np.float32)
        self.life = np.zeros(m, dtype=np.float32)
        self.max_life = np.ones(m, dtype=np.float32)

    def clear(self) -> None:
        self.n = 0

    def spawn(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        sx: float,
        sy: float,
        col: tuple[float, float, float],
        life: float,
        shape: float = 0.0,
        drag: float = 3.5,
        grow: float = 0.0,
        angle: float | None = None,
        alpha: float = 1.0,
    ) -> None:
        if self.n >= self.MAX_PARTICLES:
            return
        i = self.n
        self.n += 1
        self.pos[i] = (x, y)
        self.vel[i] = (vx, vy)
        self.size[i] = (sx, sy)
        self.grow[i] = grow
        self.drag[i] = drag
        self.shape[i] = shape
        self.col[i] = (col[0], col[1], col[2], alpha)
        self.life[i] = life
        self.max_life[i] = max(0.001, life)

    def burst(
        self,
        x: float,
        y: float,
        col: tuple[float, float, float],
        count: int = 18,
        speed_min: float = 90.0,
        speed_max: float = 380.0,
        size: float = 8.0,
        life: float = 0.45,
        shape: float = 3.0,
        ring: bool = True,
    ) -> None:
        # Cap mobile burst density for smooth 60 FPS during bullet hell
        eff_cnt = max(4, min(14, count // 2))
        for _ in range(eff_cnt):
            ang = random.uniform(0.0, math.tau)
            spd = random.uniform(speed_min, speed_max)
            self.spawn(
                x, y, math.cos(ang) * spd, math.sin(ang) * spd,
                size, size, col, life * random.uniform(0.65, 1.2), shape=shape, drag=3.8,
            )
        if ring:
            self.spawn(
                x, y, 0.0, 0.0, size * 1.4, size * 1.4, col, life * 0.72,
                shape=2.0, drag=0.0, grow=size * 20.0, alpha=0.85,
            )

    def update(self, dt: float) -> None:
        n = self.n
        if n == 0 or dt <= 0.0:
            return
        self.life[:n] -= dt
        alive = self.life[:n] > 0.0
        new_n = int(np.count_nonzero(alive))
        if new_n == 0:
            self.n = 0
            return
        if new_n < n:
            self.pos[:new_n] = self.pos[:n][alive]
            self.vel[:new_n] = self.vel[:n][alive]
            self.size[:new_n] = self.size[:n][alive]
            self.grow[:new_n] = self.grow[:n][alive]
            self.drag[:new_n] = self.drag[:n][alive]
            self.shape[:new_n] = self.shape[:n][alive]
            self.col[:new_n] = self.col[:n][alive]
            self.life[:new_n] = self.life[:n][alive]
            self.max_life[:new_n] = self.max_life[:n][alive]
            self.n = new_n
        n = self.n
        damp = np.exp(-self.drag[:n] * dt)
        self.vel[:n, 0] *= damp
        self.vel[:n, 1] *= damp
        self.pos[:n] += self.vel[:n] * dt
        self.size[:n, 0] += self.grow[:n] * dt
        self.size[:n, 1] += self.grow[:n] * dt

    def render(self) -> None:
        n = self.n
        if n == 0:
            return
        p = self.pipeline
        surf = p.glow_surf
        w2s = p.world_to_screen
        sc = p.world_scale()
        w_lim, h_lim = p.width + 60, p.height + 60
        for i in range(n):
            sx, sy = w2s(float(self.pos[i, 0]), float(self.pos[i, 1]))
            if sx < -60 or sx > w_lim or sy < -60 or sy > h_lim:
                continue
            t = max(0.0, min(1.0, float(self.life[i] / self.max_life[i])))
            rad = max(1, int(round(float(self.size[i, 0]) * sc * 0.45)))
            rgb = _hdr_to_rgb((float(self.col[i, 0]), float(self.col[i, 1]), float(self.col[i, 2])))
            a = max(0, min(255, int(float(self.col[i, 3]) * (t * t) * 210)))
            if a <= 4:
                continue
            if self.shape[i] == 2.0:
                pygame.draw.circle(surf, (*rgb, a), (sx, sy), max(2, rad), 2)
            else:
                pygame.draw.circle(surf, (*rgb, a), (sx, sy), rad)


class SDLRenderer2D:
    """Drop-in replacement for Renderer2D on SDL2 / Android."""

    def __init__(self, pipeline: SDLPipeline) -> None:
        self.pipeline = pipeline
        self.solid = SDLGeometryBatch(pipeline, is_glow=False)
        self.glow = SDLGeometryBatch(pipeline, is_glow=True)
        self.particles = SDLParticleSystem(pipeline)

    def clear_frame(self) -> None:
        self.solid.clear()
        self.glow.clear()

    def glow_line(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        width: float,
        col: tuple[float, float, float],
        alpha: float = 1.0,
    ) -> None:
        self.glow.add_line(x0, y0, x1, y1, width * 2.0, col, alpha * 0.30)
        self.glow.add_line(x0, y0, x1, y1, width, col, alpha)

    def draw_lightning(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        col: tuple[float, float, float],
        alpha: float = 1.0,
        segments: int = 6,
        jitter: float = 18.0,
    ) -> None:
        dx = x1 - x0
        dy = y1 - y0
        dist = math.hypot(dx, dy)
        if dist < 1.0:
            return
        nx, ny = -dy / dist, dx / dist
        px, py = x0, y0
        for i in range(1, segments + 1):
            t = i / segments
            if i == segments:
                qx, qy = x1, y1
            else:
                off = random.uniform(-jitter, jitter)
                qx = x0 + dx * t + nx * off
                qy = y0 + dy * t + ny * off
            self.glow_line(px, py, qx, qy, 2.8, col, alpha)
            px, py = qx, qy

    def flush(self) -> None:
        self.solid.flush()
        self.glow.flush()
        self.particles.render()
