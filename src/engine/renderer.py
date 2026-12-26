"""High-throughput batched 2D HDR vector geometry & instanced GPU particle renderer."""

from __future__ import annotations

import math
import random

import moderngl
import numpy as np

from src.engine.gl_context import GLPipeline


class GeometryBatch:
    """Dynamic float32 triangle batcher storing (x, y, r, g, b, a) vertices."""

    def __init__(self, ctx: moderngl.Context, prog: moderngl.Program, max_verts: int = 90000) -> None:
        self.ctx = ctx
        self.max_verts = max_verts
        self.data = np.zeros((max_verts, 6), dtype=np.float32)
        self.count = 0
        self.vbo = ctx.buffer(reserve=max_verts * 6 * 4, dynamic=True)
        self.vao = ctx.simple_vertex_array(prog, self.vbo, "in_pos", "in_col")

    def clear(self) -> None:
        self.count = 0

    def add_tri(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        r: float,
        g: float,
        b: float,
        a: float = 1.0,
    ) -> None:
        c = self.count
        if c + 3 > self.max_verts:
            return
        d = self.data
        d[c] = (x0, y0, r, g, b, a)
        d[c + 1] = (x1, y1, r, g, b, a)
        d[c + 2] = (x2, y2, r, g, b, a)
        self.count = c + 3

    def add_quad(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        x3: float,
        y3: float,
        r: float,
        g: float,
        b: float,
        a: float = 1.0,
    ) -> None:
        c = self.count
        if c + 6 > self.max_verts:
            return
        d = self.data
        d[c] = (x0, y0, r, g, b, a)
        d[c + 1] = (x1, y1, r, g, b, a)
        d[c + 2] = (x2, y2, r, g, b, a)
        d[c + 3] = (x0, y0, r, g, b, a)
        d[c + 4] = (x2, y2, r, g, b, a)
        d[c + 5] = (x3, y3, r, g, b, a)
        self.count = c + 6

    def add_line(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        width: float,
        col: tuple[float, float, float],
        a: float = 1.0,
    ) -> None:
        dx = x1 - x0
        dy = y1 - y0
        length = math.hypot(dx, dy)
        if length < 1e-4:
            return
        hw = width * 0.5
        nx = -dy / length * hw
        ny = dx / length * hw
        self.add_quad(
            x0 + nx,
            y0 + ny,
            x0 - nx,
            y0 - ny,
            x1 - nx,
            y1 - ny,
            x1 + nx,
            y1 + ny,
            col[0],
            col[1],
            col[2],
            a,
        )

    def add_poly_fill(
        self,
        pts: list[tuple[float, float]],
        col: tuple[float, float, float],
        a: float = 1.0,
    ) -> None:
        n = len(pts)
        if n < 3:
            return
        x0, y0 = pts[0]
        r, g, b = col
        for i in range(1, n - 1):
            self.add_tri(x0, y0, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, g, b, a)

    def add_poly_stroke(
        self,
        pts: list[tuple[float, float]],
        width: float,
        col: tuple[float, float, float],
        a: float = 1.0,
        closed: bool = True,
    ) -> None:
        n = len(pts)
        if n < 2:
            return
        limit = n if closed else n - 1
        for i in range(limit):
            p0 = pts[i]
            p1 = pts[(i + 1) % n]
            self.add_line(p0[0], p0[1], p1[0], p1[1], width, col, a)

    def add_circle_fill(
        self,
        cx: float,
        cy: float,
        radius: float,
        col: tuple[float, float, float],
        a: float = 1.0,
        segments: int = 16,
    ) -> None:
        r, g, b = col
        step = math.tau / segments
        px = cx + radius
        py = cy
        for i in range(1, segments + 1):
            ang = i * step
            nx = cx + math.cos(ang) * radius
            ny = cy + math.sin(ang) * radius
            self.add_tri(cx, cy, px, py, nx, ny, r, g, b, a)
            px, py = nx, ny

    def add_ring(
        self,
        cx: float,
        cy: float,
        radius: float,
        thickness: float,
        col: tuple[float, float, float],
        a: float = 1.0,
        segments: int = 28,
        start_angle: float = 0.0,
        end_angle: float = math.tau,
    ) -> None:
        if end_angle <= start_angle:
            return
        r_in = max(0.0, radius - thickness * 0.5)
        r_out = radius + thickness * 0.5
        r, g, b = col
        span = end_angle - start_angle
        step = span / segments
        ca = math.cos(start_angle)
        sa = math.sin(start_angle)
        ix0, iy0 = cx + ca * r_in, cy + sa * r_in
        ox0, oy0 = cx + ca * r_out, cy + sa * r_out
        for i in range(1, segments + 1):
            ang = start_angle + i * step
            ca = math.cos(ang)
            sa = math.sin(ang)
            ix1, iy1 = cx + ca * r_in, cy + sa * r_in
            ox1, oy1 = cx + ca * r_out, cy + sa * r_out
            self.add_quad(ix0, iy0, ox0, oy0, ox1, oy1, ix1, iy1, r, g, b, a)
            ix0, iy0, ox0, oy0 = ix1, iy1, ox1, oy1

    def add_rect_fill(
        self,
        cx: float,
        cy: float,
        w: float,
        h: float,
        col: tuple[float, float, float],
        a: float = 1.0,
    ) -> None:
        hw = w * 0.5
        hh = h * 0.5
        r, g, b = col
        self.add_quad(
            cx - hw, cy - hh,
            cx + hw, cy - hh,
            cx + hw, cy + hh,
            cx - hw, cy + hh,
            r, g, b, a,
        )

    def flush(self) -> None:
        if self.count == 0:
            return
        self.vbo.write(self.data[: self.count].tobytes())
        self.vao.render(moderngl.TRIANGLES, vertices=self.count)
        self.count = 0


