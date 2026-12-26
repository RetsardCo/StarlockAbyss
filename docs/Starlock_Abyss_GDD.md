# STARLOCK ABYSS — Game Design Document (GDD)

**Version:** 2.6 (Living Document)  
**Project Start Date:** September 1, 2026  
**Last Updated:** December 27, 2026  
**Engine / Stack:** Python 3.13, `pygame-ce 2.5.8`, ModernGL 3.3 Core (HDR Bloom), Procedural + Custom Audio  
**Genre:** Neon-Vector Twin-Stick Bullet-Hell Space Roguelite (Solo, 2–4P Co-Op, 1v1–3v3 PVP)

## 1. Document Control & Revision History
| Version | Date | Milestone | Summary of Changes |
| --- | --- | --- | --- |
| v0.1 | September 5, 2026 | Concept & Core Pillar Lock | Initial high-concept pitch, twin-stick neon-vector prototype, and ModernGL 3.3 HDR bloom pipeline. |
| v0.5 | September 28, 2026 | Combat & 12-Sector Campaign | Implemented 14 enemy archetypes, 5 multi-phase Sovereign Bosses, 41 tactical modules, and difficulty tiers. |
| v1.0 | October 24, 2026 | Anchorage Hub & Meta-Progression | Added interactive Anchorage Hub, Engineering Foundry, Constellation Skill Tree, Relics, and 12h rotating banners. |
| v1.5 | November 19, 2026 | Multiplayer Co-Op & Endless Abyss | Built 2-4P LAN/WAN UDP Co-Op, P1-P4 aura brackets, infinite Endless Abyss loops, and Sovereign Hunt. |
| v2.0 | December 12, 2026 | PVP Arena & Firing Range | Added 1v1/2v2/3v3 PVP Arena (BO3/BO5/BO7, Bans, Lv5 final-round scaling), Hub Firing Range Dummy, and roaming NPCs. |
| v2.6 | December 27, 2026 | Polish, Cinematics & Audio Loader | Added Refit/Skill/Warp cinematics, L4D2-style Co-Op MVP rankings, PVP winner podium, and custom Foley/BGM loader. |

## 2. Executive Summary & Design Pillars
Starlock Abyss is a high-speed, neon-vector bullet-hell space roguelite built on a custom ModernGL 3.3 Core HDR bloom pipeline. Pilots launch from the interactive **Anchorage Hub** into 12 planetary sectors, multi-phase Sovereign Boss hunts, infinite Endless Abyss loops, 2–4 player LAN Co-Op raids, and competitive 1v1/2v2/3v3 PVP arenas.

### Core Design Pillars
- **Icon-First Visual Clarity:** Minimal text clutter; every rule, module, ship role, and stat communicates through crisp geometric vector icons and color-coded HDR cues.
- **Tactile Game Feel & Cinematics:** Every player action triggers immediate visual and audio feedback—click ripples, hover cues, laser refit scans, constellation skill surges, and hyperspace warp drops.
- **Deep Build-Crafting & Replayability:** 41 tactical modules (weapons, passives, risk-reward pacts, and boss signature drops), permanent Relics, a Constellation Skill Tree, and 12 difficulty/arena modifiers.
- **Cooperative & Competitive Social Play:** 2–4P LAN Co-Op with P1–P4 color-coded locator brackets and Left 4 Dead 2–style post-run MVP rankings, paired with configurable 1v1–3v3 PVP Arena matches.

## 3. Core Gameplay Loop & Controls
1. **Prepare in Anchorage Hub:** Test live DPS on the South Firing Range Training Dummy, refit ship parts/paints/skins in the Engineering Foundry, unlock permanent perks in the Constellation Skill Tree, and equip Relics.
2. **Deploy via Warp Portal:** Fly into one of the four North Portals (Campaign Gate, Sovereign Hunt, Endless Abyss, or PVP Arena) to trigger a letterboxed Hyperspace Warp Drop cinematic.
3. **Fight & Draft:** Clear enemy rooms, manage weapon heat with Active Vent (`R`), dodge bullet curtains with Phase Dash (`SPACE`/`RMB`), and draft tactical modules between waves.
4. **Conquer & Extract:** Defeat Orbit-3 Vanguard Semi-Bosses and 3-Bar Sovereign Final Bosses to earn Aether Shards, Celestial Cores, and Boss Signature Modules, then review MVP & squad performance rankings.

### Control Scheme
| Input | Action | Context |
| --- | --- | --- |
| W / A / S / D | Omnidirectional Thruster Movement (+Y Up) | Hub, Combat, PVP |
| Mouse Aim | 360-Degree Precision Turret Reticle | Hub Firing Range, Combat, PVP |
| Left Click (Hold) | Fire Primary Weapons & Auto-Trigger Modules | Hub Firing Range, Combat, PVP |
| Space / Right Click | Phase Dash (Invulnerability Frames + Trail) | Combat, PVP |
| R | Active Heat Vent (Perfect Vent clears nearby bullets) | Combat |
| Q / E | Trigger Ship Ultimate Overdrive / Interact with Hub Station | Combat / Anchorage Hub |
| ESC | Open Settings / Pause Overlay | Global |

## 4. Game Modes & Competitive Systems
### 4.1 12-Sector Campaign
Twelve handcrafted planetary sectors featuring unique environmental modifiers (Low Drag, High Gravity, Overdrive, Singularity, Time Shear, Apocalypse) across four difficulty tiers: `EASY`, `MEDIUM`, `HARD`, and `DEMONIC`.

| Code | Sector Name | Planet Style | Environmental Modifier |
| --- | --- | --- | --- |
| SECTOR I | AURUM RING | RINGED | LOW DRAG |
| SECTOR II | CRYSTAL TIDE | ICE | HIGH GRAV |
| SECTOR III | CINDER FORGE | MAGMA | OVERDRIVE |
| SECTOR IV | SABLE HORIZON | VOID | SINGULARITY |
| SECTOR V | NEBULA DRIFT | NEBULA | ZERO-G SLIP |
| SECTOR VI | IRON BASTION | BASTION | HEAVY ARMOR |
| SECTOR VII | VOLT TEMPEST | STORM | ION STORM |
| SECTOR VIII | CRIMSON RIFT | CRIMSON | BLOOD TIDE |
| SECTOR IX | CHRONO VAULT | CHRONO | TIME SHEAR |
| SECTOR X | OBSIDIAN MAW | MAW | VOID WELL |
| SECTOR XI | ASTRAL SPIRE | PRISM | PRISM FLUX |
| SECTOR XII | OMEGA ORRERY | OMEGA | APOCALYPSE |

### 4.2 Sovereign Hunt (Boss Rush)
Direct high-intensity encounters against multi-phase Sovereign Bosses. Available in Solo and 2–4P Co-Op with end-of-run MVP awards and squad rankings.

### 4.3 Endless Abyss
Infinite loop progression (`Combat Room -> Vanguard Semi-Boss -> Loop-N Simultaneous Final Bosses`) where players keep their entire accumulated module build intact as enemy scaling and simultaneous boss counts escalate.

### 4.4 2–4P LAN Co-Op & L4D2-Style MVP Rankings
- **P1–P4 Visual Distinction:** Each pilot renders a bold color-coded outer glow aura, 4 rotating corner locator brackets (`Cyan`, `Emerald Mint`, `Solar Gold`, `Crimson Rose`), and floating `P1–P4` tags so players never lose track of their ship in chaotic waves.
- **Post-Run Squad Scorecard:** Displays `#1 MVP` Gold Crown, ranks `#2–#4`, role awards (`BOSS SLAYER`, `SHARPSHOOTER`, `VANGUARD`), kills, and total score after Sovereign Hunt and Endless runs.

