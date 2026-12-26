"""Global constants, HDR palettes, and persistent save manager for STARLOCK ABYSS."""
from __future__ import annotations

import copy
import json
from pathlib import Path

TITLE = "STARLOCK ABYSS"
SUBTITLE = "SOVEREIGN PROTOCOL"
DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
TARGET_FPS = 60

# World & Camera (V1 exact +Y UP scale)
CAMERA_VIEW_H = 820.0
ARENA_HALF_W = 860.0
ARENA_HALF_H = 540.0
# Expanded Grand Multi-Wing Anchorage Base (3 Mode Portals + Pilot Profile + 4 Wings)!
HUB_HALF_W = 1480.0
HUB_HALF_H = 880.0
DOOR_HALF_SPAN = 90.0
BOSS_TETHER_RADIUS = 1650.0

# ---------------------------------------------------------------------------
# HDR Palette (RGB > 1.0 drives V1's crisp RGBA16F bloom)
# Strictly separated: Crimson/Orange = DANGER, Emerald/Gold/Violet = LOOT
# ---------------------------------------------------------------------------
COL_VEX_GOLD = (2.15, 1.55, 0.42)
COL_VEX_CORE = (0.55, 1.95, 2.55)
COL_VEX_HULL = (0.14, 0.17, 0.25)

COL_ALLY_BULLET = (0.45, 2.00, 2.45)
COL_ALLY_CRIT = (2.55, 1.95, 0.40)
COL_ALLY_RAIL = (0.95, 2.35, 2.65)
COL_ALLY_MISSILE = (2.45, 1.35, 0.32)
COL_ALLY_LIGHTNING = (0.85, 1.65, 2.75)
COL_ALLY_DRONE = (0.45, 2.25, 1.75)
COL_ALLY_SAW = (2.25, 0.85, 2.45)
COL_ALLY_CRYO = (0.42, 2.35, 2.75)
COL_ALLY_VOID = (1.95, 0.55, 2.70)
COL_ALLY_EVO = (2.75, 2.15, 0.58)
COL_SHIELD = (0.35, 1.80, 2.40)

# HOSTILE Attacks (ALWAYS Crimson / Hot Magenta / Molten Orange + bright white core)
COL_ENEMY_BULLET = (2.60, 0.22, 0.36)
COL_ENEMY_ORB = (2.65, 0.48, 0.14)
COL_ENEMY_PRISM = (2.75, 0.35, 1.45)
COL_ENEMY_SOLAR = (2.85, 1.45, 0.22)
COL_ENEMY_CORE = (2.90, 2.65, 2.60)
COL_ENEMY_TELEGRAPH = (2.45, 0.24, 0.42)

# FRIENDLY Pickups (100% distinct Emerald-Mint / Gold / Violet / Med)
COL_EXP_CRYSTAL = (0.20, 2.40, 1.38)
COL_EXP_HALO = (0.15, 1.45, 1.25)
COL_AETHERIUM = (2.40, 1.78, 0.28)
COL_STARLIGHT = (1.70, 0.82, 2.70)
COL_MED_NANITE = (0.32, 2.55, 0.88)

# AI Adaptation Mutation Colors
COL_MUT_CHAFF = (0.85, 2.15, 2.50)
COL_MUT_SHIELD = (2.45, 1.48, 0.25)
COL_MUT_GROUND = (1.68, 0.55, 2.55)
COL_MUT_BLINK = (2.40, 0.35, 1.80)
COL_MUT_SNARE = (2.30, 0.28, 0.95)

# HUD Colors (RGB 0..255)
UI_BG = (9, 12, 21, 228)
UI_PANEL = (14, 19, 32, 238)
UI_PANEL_ALT = (20, 26, 44, 242)
UI_BORDER = (62, 86, 128, 210)
UI_GOLD = (248, 198, 78)
UI_CYAN = (72, 225, 252)
UI_MINT = (52, 238, 158)
UI_CRIMSON = (252, 68, 98)
UI_VIOLET = (190, 118, 255)
UI_ORANGE = (255, 148, 62)
UI_TEXT = (240, 244, 252)
UI_MUTED = (144, 160, 188)

SAVE_PATH = Path(__file__).resolve().parent.parent / "save_data.json"


