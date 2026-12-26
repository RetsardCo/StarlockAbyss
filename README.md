# SOLAR DRIFT

An OpenGL 3.3 Core + `pygame-ce` arcade twin-stick space action roguelite with a custom multi-pass HDR Bloom, Gravity-Warped Tactical Grid, Real-Time Shockwave Refraction, Instanced GPU SDF Particle Engine, and Procedural Stereo Synthwave Audio.

## How to Run
```bash
python run_game.py
```

## Controls
- **Move**: `W A S D` or `Arrow Keys`
- **Aim & Fire**: `Mouse` + `Left Click` (or press `F` to toggle Auto-Fire)
- **Phase Dash (i-frames + Graze)**: `Space` or `Right Click`
- **Solar Nova (Overdrive)**: `E` or `Q` or `Middle Click` when Overdrive reaches 100%
- **Upgrade Draft Selection**: Click a card or press `1`, `2`, `3`
- **Pause / Settings**: `Esc` or `P`
- **Fullscreen Toggle**: `F11`
- **Quick Redeploy (Game Over)**: `R`

## Highlights
- **OpenGL 3.3 Core HDR Pipeline (`moderngl`)**: Procedural 3-layer starfield, solar nebula, real-time gravity-warped grid, separable 9-tap Gaussian Bloom, ACES filmic tone mapping, impact chromatic aberration, and real-time radial shockwave distortion.
- **Instanced GPU Particle System**: Up to 4,096 vectorized SDF particles rendered in a single instanced draw call.
- **Graze Slow-Mo & Solar Nova**: Phase-dash through enemy fire for micro-time dilation, dash refund, and Overdrive charge; unleash Solar Nova to vaporize all enemy bullets into magnetized gold crystals and enter Hyperflux.
- **9 Stackable Roguelite Upgrades**: Heliox Split, Rail Piercer, Ricochet Prism, Seeker Salvo (homing missiles), Arc Conduit (chain lightning), Phase Discharge (EMP dash), Orbital Aegis Drones, Overclock Drive, and Solar Lattice.
- **2 Multi-Phase Bosses**: *Helios Warden* (4 destructible orbiting shield pylons + Core Meltdown) and *Eclipse Seraph* (teleporting dash-slashes + overdrive volleys).
- **Procedural Stereo Audio**: Synthesized at startup with `numpy` — zero external audio assets required.
