"""Complete game data catalog for STARLOCK ABYSS.

Contains:
- 6 Tiered Gacha Ships (R / SR / SSR) with rarer rates & deliberate base fire rates
- 5 Hill-Climb Visual Ship Parts (Lv 1..5) with steeper progression grind
- 24 Equippable Relics (8 Core / 8 Tactical / 8 Aux) across Common/Rare/Epic/Mythic
- 60-Node Vast Draggable Constellation Skill Tree (6 Branches + 6 Merge Keystones)
- 4 Planetary Sectors with tougher threat budgets & rarer Starlight Cores
- 10 Enemy Archetypes + 3 Grand Multi-Phase Bullet-Hell Bosses
- 20 Tactical Modules (10 Weapons + 10 Passives) + 10 Survivor.io Weapon Evolutions
"""
from __future__ import annotations

import math
import random
import time

# ===========================================================================
# 1. TWELVE HORIZONTALLY BALANCED SHIPS (SOUL KNIGHT DIRECT UNLOCK + WINGMATES)
# ===========================================================================
SHIP_PAINTS: dict[str, dict] = {
    "default":           {"id": "default",           "name": "FACTORY",     "rarity": "BASE", "hull_hdr": None,                "trim_hdr": None,                "core_hdr": None,                "trim_ui": (185, 198, 224), "core_ui": (120, 215, 255)},
    "cyber_cyan":        {"id": "cyber_cyan",        "name": "CYBER CYAN",  "rarity": "R",    "hull_hdr": (0.08, 0.16, 0.24),  "trim_hdr": (0.38, 2.35, 2.80),  "core_hdr": (2.30, 2.85, 2.95),  "trim_ui": (72, 232, 255),  "core_ui": (225, 250, 255)},
    "solar_gold":        {"id": "solar_gold",        "name": "SOLAR GOLD",  "rarity": "R",    "hull_hdr": (0.24, 0.17, 0.08),  "trim_hdr": (2.65, 1.95, 0.35),  "core_hdr": (2.90, 2.65, 1.65),  "trim_ui": (255, 204, 72),  "core_ui": (255, 246, 198)},
    "nova_coral":        {"id": "nova_coral",        "name": "NOVA CORAL",  "rarity": "R",    "hull_hdr": (0.22, 0.08, 0.14),  "trim_hdr": (2.75, 0.72, 0.62),  "core_hdr": (2.95, 1.95, 1.10),  "trim_ui": (255, 118, 108), "core_ui": (255, 218, 165)},
    "crimson_overdrive": {"id": "crimson_overdrive", "name": "CRIMSON",     "rarity": "SR",   "hull_hdr": (0.22, 0.06, 0.09),  "trim_hdr": (2.85, 0.32, 0.48),  "core_hdr": (2.95, 1.65, 0.45),  "trim_ui": (255, 68, 96),   "core_ui": (255, 185, 92)},
    "void_magenta":      {"id": "void_magenta",      "name": "VOID MAGENTA","rarity": "SR",   "hull_hdr": (0.14, 0.05, 0.22),  "trim_hdr": (2.45, 0.45, 2.85),  "core_hdr": (0.75, 2.45, 2.95),  "trim_ui": (232, 92, 255),  "core_ui": (120, 240, 255)},
    "emerald_pulse":     {"id": "emerald_pulse",     "name": "EMERALD",     "rarity": "SR",   "hull_hdr": (0.06, 0.19, 0.14),  "trim_hdr": (0.38, 2.65, 1.55),  "core_hdr": (2.25, 2.90, 1.15),  "trim_ui": (74, 248, 164),  "core_ui": (218, 255, 145)},
    "ghost_white":       {"id": "ghost_white",       "name": "PHANTOM WHITE","rarity": "SSR", "hull_hdr": (0.22, 0.24, 0.30),  "trim_hdr": (2.75, 2.82, 2.95),  "core_hdr": (1.25, 2.45, 2.95),  "trim_ui": (242, 248, 255), "core_ui": (135, 232, 255)},
}
PAINT_ORDER = list(SHIP_PAINTS.keys())

SHIP_SKINS: dict[str, dict] = {
    "standard":  {"id": "standard",  "name": "SOLID WHITE", "rarity": "BASE", "desc": "Luminous solid white plated chassis"},
    "wireframe": {"id": "wireframe", "name": "WIREFRAME",   "rarity": "BASE", "desc": "Classic hollow neon vector wireframe"},
    "valkyrie":  {"id": "valkyrie",  "name": "VALKYRIE",    "rarity": "SR",   "desc": "Swept halo wings + prism chevrons"},
    "archivist": {"id": "archivist", "name": "ARCHIVIST",   "rarity": "SSR",  "desc": "Rotating astrolabe rings + star sigils"},
}
SKIN_ORDER = list(SHIP_SKINS.keys())

WINGMATE_ROLE_BONUSES: dict[str, tuple[str, dict]] = {
    "CHRONO":      ("+5% Ult Charge",  {"ult_charge": 0.05}),
    "INTERCEPTOR": ("+4% Speed",       {"speed_mul": 0.04}),
    "FORTRESS":    ("+10 Max HP",      {"max_hp": 10.0}),
    "ARTILLERY":   ("+4% Weapon Dmg",  {"damage_mul": 0.04}),
    "SOLAR":       ("+4% Ability Pwr", {"ability_pwr": 0.04}),
    "VOID":        ("+3% Crit Rate",   {"crit": 0.03}),
    "ARC":         ("+4% Fire Rate",   {"fire_rate_mul": 0.04}),
    "BREAKER":     ("+6% Boss Dmg",    {"boss_dmg_mul": 0.06}),
    "CARRIER":     ("+8% Magnet",      {"magnet_mul": 0.08}),
    "ASSASSIN":    ("+3% Crit Rate",   {"crit": 0.03}),
    "ARCHITECT":   ("+4% Luck",        {"luck": 0.04}),
}

# ===========================================================================
# 1B. TWENTY GENSHIN-TIERED PLAYABLE SHIPS (3-STAR R / 4-STAR SR / 5-STAR SSR)
# ===========================================================================
SHIPS: dict[str, dict] = {
    # --- 3-STAR (R) STANDARD FLEET (8 SHIPS) ---
    "vex_09": {
        "id": "vex_09", "name": "VEX-09 CLOCKBREAKER", "short": "VEX-09", "tier": "R", "rarity_stars": 3, "role": "CHRONO",
        "hp": 116, "speed": 342.0, "damage": 17.5, "fire_rate": 3.5, "crit": 0.13,
        "passive_name": "CHRONO GRAZE", "passive_short": "2x Graze Ult + Bullet Slow",
        "ult_name": "CHRONO FRACTURE", "ult_short": "3.0s Time Freeze + Nova",
        "accent_hdr": (2.15, 1.55, 0.42), "core_hdr": (0.55, 1.95, 2.55),
    },
    "kestrel_iv": {
        "id": "kestrel_iv", "name": "KESTREL-IV VIPER", "short": "KESTREL-IV", "tier": "R", "rarity_stars": 3, "role": "INTERCEPTOR",
        "hp": 100, "speed": 384.0, "damage": 16.0, "fire_rate": 4.3, "crit": 0.15,
        "passive_name": "SLIPSTREAM", "passive_short": "+25% Dmg & ROF at Max Spd",
        "ult_name": "OVERDRIVE BARRAGE", "ult_short": "4.5s Hyper-Fire + Zero Heat",
        "accent_hdr": (2.40, 0.55, 0.42), "core_hdr": (2.55, 1.45, 0.35),
    },
    "bastion_vii": {
        "id": "bastion_vii", "name": "BASTION-VII AEGIS", "short": "BASTION-VII", "tier": "R", "rarity_stars": 3, "role": "FORTRESS",
        "hp": 158, "speed": 300.0, "damage": 19.5, "fire_rate": 3.0, "crit": 0.10,
        "passive_name": "AEGIS CAPACITOR", "passive_short": "Auto-Shield every 10s",
        "ult_name": "AEGIS REFLECTION", "ult_short": "+2 Shield & Reflect Bullets",
        "accent_hdr": (0.35, 2.35, 1.45), "core_hdr": (2.35, 1.90, 0.42),
    },
    "dart_02": {
        "id": "dart_02", "name": "DART-02 NEEDLE", "short": "DART-02", "tier": "R", "rarity_stars": 3, "role": "INTERCEPTOR",
        "hp": 98, "speed": 392.0, "damage": 15.5, "fire_rate": 4.5, "crit": 0.17,
        "passive_name": "AFTERIMAGE DART", "passive_short": "Dash Fires 3 Crit Piercers",
        "ult_name": "NEEDLE VOLLEY", "ult_short": "20-Dart Fan + Reset Dash",
        "accent_hdr": (0.42, 2.45, 2.85), "core_hdr": (2.85, 2.85, 2.95),
    },
    "glint_01": {
        "id": "glint_01", "name": "GLINT-01 LANCER", "short": "GLINT-01", "tier": "R", "rarity_stars": 3, "role": "ARTILLERY",
        "hp": 108, "speed": 346.0, "damage": 18.5, "fire_rate": 3.4, "crit": 0.15,
        "passive_name": "PIERCE LENS", "passive_short": "+1 Pierce, 4th Shot Rail",
        "ult_name": "RAIL SPEAR", "ult_short": "7-Beam Piercing Rail Fan",
        "accent_hdr": (0.65, 2.15, 2.75), "core_hdr": (2.70, 2.70, 2.95),
    },
    "anvil_05": {
        "id": "anvil_05", "name": "ANVIL-05 TITAN", "short": "ANVIL-05", "tier": "R", "rarity_stars": 3, "role": "FORTRESS",
        "hp": 166, "speed": 292.0, "damage": 21.0, "fire_rate": 2.9, "crit": 0.09,
        "passive_name": "REACTIVE ARMOR", "passive_short": "+15% Armor & Dash Slam AoE",
        "ult_name": "SEISMIC NOVA", "ult_short": "+2 Shield + Twin Quake Ring",
        "accent_hdr": (2.35, 1.35, 0.42), "core_hdr": (2.80, 1.95, 0.55),
    },
    "vector_07": {
        "id": "vector_07", "name": "VECTOR-07 DRIFT", "short": "VECTOR-07", "tier": "R", "rarity_stars": 3, "role": "CHRONO",
        "hp": 110, "speed": 372.0, "damage": 16.5, "fire_rate": 4.0, "crit": 0.14,
        "passive_name": "PHASE THRUST", "passive_short": "-25% Dash CD & Dash Surge",
        "ult_name": "DRIFT BARRAGE", "ult_short": "4.0s Hyper-Drift + Side Bolts",
        "accent_hdr": (0.38, 2.40, 2.15), "core_hdr": (2.10, 2.85, 2.55),
    },
    "scout_10": {
        "id": "scout_10", "name": "SCOUT-10 SEEKER", "short": "SCOUT-10", "tier": "R", "rarity_stars": 3, "role": "CARRIER",
        "hp": 112, "speed": 358.0, "damage": 16.0, "fire_rate": 3.8, "crit": 0.14,
        "passive_name": "SALVAGE RADAR", "passive_short": "+30% Mag, 6th Shot Seeker",
        "ult_name": "SEEKER POD", "ult_short": "10 Homing Cluster Missiles",
        "accent_hdr": (0.55, 2.35, 1.25), "core_hdr": (2.45, 2.65, 0.85),
    },

    # --- 4-STAR (SR) FEATURED RATE-UP FLEET (7 SHIPS) ---
    "seraph_xii": {
        "id": "seraph_xii", "name": "SERAPH-XII PRISM", "short": "SERAPH-XII", "tier": "SR", "rarity_stars": 4, "role": "ARTILLERY",
        "hp": 122, "speed": 342.0, "damage": 20.5, "fire_rate": 3.5, "crit": 0.17,
        "passive_name": "PRISMATIC SPLIT", "passive_short": "3rd Shot Splits x3 Pierce",
        "ult_name": "REFRACTION LANCE", "ult_short": "16-Beam Prismatic Starburst",
        "accent_hdr": (0.48, 2.25, 2.65), "core_hdr": (1.85, 0.95, 2.65),
    },
    "spark_04": {
        "id": "spark_04", "name": "SPARK-04 TESLA", "short": "SPARK-04", "tier": "SR", "rarity_stars": 4, "role": "ARC",
        "hp": 124, "speed": 352.0, "damage": 19.0, "fire_rate": 4.0, "crit": 0.15,
        "passive_name": "ARC CONDUIT", "passive_short": "4th Shot Chains 3 Arcs",
        "ult_name": "STORM OVERLOAD", "ult_short": "12-Target Lightning + EMP",
        "accent_hdr": (0.65, 2.20, 2.95), "core_hdr": (2.65, 2.40, 0.65),
    },
    "pulse_08": {
        "id": "pulse_08", "name": "PULSE-08 SONIC", "short": "PULSE-08", "tier": "SR", "rarity_stars": 4, "role": "BREAKER",
        "hp": 142, "speed": 332.0, "damage": 21.5, "fire_rate": 3.3, "crit": 0.13,
        "passive_name": "SHOCKWAVE RIM", "passive_short": "Kills Detonate Sonic Ring",
        "ult_name": "RESONANCE SHATTER", "ult_short": "Clear Screen + 420px Blast",
        "accent_hdr": (2.65, 0.82, 0.45), "core_hdr": (2.85, 2.20, 0.85),
    },
    "hive_06": {
        "id": "hive_06", "name": "HIVE-06 SWARM", "short": "HIVE-06", "tier": "SR", "rarity_stars": 4, "role": "CARRIER",
        "hp": 136, "speed": 338.0, "damage": 18.5, "fire_rate": 3.7, "crit": 0.14,
        "passive_name": "DRONE HANGAR", "passive_short": "Kills Deploy 2 Seekers",
        "ult_name": "SWARM RELEASE", "ult_short": "16-Drone Homing Blitz",
        "accent_hdr": (0.45, 2.55, 1.35), "core_hdr": (1.95, 2.85, 0.65),
    },
    "prism_11": {
        "id": "prism_11", "name": "PRISM-11 MIRAGE", "short": "PRISM-11", "tier": "SR", "rarity_stars": 4, "role": "ARTILLERY",
        "hp": 120, "speed": 354.0, "damage": 20.0, "fire_rate": 3.8, "crit": 0.18,
        "passive_name": "REFRACT ECHO", "passive_short": "+8% Crit, 5th Shot X-Lance",
        "ult_name": "MIRAGE RING", "ult_short": "14-Beam Star + Prism Well",
        "accent_hdr": (1.95, 0.85, 2.85), "core_hdr": (0.75, 2.45, 2.95),
    },
    "tempest_14": {
        "id": "tempest_14", "name": "TEMPEST-14 GALE", "short": "TEMPEST-14", "tier": "SR", "rarity_stars": 4, "role": "ARC",
        "hp": 126, "speed": 376.0, "damage": 18.8, "fire_rate": 4.3, "crit": 0.16,
        "passive_name": "STORM SURGE", "passive_short": "+12% Spd/ROF & Dash Arc",
        "ult_name": "CYCLONE ARC", "ult_short": "8-Bolt Chain + 3.5s Hyper",
        "accent_hdr": (0.42, 2.55, 2.65), "core_hdr": (2.45, 2.85, 2.95),
    },
    "warden_16": {
        "id": "warden_16", "name": "WARDEN-16 CITADEL", "short": "WARDEN-16", "tier": "SR", "rarity_stars": 4, "role": "FORTRESS",
        "hp": 174, "speed": 308.0, "damage": 22.0, "fire_rate": 3.2, "crit": 0.12,
        "passive_name": "BULWARK CORE", "passive_short": "+2 Start Shield + Auto-Regen",
        "ult_name": "FORTRESS DOME", "ult_short": "+3 Shield + Heal + Clear Nova",
        "accent_hdr": (0.35, 2.45, 1.85), "core_hdr": (2.65, 2.25, 0.65),
    },

    # --- 5-STAR (SSR) LIMITED BANNER LEGENDS (5 SHIPS) ---
    "solaris_00": {
        "id": "solaris_00", "name": "SOLARIS-00 VALKYRIE", "short": "SOLARIS-00", "tier": "SSR", "rarity_stars": 5, "role": "SOLAR",
        "hp": 144, "speed": 366.0, "damage": 23.5, "fire_rate": 3.9, "crit": 0.20,
        "passive_name": "CORONAL EMBERS", "passive_short": "Kills Spawn 2 Solar Seekers",
        "ult_name": "SUPERNOVA DESCENT", "ult_short": "Vortex + Nova + 8 Flares",
        "accent_hdr": (2.65, 1.95, 0.42), "core_hdr": (2.75, 2.60, 2.20),
    },
    "umbra_ix": {
        "id": "umbra_ix", "name": "UMBRA-IX PHANTOM", "short": "UMBRA-IX", "tier": "SSR", "rarity_stars": 5, "role": "VOID",
        "hp": 126, "speed": 388.0, "damage": 22.5, "fire_rate": 3.9, "crit": 0.24,
        "passive_name": "PHASE ECHO", "passive_short": "Dash Void Blast Clears Bullets",
        "ult_name": "ECLIPSE SINGULARITY", "ult_short": "Black Hole + 6 Void Lances",
        "accent_hdr": (1.85, 0.72, 2.75), "core_hdr": (0.55, 2.25, 2.65),
    },
    "mantis_03": {
        "id": "mantis_03", "name": "MANTIS-03 REAPER", "short": "MANTIS-03", "tier": "SSR", "rarity_stars": 5, "role": "ASSASSIN",
        "hp": 120, "speed": 392.0, "damage": 24.0, "fire_rate": 3.8, "crit": 0.26,
        "passive_name": "EXECUTION BLADE", "passive_short": "5th Shot Scythe + Kill Ult",
        "ult_name": "SCYTHE VORTEX", "ult_short": "12-Scythe Spiral + Overcharge",
        "accent_hdr": (2.75, 0.38, 1.25), "core_hdr": (2.85, 0.95, 1.95),
    },
    "orrery_prime": {
        "id": "orrery_prime", "name": "ORRERY-PRIME", "short": "ORRERY-PRIME", "tier": "SSR", "rarity_stars": 5, "role": "ARCHITECT",
        "hp": 140, "speed": 362.0, "damage": 22.5, "fire_rate": 4.0, "crit": 0.21,
        "passive_name": "ORBITAL RESONANCE", "passive_short": "+20% Ult/Luck & Star Pulse",
        "ult_name": "CELESTIAL CONVERGE", "ult_short": "Freeze + Clear + 12-Ray Star",
        "accent_hdr": (2.65, 2.05, 0.72), "core_hdr": (0.72, 2.45, 2.95),
    },
    "hyperion_omega": {
        "id": "hyperion_omega", "name": "HYPERION-OMEGA", "short": "HYPERION-X", "tier": "SSR", "rarity_stars": 5, "role": "SOLAR",
        "hp": 154, "speed": 372.0, "damage": 25.0, "fire_rate": 4.1, "crit": 0.23,
        "passive_name": "STARFORGE CROWN", "passive_short": "+1 Multishot +25% Boss +Heal",
        "ult_name": "SUPERNOVA ECLIPSE", "ult_short": "Freeze + Vortex + 16 Solar Rays",
        "accent_hdr": (2.90, 1.85, 0.45), "core_hdr": (2.95, 2.85, 2.55),
    },
}