def default_save_data() -> dict:
    return {
        "version": 5,
        "aetherium": 180,
        "starlight_cores": 5,
        "gacha_pity_sr": 0,
        "gacha_pity_ssr": 0,
        "gacha_guaranteed_5star": False,
        "gacha_banner_idx": 0,
        "selected_ship": "vex_09",
        "display_ships": ["vex_09"],
        "unlocked_paints": ["default", "cyber_cyan", "solar_gold", "nova_coral"],
        "unlocked_skins": ["standard", "wireframe", "valkyrie"],
        "owned_ships": {
            "vex_09": {
                "stars": 3,
                "constellation": 0,
                "paint": "default",
                "skin": "standard",
                "parts": {"thrusters": 1, "hull": 1, "core": 1, "weapons": 1, "collector": 1},
            }
        },
        "skill_nodes": ["root_core"],
        "owned_relics": ["chrono_lens", "aether_magnet"],
        "equipped_relics": {"core": "chrono_lens", "tactical": None, "aux": "aether_magnet"},
        "unlocked_sectors": [0],
        "cleared_sectors": [],
        "endless_unlocked": True,
        "endless_best_wave": 0,
        "endless_best_loop": 0,
        "endless_best_bosses": 0,
        "hunt_best_time": 0.0,
        "hunt_clears": 0,
        "sovereign_shards": 0,
        "difficulty_idx": 0,
        "exo_rig": {
            "finalized": False,
            "equipped": False,
            "installed": {
                "alloy_bolts": 0,
                "gyro_bearings": 0,
                "reactor_pistons": 0,
                "aether_wiring": 0,
                "vector_thrusters": 0,
                "void_seals": 0,
                "titanium_scrap": 0,
                "neural_core": 0,
                "sovereign_cell": 0,
                "module_pods": 0,
            },
            "inventory": {
                "alloy_bolts": 0,
                "gyro_bearings": 0,
                "reactor_pistons": 0,
                "aether_wiring": 0,
                "vector_thrusters": 0,
                "void_seals": 0,
                "titanium_scrap": 0,
                "neural_core": 0,
                "sovereign_cell": 0,
                "module_pods": 0,
            },
            "pity_kills": 0,
            "frame_id": "hollow_aegis",
            "wing_id": "arc_pylons",
            "thruster_id": "ion_halo",
            "owned_chips": [],
            "equipped_chip": None,
        },
        "profile": {"callsign": "COMMANDER", "emblem": 0},
        "run_history": [],
        "achievements": [],
        "total_runs": 0,
        "best_score": 0,
        "codex": {
            "enemies_seen": [],
            "enemy_kills": {},
            "bosses_defeated": [],
            "evolutions_discovered": [],
        },
        "archivist_ai": {
            "weights": {
                "missile": 0.16,
                "rapid_fire": 0.22,
                "pierce": 0.14,
                "lightning_aoe": 0.14,
                "kiting": 0.17,
                "dash_spam": 0.17,
            },
            "history_runs": 0,
            "last_report": "BASELINE TELEMETRY",
        },
        "settings": {
            "bloom": True,
            "bloom_strength": 0.85,
            "screen_shake": True,
            "auto_fire": False,
            "master_volume": 0.85,
            "sfx_volume": 0.78,
            "music_volume": 0.55,
        },
    }


def _deep_merge(default: dict, loaded: dict) -> dict:
    out = copy.deepcopy(default)
    for k, v in loaded.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_save_data() -> dict:
    base = default_save_data()
    merged = base
    if SAVE_PATH.exists():
        try:
            with open(SAVE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                merged = _deep_merge(base, data)
        except Exception:
            pass
    # Ensure v2.2 customization & 6-bay display defaults on migrated saves
    owned = merged.setdefault("owned_ships", {})
    for sid, sdata in owned.items():
        if isinstance(sdata, dict):
            sdata.setdefault("paint", "default")
            sdata.setdefault("skin", "standard")
            sdata.setdefault("constellation", max(0, int(sdata.get("stars", 1)) - 1))
    disp = merged.get("display_ships")
    if not isinstance(disp, list) or not disp:
        merged["display_ships"] = list(owned.keys())[:6] or ["vex_09"]
    else:
        merged["display_ships"] = [s for s in disp if s in owned][:6] or [merged.get("selected_ship", "vex_09")]
    paints = merged.setdefault("unlocked_paints", ["default", "cyber_cyan", "solar_gold", "nova_coral"])
    if "default" not in paints:
        paints.insert(0, "default")
    skins = merged.setdefault("unlocked_skins", ["standard", "wireframe", "valkyrie"])
    if "standard" not in skins:
        skins.insert(0, "standard")
    if "wireframe" not in skins:
        skins.insert(1, "wireframe")
    if not isinstance(merged.get("exo_rig"), dict):
        merged["exo_rig"] = copy.deepcopy(base["exo_rig"])
    return merged


def write_save_data(data: dict) -> None:
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass
