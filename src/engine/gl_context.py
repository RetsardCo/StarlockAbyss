"""ModernGL 3.3 Core multi-pass HDR, Bloom, Shockwave, and HUD pipeline."""

from __future__ import annotations

import moderngl
import numpy as np
import pygame

from src.config import ARENA_HALF_H, ARENA_HALF_W, CAMERA_VIEW_H
from src.engine import shaders
from src.engine.camera import Camera


class GLPipeline:
    def __init__(self, width: int, height: int) -> None:
        self.ctx = moderngl.create_context()
        self.width = max(1, width)
        self.height = max(1, height)
        self.bloom_strength: float = 0.85

        # Compile all GLSL 330 Core shader programs
        self.bg_prog = self.ctx.program(
            vertex_shader=shaders.FULLSCREEN_VERT,
            fragment_shader=shaders.BG_FRAG,
        )
        self.geo_prog = self.ctx.program(
            vertex_shader=shaders.GEO_VERT,
            fragment_shader=shaders.GEO_FRAG,
        )
        self.particle_prog = self.ctx.program(
            vertex_shader=shaders.PARTICLE_VERT,
            fragment_shader=shaders.PARTICLE_FRAG,
        )
        self.bright_prog = self.ctx.program(
            vertex_shader=shaders.FULLSCREEN_VERT,
            fragment_shader=shaders.BRIGHT_FRAG,
        )
        self.blur_prog = self.ctx.program(
            vertex_shader=shaders.FULLSCREEN_VERT,
            fragment_shader=shaders.BLUR_FRAG,
        )
        self.composite_prog = self.ctx.program(
            vertex_shader=shaders.FULLSCREEN_VERT,
            fragment_shader=shaders.COMPOSITE_FRAG,
        )
        self.hud_prog = self.ctx.program(
            vertex_shader=shaders.HUD_VERT,
            fragment_shader=shaders.HUD_FRAG,
        )

        # Fullscreen quad VBO + VAOs
        quad_data = np.array(
            [-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0],
            dtype=np.float32,
        )
        self.quad_vbo = self.ctx.buffer(quad_data.tobytes())
        self.bg_vao = self.ctx.simple_vertex_array(self.bg_prog, self.quad_vbo, "in_pos")
        self.bright_vao = self.ctx.simple_vertex_array(self.bright_prog, self.quad_vbo, "in_pos")
        self.blur_vao = self.ctx.simple_vertex_array(self.blur_prog, self.quad_vbo, "in_pos")
        self.composite_vao = self.ctx.simple_vertex_array(self.composite_prog, self.quad_vbo, "in_pos")
        self.hud_vao = self.ctx.simple_vertex_array(self.hud_prog, self.quad_vbo, "in_pos")

        # Framebuffers & HUD texture
        self.scene_tex = None
        self.scene_fbo = None
        self.bloom_tex_a = None
        self.bloom_fbo_a = None
        self.bloom_tex_b = None
        self.bloom_fbo_b = None
        self.hud_tex = None
        self._build_framebuffers(self.width, self.height)

    def _release_framebuffers(self) -> None:
        for obj in (
            self.scene_fbo,
            self.scene_tex,
            self.bloom_fbo_a,
            self.bloom_tex_a,
            self.bloom_fbo_b,
            self.bloom_tex_b,
            self.hud_tex,
        ):
            if obj is not None:
                obj.release()

    def _build_framebuffers(self, width: int, height: int) -> None:
        self._release_framebuffers()
        self.width = max(1, width)
        self.height = max(1, height)

        # HDR scene FBO (16-bit float per channel for smooth bloom)
        self.scene_tex = self.ctx.texture((self.width, self.height), 4, dtype="f2")
        self.scene_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.scene_tex.repeat_x = False
        self.scene_tex.repeat_y = False
        self.scene_fbo = self.ctx.framebuffer(color_attachments=[self.scene_tex])

        # Half-resolution bloom ping-pong FBOs
        bw = max(2, self.width // 2)
        bh = max(2, self.height // 2)
        self.bloom_tex_a = self.ctx.texture((bw, bh), 4, dtype="f2")
        self.bloom_tex_a.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.bloom_tex_a.repeat_x = False
        self.bloom_tex_a.repeat_y = False
        self.bloom_fbo_a = self.ctx.framebuffer(color_attachments=[self.bloom_tex_a])

        self.bloom_tex_b = self.ctx.texture((bw, bh), 4, dtype="f2")
        self.bloom_tex_b.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.bloom_tex_b.repeat_x = False
        self.bloom_tex_b.repeat_y = False
        self.bloom_fbo_b = self.ctx.framebuffer(color_attachments=[self.bloom_tex_b])

        # HUD RGBA8 texture
        self.hud_tex = self.ctx.texture((self.width, self.height), 4)
        self.hud_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.hud_tex.repeat_x = False
        self.hud_tex.repeat_y = False

    def resize(self, width: int, height: int) -> None:
        if width > 0 and height > 0 and (width != self.width or height != self.height):
            self._build_framebuffers(width, height)

    def begin_scene(
        self,
        cam: Camera,
        time_sec: float,
        hyperflux: float,
        gravity_wells: list[tuple[float, float, float, float]],
        arena_half: tuple[float, float] = (ARENA_HALF_W, ARENA_HALF_H),
    ) -> None:
        """Bind HDR Scene FBO and draw the procedural space & gravity-warped grid."""
        self.scene_fbo.use()
        self.ctx.viewport = (0, 0, self.width, self.height)
        self.ctx.disable(moderngl.BLEND)
        self.ctx.clear(0.015, 0.022, 0.05, 1.0)

        self.bg_prog["u_cam_pos"].value = (cam.render_x, cam.render_y)
        self.bg_prog["u_cam_zoom"].value = cam.zoom
        self.bg_prog["u_aspect"].value = cam.aspect
        self.bg_prog["u_view_h"].value = CAMERA_VIEW_H
        self.bg_prog["u_time"].value = time_sec
        self.bg_prog["u_arena_half"].value = arena_half
        self.bg_prog["u_hyperflux"].value = hyperflux

        wells = list(gravity_wells[:12])
        wcount = len(wells)
        while len(wells) < 12:
            wells.append((0.0, 0.0, 0.0, 1.0))
        self.bg_prog["u_well_count"].value = wcount
        self.bg_prog["u_wells"].value = wells

        self.bg_vao.render(moderngl.TRIANGLE_STRIP)

        # Configure camera uniforms for geometry & particle passes
        for prog in (self.geo_prog, self.particle_prog):
            prog["u_cam_pos"].value = (cam.render_x, cam.render_y)
            prog["u_cam_zoom"].value = cam.zoom
            prog["u_aspect"].value = cam.aspect
            prog["u_view_h"].value = CAMERA_VIEW_H

    def finish_and_present(self, cam: Camera, hud_surface: pygame.Surface | None) -> None:
        """Run separable Gaussian bloom, ACES filmic composite + shockwaves, and HUD overlay."""
        self.ctx.disable(moderngl.BLEND)

        if self.bloom_strength > 0.01:
            bw, bh = self.bloom_tex_a.size
            self.ctx.viewport = (0, 0, bw, bh)

            # Bright pass
            self.bloom_fbo_a.use()
            self.scene_tex.use(location=0)
            self.bright_prog["u_tex"].value = 0
            self.bright_prog["u_threshold"].value = 0.78
            self.bright_vao.render(moderngl.TRIANGLE_STRIP)

            # 2 iterations of separable 9-tap Gaussian blur
            self.blur_prog["u_tex"].value = 0
            for scale in (1.0, 2.2):
                # Horizontal
                self.bloom_fbo_b.use()
                self.bloom_tex_a.use(location=0)
                self.blur_prog["u_dir"].value = (scale / bw, 0.0)
                self.blur_vao.render(moderngl.TRIANGLE_STRIP)

                # Vertical
                self.bloom_fbo_a.use()
                self.bloom_tex_b.use(location=0)
                self.blur_prog["u_dir"].value = (0.0, scale / bh)
                self.blur_vao.render(moderngl.TRIANGLE_STRIP)
        else:
            self.bloom_fbo_a.use()
            self.ctx.clear(0.0, 0.0, 0.0, 1.0)

        # Final composite to screen
        self.ctx.screen.use()
        self.ctx.viewport = (0, 0, self.width, self.height)
        self.scene_tex.use(location=0)
        self.bloom_tex_a.use(location=1)

        self.composite_prog["u_scene"].value = 0
        self.composite_prog["u_bloom"].value = 1
        self.composite_prog["u_bloom_strength"].value = max(0.0, float(self.bloom_strength))
        self.composite_prog["u_aspect"].value = cam.aspect
        self.composite_prog["u_aberration"].value = cam.aberration
        self.composite_prog["u_damage_flash"].value = cam.damage_flash

        wcount, waves = cam.get_shader_shockwaves()
        self.composite_prog["u_wave_count"].value = wcount
        self.composite_prog["u_waves"].value = waves

        self.composite_vao.render(moderngl.TRIANGLE_STRIP)

        # Crisp vector HUD overlay (post-tonemap, post-bloom)
        if hud_surface is not None:
            raw = pygame.image.tobytes(hud_surface, "RGBA", False)
            self.hud_tex.write(raw)
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            self.hud_tex.use(location=0)
            self.hud_prog["u_hud"].value = 0
            self.hud_vao.render(moderngl.TRIANGLE_STRIP)
            self.ctx.disable(moderngl.BLEND)

    def release(self) -> None:
        self._release_framebuffers()
        self.quad_vbo.release()
        self.ctx.release()