SHIP_ORDER = [
    "solaris_00", "umbra_ix", "mantis_03", "orrery_prime", "hyperion_omega",
    "seraph_xii", "spark_04", "pulse_08", "hive_06", "prism_11", "tempest_14", "warden_16",
    "vex_09", "kestrel_iv", "bastion_vii", "dart_02", "glint_01", "anvil_05", "vector_07", "scout_10",
]

GACHA_BANNERS: list[dict] = [
    {"id": "solar",     "name": "SOLAR ASCENSION",   "featured_5": "solaris_00",     "featured_4": ["seraph_xii", "spark_04", "prism_11"],   "col": (255, 204, 72)},
    {"id": "eclipse",   "name": "ECLIPSE HORIZON",   "featured_5": "umbra_ix",       "featured_4": ["pulse_08", "hive_06", "tempest_14"],   "col": (190, 118, 255)},
    {"id": "harvest",   "name": "CRIMSON HARVEST",   "featured_5": "mantis_03",      "featured_4": ["seraph_xii", "tempest_14", "warden_16"],"col": (255, 76, 152)},
    {"id": "orrery",    "name": "CELESTIAL ORRERY",  "featured_5": "orrery_prime",   "featured_4": ["spark_04", "hive_06", "prism_11"],     "col": (72, 232, 255)},
    {"id": "singul",    "name": "OMEGA SINGULARITY", "featured_5": "hyperion_omega", "featured_4": ["pulse_08", "warden_16", "prism_11"],   "col": (255, 168, 62)},
]

GACHA_PITY_SR = 10
GACHA_SOFT_PITY_SSR = 40
GACHA_PITY_SSR = 50
BANNER_ROTATION_HOURS = 12