### 4.5 Competitive PVP Arena (1v1, 2v2, 3v3)
- **Team Sizes & Networking:** Supports `1v1`, `2v2`, and `3v3` matches over LAN/WAN/Hotspot UDP (port `7779`) or against Ace Bot squads.
- **Configurable Match Rules:** Best-of rounds (`BO3`, `BO5`, `BO7`) with automatic module level scaling guaranteed to reach **Lv 5 MAX** on the deciding final round; optional Module Bans; optional round timer (`INF`, `60s`, `90s`, `120s`); Bounded Room (4 cover pillars) vs. Open Space arena toggle.
- **Tiebreaker Rule:** If both teams finish a timed round with equal or full HP, victory is decided by **Total Damage Dealt**.
- **Winner Celebration Cinematic & Scorecard:** Rotating golden sunbeams, rising sparks, hovering champion ship podium, `#1 MVP` crown, all equipped module icons with levels, and full combat statistics (`ROUNDS`, `DMG GIVEN`, `DMG TAKEN`, `HEALED`, `HITS`).

## 5. Anchorage Hub & Interactive World
Inspired by *Soul Knight*'s living lobby, Anchorage Hub is a playable station where players fly freely between facilities:
- **North Portals (4):** Sovereign Hunt, Campaign Gate, Endless Abyss, and PVP Arena.
- **South Firing Range:** Interactive Training Dummy with live `[LMB]` weapon testing, hit flash/recoil, floating damage numbers, and a live 3-second DPS telemetry pill.
- **5 Roaming Station NPCs/Drones:** `WRENCH-07`, `ASTRAL-9`, `CARGO-3`, `RANGE-01`, and `ACE-WING` patrolling waypoints with welding/scanning beams, sparks, and proximity speech barks.
- **Station Facilities:** Engineering Foundry, Constellation Skill Tree, Relic Vault, Observatory Codex, and Central Atrium Aether Reactor Core.

## 6. Playable Starfighter Roster
Starlock Abyss features **22 playable starfighters** across five tactical roles (Striker, Bulwark/Aegis, Interceptor, Artillery, Support/Specialist), with a crisp Solid White filled hull default and unlockable `WIREFRAME` skin.

| Ship Name | Role | Rarity | Base HP | Speed | Signature Passive |
| --- | --- | --- | --- | --- | --- |
| VEX-09 CLOCKBREAKER | CHRONO | RARE | 116 | 342.0 | CHRONO GRAZE |
| KESTREL-IV VIPER | INTERCEPTOR | RARE | 100 | 384.0 | SLIPSTREAM |
| BASTION-VII AEGIS | FORTRESS | RARE | 158 | 300.0 | AEGIS CAPACITOR |
| DART-02 NEEDLE | INTERCEPTOR | RARE | 98 | 392.0 | AFTERIMAGE DART |
| GLINT-01 LANCER | ARTILLERY | RARE | 108 | 346.0 | PIERCE LENS |
| ANVIL-05 TITAN | FORTRESS | RARE | 166 | 292.0 | REACTIVE ARMOR |
| VECTOR-07 DRIFT | CHRONO | RARE | 110 | 372.0 | PHASE THRUST |
| SCOUT-10 SEEKER | CARRIER | RARE | 112 | 358.0 | SALVAGE RADAR |
| SERAPH-XII PRISM | ARTILLERY | RARE | 122 | 342.0 | PRISMATIC SPLIT |
| SPARK-04 TESLA | ARC | RARE | 124 | 352.0 | ARC CONDUIT |
| PULSE-08 SONIC | BREAKER | RARE | 142 | 332.0 | SHOCKWAVE RIM |
| HIVE-06 SWARM | CARRIER | RARE | 136 | 338.0 | DRONE HANGAR |
| PRISM-11 MIRAGE | ARTILLERY | RARE | 120 | 354.0 | REFRACT ECHO |
| TEMPEST-14 GALE | ARC | RARE | 126 | 376.0 | STORM SURGE |
| WARDEN-16 CITADEL | FORTRESS | RARE | 174 | 308.0 | BULWARK CORE |
| SOLARIS-00 VALKYRIE | SOLAR | RARE | 144 | 366.0 | CORONAL EMBERS |
| UMBRA-IX PHANTOM | VOID | RARE | 126 | 388.0 | PHASE ECHO |
| MANTIS-03 REAPER | ASSASSIN | RARE | 120 | 392.0 | EXECUTION BLADE |
| ORRERY-PRIME | ARCHITECT | RARE | 140 | 362.0 | ORBITAL RESONANCE |
| HYPERION-OMEGA | SOLAR | RARE | 154 | 372.0 | STARFORGE CROWN |
| AEGIS-PRIME | VANGUARD | RARE | 240 | 318.0 | CITADEL BULWARK |
| CHRONOS-ZERO | SUPPORT | RARE | 190 | 355.0 | CHRONO REPAIR |

