"""Procedural Connected-Room Space Dungeon Generator (+Y UP coordinate space!).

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


@dataclass
class DungeonRoom:
    gx: int
    gy: int
    room_type: str  # START, COMBAT, ELITE, TREASURE, BOSS
    doors: dict[str, tuple[int, int]] = field(default_factory=dict)
    visited: bool = False
    cleared: bool = False
    squad: list[str] = field(default_factory=list)
    threat_budget: int = 0


class SpaceDungeon:
    def __init__(self, sector_idx: int, seed: int | None = None) -> None:
        self.sector_idx = max(0, min(len(SECTORS) - 1, sector_idx))
        self.sector = SECTORS[self.sector_idx]
        self.rng = random.Random(seed) if seed is not None else random
        self.rooms: dict[tuple[int, int], DungeonRoom] = {}
        self.current_coord: tuple[int, int] = (0, 0)
        self._generate()

    def _generate(self) -> None:
        target_rooms = self.sector["rooms"]
        coords: list[tuple[int, int]] = [(0, 0)]
        occupied = {(0, 0)}

        attempts = 0
        while len(coords) < target_rooms and attempts < 200:
            attempts += 1
            bx, by = self.rng.choice(coords)
            dx, dy = self.rng.choice(list(DIRS.values()))
            nx, ny = bx + dx, by + dy
            if (nx, ny) not in occupied:
                occupied.add((nx, ny))
                coords.append((nx, ny))

        # Furthest room from (0,0) becomes BOSS
        boss_coord = max(coords[1:], key=lambda c: abs(c[0]) + abs(c[1]))
        remaining = [c for c in coords if c not in ((0, 0), boss_coord)]
        self.rng.shuffle(remaining)

        treasure_coord = remaining.pop(0) if remaining else None
        elite_coord = remaining.pop(0) if remaining else None
        anomaly_coord = remaining.pop(0) if len(remaining) >= 2 else None

        for c in coords:
            if c == (0, 0):
                rtype = "START"
            elif c == boss_coord:
                rtype = "BOSS"
            elif c == treasure_coord:
                rtype = "TREASURE"
            elif c == elite_coord:
                rtype = "ELITE"
            elif c == anomaly_coord:
                rtype = "ANOMALY"
            else:
                rtype = "COMBAT"

            dist = abs(c[0]) + abs(c[1])
            budget = self.sector["base_budget"] + dist * 2 + (5 if rtype == "ELITE" else 0)
            room = DungeonRoom(gx=c[0], gy=c[1], room_type=rtype, threat_budget=budget)
            if rtype == "START":
                room.visited = True
                room.cleared = True
            elif rtype in ("COMBAT", "ELITE"):
                room.squad = self._plan_squad(budget)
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
        rem = max(4, budget)

        # Guarantee at least one appearance of the planet's introduced enemy if it fits
        if intro_id and intro_id in ENEMY_TYPES and ENEMY_TYPES[intro_id]["cost"] <= rem:
            squad.append(intro_id)
            rem -= ENEMY_TYPES[intro_id]["cost"]

        safety = 0
        while rem > 0 and safety < 40:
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