def get_active_banner_rotation(now_ts: float | None = None) -> tuple[int, int]:
    """Returns (active_banner_index, seconds_remaining) for deterministic 12-hour rotation."""
    ts = time.time() if now_ts is None else now_ts
    period = BANNER_ROTATION_HOURS * 3600
    slot = int(ts // period)
    idx = slot % len(GACHA_BANNERS)
    rem = int(period - (ts % period))
    return idx, rem


def roll_genshin_wish(save_data: dict, banner_idx: int = 0) -> dict:
    """Genshin-style Wish with 4-star 10-pity, 5-star soft/hard pity (40/50), 50/50 guarantee & Star-Up (1★->6★)."""
    banner = GACHA_BANNERS[banner_idx % len(GACHA_BANNERS)]
    pity_sr = save_data.get("gacha_pity_sr", 0) + 1
    pity_ssr = save_data.get("gacha_pity_ssr", 0) + 1
    guaranteed = bool(save_data.get("gacha_guaranteed_5star", False))

    if pity_ssr >= GACHA_PITY_SSR:
        ssr_rate = 1.0
    elif pity_ssr >= GACHA_SOFT_PITY_SSR:
        ssr_rate = min(1.0, 0.012 + (pity_ssr - GACHA_SOFT_PITY_SSR + 1) * 0.085)
    else:
        ssr_rate = 0.012

    sr_rate = 1.0 if pity_sr >= GACHA_PITY_SR else 0.11
    r = random.random()
    if r < ssr_rate:
        tier = "SSR"
        pity_ssr = 0
        pity_sr = 0
    elif r < ssr_rate + sr_rate:
        tier = "SR"
        pity_sr = 0
    else:
        tier = "R"

    save_data["gacha_pity_sr"] = pity_sr
    save_data["gacha_pity_ssr"] = pity_ssr

    won_featured = False
    if tier == "SSR":
        if guaranteed or random.random() < 0.50:
            ship_id = banner["featured_5"]
            save_data["gacha_guaranteed_5star"] = False
            won_featured = True
        else:
            off_pool = [sid for sid, s in SHIPS.items() if s["tier"] == "SSR" and sid != banner["featured_5"]]
            ship_id = random.choice(off_pool) if off_pool else banner["featured_5"]
            save_data["gacha_guaranteed_5star"] = True
    elif tier == "SR":
        if random.random() < 0.55:
            ship_id = random.choice(banner["featured_4"])
            won_featured = True
        else:
            pool = [sid for sid, s in SHIPS.items() if s["tier"] == "SR"]
            ship_id = random.choice(pool)
    else:
        pool = [sid for sid, s in SHIPS.items() if s["tier"] == "R"]
        ship_id = random.choice(pool)

    owned = save_data.setdefault("owned_ships", {})
    is_new = ship_id not in owned
    starglitter_msg = ""
    if is_new:
        owned[ship_id] = {
            "stars": 1,
            "constellation": 0,
            "paint": "default",
            "skin": "standard",
            "parts": {"thrusters": 1, "hull": 1, "core": 1, "weapons": 1, "collector": 1},
        }
        disp = save_data.setdefault("display_ships", ["vex_09"])
        if ship_id not in disp and len(disp) < 6:
            disp.append(ship_id)
        star_lv = 1
        const_lv = 0
    else:
        cur_stars = max(1, int(owned[ship_id].get("stars", 1)))
        if cur_stars < 6:
            star_lv = cur_stars + 1
            const_lv = star_lv - 1
            owned[ship_id]["stars"] = star_lv
            owned[ship_id]["constellation"] = const_lv
        else:
            star_lv = 6
            const_lv = 5
            if tier in ("SR", "SSR"):
                save_data["starlight_cores"] = save_data.get("starlight_cores", 0) + 1
                starglitter_msg = "6-STAR MAX -> +1 CORE"
            else:
                save_data["aetherium"] = save_data.get("aetherium", 0) + 120
                starglitter_msg = "6-STAR MAX -> +120 AETH"

    return {
        "ship_id": ship_id,
        "is_new": is_new,
        "tier": tier,
        "rarity_stars": SHIPS[ship_id]["rarity_stars"],
        "stars": star_lv,
        "constellation": const_lv,
        "won_featured": won_featured,
        "starglitter": starglitter_msg,
    }


def roll_gacha_ship(save_data: dict) -> tuple[str, bool, str]:
    """Compatibility wrapper returning (ship_id, is_new, tier) using Genshin wish logic."""
    res = roll_genshin_wish(save_data, int(save_data.get("gacha_banner_idx", 0)))
    return res["ship_id"], res["is_new"], res["tier"]


def unlock_ship_direct(save_data: dict, ship_id: str) -> tuple[bool, str]:
    return False, "Acquire via Wish Banner"


def roll_cosmetic_fabricator(save_data: dict) -> dict:
    """Craft a random locked Neon Paint or Geometric Skin using Aetherium in Engineering Foundry."""
    unlocked_paints = save_data.setdefault("unlocked_paints", ["default", "cyber_cyan", "solar_gold", "nova_coral"])
    unlocked_skins = save_data.setdefault("unlocked_skins", ["standard", "valkyrie"])
    locked_paints = [pid for pid in PAINT_ORDER if pid not in unlocked_paints]
    locked_skins = [sid for sid in SKIN_ORDER if sid not in unlocked_skins]
    pool: list[tuple[str, str]] = [("paint", pid) for pid in locked_paints] + [("skin", sid) for sid in locked_skins]
    if pool:
        kind, cid = random.choice(pool)
        if kind == "paint":
            unlocked_paints.append(cid)
            p = SHIP_PAINTS[cid]
            return {"kind": "paint", "id": cid, "name": p["name"], "tier": p["rarity"], "is_new": True, "col": p["trim_ui"]}
        unlocked_skins.append(cid)
        sk = SHIP_SKINS[cid]
        return {"kind": "skin", "id": cid, "name": sk["name"], "tier": sk["rarity"], "is_new": True, "col": (255, 204, 72) if sk["rarity"] == "SSR" else (190, 118, 255)}
    return {"kind": "salvage", "id": "all_owned", "name": "ALL COSMETICS OWNED", "tier": "SR", "is_new": False, "col": (72, 232, 255)}


# ===========================================================================
# 2. FIVE HILL-CLIMB VISUAL SHIP PARTS (Lv 1..10, BALANCED PROGRESSION CURVE)
# ===========================================================================
SHIP_PART_MAX_LV: int = 10

SHIP_PARTS: list[dict] = [
    {"id": "thrusters", "name": "THRUSTERS", "stat": "+4% SPD  -3% DASH", "base_cost": 180},
    {"id": "hull", "name": "HULL PLATING", "stat": "+14 HP   +2.5% ARMOR", "base_cost": 200},
    {"id": "core", "name": "CORE REACTOR", "stat": "+6% ULT  +5% PWR", "base_cost": 210},
    {"id": "weapons", "name": "WEAPON RIG", "stat": "+6% DMG  +3% ROF", "base_cost": 230},
    {"id": "collector", "name": "GRAV-COLLECTOR", "stat": "+12% MAG +5% GOLD", "base_cost": 160},
]


def part_upgrade_cost(part_id: str, current_lv: int) -> int:
    base = next((p["base_cost"] for p in SHIP_PARTS if p["id"] == part_id), 200)
    return int(base * 1.15 * (1.42 ** max(0, current_lv - 1)))


# ===========================================================================
# 3. TWENTY-FOUR EQUIPPABLE RELICS (8 CORE / 8 TACTICAL / 8 AUX)
# ===========================================================================
RELICS: dict[str, dict] = {
    # CORE (8)
    "chrono_lens":     {"id": "chrono_lens",     "name": "CHRONO LENS",     "slot": "core", "rarity": "COMMON", "cost": 0,    "stat": "+16% Ult Charge",            "bonus": {"ult_charge": 0.16}},
    "ember_capacitor": {"id": "ember_capacitor", "name": "EMBER CAPACITOR", "slot": "core", "rarity": "COMMON", "cost": 260,  "stat": "+12% Dmg",                   "bonus": {"damage_mul": 0.12}},
    "solar_heart":     {"id": "solar_heart",     "name": "SOLAR HEART",     "slot": "core", "rarity": "RARE",   "cost": 480,  "stat": "+18% Dmg, +8% Crit",         "bonus": {"damage_mul": 0.18, "crit": 0.08}},
    "void_prism":      {"id": "void_prism",      "name": "VOID PRISM",      "slot": "core", "rarity": "RARE",   "cost": 560,  "stat": "+1 Pierce, +12% ROF",        "bonus": {"pierce": 1, "fire_rate_mul": 0.12}},
    "crimson_fang":    {"id": "crimson_fang",    "name": "CRIMSON FANG",    "slot": "core", "rarity": "EPIC",   "cost": 780,  "stat": "+14% Crit, +3% Leech",       "bonus": {"crit": 0.14, "life_steal": 0.03}},
    "pulsar_dynamo":   {"id": "pulsar_dynamo",   "name": "PULSAR DYNAMO",   "slot": "core", "rarity": "EPIC",   "cost": 860,  "stat": "+22% ROF, +18% Ult",         "bonus": {"fire_rate_mul": 0.22, "ult_charge": 0.18}},
    "boss_crown":      {"id": "boss_crown",      "name": "SOVEREIGN CROWN", "slot": "core", "rarity": "MYTHIC", "cost": 1450, "stat": "+30% Boss Dmg, +14% Crit",   "bonus": {"boss_dmg_mul": 0.30, "crit": 0.14}},
    "astral_singul":   {"id": "astral_singul",   "name": "ASTRAL CORE",     "slot": "core", "rarity": "MYTHIC", "cost": 1650, "stat": "+1 Multishot, +15% Dmg",     "bonus": {"multishot": 1, "damage_mul": 0.15}},

    # TACTICAL (8)
    "ion_gyro":        {"id": "ion_gyro",        "name": "ION GYRO",        "slot": "tactical", "rarity": "COMMON", "cost": 240,  "stat": "+10% Speed",                 "bonus": {"speed_mul": 0.10}},
    "phase_coil":      {"id": "phase_coil",      "name": "PHASE COIL",      "slot": "tactical", "rarity": "RARE",   "cost": 420,  "stat": "-20% Dash CD, +10% Spd",     "bonus": {"dash_cd_mul": -0.20, "speed_mul": 0.10}},
    "aegis_matrix":    {"id": "aegis_matrix",    "name": "AEGIS MATRIX",    "slot": "tactical", "rarity": "RARE",   "cost": 460,  "stat": "+1 Shield, +30 HP",          "bonus": {"start_shield": 1, "max_hp": 30}},
    "overclock_chip":  {"id": "overclock_chip",  "name": "OVERCLOCK CHIP",  "slot": "tactical", "rarity": "EPIC",   "cost": 720,  "stat": "+20% ROF, +8% Crit",         "bonus": {"fire_rate_mul": 0.20, "crit": 0.08}},
    "reactive_plate":  {"id": "reactive_plate",  "name": "REACTIVE PLATE",  "slot": "tactical", "rarity": "EPIC",   "cost": 760,  "stat": "+12% Armor, +45 HP",         "bonus": {"armor": 0.12, "max_hp": 45}},
    "mirage_cloak":    {"id": "mirage_cloak",    "name": "MIRAGE CLOAK",    "slot": "tactical", "rarity": "EPIC",   "cost": 820,  "stat": "-25% Dash CD, +1 Shield",    "bonus": {"dash_cd_mul": -0.25, "start_shield": 1}},
    "valkyrie_wing":   {"id": "valkyrie_wing",   "name": "VALKYRIE WING",   "slot": "tactical", "rarity": "MYTHIC", "cost": 1380, "stat": "+18% Spd, +18% Dmg, -15% CD","bonus": {"speed_mul": 0.18, "damage_mul": 0.18, "dash_cd_mul": -0.15}},
    "aegis_citadel":   {"id": "aegis_citadel",   "name": "CITADEL SHELL",   "slot": "tactical", "rarity": "MYTHIC", "cost": 1520, "stat": "+2 Shield, +15% Armor",      "bonus": {"start_shield": 2, "armor": 0.15}},

    # AUX (8)
    "aether_magnet":   {"id": "aether_magnet",   "name": "AETHER MAGNET",   "slot": "aux", "rarity": "COMMON", "cost": 0,    "stat": "+38% Magnet, +12% Gold",     "bonus": {"magnet_mul": 0.38, "gold_mul": 0.12}},
    "nanite_vial":     {"id": "nanite_vial",     "name": "NANITE VIAL",     "slot": "aux", "rarity": "COMMON", "cost": 290,  "stat": "+12 HP per Room Clear",      "bonus": {"room_heal": 12}},
    "star_compass":    {"id": "star_compass",    "name": "STAR COMPASS",    "slot": "aux", "rarity": "RARE",   "cost": 480,  "stat": "+22% EXP, +15% Gold",        "bonus": {"exp_mul": 0.22, "gold_mul": 0.15}},
    "siphon_chalice":  {"id": "siphon_chalice",  "name": "SIPHON CHALICE",  "slot": "aux", "rarity": "RARE",   "cost": 540,  "stat": "+4% Leech, +15 HP",          "bonus": {"life_steal": 0.04, "max_hp": 15}},
    "void_hourglass":  {"id": "void_hourglass",  "name": "VOID HOURGLASS",  "slot": "aux", "rarity": "EPIC",   "cost": 790,  "stat": "+28% Ult Charge, +15% EXP",  "bonus": {"ult_charge": 0.28, "exp_mul": 0.15}},
    "gilded_orrery":   {"id": "gilded_orrery",   "name": "GILDED ORRERY",   "slot": "aux", "rarity": "EPIC",   "cost": 880,  "stat": "+35% Gold, +50% Magnet",     "bonus": {"gold_mul": 0.35, "magnet_mul": 0.50}},
    "phoenix_seed":    {"id": "phoenix_seed",    "name": "PHOENIX SEED",    "slot": "aux", "rarity": "MYTHIC", "cost": 1400, "stat": "+22 Room Heal, +50 HP",      "bonus": {"room_heal": 22, "max_hp": 50}},
    "archivist_eye":   {"id": "archivist_eye",   "name": "ARCHIVIST EYE",   "slot": "aux", "rarity": "MYTHIC", "cost": 1680, "stat": "+25% Boss Dmg, +25% EXP",    "bonus": {"boss_dmg_mul": 0.25, "exp_mul": 0.25}},
}

# ===========================================================================
# 4. 60-NODE VAST DRAGGABLE CONSTELLATION SKILL TREE (6 BRANCHES + 6 MERGES)
# World-space coordinates in [-2.6 .. +2.6] for free panning & zooming!
# ===========================================================================
def _build_vast_skill_tree() -> dict[str, dict]:
    tree: dict[str, dict] = {
        "root_core": {
            "id": "root_core", "name": "ORRERY ORIGIN", "branch": "core", "cost": 0,
            "req": [], "pos": (0.0, 0.0), "stat": "+5% Dmg, +10 HP",
            "bonus": {"damage_mul": 0.05, "max_hp": 10},
        }
    }

    # 6 sprawling radial constellations, 14 nodes each (84 branch nodes + 12 merge keystones + 1 root = 97 nodes!)
    branches = [
        ("ballistics", -30.0, [
            ("POWDER CHARGE",     120,  "+8% Dmg",                 {"damage_mul": 0.08}),
            ("HEAVY CALIBER",     190,  "+10% Dmg",                {"damage_mul": 0.10}),
            ("RAIL RIFLING",      260,  "+1 Pierce",               {"pierce": 1}),
            ("ARMOR BREAKER",     340,  "+14% Boss Dmg",           {"boss_dmg_mul": 0.14}),
            ("HYPER VELOCITY",    420,  "+12% Dmg, +6% ROF",       {"damage_mul": 0.12, "fire_rate_mul": 0.06}),
            ("CONCUSSION SHELL",  520,  "+15% Dmg",                {"damage_mul": 0.15}),
            ("TITAN SLAYER",      640,  "+20% Boss Dmg",           {"boss_dmg_mul": 0.20}),
            ("TWIN BARREL",       780,  "+1 Multishot",            {"multishot": 1}),
            ("SOLAR ANNIHILATOR", 980,  "+22% Dmg, +1 Pierce",     {"damage_mul": 0.22, "pierce": 1}),
            ("SIEGE ORDNANCE",    1120, "+18% Dmg, +15% Vent",     {"damage_mul": 0.18, "vent_pwr": 0.15}),
            ("ORBITAL BREAKER",   1240, "+24% Boss Dmg, +1 Pierce",{"boss_dmg_mul": 0.24, "pierce": 1}),
            ("NOVA PAYLOAD",      1360, "+20% Dmg, +20% Combo",    {"damage_mul": 0.20, "combo_bonus": 0.20}),
            ("TRIPLE SALVO",      1520, "+1 Multishot, +12% Dmg",  {"multishot": 1, "damage_mul": 0.12}),
            ("CATACLYSM CANNON",  1850, "+32% Dmg, +25% Boss",     {"damage_mul": 0.32, "boss_dmg_mul": 0.25}),
        ]),
        ("precision", -90.0, [
            ("LASER SIGHT",       120,  "+6% Crit",                {"crit": 0.06}),
            ("OPTIC LENS",        190,  "+8% Crit",                {"crit": 0.08}),
            ("WEAKPOINT SCAN",    260,  "+10% Boss Dmg",           {"boss_dmg_mul": 0.10}),
            ("DEADEYE LOCK",      340,  "+9% Crit, +6% Dmg",       {"crit": 0.09, "damage_mul": 0.06}),
            ("CRITICAL SURGE",    430,  "+10% Crit",               {"crit": 0.10}),
            ("ASSASSIN PROTOCOL", 540,  "+16% Boss Dmg",           {"boss_dmg_mul": 0.16}),
            ("LETHAL FOCUS",      660,  "+12% Crit, +10% Dmg",     {"crit": 0.12, "damage_mul": 0.10}),
            ("HEARTSEEKER",       800,  "+1 Pierce, +8% Crit",     {"pierce": 1, "crit": 0.08}),
            ("APEX EXECUTIONER",  980,  "+16% Crit, +20% Boss",    {"crit": 0.16, "boss_dmg_mul": 0.20}),
            ("COMBO TARGETING",   1120, "+10% Crit, +25% Combo",   {"crit": 0.10, "combo_bonus": 0.25}),
            ("PRISM CALIBRATION", 1240, "+14% Crit, +1 Pierce",    {"crit": 0.14, "pierce": 1}),
            ("WEAKSPOT MATRIX",   1360, "+25% Boss Dmg, +10% Crit",{"boss_dmg_mul": 0.25, "crit": 0.10}),
            ("ZERO-ERROR OPTICS", 1520, "+18% Crit, +15% Dmg",     {"crit": 0.18, "damage_mul": 0.15}),
            ("GODSLAYER EYE",     1850, "+22% Crit, +30% Boss",    {"crit": 0.22, "boss_dmg_mul": 0.30}),
        ]),
        ("tempo", -150.0, [
            ("RAPID CYCLER",      120,  "+8% ROF",                 {"fire_rate_mul": 0.08}),
            ("FLUX FEEDER",       190,  "+10% ROF",                {"fire_rate_mul": 0.10}),
            ("COOLANT VENT",      260,  "+8% ROF, +15% Vent",      {"fire_rate_mul": 0.08, "vent_pwr": 0.15}),
            ("TACHYON LOADER",    340,  "+12% ROF",                {"fire_rate_mul": 0.12}),
            ("PULSE OVERDRIVE",   430,  "+14% ROF",                {"fire_rate_mul": 0.14}),
            ("KINETIC TEMPO",     540,  "+10% ROF, +8% Crit",      {"fire_rate_mul": 0.10, "crit": 0.08}),
            ("STORM BARREL",      660,  "+16% ROF",                {"fire_rate_mul": 0.16}),
            ("CYCLONE MATRIX",    800,  "+1 Multishot",            {"multishot": 1}),
            ("HYPERION CADENCE",  980,  "+22% ROF, +10% Dmg",      {"fire_rate_mul": 0.22, "damage_mul": 0.10}),
            ("THERMAL PURGE",     1120, "+25% Vent, +12% ROF",     {"vent_pwr": 0.25, "fire_rate_mul": 0.12}),
            ("RHYTHM CHAIN",      1240, "+25% Combo, +14% ROF",    {"combo_bonus": 0.25, "fire_rate_mul": 0.14}),
            ("OVERCLOCK VALVE",   1360, "+30% Vent, +10% Crit",    {"vent_pwr": 0.30, "crit": 0.10}),
            ("GALE CYCLER",       1520, "+24% ROF, +1 Multishot",  {"fire_rate_mul": 0.24, "multishot": 1}),
            ("CHRONO TEMPEST",    1850, "+30% ROF, +35% Vent",     {"fire_rate_mul": 0.30, "vent_pwr": 0.35}),
        ]),
        ("phase", 150.0, [
            ("ION THRUSTERS",     120,  "+7% Speed",               {"speed_mul": 0.07}),
            ("VECTOR NOZZLES",    190,  "-10% Dash CD",            {"dash_cd_mul": -0.10}),
            ("DRIFT STABILIZER",  260,  "+8% Speed",               {"speed_mul": 0.08}),
            ("BLINK CAPACITOR",   340,  "-12% Dash CD",            {"dash_cd_mul": -0.12}),
            ("SLIPSTREAM HULL",   430,  "+10% Spd, +6% Crit",      {"speed_mul": 0.10, "crit": 0.06}),
            ("AFTERBURN DRIVE",   540,  "-14% Dash CD, +8% Spd",   {"dash_cd_mul": -0.14, "speed_mul": 0.08}),
            ("PHANTOM WEAVE",     660,  "+1 Shield, +8% Spd",      {"start_shield": 1, "speed_mul": 0.08}),
            ("QUANTUM DASH",      800,  "-16% Dash CD, +12% Ult",  {"dash_cd_mul": -0.16, "ult_charge": 0.12}),
            ("EVENT HORIZON",     980,  "+16% Spd, -18% Dash",     {"speed_mul": 0.16, "dash_cd_mul": -0.18}),
            ("GRAZE FLOW",        1120, "+25% Combo, +10% Spd",    {"combo_bonus": 0.25, "speed_mul": 0.10}),
            ("WARP VECTOR",       1240, "-18% Dash CD, +15% Vent", {"dash_cd_mul": -0.18, "vent_pwr": 0.15}),
            ("HYPER DRIFT",       1360, "+18% Spd, +10% Crit",     {"speed_mul": 0.18, "crit": 0.10}),
            ("PHASE SPECTER",     1520, "+1 Shield, -20% Dash",    {"start_shield": 1, "dash_cd_mul": -0.20}),
            ("LIGHTSPEED CORE",   1850, "+24% Spd, +30% Combo",    {"speed_mul": 0.24, "combo_bonus": 0.30}),
        ]),
        ("aegis", 90.0, [
            ("TITAN ALLOY",       120,  "+12 Max HP",              {"max_hp": 12}),
            ("KINETIC PLATING",   190,  "+3% Armor",               {"armor": 0.03}),
            ("NANITE WEAVE",      260,  "+4 Room Heal",            {"room_heal": 4}),
            ("SHIELD CELL",       340,  "+1 Start Shield",         {"start_shield": 1}),
            ("BULWARK FRAME",     430,  "+18 Max HP, +4% Armor",   {"max_hp": 18, "armor": 0.04}),
            ("VAMPIRIC HULL",     540,  "+2% Life Steal",          {"life_steal": 0.02}),
            ("REACTIVE AEGIS",    660,  "+5% Armor, +5 Heal",      {"armor": 0.05, "room_heal": 5}),
            ("FORTRESS CORE",     800,  "+28 Max HP, +1 Shield",   {"max_hp": 28, "start_shield": 1}),
            ("IMMORTAL BASTION",  980,  "+6% Armor, +2% Leech",    {"armor": 0.06, "life_steal": 0.02}),
            ("CRYSTAL HULL",      1120, "+32 Max HP, +6 Heal",     {"max_hp": 32, "room_heal": 6}),
            ("VOID PLATING",      1240, "+6% Armor, +1 Shield",    {"armor": 0.06, "start_shield": 1}),
            ("REGEN REACTOR",     1360, "+2% Leech, +7 Heal",      {"life_steal": 0.02, "room_heal": 7}),
            ("STARFORGED AEGIS",  1520, "+40 Max HP, +8% Armor",   {"max_hp": 40, "armor": 0.08}),
            ("ETERNAL CITADEL",   1850, "+50 HP, +1 Shield",       {"max_hp": 50, "start_shield": 1}),
        ]),
        ("arcane", 30.0, [
            ("AETHER CELL",       120,  "+12% Ult, +6% Luck",      {"ult_charge": 0.12, "luck": 0.06}),
            ("FLUX SIPHON",       190,  "+16% EXP, +8% Luck",      {"exp_mul": 0.16, "luck": 0.08}),
            ("GOLD HARVEST",      260,  "+18% Gold, +8% Luck",     {"gold_mul": 0.18, "luck": 0.08}),
            ("GRAV MAGNET",       340,  "+35% Magnet Range",       {"magnet_mul": 0.35}),
            ("STARLIGHT CONDUIT", 430,  "+20% Ult, +10% Luck",     {"ult_charge": 0.20, "luck": 0.10}),
            ("ALCHEMIC CORE",     540,  "+22% Gold, +12% Luck",    {"gold_mul": 0.22, "luck": 0.12}),
            ("SINGULARITY CELL",  660,  "+26% Ult, +10% Dmg",      {"ult_charge": 0.26, "damage_mul": 0.10}),
            ("OMNI COLLECTOR",    800,  "+55% Mag, +14% Luck",     {"magnet_mul": 0.55, "luck": 0.14}),
            ("ARCHIVIST SOVEREIGN",980, "+35% Ult, +18% Luck",     {"ult_charge": 0.35, "luck": 0.18}),
            ("FORTUNE LENS",      1120, "+20% Luck, +22% Gold",    {"luck": 0.20, "gold_mul": 0.22}),
            ("GEOM HARVESTER",    1240, "+30% Combo, +24% EXP",    {"combo_bonus": 0.30, "exp_mul": 0.24}),
            ("ASTRAL TREASURY",   1360, "+30% Gold, +18% Luck",    {"gold_mul": 0.30, "luck": 0.18}),
            ("COSMIC SINGULARITY",1520, "+40% Ult, +22% Luck",     {"ult_charge": 0.40, "luck": 0.22}),
            ("ORRERY ARCHITECT",  1850, "+35% Luck, +35% Gold",    {"luck": 0.35, "gold_mul": 0.35, "ult_charge": 0.30}),
        ]),
    ]

    # Deep multi-ring constellation layout (14 nodes per branch with wide outer forks!)
    offsets = [
        (0.48, 0.0),    # 0
        (0.92, -0.22),  # 1
        (0.92, 0.22),   # 2
        (1.38, -0.34),  # 3
        (1.36, 0.0),    # 4
        (1.38, 0.34),   # 5
        (1.86, -0.26),  # 6
        (1.86, 0.26),   # 7
        (2.34, 0.0),    # 8
        (2.42, -0.52),  # 9  (Outer Left Wing)
        (2.42, 0.52),   # 10 (Outer Right Wing)
        (2.92, -0.34),  # 11 (Deep Left)
        (2.92, 0.34),   # 12 (Deep Right)
        (3.42, 0.0),    # 13 (Apex Grand Capstone)
    ]
    reqs_map = [
        None,  # 0 -> root_core
        [0],   # 1
        [0],   # 2
        [1],   # 3
        [1],   # 4
        [2],   # 5
        [3],   # 6
        [5],   # 7
        [4],   # 8
        [6],   # 9
        [7],   # 10
        [9],   # 11
        [10],  # 12
        [8],   # 13
    ]

    for bname, deg, items in branches:
        rad = math.radians(deg)
        ca, sa = math.cos(rad), math.sin(rad)
        for i, (nm, cost, stat, bonus) in enumerate(items):
            nid = f"{bname}_{i}"
            lx, ly = offsets[i]
            px = round(lx * ca - ly * sa, 3)
            py = round(lx * sa + ly * ca, 3)
            req = ["root_core"] if i == 0 else [f"{bname}_{r}" for r in reqs_map[i]]
            tree[nid] = {
                "id": nid, "name": nm, "branch": bname, "cost": cost,
                "req": req, "pos": (px, py), "stat": stat, "bonus": bonus,
            }

    # 6 Mid-Ring + 6 Outer-Ring Cross-Branch Merge Keystones (12 Total Keystones!)
    merges = [
        ("merge_solar_edge", "SOLAR EDGE",       -60.0,  1.78, 720,  ["ballistics_3", "precision_5"],   "+20% Dmg, +14% Crit",     {"damage_mul": 0.20, "crit": 0.14}),
        ("merge_tempest",    "TEMPEST FURY",     -120.0, 1.78, 720,  ["precision_3", "tempo_5"],        "+22% ROF, +12% Crit",     {"fire_rate_mul": 0.22, "crit": 0.12}),
        ("merge_mirage",     "MIRAGE CYCLONE",   180.0,  1.78, 720,  ["tempo_3", "phase_5"],            "+18% ROF, -18% Dash CD",  {"fire_rate_mul": 0.18, "dash_cd_mul": -0.18}),
        ("merge_vanguard",   "VANGUARD SHELL",   120.0,  1.78, 720,  ["phase_3", "aegis_5"],            "+16% Spd, +30 Max HP",    {"speed_mul": 0.16, "max_hp": 30}),
        ("merge_eternity",   "ETERNAL SIPHON",   60.0,   1.78, 720,  ["aegis_3", "arcane_5"],           "+8% Arm, +20% Luck",      {"armor": 0.08, "gold_mul": 0.25, "luck": 0.20}),
        ("merge_eclipse",    "ECLIPSE NOVA",     0.0,    1.78, 720,  ["arcane_3", "ballistics_5"],      "+25% Boss Dmg, +25% Ult", {"boss_dmg_mul": 0.25, "ult_charge": 0.25}),
        # Outer-Ring Grand Ascension Keystones!
        ("merge_supernova",  "SUPERNOVA CROWN",  -60.0,  2.98, 1600, ["ballistics_11", "precision_12"], "+30% Dmg, +1 Multishot",  {"damage_mul": 0.30, "multishot": 1}),
        ("merge_hyperstorm", "HYPERSTORM CORE",  -120.0, 2.98, 1600, ["precision_11", "tempo_12"],      "+28% ROF, +35% Vent",     {"fire_rate_mul": 0.28, "vent_pwr": 0.35}),
        ("merge_slipstream", "SLIPSTREAM GOD",   180.0,  2.98, 1600, ["tempo_11", "phase_12"],          "+35% Combo, -22% Dash",   {"combo_bonus": 0.35, "dash_cd_mul": -0.22}),
        ("merge_immortal",   "IMMORTAL TITAN",   120.0,  2.98, 1600, ["phase_11", "aegis_12"],          "+55 HP, +1 Shield",       {"max_hp": 55, "start_shield": 1}),
        ("merge_midas",      "MIDAS SINGULARITY",60.0,   2.98, 1600, ["aegis_11", "arcane_12"],         "+30% Luck, +40% Gold",    {"luck": 0.30, "gold_mul": 0.40}),
        ("merge_apotheosis", "VOID APOTHEOSIS",  0.0,    2.98, 1600, ["arcane_11", "ballistics_12"],    "+35% Boss, +35% Combo",   {"boss_dmg_mul": 0.35, "combo_bonus": 0.35}),
    ]
    for mid, mname, deg, dist_r, mcost, reqs, stat, bonus in merges:
        rad = math.radians(deg)
        tree[mid] = {
            "id": mid, "name": mname, "branch": "merge", "cost": mcost,
            "req": reqs, "pos": (round(math.cos(rad) * dist_r, 3), round(math.sin(rad) * dist_r, 3)),
            "stat": f"KEYSTONE: {stat}", "bonus": bonus,
        }
    return tree


SKILL_TREE: dict[str, dict] = _build_vast_skill_tree()


def compute_meta_bonuses(save_data: dict) -> dict:
    """Aggregate Ship base + Star multiplier + Hill-Climb Parts + Wingmate Links + 97-Node Skill Tree + 24 Relics."""
    ship_id = save_data.get("selected_ship", "vex_09")
    ship = SHIPS.get(ship_id, SHIPS["vex_09"])
    all_owned = save_data.get("owned_ships", {})
    owned = all_owned.get(ship_id, {"stars": 1, "constellation": 0, "parts": {}, "paint": "default", "skin": "standard"})
    stars = max(1, min(6, int(owned.get("stars", 1))))
    star_steps = stars - 1  # 0 at 1-star .. 5 at 6-star MAX
    parts = owned.get("parts", {})

    star_mul = 1.0 + star_steps * 0.12  # +12% HP & DMG per duplicate Star-Up!
    thr_lv = max(1, parts.get("thrusters", 1))
    hull_lv = max(1, parts.get("hull", 1))
    core_lv = max(1, parts.get("core", 1))
    weap_lv = max(1, parts.get("weapons", 1))
    coll_lv = max(1, parts.get("collector", 1))

    bon = {
        "ship_id": ship_id,
        "ship": ship,
        "stars": stars,
        "constellation": star_steps,
        "paint": owned.get("paint", "default"),
        "skin": owned.get("skin", "standard"),
        "parts": {"thrusters": thr_lv, "hull": hull_lv, "core": core_lv, "weapons": weap_lv, "collector": coll_lv},
        "max_hp": ship["hp"] * star_mul + (hull_lv - 1) * 14.0,
        "speed": ship["speed"] * (1.0 + star_steps * 0.03) * (1.0 + (thr_lv - 1) * 0.04) * (1.12 if ship_id == "tempest_14" else 1.0),
        "damage": ship["damage"] * star_mul * (1.0 + (weap_lv - 1) * 0.06),
        "fire_rate": ship["fire_rate"] * (1.0 + star_steps * 0.025) * (1.0 + (weap_lv - 1) * 0.03) * (1.12 if ship_id == "tempest_14" else 1.0),
        "crit": ship["crit"] + star_steps * 0.015 + (0.08 if ship_id == "prism_11" else 0.0),
        "armor": min(0.42, (hull_lv - 1) * 0.025 + (0.15 if ship_id == "anvil_05" else 0.0)),
        "dash_cd_mul": max(0.45, 1.0 - (thr_lv - 1) * 0.03 - (0.25 if ship_id == "vector_07" else 0.0)),
        "ult_charge": 1.0 + (core_lv - 1) * 0.06 + (0.20 if ship_id == "orrery_prime" else 0.0) + (0.15 if stars >= 3 else 0.0),
        "ability_pwr": 1.0 + (core_lv - 1) * 0.05 + (0.10 if ship_id == "solaris_00" else 0.0) + (0.20 if stars >= 6 else 0.0),
        "magnet_mul": 1.0 + (coll_lv - 1) * 0.12 + (0.30 if ship_id == "scout_10" else 0.0),
        "gold_mul": 1.0 + (coll_lv - 1) * 0.05 + (0.15 if ship_id == "scout_10" else 0.0),
        "exp_mul": 1.0,
        "pierce": 1 if ship_id in ("glint_01", "prism_11") else 0,
        "start_shield": 2 if ship_id == "warden_16" else 0,
        "room_heal": 0,
        "life_steal": 0.0,
        "multishot": 1 if ship_id == "hyperion_omega" else 0,
        "boss_dmg_mul": 1.25 if ship_id == "hyperion_omega" else 1.0,
        "luck": 0.20 if ship_id == "orrery_prime" else 0.0,
        "combo_bonus": 1.0,
        "vent_pwr": 1.0,
        "wingmate_summary": [],
    }

    # Wingmate Link bonuses from pinned Display Bays (up to 5 non-active pinned ships)
    disp = save_data.get("display_ships", [])[:6]
    wing_count = 0
    for wsid in disp:
        if wsid == ship_id or wsid not in all_owned or wsid not in SHIPS:
            continue
        if wing_count >= 5:
            break
        role = SHIPS[wsid]["role"]
        w_entry = WINGMATE_ROLE_BONUSES.get(role)
        if w_entry:
            _apply_bonus_dict(bon, w_entry[1])
            bon["wingmate_summary"].append((SHIPS[wsid]["short"], w_entry[0]))
            wing_count += 1

    for nid in save_data.get("skill_nodes", []):
        node = SKILL_TREE.get(nid)
        if node:
            _apply_bonus_dict(bon, node["bonus"])

    for rid in save_data.get("equipped_relics", {}).values():
        if rid and rid in RELICS:
            _apply_bonus_dict(bon, RELICS[rid]["bonus"])

    # Apply additive meta multipliers with balanced soft-caps so 97-node veterans feel strong without 70+ ROF / 800+ base dmg explosion!
    dmg_add = bon.pop("_dmg_add", 0.0)
    fr_add = bon.pop("_fr_add", 0.0)
    spd_add = bon.pop("_spd_add", 0.0)
    # Smooth diminishing returns above +150% additive bonus
    eff_dmg_mul = 1.0 + (dmg_add if dmg_add <= 1.5 else 1.5 + (dmg_add - 1.5) * 0.45)
    eff_fr_mul = 1.0 + (fr_add if fr_add <= 0.9 else 0.9 + (fr_add - 0.9) * 0.35)
    eff_spd_mul = 1.0 + min(0.65, spd_add)
    bon["damage"] = min(135.0, bon["damage"] * eff_dmg_mul)
    bon["fire_rate"] = min(10.5, bon["fire_rate"] * eff_fr_mul)
    bon["speed"] = min(560.0, bon["speed"] * eff_spd_mul)
    bon["crit"] = min(0.65, bon["crit"])
    bon["multishot"] = min(3, bon["multishot"])
    bon["pierce"] = min(5, bon["pierce"])
    bon["boss_dmg_mul"] = min(2.10, bon["boss_dmg_mul"])
    bon["life_steal"] = min(0.10, bon["life_steal"])
    bon["start_shield"] = min(4, bon["start_shield"])
    return bon


def _apply_bonus_dict(bon: dict, b: dict) -> None:
    if "max_hp" in b:
        bon["max_hp"] += b["max_hp"]
    if "damage_mul" in b:
        bon["_dmg_add"] = bon.get("_dmg_add", 0.0) + b["damage_mul"]
    if "speed_mul" in b:
        bon["_spd_add"] = bon.get("_spd_add", 0.0) + b["speed_mul"]
    if "fire_rate_mul" in b:
        bon["_fr_add"] = bon.get("_fr_add", 0.0) + b["fire_rate_mul"]
    if "crit" in b:
        bon["crit"] += b["crit"]
    if "armor" in b:
        bon["armor"] = min(0.42, bon["armor"] + b["armor"])
    if "dash_cd_mul" in b:
        bon["dash_cd_mul"] = max(0.45, bon["dash_cd_mul"] + b["dash_cd_mul"])
    if "ult_charge" in b:
        bon["ult_charge"] = min(2.4, bon["ult_charge"] + b["ult_charge"])
    if "magnet_mul" in b:
        bon["magnet_mul"] += b["magnet_mul"]
    if "gold_mul" in b:
        bon["gold_mul"] = min(2.8, bon["gold_mul"] + b["gold_mul"])
    if "exp_mul" in b:
        bon["exp_mul"] = min(2.4, bon["exp_mul"] + b["exp_mul"])
    if "pierce" in b:
        bon["pierce"] += b["pierce"]
    if "start_shield" in b:
        bon["start_shield"] += b["start_shield"]
    if "room_heal" in b:
        bon["room_heal"] += b["room_heal"]
    if "life_steal" in b:
        bon["life_steal"] = min(0.10, bon["life_steal"] + b["life_steal"])
    if "multishot" in b:
        bon["multishot"] += b["multishot"]
    if "boss_dmg_mul" in b:
        bon["boss_dmg_mul"] += b["boss_dmg_mul"]
    if "luck" in b:
        bon["luck"] = min(1.5, bon["luck"] + b["luck"])
    if "combo_bonus" in b:
        bon["combo_bonus"] = min(2.5, bon["combo_bonus"] + b["combo_bonus"])
    if "vent_pwr" in b:
        bon["vent_pwr"] = min(2.4, bon["vent_pwr"] + b["vent_pwr"])


# ===========================================================================
# 4B. MID-RUN HULL EVOLUTION MUTATORS & COSMIC ANOMALY SHRINES
# ===========================================================================
HULL_MUTATORS: dict[str, dict] = {
    "interceptor_wings": {
        "id": "interceptor_wings", "name": "INTERCEPTOR WINGS",
        "col": (72, 232, 255), "short": "+22% Speed, -25% Dash CD, Dash Plasma Wake",
        "desc": "+22% Speed, -25% Dash CD, Dash Plasma Wake",
    },
    "halo_fortress": {
        "id": "halo_fortress", "name": "HALO FORTRESS",
        "col": (82, 245, 168), "short": "+45 Max HP, +2 Shield, Auto-Barrier Every 6s",
        "desc": "+45 Max HP, +2 Shield, Auto-Barrier Every 6s",
    },
    "phase_phantom": {
        "id": "phase_phantom", "name": "PHASE PHANTOM",
        "col": (222, 118, 255), "short": "+18% Crit, +1 Pierce, Twin Echo Bolts on Crit",
        "desc": "+18% Crit, +1 Pierce, Twin Echo Bolts on Crit",
    },
}

ANOMALY_SHRINES: list[dict] = [
    {
        "id": "blood_catalyst",
        "name": "CRIMSON SINGULARITY ALTAR",
        "title": "CRIMSON SINGULARITY ALTAR",
        "col": (255, 76, 118),
        "desc": "Offer hull integrity to permanently overcharge your weapons and optics.",
        "cost_text": "COST: -25% Current Hull HP",
        "reward_text": "GAIN: +35% Weapon Dmg & +12% Crit",
        "accept_lbl": "SACRIFICE 25% HP -> +35% DMG & +12% CRIT",
        "decline_lbl": "HARVEST ENERGY (+35% HP & +35 AETHER)",
    },
    {
        "id": "chrono_gamble",
        "name": "CHRONO-RIFT ORACLE",
        "title": "CHRONO-RIFT ORACLE",
        "col": (72, 232, 255),
        "desc": "Shatter active shields to accelerate thrusters, dash recharge, and pulse vent.",
        "cost_text": "COST: Shatter All Active Shields",
        "reward_text": "GAIN: +18% Spd, -25% Dash CD & +45% Vent",
        "accept_lbl": "SHATTER SHIELDS -> +18% SPD & VENT",
        "decline_lbl": "HARVEST ENERGY (+35% HP & +35 AETHER)",
    },
    {
        "id": "void_forge",
        "name": "ARCHIVIST OVERCLOCK ANVIL",
        "title": "ARCHIVIST OVERCLOCK ANVIL",
        "col": (196, 120, 255),
        "desc": "Etch forbidden twin barrels directly into your chassis at the cost of max hull.",
        "cost_text": "COST: -25 Max Hull HP",
        "reward_text": "GAIN: +1 Multishot Stream & +1 Pierce",
        "accept_lbl": "SACRIFICE 25 MAX HP -> +1 STREAM & PIERCE",
        "decline_lbl": "HARVEST ENERGY (+35% HP & +35 AETHER)",
    },
]


# ===========================================================================
# 5. TWELVE PLANETARY SECTORS (CURATED NATIVE INHABITANTS + PLANET STYLES)
# ===========================================================================
SECTORS: list[dict] = [
    {"id": 0,  "code": "SECTOR I",    "name": "AURUM RING",     "planet_style": "ringed",  "accent_hdr": (2.25, 1.65, 0.45), "accent_ui": (248, 198, 78),  "mod_label": "LOW DRAG",     "drag_mul": 0.85, "gravity_pull": 0.0,   "base_budget": 12, "rooms": 6,  "boss_id": "boss_helios",    "reward_gold": 160,  "reward_cores": 1,
     "intro_enemy": "shooter",       "native_enemies": ["chaser", "splitter", "shooter", "charger"]},
    {"id": 1,  "code": "SECTOR II",   "name": "CRYSTAL TIDE",   "planet_style": "ice",     "accent_hdr": (0.45, 2.15, 2.60), "accent_ui": (72, 225, 252),  "mod_label": "HIGH GRAV",    "drag_mul": 1.15, "gravity_pull": 48.0,  "base_budget": 16, "rooms": 7,  "boss_id": "boss_leviathan", "reward_gold": 220,  "reward_cores": 1,
     "intro_enemy": "sniper",        "native_enemies": ["chaser", "shooter", "orbit", "sniper"]},
    {"id": 2,  "code": "SECTOR III",  "name": "CINDER FORGE",   "planet_style": "magma",   "accent_hdr": (2.55, 0.65, 0.35), "accent_ui": (255, 132, 68),  "mod_label": "OVERDRIVE",    "drag_mul": 0.95, "gravity_pull": 22.0,  "base_budget": 20, "rooms": 7,  "boss_id": "boss_helios",    "reward_gold": 290,  "reward_cores": 1,
     "intro_enemy": "artillery",     "native_enemies": ["chaser", "charger", "splitter", "artillery", "bulwark"]},
    {"id": 3,  "code": "SECTOR IV",   "name": "SABLE HORIZON",  "planet_style": "void",    "accent_hdr": (1.85, 0.65, 2.75), "accent_ui": (190, 118, 255), "mod_label": "SINGULARITY",  "drag_mul": 0.80, "gravity_pull": 75.0,  "base_budget": 24, "rooms": 8,  "boss_id": "boss_kronos",    "reward_gold": 370,  "reward_cores": 1,
     "intro_enemy": "siphon",        "native_enemies": ["orbit", "sniper", "siphon", "charger", "carrier"]},
    {"id": 4,  "code": "SECTOR V",    "name": "NEBULA DRIFT",   "planet_style": "nebula",  "accent_hdr": (0.35, 2.35, 1.65), "accent_ui": (64, 240, 178),  "mod_label": "ZERO-G SLIP",  "drag_mul": 0.72, "gravity_pull": 15.0,  "base_budget": 28, "rooms": 8,  "boss_id": "boss_leviathan", "reward_gold": 450,  "reward_cores": 1,
     "intro_enemy": "carrier",       "native_enemies": ["chaser", "splitter", "orbit", "carrier", "siphon"]},
    {"id": 5,  "code": "SECTOR VI",   "name": "IRON BASTION",   "planet_style": "bastion", "accent_hdr": (1.85, 1.85, 2.15), "accent_ui": (185, 202, 232), "mod_label": "HEAVY ARMOR",  "drag_mul": 1.18, "gravity_pull": 60.0,  "base_budget": 32, "rooms": 8,  "boss_id": "boss_kronos",    "reward_gold": 540,  "reward_cores": 1,
     "intro_enemy": "aegis_medic",   "native_enemies": ["bulwark", "aegis_medic", "shooter", "artillery", "charger"]},
    {"id": 6,  "code": "SECTOR VII",  "name": "VOLT TEMPEST",   "planet_style": "storm",   "accent_hdr": (0.65, 1.55, 2.85), "accent_ui": (108, 182, 255), "mod_label": "ION STORM",    "drag_mul": 0.88, "gravity_pull": 35.0,  "base_budget": 36, "rooms": 9,  "boss_id": "boss_seraph",    "reward_gold": 640,  "reward_cores": 2,
     "intro_enemy": "sentinel",      "native_enemies": ["orbit", "sniper", "sentinel", "siphon", "charger"]},
    {"id": 7,  "code": "SECTOR VIII", "name": "CRIMSON RIFT",   "planet_style": "crimson", "accent_hdr": (2.75, 0.35, 0.55), "accent_ui": (255, 78, 118),  "mod_label": "BLOOD TIDE",   "drag_mul": 0.92, "gravity_pull": 55.0,  "base_budget": 40, "rooms": 9,  "boss_id": "boss_seraph",    "reward_gold": 760,  "reward_cores": 2,
     "intro_enemy": "mine_layer",    "native_enemies": ["mine_layer", "artillery", "charger", "splitter", "sentinel"]},
    {"id": 8,  "code": "SECTOR IX",   "name": "CHRONO VAULT",   "planet_style": "chrono",  "accent_hdr": (2.45, 2.05, 0.55), "accent_ui": (255, 220, 102), "mod_label": "TIME SHEAR",   "drag_mul": 0.82, "gravity_pull": 68.0,  "base_budget": 44, "rooms": 9,  "boss_id": "boss_kronos",    "reward_gold": 900,  "reward_cores": 2,
     "intro_enemy": "phantom_blink", "native_enemies": ["phantom_blink", "sniper", "sentinel", "aegis_medic", "siphon"]},
    {"id": 9,  "code": "SECTOR X",    "name": "OBSIDIAN MAW",   "planet_style": "maw",     "accent_hdr": (1.45, 0.45, 2.55), "accent_ui": (168, 96, 255),  "mod_label": "VOID WELL",    "drag_mul": 0.78, "gravity_pull": 95.0,  "base_budget": 48, "rooms": 10, "boss_id": "boss_archivist", "reward_gold": 1060, "reward_cores": 2,
     "intro_enemy": "phantom_blink", "native_enemies": ["phantom_blink", "mine_layer", "siphon", "bulwark", "carrier"]},
    {"id": 10, "code": "SECTOR XI",   "name": "ASTRAL SPIRE",   "planet_style": "prism",   "accent_hdr": (0.75, 2.55, 2.45), "accent_ui": (122, 248, 242), "mod_label": "PRISM FLUX",   "drag_mul": 0.86, "gravity_pull": 78.0,  "base_budget": 52, "rooms": 10, "boss_id": "boss_seraph",    "reward_gold": 1240, "reward_cores": 2,
     "intro_enemy": "sentinel",      "native_enemies": ["sentinel", "sniper", "artillery", "aegis_medic", "phantom_blink"]},
    {"id": 11, "code": "SECTOR XII",  "name": "OMEGA ORRERY",   "planet_style": "omega",   "accent_hdr": (2.65, 0.75, 2.35), "accent_ui": (248, 118, 238), "mod_label": "APOCALYPSE",   "drag_mul": 0.80, "gravity_pull": 105.0, "base_budget": 58, "rooms": 11, "boss_id": "boss_archivist", "reward_gold": 1600, "reward_cores": 3,
     "intro_enemy": "phantom_blink", "native_enemies": ["phantom_blink", "mine_layer", "aegis_medic", "sentinel", "artillery", "bulwark"]},
]

ENDLESS_SECTOR: dict = {
    "id": 99,
    "code": "ENDLESS",
    "name": "INFINITE ABYSS",
    "accent_hdr": (2.60, 0.48, 1.45),
    "accent_ui": (255, 92, 188),
    "mod_label": "INFINITE",
    "drag_mul": 0.84,
    "gravity_pull": 65.0,
    "base_budget": 30,
    "rooms": 1,
    "boss_id": "boss_archivist",
    "reward_gold": 250,
    "reward_cores": 1,
}

# ===========================================================================
# 6. FOURTEEN STRATEGIC ENEMY ARCHETYPES + 5 GRAND BULLET-HELL BOSSES
# ===========================================================================
ENEMY_TYPES: dict[str, dict] = {
    "chaser":        {"name": "DART DRONE",      "role": "FLANKER",    "cost": 1, "hp": 52,  "speed": 195.0, "radius": 15.0, "exp": 12, "score": 60,  "min_sec": 0,
                      "tactics": "Pincer-encircles via flank slots & intercepts player velocity.",
                      "powers":  ["Velocity Cutoff", "High-Speed Swarm Ram"]},
    "splitter":      {"name": "HEX SPLITTER",    "role": "SWARMER",    "cost": 2, "hp": 86,  "speed": 154.0, "radius": 19.0, "exp": 18, "score": 95,  "min_sec": 0,
                      "tactics": "Flanks aggressively to force close-quarters engagements.",
                      "powers":  ["Binary Mitosis (splits into 2 fast drones on death)"]},
    "shooter":       {"name": "SPIRE TURRET",    "role": "SKIRMISHER", "cost": 2, "hp": 82,  "speed": 108.0, "radius": 17.0, "exp": 20, "score": 110, "min_sec": 0,
                      "tactics": "Spreads into crossfire quadrants & kites backward if rushed.",
                      "powers":  ["3-Shot Predictive Dart Fan"]},
    "charger":       {"name": "LANCE RAMMER",    "role": "INTERCEPT",  "cost": 2, "hp": 108, "speed": 148.0, "radius": 18.0, "exp": 22, "score": 120, "min_sec": 0,
                      "tactics": "Circles while winding up, then cuts across your escape line.",
                      "powers":  ["2.65x Predictive Intercept Charge"]},
    "orbit":         {"name": "RING WRAITH",     "role": "ORBITER",    "cost": 3, "hp": 122, "speed": 175.0, "radius": 17.0, "exp": 28, "score": 145, "min_sec": 0,
                      "tactics": "Maintains high-speed lateral orbit to deny safe zones.",
                      "powers":  ["4-Way Rotating Star Cross Volley"]},
    "sniper":        {"name": "PRISM SNIPER",    "role": "MARKSMAN",   "cost": 3, "hp": 104, "speed": 106.0, "radius": 16.0, "exp": 32, "score": 160, "min_sec": 1,
                      "tactics": "Holds long range, kites when rushed & sidesteps incoming shots.",
                      "powers":  ["Twin High-Velocity Lead Rails", "Bullet-Dodge Reflex"]},
    "bulwark":       {"name": "AEGIS BRUTE",     "role": "VANGUARD",   "cost": 4, "hp": 265, "speed": 96.0,  "radius": 24.0, "exp": 45, "score": 210, "min_sec": 1,
                      "tactics": "Moves between you and fragile backline units to body-block fire.",
                      "powers":  ["Heavy Front Aegis Arc", "Squad Shield Wall"]},
    "carrier":       {"name": "BROOD HIVE",      "role": "SUMMONER",   "cost": 4, "hp": 230, "speed": 80.0,  "radius": 25.0, "exp": 50, "score": 230, "min_sec": 1,
                      "tactics": "Retreats to arena edges and overwhelms with reinforcements.",
                      "powers":  ["Autonomous Dart Drone Fabrication"]},
    "siphon":        {"name": "GRAV SIPHON",     "role": "DISRUPTOR",  "cost": 5, "hp": 245, "speed": 110.0, "radius": 22.0, "exp": 58, "score": 260, "min_sec": 2,
                      "tactics": "Flanks mid-range while pressuring movement lanes.",
                      "powers":  ["3-Shot Predictive Disruption Burst"]},
    "sentinel":      {"name": "VOID SENTINEL",   "role": "ELITE",      "cost": 5, "hp": 300, "speed": 135.0, "radius": 23.0, "exp": 68, "score": 310, "min_sec": 2,
                      "tactics": "Elite skirmisher that dodges player shots & holds crossfire.",
                      "powers":  ["5-Way Predictive Orb Curtain", "Bullet-Dodge Reflex"]},
    "artillery":     {"name": "NOVA BOMBARDIER", "role": "ARTILLERY",  "cost": 4, "hp": 175, "speed": 92.0,  "radius": 21.0, "exp": 46, "score": 220, "min_sec": 2,
                      "tactics": "Long-range siege cruiser that kites away from close threats.",
                      "powers":  ["Splitting Plasma Gigablast (bursts into bullet ring)"]},
    "phantom_blink": {"name": "VOID STALKER",    "role": "ASSASSIN",   "cost": 5, "hp": 165, "speed": 162.0, "radius": 17.0, "exp": 62, "score": 280, "min_sec": 3,
                      "tactics": "Orbits, dodges shots & warps behind your aim direction.",
                      "powers":  ["Blind-Spot Phase Teleport", "3-Shot Ambush Burst", "Bullet-Dodge"]},
    "mine_layer":    {"name": "RIFT TRAPPER",    "role": "CONTROLLER", "cost": 4, "hp": 195, "speed": 140.0, "radius": 20.0, "exp": 52, "score": 240, "min_sec": 3,
                      "tactics": "Cuts ahead of your trajectory to seal off escape routes.",
                      "powers":  ["Armed Proximity Plasma Mines (detonate into rings)"]},
    "aegis_medic":   {"name": "AEGIS MEDIC",     "role": "SUPPORT",    "cost": 5, "hp": 190, "speed": 115.0, "radius": 19.0, "exp": 64, "score": 290, "min_sec": 4,
                      "tactics": "Hides behind wounded squadmates to sustain the enemy line.",
                      "powers":  ["Emerald Repair Tether (+14% Max HP/sec to injured ally)"]},
}

BOSS_TYPES: dict[str, dict] = {
    "boss_helios":    {"id": "boss_helios",    "name": "HELIOS SENTINEL",     "subtitle": "EMPRESS OF THE SOLAR RING",   "hp": 4200,  "radius": 54.0, "score": 3500,
                       "powers": ["1. Solar Flare Rings (alternating weave)", "2. Sun Dance (rotating solar rays)", "3. Coronal Dash (telegraphed ember lane)", "4. Solar Cross Lances (+ and X grid)"]},
    "boss_leviathan": {"id": "boss_leviathan", "name": "CRYO LEVIATHAN",      "subtitle": "SOVEREIGN OF FROZEN PRISMS",  "hp": 6800,  "radius": 58.0, "score": 5200,
                       "powers": ["1. Glacial Walls (alternating safe-corridor curtains)", "2. Everlasting Prisms (outward & returning stars)", "3. Frostbitten Homing (twin curving arcs)", "4. Shatter Lance Cage (hexagonal trap)"]},
    "boss_kronos":    {"id": "boss_kronos",    "name": "KRONOS TITAN",        "subtitle": "ARCHITECT OF TIME SHEAR",     "hp": 8600,  "radius": 62.0, "score": 7000,
                       "powers": ["1. Clockwork Hands (sweeping watch-face beams)", "2. Pendulum Volley (3-beat L-R-L weave)", "3. Chrono Bombs (timed splitting gigablasts)", "4. Time-Shear Lance Grid (parallel safe alleys)"]},
    "boss_seraph":    {"id": "boss_seraph",    "name": "SERAPHIM SOVEREIGN",  "subtitle": "HARBINGER OF ASTRAL LANCES",  "hp": 10800, "radius": 62.0, "score": 8800,
                       "powers": ["1. Seraphic Wing Fan (symmetrical converging arcs)", "2. Astral Lance Waltz (clean converging spear fan)", "3. Valkyrie Dive (dash + endpoint star nova)", "4. Halo Starburst (boomerang spiral + feathers)"]},
    "boss_archivist": {"id": "boss_archivist", "name": "THE ARCHIVIST PRIME", "subtitle": "CALAMITY OF THE SABLE VOID",  "hp": 13500, "radius": 66.0, "score": 12000,
                       "powers": ["1. Void Curtain (clean horizontal/vertical wave)", "2. Singularity Gigablasts (symmetrical V-cores)", "3. Judgment Lances (star-pattern spear grid)", "4. Eclipse Sun Dance (void rays)", "5. Apocalypse Dash + Nova"]},
}

# ===========================================================================
# 7. FORTY-ONE TACTICAL MODULES (16 WEAPONS + 16 PASSIVES + 4 PACTS + 5 BOSS
#    SIGNATURES) + 16 EVOLUTIONS + 4 CROSS-WEAPON DUAL FUSIONS
# ===========================================================================
UPGRADES: dict[str, dict] = {
    # --- 16 Weapons (10 Core + 6 Wave-1 Archetypes) ---
    "twin_cannon":      {"id": "twin_cannon",      "name": "TWIN CANNON",      "kind": "weapon",   "max_lv": 5, "short": "+1 Shot Stream",             "pair": "overclock_core"},
    "homing_missiles":  {"id": "homing_missiles",  "name": "HOMING MISSILES",  "kind": "weapon",   "max_lv": 5, "short": "Auto-Lock Rockets",          "pair": "chain_lightning"},
    "orbit_saw":        {"id": "orbit_saw",        "name": "ORBIT SAWBLADES",  "kind": "weapon",   "max_lv": 5, "short": "Spinning Blades",            "pair": "crit_optics"},
    "rail_beam":        {"id": "rail_beam",        "name": "RAILGUN LANCE",    "kind": "weapon",   "max_lv": 5, "short": "Piercing Rail Shot",         "pair": "phase_thrusters"},
    "plasma_mortar":    {"id": "plasma_mortar",    "name": "PLASMA MORTAR",    "kind": "weapon",   "max_lv": 5, "short": "Explosive Shells",           "pair": "gravity_core"},
    "pulse_drone":      {"id": "pulse_drone",      "name": "PULSE DRONES",     "kind": "weapon",   "max_lv": 5, "short": "Auto-Firing Wingmen",        "pair": "shield_matrix"},
    "void_scythe":      {"id": "void_scythe",      "name": "VOID SCYTHE",      "kind": "weapon",   "max_lv": 5, "short": "Boomerang Plasma Arc",       "pair": "vampiric_siphon"},
    "cryo_shard":       {"id": "cryo_shard",       "name": "CRYO SHARDS",      "kind": "weapon",   "max_lv": 5, "short": "Chilling Ice Fan",           "pair": "chrono_coil"},
    "prism_laser":      {"id": "prism_laser",      "name": "PRISM BEAM",       "kind": "weapon",   "max_lv": 5, "short": "Auto-Lock Laser Pulse",      "pair": "echo_matrix"},
    "nova_mine":        {"id": "nova_mine",        "name": "NOVA MINES",       "kind": "weapon",   "max_lv": 5, "short": "Proximity Blast Orbs",       "pair": "berserk_core"},
    # Wave 1 Weapons
    "solar_flamer":     {"id": "solar_flamer",     "name": "SOLAR FLAMER",     "kind": "weapon",   "max_lv": 5, "short": "Plasma Cone + Burn DoT",     "pair": "thermal_core"},
    "flak_cannon":      {"id": "flak_cannon",      "name": "FLAK SCATTERGUN",  "kind": "weapon",   "max_lv": 5, "short": "Wide Shotgun + Knockback",   "pair": "kinetic_coil"},
    "ricochet_chakram": {"id": "ricochet_chakram", "name": "RICOCHET CHAKRAM", "kind": "weapon",   "max_lv": 5, "short": "Bouncing Energy Disc",       "pair": "vector_lens"},
    "gravity_tether":   {"id": "gravity_tether",   "name": "GRAVITY TETHER",   "kind": "weapon",   "max_lv": 5, "mythic": True, "short": "MYTHIC: Steady Lock-On Slow Beam", "pair": "singularity_lens"},
    "orbital_beacon":   {"id": "orbital_beacon",   "name": "ORBITAL BEACON",   "kind": "weapon",   "max_lv": 5, "short": "Delayed Orbital Strike",     "pair": "targeting_array"},
    "swarm_nanites":    {"id": "swarm_nanites",    "name": "SWARM NANITES",    "kind": "weapon",   "max_lv": 5, "short": "Contagious DoT Swarm",       "pair": "hive_protocol"},

    # --- 16 Passives (10 Core + 6 Wave-1 Synergies) ---
    "overclock_core":   {"id": "overclock_core",   "name": "OVERCLOCK CORE",   "kind": "passive",  "max_lv": 5, "short": "+15% Fire Rate",             "pair": "twin_cannon"},
    "chain_lightning":  {"id": "chain_lightning",  "name": "CHAIN LIGHTNING",  "kind": "passive",  "max_lv": 5, "short": "Controlled Arc Bolts",       "pair": "homing_missiles"},
    "crit_optics":      {"id": "crit_optics",      "name": "CRIT OPTICS",      "kind": "passive",  "max_lv": 5, "short": "+10% Crit +22% CDmg",        "pair": "orbit_saw"},
    "phase_thrusters":  {"id": "phase_thrusters",  "name": "PHASE THRUSTERS",  "kind": "passive",  "max_lv": 5, "short": "+10% Spd -14% Dash",         "pair": "rail_beam"},
    "gravity_core":     {"id": "gravity_core",     "name": "GRAVITY CORE",     "kind": "passive",  "max_lv": 5, "short": "+20% AoE +14% Pwr",          "pair": "plasma_mortar"},
    "shield_matrix":    {"id": "shield_matrix",    "name": "SHIELD MATRIX",    "kind": "passive",  "max_lv": 5, "short": "+25 HP & Auto-Shield",       "pair": "pulse_drone"},
    "vampiric_siphon":  {"id": "vampiric_siphon",  "name": "SIPHON MATRIX",    "kind": "passive",  "max_lv": 5, "short": "+1.2% Leech (Cap) +6% Dmg",  "pair": "void_scythe"},
    "chrono_coil":      {"id": "chrono_coil",      "name": "CHRONO COIL",      "kind": "passive",  "max_lv": 5, "short": "+18% Ult +10% Slow",         "pair": "cryo_shard"},
    "echo_matrix":      {"id": "echo_matrix",      "name": "ECHO MATRIX",      "kind": "passive",  "max_lv": 5, "short": "+10% Dmg +1 Pierce",         "pair": "prism_laser"},
    "berserk_core":     {"id": "berserk_core",     "name": "BERSERK CORE",     "kind": "passive",  "max_lv": 5, "short": "Up to +45% Low-HP Dmg",      "pair": "nova_mine"},
    # Wave 1 Passives
    "thermal_core":     {"id": "thermal_core",     "name": "THERMAL CORE",     "kind": "passive",  "max_lv": 5, "short": "+25% Burn/DoT +8% Dmg",      "pair": "solar_flamer"},
    "kinetic_coil":     {"id": "kinetic_coil",     "name": "KINETIC COIL",     "kind": "passive",  "max_lv": 5, "short": "+25% Knockback +10% Dmg",    "pair": "flak_cannon"},
    "vector_lens":      {"id": "vector_lens",      "name": "VECTOR LENS",      "kind": "passive",  "max_lv": 5, "short": "+2 Bounces +8% Crit",        "pair": "ricochet_chakram"},
    "singularity_lens": {"id": "singularity_lens", "name": "EVENT LENS",       "kind": "passive",  "max_lv": 5, "short": "+14% Boss Dmg +12% AoE",     "pair": "gravity_tether"},
    "targeting_array":  {"id": "targeting_array",  "name": "TARGET ARRAY",     "kind": "passive",  "max_lv": 5, "short": "-10% Subweapon CD +6% Crit", "pair": "orbital_beacon"},
    "hive_protocol":    {"id": "hive_protocol",    "name": "HIVE PROTOCOL",    "kind": "passive",  "max_lv": 5, "short": "+22% DoT & +12% Ability Pwr","pair": "swarm_nanites"},

    # --- Wave 3: 4 Bullet-Hell Risk/Reward Pact Modules ---
    "pact_graze":          {"id": "pact_graze",          "name": "GRAZE CAPACITOR", "kind": "pact", "max_lv": 3, "short": "Near-Misses Fire Arcs + Ult", "pair": ""},
    "pact_phase_siphon":   {"id": "pact_phase_siphon",   "name": "PHASE SIPHON",    "kind": "pact", "max_lv": 3, "short": "Dash Eats Bullets -> Shield", "pair": ""},
    "pact_glass_overdrive":{"id": "pact_glass_overdrive","name": "GLASS OVERDRIVE", "kind": "pact", "max_lv": 3, "short": "+38% Dmg, -15% Max HP",       "pair": ""},
    "pact_blood_forge":    {"id": "pact_blood_forge",    "name": "BLOOD FORGE",     "kind": "pact", "max_lv": 3, "short": "+20% ROF +14% Crit, -12 HP",  "pair": ""},

    # --- Wave 5: 5 Boss-Drop Signature Modules (Unlocked by defeating Bosses!) ---
    "sig_helios":    {"id": "sig_helios",    "name": "HELIOS CORONA",      "kind": "boss_sig", "max_lv": 3, "short": "Radiates Solar Flare Rings",     "pair": "", "boss_req": "boss_helios"},
    "sig_leviathan": {"id": "sig_leviathan", "name": "LEVIATHAN PRISM",    "kind": "boss_sig", "max_lv": 3, "short": "Boomerang Frost Starburst",      "pair": "", "boss_req": "boss_leviathan"},
    "sig_kronos":    {"id": "sig_kronos",    "name": "KRONOS CLOCKWORK",   "kind": "boss_sig", "max_lv": 3, "short": "Sweeping Time-Shear Laser",      "pair": "", "boss_req": "boss_kronos"},
    "sig_seraph":    {"id": "sig_seraph",    "name": "SERAPHIM LANCES",    "kind": "boss_sig", "max_lv": 3, "short": "Converging Astral Spear Volley", "pair": "", "boss_req": "boss_seraph"},
    "sig_archivist": {"id": "sig_archivist", "name": "ARCHIVIST PROTOCOL", "kind": "boss_sig", "max_lv": 3, "short": "Auto-Singularity Void Barrage",  "pair": "", "boss_req": "boss_archivist"},
}

EVOLUTIONS: dict[str, dict] = {
    "evo_gatling":        {"id": "evo_gatling",        "name": "HYPERION GATLING", "weapon": "twin_cannon",      "passive": "overclock_core",   "short": "5-Stream Golden Storm"},
    "evo_tempest":        {"id": "evo_tempest",        "name": "TEMPEST SWARM",    "weapon": "homing_missiles",  "passive": "chain_lightning",  "short": "Arcing Lightning Rockets"},
    "evo_vortex":         {"id": "evo_vortex",         "name": "CRIMSON VORTEX",   "weapon": "orbit_saw",        "passive": "crit_optics",      "short": "6 Giant Crit Sawblades"},
    "evo_hyper":          {"id": "evo_hyper",          "name": "HYPERLANCE BEAM",  "weapon": "rail_beam",        "passive": "phase_thrusters",  "short": "Triple Piercing Rail"},
    "evo_nova":           {"id": "evo_nova",           "name": "SINGULARITY NOVA", "weapon": "plasma_mortar",    "passive": "gravity_core",     "short": "Black-Hole Mortar Blasts"},
    "evo_seraph":         {"id": "evo_seraph",         "name": "SERAPHIM FLEET",   "weapon": "pulse_drone",      "passive": "shield_matrix",    "short": "4 Shielded Laser Drones"},
    "evo_reaper":         {"id": "evo_reaper",         "name": "ASTRAL REAPER",    "weapon": "void_scythe",      "passive": "vampiric_siphon",  "short": "Twin Leeching Void Scythes"},
    "evo_glacier":        {"id": "evo_glacier",        "name": "ABSOLUTE ZERO",    "weapon": "cryo_shard",       "passive": "chrono_coil",      "short": "360 Cryo Shatter Ring"},
    "evo_prism":          {"id": "evo_prism",          "name": "SOLAR PRISMATICA", "weapon": "prism_laser",      "passive": "echo_matrix",      "short": "Triple Auto-Lock Beams"},
    "evo_cataclysm":      {"id": "evo_cataclysm",      "name": "CATACLYSM CORE",   "weapon": "nova_mine",        "passive": "berserk_core",     "short": "Chain-Detonating Star Mines"},
    # Wave 1 Evolutions
    "evo_inferno":        {"id": "evo_inferno",        "name": "SOLAR INFERNO",    "weapon": "solar_flamer",     "passive": "thermal_core",     "short": "360 Coronal Flame Ring"},
    "evo_shrapnel":       {"id": "evo_shrapnel",       "name": "STARBURST FLAK",   "weapon": "flak_cannon",      "passive": "kinetic_coil",     "short": "Explosive Shrapnel Wall"},
    "evo_astral_chakram": {"id": "evo_astral_chakram", "name": "ASTRAL CHAKRAM",   "weapon": "ricochet_chakram", "passive": "vector_lens",      "short": "Twin 8-Bounce Splitting Discs"},
    "evo_void_tether":    {"id": "evo_void_tether",    "name": "ECLIPSE TETHER",   "weapon": "gravity_tether",   "passive": "singularity_lens", "short": "Triple Crushing Void Beams"},
    "evo_exterminatus":   {"id": "evo_exterminatus",   "name": "SOLAR JUDGMENT",   "weapon": "orbital_beacon",   "passive": "targeting_array",  "short": "Triple Orbital Laser Pillars"},
    "evo_grey_goo":       {"id": "evo_grey_goo",       "name": "APEX SWARM",       "weapon": "swarm_nanites",    "passive": "hive_protocol",    "short": "Self-Replicating Nanite Storm"},
}

# Wave 4: Cross-Weapon Dual Fusions (unlocked when BOTH parent weapons reach LV 3+!)
DUAL_FUSIONS: dict[str, dict] = {
    "fusion_storm_rail":   {"id": "fusion_storm_rail",   "name": "TEMPEST RAILCANNON", "weapon_a": "rail_beam",     "weapon_b": "homing_missiles",  "short": "Piercing Rails + Arc Missiles"},
    "fusion_cryo_saw":     {"id": "fusion_cryo_saw",     "name": "GLACIAL SAWS",       "weapon_a": "orbit_saw",     "weapon_b": "cryo_shard",       "short": "Freezing Shatter Sawblades"},
    "fusion_solar_mortar": {"id": "fusion_solar_mortar", "name": "SUPERNOVA MORTAR",   "weapon_a": "plasma_mortar", "weapon_b": "solar_flamer",     "short": "Burning Singularity Shells"},
    "fusion_void_chakram": {"id": "fusion_void_chakram", "name": "ECLIPSE CHAKRAM",    "weapon_a": "void_scythe",   "weapon_b": "ricochet_chakram", "short": "Bouncing Void Reaper Blades"},
}

# Wave 2: Draft Rarity Tiers for Module Cards (including super-rare MYTHIC tier!)
DRAFT_RARITIES: dict[str, dict] = {
    "STANDARD":    {"label": "STANDARD",    "col": (110, 215, 245), "bonus_text": ""},
    "OVERCLOCKED": {"label": "OVERCLOCKED", "col": (178, 128, 255), "bonus_text": "+5% DMG  +3% CRIT"},
    "PROTOTYPE":   {"label": "PROTOTYPE",   "col": (255, 198, 72),  "bonus_text": "+9% DMG  +5% CRIT  +15 HP"},
    "MYTHIC":      {"label": "MYTHIC",      "col": (255, 86, 218),  "bonus_text": "SUPER RARE  +9% DMG  +5% CRIT"},
}

# ===========================================================================
# 8. ACHIEVEMENTS (Tracked in save_data['achievements'], Auto-Rewarded!)
# ===========================================================================
ACHIEVEMENTS: list[dict] = [
    {"id": "first_blood",     "name": "FIRST DESCENT",       "desc": "Clear any planet Sector Boss.",                         "aether": 400,  "cores": 1},
    {"id": "vanguard_slayer", "name": "VANGUARD SLAYER",     "desc": "Defeat an Orbit-3 Vanguard Mini-Boss.",                 "aether": 350,  "cores": 1},
    {"id": "untouchable",     "name": "UNTOUCHABLE ACE",     "desc": "Achieve an S-Rank Sector Victory.",                     "aether": 750,  "cores": 2},
    {"id": "boss_speedrun",   "name": "APEX EXECUTIONER",    "desc": "Defeat a Final Sector Boss in under 45 seconds.",       "aether": 600,  "cores": 2},
    {"id": "evolutionist",    "name": "SYNERGY ARCHITECT",   "desc": "Forge an Evolved Weapon or Dual Fusion in a run.",      "aether": 500,  "cores": 1},
    {"id": "counter_breaker", "name": "PROTOCOL BREAKER",    "desc": "Clear a planet while countering the Archivist AI.",     "aether": 550,  "cores": 1},
    {"id": "fleet_commander", "name": "FLEET COMMANDER",     "desc": "Own 6 or more distinct ships in the Hangar.",           "aether": 600,  "cores": 2},
    {"id": "starforged",      "name": "STARFORGED CHASSIS",  "desc": "Ascend any spaceship to 5 Stars or higher.",            "aether": 800,  "cores": 3},
    {"id": "heat_survivor",   "name": "SOLAR CRUCIBLE",      "desc": "Clear a planet at Ascension Heat 3 or higher.",         "aether": 900,  "cores": 3},
    {"id": "sector_conqueror","name": "SECTOR CONQUEROR",    "desc": "Clear 4 or more unique planets.",                       "aether": 1000, "cores": 3},
    {"id": "grand_orrery",    "name": "SOVEREIGN OF ORRERY", "desc": "Clear all 7 Sector Planets.",                           "aether": 2000, "cores": 5},
    {"id": "endless_diver",   "name": "ABYSSAL DIVER",       "desc": "Clear Loop 2 (Double Boss) in Endless Abyss.",          "aether": 1200, "cores": 3},
]

# ===========================================================================
# 9. DIFFICULTY TIERS, SHIP CLASS ROLES, EXCLUSIVE SHARD SHIPS & RUN MODIFIERS
# ===========================================================================
DIFFICULTY_TIERS: list[dict] = [
    {"id": "easy",    "name": "EASY",    "hp_mul": 1.00, "dmg_mul": 1.15, "spd_mul": 1.00, "rew_mul": 1.00, "heal_mul": 0.90, "med_drop": 0.032, "med_val": 16.0, "col": (84, 240, 178)},
    {"id": "medium",  "name": "MEDIUM",  "hp_mul": 1.40, "dmg_mul": 1.48, "spd_mul": 1.10, "rew_mul": 1.40, "heal_mul": 0.78, "med_drop": 0.022, "med_val": 14.0, "col": (72, 232, 255)},
    {"id": "hard",    "name": "HARD",    "hp_mul": 1.95, "dmg_mul": 1.88, "spd_mul": 1.20, "rew_mul": 1.95, "heal_mul": 0.65, "med_drop": 0.015, "med_val": 12.0, "col": (255, 168, 62)},
    {"id": "demonic", "name": "DEMONIC", "hp_mul": 2.75, "dmg_mul": 2.45, "spd_mul": 1.32, "rew_mul": 2.85, "heal_mul": 0.50, "med_drop": 0.008, "med_val": 10.0, "col": (255, 68, 108)},
]

SHIP_ROLES: dict[str, dict] = {
    "VANGUARD":   {"name": "VANGUARD",   "tag": "TANK",       "col": (84, 240, 178),  "perk": "+18% Armor & Periodic Team Aegis Barrier"},
    "SUPPORT":    {"name": "SUPPORT",    "tag": "REPAIR",     "col": (72, 232, 255),  "perk": "Auto-Repair Pulse (+3% HP every 5s) & Shield Regen"},
    "ASSASSIN":   {"name": "ASSASSIN",   "tag": "STRIKER",    "col": (255, 76, 152),  "perk": "+28% Boss Execution Damage below 35% HP"},
    "CONTROLLER": {"name": "CONTROLLER", "tag": "DISRUPT",    "col": (190, 118, 255), "perk": "Dash Emits Bullet-Erase Shockwave + Slows Hostiles"},
    "ARTILLERY":  {"name": "ARTILLERY",  "tag": "SWARM",      "col": (255, 198, 72),  "perk": "+24% AoE Radius & Explosive Swarm Clear"},
}

SHIP_ROLE_MAP: dict[str, str] = {
    "solaris_00": "ARTILLERY", "umbra_ix": "ASSASSIN", "mantis_03": "ASSASSIN", "orrery_prime": "CONTROLLER", "hyperion_omega": "ARTILLERY",
    "seraph_xii": "SUPPORT", "spark_04": "CONTROLLER", "pulse_08": "ARTILLERY", "hive_06": "SUPPORT", "prism_11": "CONTROLLER",
    "tempest_14": "ASSASSIN", "warden_16": "VANGUARD", "vex_09": "ASSASSIN", "kestrel_iv": "ASSASSIN", "bastion_vii": "VANGUARD",
    "dart_02": "ASSASSIN", "glint_01": "CONTROLLER", "anvil_05": "VANGUARD", "vector_07": "ASSASSIN", "scout_10": "SUPPORT",
    "aegis_prime": "VANGUARD", "chronos_zero": "SUPPORT",
}

# 2 Exclusive Non-Gacha Ships craftable ONLY with Sovereign Shards from Hunt / Endless!
SHARD_EXCLUSIVE_SHIPS: dict[str, dict] = {
    "aegis_prime": {
        "id": "aegis_prime", "name": "AEGIS-PRIME", "short": "AEGIS-PR", "tier": "SSR", "rarity_stars": 5, "base_stars": 5, "shard_cost": 120,
        "role": "VANGUARD", "wingmate_role": "TANK", "subtitle": "FORTRESS BASTION (SHARD EXCLUSIVE)",
        "hp": 240, "speed": 318.0, "damage": 22.0, "fire_rate": 3.6, "crit": 0.14, "armor": 0.24,
        "passive_name": "CITADEL BULWARK", "passive_short": "Auto-Barrier 7s + Reflect", "passive_desc": "Auto-Barrier every 7s + reflects blocked shots.",
        "ult_name": "AEGIS DOME", "ult_short": "Erase Bullets +3 Shield", "ult_desc": "Erases all hostile bullets & grants +3 Shield + 5s Invuln Burst.",
    },
    "chronos_zero": {
        "id": "chronos_zero", "name": "CHRONOS-ZERO", "short": "CHRONO-0", "tier": "SSR", "rarity_stars": 5, "base_stars": 5, "shard_cost": 120,
        "role": "SUPPORT", "wingmate_role": "SUPPORT", "subtitle": "TEMPORAL MEDIC (SHARD EXCLUSIVE)",
        "hp": 190, "speed": 355.0, "damage": 20.0, "fire_rate": 4.1, "crit": 0.16, "armor": 0.12,
        "passive_name": "CHRONO REPAIR", "passive_short": "+4% HP/5s + 30% Slow", "passive_desc": "Restores +4% HP every 5s & slows nearby enemies 30%.",
        "ult_name": "TIME REWIND", "ult_short": "+40% Heal + 70% Slow", "ult_desc": "Heals +40% HP, slows all hostiles 70% for 5s & charges Nova.",
    },
}

for _sid, _sdef in SHARD_EXCLUSIVE_SHIPS.items():
    if _sid not in SHIPS:
        SHIPS[_sid] = _sdef
    if _sid not in SHIP_ORDER:
        SHIP_ORDER.append(_sid)

# Rebalance Skill Tree costs upward (2.3x steeper grind so 1 run can't max the tree!)
for _node in SKILL_TREE.values():
    if _node.get("cost", 0) > 0:
        _node["cost"] = int(round(_node["cost"] * 2.3 / 10.0) * 10)

# 12 Icon-Driven Run Modifiers for Sovereign Hunt & Endless Abyss (+Sovereign Shards!)
RUN_MODIFIERS: list[dict] = [
    {"id": "mod_fog",         "code": "FOG",  "name": "FOG OF WAR",      "shard_mul": 0.30, "col": (140, 125, 255), "short": "Tight vision halo around ship"},
    {"id": "mod_siege_laser", "code": "BEAM", "name": "SIEGE LASER",     "shard_mul": 0.35, "col": (255, 130, 62),  "short": "Standing still >1.5s locks laser"},
    {"id": "mod_ghost_coop",  "code": "GHOST","name": "GHOST PHASE",     "shard_mul": 0.25, "col": (185, 225, 255), "short": "Ship turns invisible periodically"},
    {"id": "mod_big_bullets", "code": "ORB+", "name": "GIANT BULLETS",   "shard_mul": 0.30, "col": (255, 86, 132),  "short": "Enemy projectiles 1.6x larger"},
    {"id": "mod_fast_enemies","code": "SPD+", "name": "HYPER HOSTILES",  "shard_mul": 0.35, "col": (255, 198, 72),  "short": "+35% enemy speed & fire rate"},
    {"id": "mod_big_swarm",   "code": "SWARM","name": "MEGA SWARM",      "shard_mul": 0.40, "col": (255, 118, 78),  "short": "+60% enemy count per wave"},
    {"id": "mod_titan_hulls", "code": "TITAN","name": "TITAN ENEMIES",   "shard_mul": 0.35, "col": (255, 92, 188),  "short": "Enemies 1.45x larger & +45% HP"},
    {"id": "mod_double_boss", "code": "2X B", "name": "DOUBLE BOSS",     "shard_mul": 0.65, "col": (255, 58, 92),   "short": "+1 simultaneous Boss per fight"},
    {"id": "mod_x2_diff",     "code": "2X",   "name": "2X DIFFICULTY",   "shard_mul": 0.55, "col": (255, 68, 68),   "short": "2x Hostile HP & +50% Damage"},
    {"id": "mod_glass",       "code": "GLAS", "name": "GLASS PROTOCOL",  "shard_mul": 0.45, "col": (96, 238, 255),  "short": "+55% Dmg dealt & taken by all"},
    {"id": "mod_ricochet",    "code": "RICO", "name": "RICOCHET WALLS",  "shard_mul": 0.30, "col": (84, 240, 178),  "short": "Enemy shots bounce once off walls"},
    {"id": "mod_zero_g",      "code": "0-G",  "name": "ZERO-G DRIFT",    "shard_mul": 0.25, "col": (170, 145, 255), "short": "Low-friction orbital momentum"},
]

TEAM_BUFFS: list[dict] = [
    {"id": "tb_big_shots",  "name": "TITAN SALVO",     "short": "+20% Bullet Size & +6% Base Dmg",  "col": (255, 198, 72)},
    {"id": "tb_hyper_rof",  "name": "OVERCLOCK SQUAD", "short": "+10% Team Fire Rate",              "col": (72, 232, 255)},
    {"id": "tb_fast_proj",  "name": "HYPERSONIC RAIL", "short": "+20% Bullet Speed & +1 Pierce",    "col": (178, 128, 255)},
    {"id": "tb_aegis_wave", "name": "SQUADRON AEGIS",  "short": "+1 Shield & +14% Max HP",          "col": (84, 240, 178)},
    {"id": "tb_crit_surge", "name": "APEX OPTICS",     "short": "+7% Team Crit & +16% Crit Dmg",    "col": (255, 118, 152)},
]

MAJOR_TEAM_BUFFS: list[dict] = [
    {"id": "mtb_nova_core",   "name": "SOVEREIGN OVERDRIVE", "short": "+8% Base Dmg, +1 Pierce & +25% Heal",        "col": (255, 204, 72)},
    {"id": "mtb_chrono_flux", "name": "CHRONO ASCENSION",    "short": "+10% ROF, -14% Dash CD & +15% Ult Charge",   "col": (72, 232, 255)},
    {"id": "mtb_immortal",    "name": "CITADEL BLESSING",    "short": "+16% Max HP, +1 Shield & +6% Armor",         "col": (84, 240, 178)},
    {"id": "mtb_phantom",     "name": "PHANTOM THRUSTERS",   "short": "+12% Move Spd, -16% Dash CD & +1 Shield",    "col": (112, 218, 255)},
    {"id": "mtb_precision",   "name": "PRECISION PROTOCOL",  "short": "+8% Crit Chance, +20% Crit Dmg & +1 Pierce", "col": (255, 118, 152)},
    {"id": "mtb_siphon",      "name": "SIPHON MATRIX",       "short": "+1.5% Life Leech, +12 Room Heal & +12% HP",  "col": (190, 118, 255)},
    {"id": "mtb_cataclysm",   "name": "CATACLYSM CORE",      "short": "+16% AoE Radius, +14% Ability Pwr & +14% DoT","col": (255, 138, 68)},
    {"id": "mtb_ricochet",    "name": "PRISM RICOCHET",      "short": "+1 Bounce, +16% Bullet Spd & +1 Pierce",     "col": (92, 242, 215)},
    {"id": "mtb_vanguard",    "name": "VANGUARD COMMAND",    "short": "+12% Boss Dmg, +15% Vent Pwr & +1 Shield",   "col": (255, 192, 92)},
]


# ===========================================================================
# 10. HOLLOW SOVEREIGN EXO-RIG (PLANET 10 GATE, 10-PART BLUEPRINT & BOSS CHIPS)
# ===========================================================================
EXO_RIG_UNLOCK_SECTOR_IDX: int = 9  # Planet 10: SECTOR X — OBSIDIAN MAW (0-indexed)

EXO_RIG_BLUEPRINT: list[dict] = [
    # Arranged around the central holographic blueprint just like LDoE Chopper assembly!
    # Top row (2)
    {"id": "alloy_bolts",      "name": "ALLOY BOLTS",      "short": "BOLTS",  "need": 30, "tier": "COMMON", "col": (165, 198, 224), "slot": "top_l"},
    {"id": "gyro_bearings",    "name": "GYRO BEARINGS",    "short": "GYRO",   "need": 10, "tier": "RARE",   "col": (92, 228, 255),  "slot": "top_r"},
    # Left column (3)
    {"id": "reactor_pistons",  "name": "REACTOR PISTONS",  "short": "PISTON", "need": 20, "tier": "COMMON", "col": (255, 186, 82),  "slot": "left_0"},
    {"id": "aether_wiring",    "name": "AETHER WIRING",    "short": "WIRING", "need": 10, "tier": "RARE",   "col": (84, 240, 178),  "slot": "left_1"},
    {"id": "vector_thrusters", "name": "VECTOR THRUSTERS", "short": "THRUST", "need": 2,  "tier": "EPIC",   "col": (178, 122, 255), "slot": "left_2"},
    # Right column (3)
    {"id": "neural_core",      "name": "NEURAL CORE",      "short": "NEURAL", "need": 1,  "tier": "MYTHIC", "col": (255, 76, 152),  "slot": "right_0"},
    {"id": "sovereign_cell",   "name": "SOVEREIGN CELL",   "short": "CELL",   "need": 1,  "tier": "MYTHIC", "col": (255, 212, 72),  "slot": "right_1"},
    {"id": "module_pods",      "name": "MODULE PODS",      "short": "PODS",   "need": 4,  "tier": "EPIC",   "col": (96, 218, 255),  "slot": "right_2"},
    # Bottom row (2)
    {"id": "void_seals",       "name": "VOID SEALS",       "short": "SEALS",  "need": 20, "tier": "COMMON", "col": (146, 176, 215), "slot": "bot_l"},
    {"id": "titanium_scrap",   "name": "TITANIUM SCRAP",   "short": "SCRAP",  "need": 30, "tier": "COMMON", "col": (195, 208, 225), "slot": "bot_r"},
]

EXO_RIG_BLUEPRINT_MAP: dict[str, dict] = {p["id"]: p for p in EXO_RIG_BLUEPRINT}

EXO_RIG_FRAMES: dict[str, dict] = {
    "hollow_aegis": {
        "id": "hollow_aegis", "name": "HOLLOW AEGIS", "tag": "BALANCED",
        "col": (72, 232, 255), "hdr": (0.45, 2.55, 2.95),
        "hp": 140.0, "dmg": 4.0, "fr": 0.35, "spd": 12.0, "armor": 0.08, "weight": 48, "en": 52,
        "short": "+140 Rig HP  +4 DMG  +8% Armor",
    },
    "hollow_striker": {
        "id": "hollow_striker", "name": "HOLLOW STRIKER", "tag": "ASSAULT",
        "col": (255, 198, 72), "hdr": (2.90, 1.95, 0.42),
        "hp": 105.0, "dmg": 9.5, "fr": 0.75, "spd": 24.0, "armor": 0.04, "weight": 42, "en": 64,
        "short": "+105 Rig HP  +9.5 DMG  +0.75 ROF",
    },
    "hollow_phantom": {
        "id": "hollow_phantom", "name": "HOLLOW PHANTOM", "tag": "AGILE",
        "col": (188, 118, 255), "hdr": (2.05, 0.78, 2.95),
        "hp": 115.0, "dmg": 6.5, "fr": 0.55, "spd": 42.0, "armor": 0.06, "weight": 34, "en": 58,
        "short": "+115 Rig HP  +42 SPD  +0.55 ROF",
    },
}

EXO_RIG_WINGS: dict[str, dict] = {
    "arc_pylons": {
        "id": "arc_pylons", "name": "ARC PYLONS", "col": (72, 232, 255),
        "hp": 15.0, "dmg": 3.5, "fr": 0.35, "spd": 0.0, "weight": 18, "en": 22,
        "short": "+3.5 DMG  +0.35 ROF  +15 Rig HP",
    },
    "nova_rails": {
        "id": "nova_rails", "name": "NOVA RAILS", "col": (255, 138, 68),
        "hp": 10.0, "dmg": 6.5, "fr": 0.15, "spd": -6.0, "weight": 26, "en": 28,
        "short": "+6.5 DMG  +10 Rig HP  Heavy Rails",
    },
    "aegis_vanes": {
        "id": "aegis_vanes", "name": "AEGIS VANES", "col": (84, 240, 178),
        "hp": 45.0, "dmg": 1.5, "fr": 0.20, "spd": 6.0, "weight": 22, "en": 16,
        "short": "+45 Rig HP  +6 SPD  Reinforced",
    },
}

EXO_RIG_THRUSTERS: dict[str, dict] = {
    "ion_halo": {
        "id": "ion_halo", "name": "ION HALO", "col": (84, 240, 178),
        "hp": 15.0, "dmg": 0.0, "fr": 0.15, "spd": 20.0, "weight": 12, "en": 14,
        "short": "+20 SPD  +15 Rig HP  +0.15 ROF",
    },
    "blink_jets": {
        "id": "blink_jets", "name": "BLINK JETS", "col": (178, 122, 255),
        "hp": 0.0, "dmg": 1.5, "fr": 0.25, "spd": 36.0, "weight": 10, "en": 20,
        "short": "+36 SPD  +0.25 ROF  Hyper-Agile",
    },
    "vector_boost": {
        "id": "vector_boost", "name": "VECTOR BOOST", "col": (255, 204, 72),
        "hp": 30.0, "dmg": 2.0, "fr": 0.05, "spd": 14.0, "weight": 16, "en": 18,
        "short": "+30 Rig HP  +2 DMG  +14 SPD",
    },
}

EXO_RIG_SKILL_CHIPS: dict[str, dict] = {
    "chip_helios": {
        "id": "chip_helios", "boss_id": "boss_helios", "name": "HELIOS CORONA", "code": "SOLAR",
        "col": (255, 196, 68), "hdr": (2.95, 1.88, 0.38), "cd": 8.5,
        "short": "Fires 12 piercing solar flares in a 360 nova burst",
    },
    "chip_leviathan": {
        "id": "chip_leviathan", "boss_id": "boss_leviathan", "name": "CRYO MAELSTROM", "code": "CRYO",
        "col": (72, 232, 255), "hdr": (0.45, 2.55, 2.95), "cd": 8.0,
        "short": "Launches 8 frost-seeking needles that chill hostiles",
    },
    "chip_kronos": {
        "id": "chip_kronos", "boss_id": "boss_kronos", "name": "KRONOS RAIL-LANCE", "code": "RAIL",
        "col": (255, 118, 62), "hdr": (2.90, 0.92, 0.35), "cd": 7.5,
        "short": "Fires a twin high-velocity railgun volley at nearest foe",
    },
    "chip_seraph": {
        "id": "chip_seraph", "boss_id": "boss_seraph", "name": "SERAPH AEGIS PULSE", "code": "AEGIS",
        "col": (84, 240, 178), "hdr": (0.45, 2.85, 1.65), "cd": 10.0,
        "short": "Erases nearby enemy bullets & blasts a shock ring",
    },
    "chip_archivist": {
        "id": "chip_archivist", "boss_id": "boss_archivist", "name": "ARCHIVIST SINGULARITY", "code": "VOID",
        "col": (198, 108, 255), "hdr": (2.15, 0.72, 2.95), "cd": 9.5,
        "short": "Deploys a gravity singularity that pulls & shreds foes",
    },
}


def is_exo_rig_unlocked(save_data: dict) -> bool:
    """Planet 10 (Sector X — Obsidian Maw, index 9) MUST be cleared to unlock Exo-Rig Bay & boss drops."""
    cleared = save_data.get("cleared_sectors", [])
    return EXO_RIG_UNLOCK_SECTOR_IDX in cleared


def is_exo_rig_blueprint_complete(save_data: dict) -> bool:
    exo = save_data.get("exo_rig", {})
    inst = exo.get("installed", {})
    return all(int(inst.get(p["id"], 0)) >= p["need"] for p in EXO_RIG_BLUEPRINT)


def compute_exo_rig_stats(save_data: dict) -> dict:
    exo = save_data.get("exo_rig", {})
    unlocked = is_exo_rig_unlocked(save_data)
    finalized = bool(exo.get("finalized", False))
    equipped = bool(exo.get("equipped", False))
    active = unlocked and finalized and equipped
    fid = exo.get("frame_id", "hollow_aegis")
    wid = exo.get("wing_id", "arc_pylons")
    tid = exo.get("thruster_id", "ion_halo")
    fr = EXO_RIG_FRAMES.get(fid, EXO_RIG_FRAMES["hollow_aegis"])
    wg = EXO_RIG_WINGS.get(wid, EXO_RIG_WINGS["arc_pylons"])
    th = EXO_RIG_THRUSTERS.get(tid, EXO_RIG_THRUSTERS["ion_halo"])
    chip_id = exo.get("equipped_chip")
    if chip_id not in EXO_RIG_SKILL_CHIPS or chip_id not in exo.get("owned_chips", []):
        chip_id = None
    return {
        "unlocked": unlocked,
        "finalized": finalized,
        "equipped": equipped,
        "active": active,
        "max_hp": float(fr["hp"] + wg["hp"] + th["hp"]),
        "dmg_bonus": float(fr["dmg"] + wg["dmg"] + th["dmg"]),
        "fr_bonus": float(fr["fr"] + wg["fr"] + th["fr"]),
        "spd_bonus": float(fr["spd"] + wg["spd"] + th["spd"]),
        "armor_bonus": float(fr["armor"]),
        "weight": int(fr["weight"] + wg["weight"] + th["weight"]),
        "en_load": int(fr["en"] + wg["en"] + th["en"]),
        "frame_id": fid,
        "wing_id": wid,
        "thruster_id": tid,
        "skill_chip": chip_id,
    }


def roll_exo_rig_boss_drops(
    save_data: dict,
    boss_id: str,
    difficulty_idx: int = 0,
    mode: str = "campaign",
) -> list[dict]:
    """Roll Exo-Rig blueprint parts & Boss Skill Chips on Final Boss kill.

    STRICT GATE: Returns [] (zero drops) if Planet 10 (sector index 9) is NOT cleared!
    """
    if not is_exo_rig_unlocked(save_data):
        return []

    exo = save_data.setdefault("exo_rig", {})
    inv = exo.setdefault("inventory", {})
    inst = exo.setdefault("installed", {})
    owned_chips = exo.setdefault("owned_chips", [])
    pity = int(exo.get("pity_kills", 0)) + 1

    # Difficulty tier scaling: EASY 1.0x < MEDIUM 1.35x < HARD 1.80x < DEMONIC 2.40x
    diff_idx = max(0, min(3, int(difficulty_idx)))
    diff_mul = (1.00, 1.35, 1.80, 2.40)[diff_idx]
    mode_mul = 1.25 if mode in ("hunt", "endless") else 1.0
    rng = random.Random()
    drops: list[dict] = []

    def _still_needs(pid: str) -> bool:
        need = EXO_RIG_BLUEPRINT_MAP[pid]["need"]
        have = int(inst.get(pid, 0)) + int(inv.get(pid, 0))
        return have < need

    # 1. Guaranteed common/uncommon structural salvage bundle (scales with difficulty)
    commons = ["alloy_bolts", "titanium_scrap", "reactor_pistons", "void_seals"]
    rares = ["gyro_bearings", "aether_wiring"]
    epics = ["vector_thrusters", "module_pods"]
    mythics = ["neural_core", "sovereign_cell"]

    # Pick 2 common bundles
    common_pool = [p for p in commons if _still_needs(p)] or commons
    for pid in rng.sample(common_pool, min(2, len(common_pool))):
        qty = max(1, int(round(rng.randint(2, 4) * diff_mul * mode_mul)))
        inv[pid] = int(inv.get(pid, 0)) + qty
        pdef = EXO_RIG_BLUEPRINT_MAP[pid]
        drops.append({"id": pid, "qty": qty, "name": pdef["name"], "col": pdef["col"], "kind": "part"})

    # 2. Rare part roll (45% base * diff_mul)
    if rng.random() < min(0.95, 0.45 * diff_mul * mode_mul):
        rare_pool = [p for p in rares if _still_needs(p)] or rares
        pid = rng.choice(rare_pool)
        qty = 1 + (1 if diff_idx >= 2 and rng.random() < 0.55 else 0)
        inv[pid] = int(inv.get(pid, 0)) + qty
        pdef = EXO_RIG_BLUEPRINT_MAP[pid]
        drops.append({"id": pid, "qty": qty, "name": pdef["name"], "col": pdef["col"], "kind": "part"})

    # 3. Epic part roll (20% base * diff_mul)
    if rng.random() < min(0.80, 0.20 * diff_mul * mode_mul):
        epic_pool = [p for p in epics if _still_needs(p)] or epics
        pid = rng.choice(epic_pool)
        inv[pid] = int(inv.get(pid, 0)) + 1
        pdef = EXO_RIG_BLUEPRINT_MAP[pid]
        drops.append({"id": pid, "qty": 1, "name": pdef["name"], "col": pdef["col"], "kind": "part"})

    # 4. Mythic 1/1 part roll with soft pity (from kill 8) and hard pity (kill 15)
    needed_mythics = [p for p in mythics if _still_needs(p)]
    if needed_mythics:
        base_m = 0.05 * diff_mul * mode_mul
        pity_bonus = max(0, pity - 7) * 0.08
        if pity >= 15 or rng.random() < min(1.0, base_m + pity_bonus):
            pid = rng.choice(needed_mythics)
            inv[pid] = int(inv.get(pid, 0)) + 1
            pdef = EXO_RIG_BLUEPRINT_MAP[pid]
            drops.append({"id": pid, "qty": 1, "name": pdef["name"], "col": pdef["col"], "kind": "mythic"})
            pity = 0
    exo["pity_kills"] = pity

    # 5. Boss Sovereign Skill Chip drop (35% base * diff_mul, guaranteed on Hard/Demonic if missing)
    chip_match = next((c for c in EXO_RIG_SKILL_CHIPS.values() if c["boss_id"] == boss_id), None)
    if chip_match and chip_match["id"] not in owned_chips:
        chip_chance = min(1.0, 0.35 * diff_mul * mode_mul)
        if diff_idx >= 2 or rng.random() < chip_chance:
            owned_chips.append(chip_match["id"])
            if not exo.get("equipped_chip"):
                exo["equipped_chip"] = chip_match["id"]
            drops.append({"id": chip_match["id"], "qty": 1, "name": f"CHIP: {chip_match['name']}", "col": chip_match["col"], "kind": "chip"})

    return drops
