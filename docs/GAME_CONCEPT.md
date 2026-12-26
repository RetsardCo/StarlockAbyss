# SOLAR DRIFT — Game Concept Document

## 1. High Concept
**SOLAR DRIFT** is a high-velocity, OpenGL-accelerated arcade twin-stick space action roguelite built with **pygame-ce** and **ModernGL (OpenGL 3.3 Core)**. You pilot the *Valkyrie-07*, an agile solar-forged interceptor defending an orbital observatory sector against escalating waves of geometric war-machines and multi-phase dreadnought bosses.

The game fuses the kinetic precision of *Geometry Wars* and *Hyper Light Drifter* with roguelite build-crafting (*Hades* / *Nova Drift*) and a custom multi-pass HDR OpenGL rendering pipeline.

---

## 2. Core Design Pillars
1. **Kinetic Mastery (Zero Sluggishness)**: Tight, momentum-respecting thrusters paired with an invulnerable **Phase Dash** that rewards bold play. Dashing *through* enemy projectiles triggers a **Graze Slow-Mo** pulse, siphons Overdrive energy, and refunds dash cooldown.
2. **Readable Spectacle**: High-contrast, authored **Obsidian & Solar-Forge** color theory (deep midnight indigo `#060913`, alabaster gold `#F5E6C8`, molten amber `#FF8A2B`, phase cyan `#38E8FF`, crimson threat `#FF2E5B`). Every enemy attack is clearly telegraphed; friendly vs. hostile silhouettes are unmistakable even during intense bullet storms.
3. **Escalating Build Synergies**: Every cleared wave presents 3 curated ship augmentations (Twin Cannons, Piercing Rails, Ricochet Prisms, Homing Micro-Missiles, Chain Lightning, Phase Nova, Orbital Aegis Drones, Overclock Thrusters, Vampiric Hull) that stack and visibly transform combat.
4. **Tactile Audio-Visual Feedback**: Directional screen shake, micro-hitstop freeze frames, real-time shader shockwave refraction, glowing magnetic flux shards, and procedurally synthesized stereo SFX + dynamic synth soundtrack.

---

## 3. Core Gameplay Loop
1. **Combat Wave**: Survive and clear escalating enemy formations inside an energy-bounded orbital arena.
2. **Risk-Reward Scoring**: Chain kills and graze bullets to push the **Combo Multiplier (x1 → x16)** while magnetizing dropped **Flux Shards**.
3. **Overdrive Nova**: Fill the Overdrive ring through kills and grazes, then trigger **SOLAR NOVA (`E` / `Q`)** to vaporize enemy bullets into gold score crystals and enter a 6-second **HYPERFLUX** fire-rate surge.
4. **Upgrade Draft**: Choose 1 of 3 tactical ship augmentations between waves.
5. **Boss Encounters**: Every 3rd wave pits you against a multi-phase boss (*Helios Warden*, *Eclipse Seraph*, and Overclocked Apex variants in endless waves).

---

## 4. Enemy Roster & Bosses
| Unit | Silhouette | Behavior & Counterplay |
|---|---|---|
| **Mite (Swarmer)** | Crimson dart | Fast flanking arcs; great for chaining combos. |
| **Lancer (Sniper)** | Violet hexagon | Locks a visible targeting beam, charges, then fires a high-speed rail bolt. Dash perpendicular on lock flash. |
| **Bulwark (Aegis)** | Amber armored ring | Rotating directional shield blocks frontal fire; flank with Phase Dash or crack with missiles/lightning. |
| **Vortex (Singularity)** | Cyan/Indigo core | Generates a real-time gravity well that warps the background grid and bends projectiles. |
| **Prism (Splitter)** | Magenta diamond | Fires slow spread orbs and fractures into twin agile shards upon destruction. |
| **BOSS: Helios Warden** | Giant solar core + 4 orbiting pylons | Phase 1: Destructible shield pylons + sweeping plasma lasers. Phase 2: Exposed core meltdown with spiral bullet rings. |
| **BOSS: Eclipse Seraph** | Twin-wing obsidian seraph | Phase 1: Teleporting dash-slashes with shockwaves. Phase 2: Homing void orbs + twin laser volleys. |

---

## 5. Controls
- **Move**: `W A S D` or `Arrow Keys`
- **Aim & Fire**: `Mouse` + `Left Click` (or toggle Auto-Fire with `F`)
- **Phase Dash**: `Space` or `Right Click`
- **Solar Nova (Overdrive)**: `E` or `Q` or `Middle Click`
- **Pause**: `Esc` / `P`
- **Fullscreen**: `F11`
- **Quick Restart**: `R` (on Game Over)
