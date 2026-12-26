# SOLAR DRIFT — Production Roadmap

## Phase 1: Foundation & Design Docs
- [x] Verify local `pygame-ce`, `moderngl`, `numpy`, and OpenGL 3.3 Core GPU support.
- [x] Author `docs/GAME_CONCEPT.md`, `docs/ARCHITECTURE.md`, and `docs/ROADMAP.md`.

## Phase 2: OpenGL 3.3 Core Rendering & Audio Engine
- [x] Implement `src/config.py` (palette, constants, arena geometry, persistence helpers).
- [x] Implement `src/engine/shaders.py` (all GLSL 330 Core shaders: warped nebula/grid, HDR geometry, instanced SDF particles, separable bloom, ACES composite + shockwaves, HUD overlay).
- [x] Implement `src/engine/gl_context.py` (FBO pipeline, resize support, post-process passes).
- [x] Implement `src/engine/renderer.py` (numpy-batched 2D HDR vector geometry & instanced particle system).
- [x] Implement `src/engine/camera.py` (arena camera, trauma screen shake, hitstop, time dilation).
- [x] Implement `src/engine/audio.py` (procedural stereo SFX & looping synthwave soundtrack).

## Phase 3: Gameplay Core, AI, Upgrades & Bosses
- [x] Implement `src/game/upgrades.py` (9 stackable roguelite augmentations + custom vector icons).
- [x] Implement `src/game/entities.py` (Player, 5 distinct enemy classes, 2 multi-phase bosses, bullets, missiles, drones, flux shards).
- [x] Implement `src/game/waves.py` (wave director, spawn telegraphs, boss scheduling, endless scaling).
- [x] Implement `src/game/world.py` (combat simulation, graze slow-mo, combo multiplier, chain lightning, Solar Nova, high-score persistence).

## Phase 4: Vector HUD, Menus & Main Loop
- [x] Implement `src/game/hud.py` (crisp anti-aliased HUD, title screen, upgrade cards, boss bar, pause/settings, game-over summary).
- [x] Implement `src/main.py`, `run_game.py`, `requirements.txt`, and `README.md`.

## Phase 5: Verification, Headless Shader/Smoke Testing & Visual Polish
- [x] Compile-verify all GLSL 330 Core shaders against the local Intel Iris Xe OpenGL 3.3 context.
- [x] Run automated multi-frame simulation + OpenGL render verification (Title, Playing, Combat, Boss, Upgrade Draft, Game Over) and capture real rendered screenshots to inspect visually.
- [x] Fix any visual, balance, or performance issues until locked 60 FPS and zero runtime errors.
- [x] Launch the finished game for the user!