## 7. Progression, Modules & Meta Systems
- **Tactical Modules (41 Total):** 16 Weapons, 16 Passives, 4 Risk-Reward Pacts, and 5 Boss-Drop Signature Modules.
- **Constellation Skill Tree (97 Nodes):** Interactive select-then-confirm star map preventing accidental purchases, complete with Constellation Surge edge-pulse and starburst unlock animations.
- **Relic Vault (24 Relics):** Equipable passive artifacts spanning Common through Mythic tiers.
- **Engineering Foundry:** Upgrade Chassis, Engine, and Weapon parts, apply Neon Paints, and swap Ship Skins—each triggering bespoke laser-scan, plasma-coat, or dual-weld cutscene animations.
- **12-Hour Rotating Banners:** Local-currency Celestial Core wish banners plus shard-exclusive milestone vessels.

## 8. Enemy Fleet & Sovereign Boss Bestiary
Fourteen distinct hostile archetypes (Swarmer, Striker, Sniper, Carrier, Aegis, Stalker, Mortar, Splitter, Suppressor, Sentinel, Artillery, Phantom Blink, Mine Layer, Aegis Medic) lead up to five multi-phase Sovereign Bosses with 3-bar rainbow final-phase overdrive.

| Boss Name | Title | Base HP | Score Value | Phase Mechanics |
| --- | --- | --- | --- | --- |
| HELIOS SENTINEL | EMPRESS OF THE SOLAR RING | 4,200 | 3,500 | 3-Bar Multi-Phase + Rainbow Overdrive Final Bar |
| CRYO LEVIATHAN | SOVEREIGN OF FROZEN PRISMS | 6,800 | 5,200 | 3-Bar Multi-Phase + Rainbow Overdrive Final Bar |
| KRONOS TITAN | ARCHITECT OF TIME SHEAR | 8,600 | 7,000 | 3-Bar Multi-Phase + Rainbow Overdrive Final Bar |
| SERAPHIM SOVEREIGN | HARBINGER OF ASTRAL LANCES | 10,800 | 8,800 | 3-Bar Multi-Phase + Rainbow Overdrive Final Bar |
| THE ARCHIVIST PRIME | CALAMITY OF THE SABLE VOID | 13,500 | 12,000 | 3-Bar Multi-Phase + Rainbow Overdrive Final Bar |

## 9. Technical Architecture, Art & Audio Pipeline
- **Rendering Engine:** Custom ModernGL 3.3 Core 2D HDR pipeline (`GLPipeline` + `Renderer2D`) with multi-pass Gaussian bloom, additive neon glow buffers, dynamic shockwaves, and procedural starfields.
- **UI Architecture:** Curved Endless Space 2–inspired Orbital Arc Main Menu over live attract combat; icon-first modal panels with hover SFX and click ripple VFX.
- **Audio Pipeline:** Procedural NumPy/Pygame synth SFX engine (`SoundEngine`) paired with a non-blocking streaming BGM engine (`pygame.mixer.music`) that auto-discovers numbered playlists (`hub_1..3`, `combat_1..3`, `boss`, `pvp`), shuffles without back-to-back repeats, and smoothly fades across state transitions (`Hub <-> Combat <-> Boss <-> PVP`).
- **Networking:** Lightweight UDP state-sync (`LocalCoopSession` and `PvpNetSession`) for zero-cost LAN/Hotspot play.

