"""Roguelite upgrade catalog and custom vector icon renderer (zero emojis)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from src.config import HUD_CRIMSON, HUD_CYAN, HUD_EMERALD, HUD_GOLD


@dataclass(frozen=True)
class UpgradeDef:
    id: str
    name: str
    tag: str
    description: str
    max_rank: int
    accent: tuple[int, int, int]


UPGRADES: list[UpgradeDef] = [
    UpgradeDef(
        id="twin_cannons",
        name="HELIOX SPLIT",
        tag="WEAPON",
        description="+1 parallel solar bolt per volley & +12% fire rate.",
        max_rank=4,
        accent=HUD_GOLD,
    ),
    UpgradeDef(
        id="rail_piercer",
        name="RAIL PIERCER",
        tag="WEAPON",
        description="Bolts pierce +1 enemy, fly +22% faster & deal +22% dmg.",
        max_rank=4,
        accent=HUD_CYAN,
    ),
    UpgradeDef(
        id="ricochet_prism",
        name="RICOCHET PRISM",
        tag="WEAPON",
        description="Shots ricochet off arena walls & hulls (+1 bounce, +15% dmg).",
        max_rank=3,
        accent=(235, 110, 255),
    ),
    UpgradeDef(
        id="homing_missiles",
        name="SEEKER SALVO",
        tag="ORDNANCE",
        description="Auto-launches homing micro-missiles every 1.5s (+2 per rank).",
        max_rank=4,
        accent=(255, 140, 66),
    ),
    UpgradeDef(
        id="chain_lightning",
        name="ARC CONDUIT",
        tag="ENERGY",
        description="Hits arc high-voltage lightning to nearby foes (+2 jumps).",
        max_rank=4,
        accent=(110, 215, 255),
    ),
    UpgradeDef(
        id="phase_nova",
        name="PHASE DISCHARGE",
        tag="MOBILITY",
        description="Phase Dash unleashes an EMP blast that clears nearby bullets.",
        max_rank=3,
        accent=HUD_CYAN,
    ),
    UpgradeDef(
        id="aegis_drones",
        name="ORBITAL AEGIS",
        tag="DEFENSE",
        description="Deploys an autonomous orbiting sentinel that shoots & blocks.",
        max_rank=3,
        accent=HUD_EMERALD,
    ),
    UpgradeDef(
        id="overclock",
        name="OVERCLOCK DRIVE",
        tag="MOBILITY",
        description="+16% speed, -18% dash cooldown & +28% Overdrive gain.",
        max_rank=4,
        accent=HUD_GOLD,
    ),
    UpgradeDef(
        id="solar_hull",
        name="SOLAR LATTICE",
        tag="SURVIVAL",
        description="Repairs +2 Hull, +1 Max Shield charge & +14% fire rate.",
        max_rank=4,
        accent=HUD_EMERALD,
    ),
]

UPGRADE_BY_ID: dict[str, UpgradeDef] = {u.id: u for u in UPGRADES}


def roll_upgrade_choices(current_ranks: dict[str, int], count: int = 3) -> list[UpgradeDef]:
    """Select `count` distinct eligible upgrades not yet at max rank."""
    pool = [u for u in UPGRADES if current_ranks.get(u.id, 0) < u.max_rank]
    if len(pool) <= count:
        return pool
    return random.sample(pool, count)


def draw_upgrade_icon(
    surf: pygame.Surface,
    upgrade_id: str,
    cx: int,
    cy: int,
    r: int,
    color: tuple[int, int, int],
) -> None:
    """Draw a crisp geometric vector emblem for each upgrade card."""
    # Outer subtle hexagon frame
    hex_pts = [
        (cx + int(math.cos(math.radians(60 * i - 30)) * r), cy + int(math.sin(math.radians(60 * i - 30)) * r))
        for i in range(6)
    ]
    pygame.draw.polygon(surf, (*color, 35), hex_pts)
    pygame.draw.polygon(surf, (*color, 210), hex_pts, 2)

    s = int(r * 0.56)
    if upgrade_id == "twin_cannons":
        for dx in (-s // 2, 0, s // 2):
            pygame.draw.line(surf, color, (cx + dx, cy + s), (cx + dx, cy - s), 3)
            pygame.draw.circle(surf, (255, 255, 255), (cx + dx, cy - s), 2)
    elif upgrade_id == "rail_piercer":
        pygame.draw.line(surf, color, (cx - s, cy + s // 2), (cx + s, cy - s // 2), 3)
        pygame.draw.polygon(
            surf, color, [(cx + s + 3, cy - s // 2 - 2), (cx + s - 9, cy - s // 2 - 6), (cx + s - 5, cy - s // 2 + 5)]
        )
        pygame.draw.circle(surf, color, (cx, cy), s // 2, 2)
    elif upgrade_id == "ricochet_prism":
        pts = [(cx - s, cy + s // 2), (cx, cy - s // 2), (cx + s, cy + s // 3)]
        pygame.draw.lines(surf, color, False, pts, 3)
        pygame.draw.polygon(surf, color, [(cx, cy - s // 2 - 6), (cx + 6, cy - s // 2), (cx, cy - s // 2 + 6), (cx - 6, cy - s // 2)])
    elif upgrade_id == "homing_missiles":
        pygame.draw.polygon(surf, color, [(cx, cy - s), (cx + s // 2, cy + s // 2), (cx, cy + s // 5), (cx - s // 2, cy + s // 2)], 2)
        pygame.draw.circle(surf, color, (cx, cy - s // 4), 3)
    elif upgrade_id == "chain_lightning":
        bolt = [(cx + 4, cy - s), (cx - 7, cy - 1), (cx + 3, cy + 1), (cx - 6, cy + s)]
        pygame.draw.lines(surf, color, False, bolt, 3)
    elif upgrade_id == "phase_nova":
        pygame.draw.circle(surf, color, (cx, cy), int(s * 0.85), 2)
        pygame.draw.circle(surf, color, (cx, cy), int(s * 0.42), 2)
        for i in range(4):
            a = i * math.pi * 0.5
            pygame.draw.line(
                surf,
                color,
                (cx + int(math.cos(a) * s * 0.5), cy + int(math.sin(a) * s * 0.5)),
                (cx + int(math.cos(a) * s * 1.05), cy + int(math.sin(a) * s * 1.05)),
                2,
            )
    elif upgrade_id == "aegis_drones":
        pygame.draw.circle(surf, color, (cx, cy), int(s * 0.72), 2)
        for i in range(3):
            a = math.radians(i * 120 - 90)
            px = cx + int(math.cos(a) * s * 0.72)
            py = cy + int(math.sin(a) * s * 0.72)
            pygame.draw.circle(surf, (255, 255, 255), (px, py), 4)
    elif upgrade_id == "overclock":
        for dy in (-6, 2, 10):
            pts = [(cx - s // 2, cy + dy), (cx, cy + dy - 8), (cx + s // 2, cy + dy)]
            pygame.draw.lines(surf, color, False, pts, 3)
    elif upgrade_id == "solar_hull":
        pygame.draw.rect(surf, color, (cx - 3, cy - s // 2 - 2, 6, s + 4))
        pygame.draw.rect(surf, color, (cx - s // 2 - 2, cy - 3, s + 4, 6))
    else:
        pygame.draw.circle(surf, HUD_CRIMSON, (cx, cy), s // 2, 2)
