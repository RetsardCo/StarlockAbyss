"""Procedural Multi-Orbit Space Dungeon Generator (+Y UP coordinate space!).

Inspired by Soul Knight (5 stages X-1..X-5 per biome with connected rooms & warp portals)
and Hades (long multi-wave chamber gauntlets + mid-planet Mini-Boss before the Final Boss):
- Orbit 1 (X-1): Outer Approach -> Warp Exit
- Orbit 2 (X-2): Debris Gauntlet -> Warp Exit
- Orbit 3 (X-3): Vanguard Ring -> MINI-BOSS CHAMBER -> Warp Exit
- Orbit 4 (X-4): Inner Perimeter -> Warp Exit
- Orbit 5 (X-5): Planetary Core -> GRAND SECTOR BOSS ARENA

N = (0, +1) -> Top of screen (+ARENA_HALF_H)
S = (0, -1) -> Bottom of screen (-ARENA_HALF_H)
E = (+1, 0) -> Right of screen (+ARENA_HALF_W)
W = (-1, 0) -> Left of screen (-ARENA_HALF_W)
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from src.game.data import ENEMY_TYPES, SECTORS

DIRS = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}

ORBIT_NAMES = {
    1: "OUTER APPROACH",
    2: "DEBRIS GAUNTLET",
    3: "VANGUARD RING",
    4: "INNER PERIMETER",
    5: "PLANETARY CORE",
}


@dataclass
class DungeonRoom:
    gx: int
    gy: int
    room_type: str  # START, COMBAT, ELITE, TREASURE, ANOMALY, WARP_EXIT, MINIBOSS, BOSS
    doors: dict[str, tuple[int, int]] = field(default_factory=dict)
    visited: bool = False
    cleared: bool = False
    squad: list[str] = field(default_factory=list)
    waves: list[list[str]] = field(default_factory=list)
    threat_budget: int = 0


class SpaceDungeon:
    def __init__(self, sector_idx: int, seed: int | None = None, orbit: int = 1, total_orbits: int = 5) -> None:
        self.sector_idx = max(0, min(len(SECTORS) - 1, sector_idx))
        self.sector = SECTORS[self.sector_idx]
        self.seed = seed
        self.rng = random.Random(seed) if seed is not None else random
        self.orbit = max(1, orbit)
        self.total_orbits = max(1, total_orbits)
        self.rooms: dict[tuple[int, int], DungeonRoom] = {}
        self.current_coord: tuple[int, int] = (0, 0)
        self._generate()

    @property
    def orbit_code(self) -> str:
        return f"{self.sector_idx + 1}-{self.orbit}"

    @property
    def orbit_name(self) -> str:
        return ORBIT_NAMES.get(self.orbit, f"ORBIT {self.orbit}")

    def advance_orbit(self) -> bool:
        """Advance to the next Orbit on this planet and generate a fresh connected chamber grid."""
        if self.orbit >= self.total_orbits:
            return False
        self.orbit += 1
        self.rooms.clear()
        self.current_coord = (0, 0)
        self._generate()
        return True

    def _generate(self) -> None:
        # 7 to 10 rooms per Orbit (35-45 rooms total across 5 Orbits!)
        base_rooms = max(7, min(10, self.sector["rooms"] + (1 if self.orbit in (2, 4) else 0)))
        coords: list[tuple[int, int]] = [(0, 0)]
        occupied = {(0, 0)}

        attempts = 0
        while len(coords) < base_rooms and attempts < 260:
            attempts += 1
            # Bias slightly toward expanding outward so the map has real depth before the exit/boss!
            if self.rng.random() < 0.62:
                bx, by = coords[-1]
            else:
                bx, by = self.rng.choice(coords)
            dx, dy = self.rng.choice(list(DIRS.values()))
            nx, ny = bx + dx, by + dy
            if (nx, ny) not in occupied:
                occupied.add((nx, ny))
                coords.append((nx, ny))

        # Furthest room from (0,0) becomes BOSS (Orbit 5), MINIBOSS (Orbit 3), or WARP_EXIT (Orbits 1, 2, 4)
        far_coord = max(coords[1:], key=lambda c: abs(c[0]) + abs(c[1]))
        if self.orbit >= self.total_orbits:
            far_type = "BOSS"
        elif self.orbit == 3:
            far_type = "MINIBOSS"
        else:
            far_type = "WARP_EXIT"

        remaining = [c for c in coords if c not in ((0, 0), far_coord)]
        self.rng.shuffle(remaining)

        treasure_coord = remaining.pop(0) if remaining and self.orbit in (1, 3, 5) else None
        anomaly_coord = remaining.pop(0) if remaining and self.orbit in (2, 4) else None
        elite_coord = remaining.pop(0) if remaining else None
        elite_coord_2 = remaining.pop(0) if len(remaining) >= 3 and self.orbit >= 3 else None

        for c in coords:
            if c == (0, 0):
                rtype = "START"
            elif c == far_coord:
                rtype = far_type
            elif c == treasure_coord:
                rtype = "TREASURE"
            elif c == anomaly_coord:
                rtype = "ANOMALY"
            elif c in (elite_coord, elite_coord_2):
                rtype = "ELITE"
            else:
                rtype = "COMBAT"

            dist = abs(c[0]) + abs(c[1])
            orbit_bonus = (self.orbit - 1) * 4
            budget = self.sector["base_budget"] + orbit_bonus + dist * 2
            if rtype == "ELITE":
                budget += 7
            elif rtype == "WARP_EXIT":
                budget += 6

            room = DungeonRoom(gx=c[0], gy=c[1], room_type=rtype, threat_budget=budget)
            if rtype == "START":
                room.visited = True
                room.cleared = True
            elif rtype in ("COMBAT", "ELITE", "WARP_EXIT"):
                # Multi-wave Hades-style chamber ambushes!
                w1 = self._plan_squad(budget)
                w2_budget = max(6, int(budget * (0.90 if rtype in ("ELITE", "WARP_EXIT") else 0.78)))
                w2 = self._plan_squad(w2_budget)
                room.squad = list(w1)
                room.waves = [w1, w2]
            self.rooms[c] = room

        # Link adjacent rooms
        for (x, y), room in self.rooms.items():
            for dname, (dx, dy) in DIRS.items():
                nc = (x + dx, y + dy)
                if nc in self.rooms:
                    room.doors[dname] = nc

    def _plan_squad(self, budget: int) -> list[str]:
        """Threat-Budget Encounter Director: spawns each planet's native inhabitants
        and guarantees progressive introduction of the planet's signature enemy."""
        native_ids = self.sector.get("native_enemies")
        intro_id = self.sector.get("intro_enemy")
        if native_ids:
            eligible = [
                (k, ENEMY_TYPES[k]["cost"]) for k in native_ids
                if k in ENEMY_TYPES
            ]
        else:
            eligible = [
                (k, v["cost"]) for k, v in ENEMY_TYPES.items()
                if v["min_sec"] <= self.sector_idx
            ]
        squad: list[str] = []
        rem = max(5, budget)

        # Guarantee at least one appearance of the planet's introduced enemy if it fits
        if intro_id and intro_id in ENEMY_TYPES and ENEMY_TYPES[intro_id]["cost"] <= rem:
            squad.append(intro_id)
            rem -= ENEMY_TYPES[intro_id]["cost"]

        safety = 0
        while rem > 0 and safety < 48:
            safety += 1
            choices = [(k, c) for k, c in eligible if c <= rem]
            if not choices:
                break
            weights = [2.2 if k == intro_id else 1.0 for k, _ in choices]
            k, c = self.rng.choices(choices, weights=weights, k=1)[0]
            squad.append(k)
            rem -= c
        return squad

    @property
    def current_room(self) -> DungeonRoom:
        return self.rooms[self.current_coord]

    def open_door_types(self) -> dict[str, str]:
        """Returns {dir_name: destination_room_type} for current room."""
        room = self.current_room
        return {d: self.rooms[nc].room_type for d, nc in room.doors.items()}

    def move(self, direction: str) -> DungeonRoom | None:
        room = self.current_room
        if direction not in room.doors:
            return None
        self.current_coord = room.doors[direction]
        new_room = self.current_room
        new_room.visited = True
        return new_room