## 10. Hollow Sovereign Exo-Rig (Endgame Dry Dock)
- **Planet 10 Unlock & Drop Gate:** The **EXO-RIG BAY** in Anchorage Hub remains locked until **Planet 10 (`SECTOR X — OBSIDIAN MAW`, sector index `9`)** is cleared. Bosses drop **zero** Exo-Rig parts before Planet 10 is cleared.
- **10-Part Blueprint Assembly (LDoE-Style):** Once unlocked, Final Bosses across Campaign, Sovereign Hunt, and Endless Abyss drop parts scaling with difficulty (`EASY` < `MEDIUM` < `HARD` < `DEMONIC`) plus soft/hard pity on the two `1/1` Mythic parts:
  - `30/30` Alloy Bolts, `10/10` Gyro Bearings, `20/20` Reactor Pistons, `10/10` Aether Wiring, `2/2` Vector Thrusters, `20/20` Void Seals, `30/30` Titanium Scrap, `1/1` Neural Core, `1/1` Sovereign Cell, and `4/4` Module Pods -> glowing gold **FINALIZE EXO-RIG**.
- **Hollow Visuals & Identical Hitbox:** Attaches to any owned ship as a translucent neon-vector outer frame and wing pylons while preserving P1–P4 brackets and keeping **`player.radius` 100% unchanged**.
- **Modular Loadout & Sovereign Boss Skill Chips:** Customizable across **Frame Core** (`Hollow Aegis`, `Hollow Striker`, `Hollow Phantom`), **Wing Ordnance** (`Arc Pylons`, `Nova Rails`, `Aegis Vanes`), **Thruster Pack** (`Ion Halo`, `Blink Jets`, `Vector Boost`), and **1 Boss-Dropped Sovereign Skill Chip** (`Helios Corona`, `Cryo Maelstrom`, `Kronos Rail-Lance`, `Seraph Aegis Pulse`, `Archivist Singularity`).
- **Temporary Combat Shatter & Automatic Base Repair:** Absorbs incoming hits via its own **Structural Integrity** bar before ship HP. Reaching `0` triggers **EXO-RIG SHATTER** (temporarily destroyed for the rest of the run, stripping bonus stats and boss skill); returning to Anchorage Hub automatically repairs it to **100%**.

## 11. Production Schedule & Milestones (Sep – Dec 2026)
| Milestone | Target Window | Status | Key Deliverables |
| --- | --- | --- | --- |
| M1 — Pre-Production & Engine Core | Sep 1 – Sep 20, 2026 | Completed | ModernGL 3.3 Core HDR pipeline, 60fps twin-stick physics, procedural audio synthesizer. |
| M2 — Vertical Slice & Bosses | Sep 21 – Oct 15, 2026 | Completed | First 4 Sectors, 5 Sovereign Bosses with 3-bar rainbow phase transitions, tactical module draft. |
| M3 — Meta-Progression & Hub | Oct 16 – Nov 10, 2026 | Completed | Anchorage Hub, Foundry skins/paints/parts, Constellation Skill Tree, Relics, 12h Gacha banners. |
| M4 — Multiplayer & Competitive PVP | Nov 11 – Dec 10, 2026 | Completed | 2-4P LAN Co-Op, Endless Abyss infinite loops, 1v1/2v2/3v3 PVP Arena, L4D2 & PVP scorecards. |
| M5 — Polish, VFX & GDD Lock | Dec 11 – Dec 27, 2026 | Completed | Orbital Arc Main Menu, Firing Range & NPCs, Refit/Skill/Warp cinematics, Hollow Sovereign Exo-Rig, Dynamic Shuffled BGM, full QA & GDD v2.7. |
| M6 — Live-Ops & Online Relay | Jan 2027 (Planned) | Planned | Online relay matchmaking (Supabase + EOS P2P / WebRTC), Android port optimization, seasonal events. |
