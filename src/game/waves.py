"""Wave director: escalating combat pacing, telegraphed spawns, and boss encounters."""

from __future__ import annotations

import math
import random

from src.config import ARENA_HALF_H, ARENA_HALF_W
from src.game.entities import SpawnTelegraph


class WaveDirector:
    def __init__(self) -> None:
        self.wave = 0
        self.pending_spawns: list[tuple[float, str]] = []  # (delay_sec, kind)
        self.spawn_clock = 0.0
        self.boss_wave = False
        self.wave_banner_timer = 0.0
        self.wave_banner_title = ""
        self.wave_banner_sub = ""

    def reset(self) -> None:
        self.wave = 0
        self.pending_spawns.clear()
        self.spawn_clock = 0.0
        self.boss_wave = False
        self.wave_banner_timer = 0.0

    def start_next_wave(self) -> tuple[bool, str]:
        """Queue enemy formations for the next wave. Returns (is_boss_wave, banner_title)."""
        self.wave += 1
        self.pending_spawns.clear()
        self.spawn_clock = 0.0
        self.boss_wave = (self.wave % 3 == 0)

        w = self.wave
        if self.boss_wave:
            if (w // 3) % 2 == 1:
                self.pending_spawns.append((0.4, "boss_helios"))
                self.wave_banner_title = f"WAVE {w:02d}  //  HELIOS WARDEN"
                self.wave_banner_sub = "DESTROY THE ORBITING SHIELD PYLONS TO EXPOSE THE CORE"
            else:
                self.pending_spawns.append((0.4, "boss_eclipse"))
                self.wave_banner_title = f"WAVE {w:02d}  //  ECLIPSE SERAPH"
                self.wave_banner_sub = "WATCH THE TELEPORT TELEGRAPHS AND PHASE-DASH THROUGH"
            # Periodic light escort mites during boss fight
            for i in range(4 + w // 2):
                self.pending_spawns.append((4.5 + i * 3.8, "mite"))
        else:
            self.wave_banner_title = f"SECTOR WAVE {w:02d}"
            self.wave_banner_sub = self._subtitle_for_wave(w)
            self._populate_standard_wave(w)

        self.wave_banner_timer = 2.8
        return self.boss_wave, self.wave_banner_title

    def _subtitle_for_wave(self, w: int) -> str:
        if w == 1:
            return "INTERCEPTOR ONLINE  //  GRAZE BULLETS WITH SPACE TO CHARGE NOVA"
        if w == 2:
            return "LANCER SNIPERS & BULWARK SHIELDS DETECTED"
        if w == 4:
            return "SINGULARITY VORTEX CORES WARPING SECTOR SPACE"
        if w == 5:
            return "HEAVY COMBINED ASSAULT  //  PREPARE FOR SERAPH"
        return "OVERCLOCKED HOSTILE SWARM DETECTED"

    def _populate_standard_wave(self, w: int) -> None:
        t = 0.35
        if w == 1:
            for _ in range(7):
                self.pending_spawns.append((t, "mite"))
                t += 0.35
            self.pending_spawns.append((2.4, "prism"))
            for _ in range(5):
                self.pending_spawns.append((4.2 + random.uniform(0.0, 1.2), "mite"))
            return

        if w == 2:
            for i in range(6):
                self.pending_spawns.append((0.4 + i * 0.3, "mite"))
            for i in range(2):
                self.pending_spawns.append((2.0 + i * 0.7, "lancer"))
            for i in range(2):
                self.pending_spawns.append((3.6 + i * 0.8, "bulwark"))
            self.pending_spawns.append((5.2, "prism"))
            for i in range(4):
                self.pending_spawns.append((6.0 + i * 0.35, "mite"))
            return

        # Dynamic budget-based pacing for wave 4+
        budget = 12 + w * 5
        weights: list[tuple[str, int, float]] = [
            ("mite", 1, 0.34),
            ("lancer", 3, 0.22),
            ("bulwark", 3, 0.18),
            ("prism", 3, 0.16),
            ("vortex", 4, 0.14 if w >= 4 else 0.0),
        ]
        kinds = [k for k, _, wt in weights if wt > 0]
        wts = [wt for _, _, wt in weights if wt > 0]
        costs = {k: c for k, c, _ in weights}

        burst_time = 0.4
        while budget > 0:
            batch_size = random.randint(3, 5)
            for _ in range(batch_size):
                if budget <= 0:
                    break
                choice = random.choices(kinds, weights=wts, k=1)[0]
                if costs[choice] > budget:
                    choice = "mite"
                budget -= costs[choice]
                self.pending_spawns.append((burst_time + random.uniform(0.0, 0.7), choice))
            burst_time += max(1.4, 2.5 - w * 0.08)

        self.pending_spawns.sort(key=lambda item: item[0])

    def update(self, dt: float, player_x: float, player_y: float) -> list[SpawnTelegraph]:
        if self.wave_banner_timer > 0.0:
            self.wave_banner_timer = max(0.0, self.wave_banner_timer - dt)

        if not self.pending_spawns:
            return []

        self.spawn_clock += dt
        ready: list[SpawnTelegraph] = []
        remaining: list[tuple[float, str]] = []
        for delay, kind in self.pending_spawns:
            if delay <= self.spawn_clock:
                sx, sy = self._pick_safe_spawn(player_x, player_y, kind)
                scale = 2.2 if kind.startswith("boss_") else 1.0
                dur = 1.25 if kind.startswith("boss_") else 0.85
                ready.append(SpawnTelegraph(x=sx, y=sy, kind=kind, timer=dur, max_timer=dur, scale=scale))
            else:
                remaining.append((delay, kind))
        self.pending_spawns = remaining
        return ready

    def _pick_safe_spawn(self, px: float, py: float, kind: str) -> tuple[float, float]:
        if kind.startswith("boss_"):
            # Spawn boss away from player on opposite side of arena
            bx = -340.0 if px > 0 else 340.0
            by = -180.0 if py > 0 else 180.0
            return bx, by

        margin = 95.0
        for _ in range(18):
            x = random.uniform(-ARENA_HALF_W + margin, ARENA_HALF_W - margin)
            y = random.uniform(-ARENA_HALF_H + margin, ARENA_HALF_H - margin)
            if math.hypot(x - px, y - py) >= 270.0:
                return x, y
        # Fallback opposite corner
        return (-px * 0.65, -py * 0.65)

    @property
    def is_finished_spawning(self) -> bool:
        return len(self.pending_spawns) == 0
