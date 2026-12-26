# SOLAR DRIFT — Technical Architecture

## 1. Tech Stack
- **Windowing, Input, Audio, & Vector HUD**: `pygame-ce` (SDL2)
- **GPU Rendering & Shaders**: `moderngl` (OpenGL 3.3 Core Profile)
- **Math, Geometry Batching & Procedural Audio DSP**: `numpy`

---

## 2. Multi-Pass OpenGL 3.3 Core Pipeline
To deliver peak visual quality at a locked 60+ FPS on integrated and discrete GPUs alike (tested on Intel Iris Xe OpenGL 3.3 Core):

1. **Pass 0 — Procedural Space & Gravity-Warped Grid (`bg_prog`)**:
   - Fullscreen quad rendered into an HDR `RGBA16F` Scene Framebuffer (`scene_fbo`).
   - Computes layered parallax starfield, subtle solar nebula glow, and an interactive tactical grid whose vertices/UVs bend in real time around up to **12 active gravity/explosion wells** passed via uniforms.
2. **Pass 1 — Batched HDR Vector & Glow Geometry (`geo_prog` + `particle_prog`)**:
   - All ships, bosses, shields, laser beams, arena walls, and telegraphs are tessellated into a single dynamic float32 VBO (`(x, y, r, g, b, a)` with HDR colors > `1.0` for emissive bloom) and drawn in **1–2 batched draw calls**.
   - **Instanced GPU Particle System**: Up to **4,096 active particles** (sparks, thruster plumes, shock rings, crystal shards, afterimages) rendered in a single `render(instances=N)` call using a procedural soft-radial / diamond SDF fragment shader.
3. **Pass 2 & 3 — Separable Dual-Pass Gaussian Bloom (`bright_prog` + `blur_prog`)**:
   - Downsampled half-res `RGBA16F` ping-pong FBOs (`bloom_fbo_a`, `bloom_fbo_b`).
   - Extracts HDR luminance above threshold, then runs 2 iterations of separable 9-tap Gaussian blur (H + V).
4. **Pass 4 — Final Composite & Screen-Space Distortion (`composite_prog`)**:
   - Combines `scene_tex` + `bloom_tex` with **ACES Filmic Tone Mapping**.
   - Applies real-time **radial shockwave UV refraction** for up to **6 simultaneous shockwaves** (dashes, explosions, boss phase shifts).
   - Adds impact-driven **Chromatic Aberration** and subtle atmospheric **Vignette**.
5. **Pass 5 — Crisp Vector HUD Overlay (`hud_prog`)**:
   - Rendered cleanly to an RGBA `pygame.Surface` using anti-aliased `pygame.draw` primitives and custom geometric vector icons (zero emoji icons), uploaded to a GPU texture only when dirty or at HUD cadence, and alpha-composited *after* tone-mapping/bloom so text and meters stay razor-sharp.

---

## 3. Module Architecture
- `src/config.py`: Display resolution, physics constants, HDR color palette, tuning knobs, and save file path.
- `src/engine/shaders.py`: GLSL 330 Core shader source strings (background warp grid, HDR batched geometry, instanced SDF particles, bright-pass, Gaussian blur, ACES composite + shockwaves, HUD overlay).
- `src/engine/gl_context.py`: ModernGL context, FBO lifecycle, resize handling, post-processing pipeline orchestration.
- `src/engine/renderer.py`: High-throughput `numpy`-backed geometry batcher (polygons, thick glowing lines, arcs, rings, beams) and instanced particle pool.
- `src/engine/camera.py`: Smooth world-to-NDC transform, trauma-based directional screen shake, hitstop freeze timer, and graze time-dilation scalar.
- `src/engine/audio.py`: Procedural 44.1kHz stereo `numpy` synthesizer generating all SFX and a seamless looping ambient-synthwave music track.
- `src/game/entities.py`: Dataclasses and behaviors for Player, Enemies, Bosses, Projectiles, Missiles, Orbital Drones, Lightning Arcs, and Flux Shards.
- `src/game/upgrades.py`: 9 distinct stackable roguelite upgrades with synergy hooks and custom vector icon drawers.
- `src/game/waves.py`: Wave director with dynamic enemy budgets, spawn telegraphs, and Boss encounters (Wave 3, 6, 9...).
- `src/game/world.py`: Fixed-timestep game simulation, spatial collision checks, graze/combo engine, particle/shockwave emitters, and persistent high score manager.
- `src/game/hud.py`: Title screen, in-game HUD, boss health bar, upgrade draft modal, pause overlay, settings panel, and Game Over summary.
- `src/main.py`: Top-level state machine (`TITLE`, `PLAYING`, `UPGRADE`, `PAUSED`, `GAME_OVER`), input routing, and main loop.