class ParticleSystem:
    """Vectorized numpy particle simulation + single-call instanced OpenGL SDF renderer."""

    MAX_PARTICLES = 4096

    def __init__(self, ctx: moderngl.Context, prog: moderngl.Program) -> None:
        self.ctx = ctx
        self.n = 0
        m = self.MAX_PARTICLES

        self.pos = np.zeros((m, 2), dtype=np.float32)
        self.vel = np.zeros((m, 2), dtype=np.float32)
        self.size = np.zeros((m, 2), dtype=np.float32)
        self.grow = np.zeros(m, dtype=np.float32)
        self.drag = np.zeros(m, dtype=np.float32)
        self.angle = np.zeros(m, dtype=np.float32)
        self.shape = np.zeros(m, dtype=np.float32)
        self.col = np.zeros((m, 4), dtype=np.float32)
        self.life = np.zeros(m, dtype=np.float32)
        self.max_life = np.ones(m, dtype=np.float32)

        # Packed instance upload buffer: [x, y, sx, sy, angle, shape, r, g, b, a] = 10 floats
        self.inst_buf = np.zeros((m, 10), dtype=np.float32)

        quad = np.array([-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0], dtype=np.float32)
        self.quad_vbo = ctx.buffer(quad.tobytes())
        self.inst_vbo = ctx.buffer(reserve=m * 10 * 4, dynamic=True)
        self.vao = ctx.vertex_array(
            prog,
            [
                (self.quad_vbo, "2f", "in_quad"),
                (self.inst_vbo, "2f 2f 1f 1f 4f /i", "i_pos", "i_size", "i_angle", "i_shape", "i_col"),
            ],
        )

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
        self.angle[i] = math.atan2(vy, vx) if angle is None else angle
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
        for _ in range(count):
            ang = random.uniform(0.0, math.tau)
            spd = random.uniform(speed_min, speed_max)
            vx = math.cos(ang) * spd
            vy = math.sin(ang) * spd
            l = life * random.uniform(0.65, 1.25)
            s = size * random.uniform(0.7, 1.35)
            sx = s * 2.1 if shape == 3.0 else s
            sy = s * 0.55 if shape == 3.0 else s
            self.spawn(x, y, vx, vy, sx, sy, col, l, shape=shape, drag=3.8, angle=ang)
        if ring:
            self.spawn(
                x, y, 0.0, 0.0, size * 1.4, size * 1.4, col, life * 0.72,
                shape=2.0, drag=0.0, grow=size * 22.0, angle=0.0, alpha=0.9,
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
            self.angle[:new_n] = self.angle[:n][alive]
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
        t = np.clip(self.life[:n] / self.max_life[:n], 0.0, 1.0)
        buf = self.inst_buf[:n]
        buf[:, 0:2] = self.pos[:n]
        buf[:, 2:4] = self.size[:n]
        buf[:, 4] = self.angle[:n]
        buf[:, 5] = self.shape[:n]
        buf[:, 6:9] = self.col[:n, 0:3]
        buf[:, 9] = self.col[:n, 3] * (t * t)
        self.inst_vbo.write(buf.tobytes())
        self.vao.render(moderngl.TRIANGLE_STRIP, instances=n)


class Renderer2D:
    """Unified 2D HDR renderer with solid alpha layer, additive glow layer, and particles."""

    def __init__(self, pipeline: GLPipeline) -> None:
        self.pipeline = pipeline
        self.ctx = pipeline.ctx
        self.solid = GeometryBatch(self.ctx, pipeline.geo_prog, max_verts=65000)
        self.glow = GeometryBatch(self.ctx, pipeline.geo_prog, max_verts=90000)
        self.particles = ParticleSystem(self.ctx, pipeline.particle_prog)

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
        """Draw a crisp bright core with a wider soft HDR outer aura."""
        self.glow.add_line(x0, y0, x1, y1, width * 2.4, col, alpha * 0.28)
        self.glow.add_line(x0, y0, x1, y1, width, (col[0] * 1.15, col[1] * 1.15, col[2] * 1.15), alpha)

    def draw_lightning(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        col: tuple[float, float, float],
        alpha: float = 1.0,
        segments: int = 7,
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
            self.glow_line(px, py, qx, qy, 3.0, col, alpha)
            px, py = qx, qy

    def flush(self) -> None:
        self.ctx.enable(moderngl.BLEND)
        # 1. Alpha-blended solid hulls & dark ship interiors
        self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
        self.solid.flush()

        # 2. Additive HDR glow geometry (edges, lasers, shields, thrusters)
        self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE)
        self.glow.flush()

        # 3. Instanced GPU SDF particles (additive)
        self.particles.render()
        self.ctx.disable(moderngl.BLEND)
