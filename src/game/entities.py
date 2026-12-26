"""Game entities for STARLOCK ABYSS (strictly +Y UP world coordinates)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class Player:
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    angle: float = math.pi * 0.5
    radius: float = 16.0
    hp: float = 120.0
    max_hp: float = 120.0
    speed: float = 345.0
    damage: float = 18.0
    fire_rate: float = 3.6
    crit_chance: float = 0.12
    crit_mult: float = 1.75
    armor: float = 0.0
    pierce: int = 0
    magnet_range: float = 140.0
    gold_mul: float = 1.0
    exp_mul: float = 1.0
    ult_charge_mul: float = 1.0
    ability_pwr: float = 1.0
    aoe_mul: float = 1.0
    room_heal: float = 0.0
    life_steal: float = 0.0
    multishot: int = 0
    boss_dmg_mul: float = 1.0
    luck: float = 0.0
    combo_bonus: float = 0.0
    vent_pwr: float = 0.0

    # Combat state
    fire_cd: float = 0.0
    chain_lightning_cd: float = 0.0
    dash_cd: float = 0.0
    dash_cd_max: float = 1.40
    dash_timer: float = 0.0
    dash_dir_x: float = 0.0
    dash_dir_y: float = 1.0
    invuln: float = 0.0
    shield: int = 0
    shield_regen_timer: float = 0.0
    ult_charge: float = 0.0
    ult_active_timer: float = 0.0
    shot_counter: int = 0

    # Progression in run
    level: int = 1
    exp: float = 0.0
    exp_next: float = 65.0
    upgrades: dict[str, int] = field(default_factory=dict)
    evolutions: set[str] = field(default_factory=set)
    banished_modules: set[str] = field(default_factory=set)
    draft_rerolls: int = 3
    draft_banishes: int = 2
    graze_arc_cd: float = 0.0
    subweapon_cd_mul: float = 1.0
    dot_mul: float = 1.0
    knockback_mul: float = 1.0
    extra_bounces: int = 0

    # 6 High-Impact Roguelite Mechanics State
    combo_count: int = 0
    combo_mult: float = 1.0
    combo_timer: float = 0.0
    max_combo: int = 0
    hits_taken: int = 0
    heat: float = 0.0
    overcharge_timer: float = 0.0
    vent_cd: float = 0.0
    hull_mutator: str | None = None
    halo_shield_cd: float = 0.0

    # Meta visuals
    ship_id: str = "vex_09"
    paint_id: str = "default"
    skin_id: str = "standard"
    parts: dict[str, int] = field(default_factory=lambda: {"thrusters": 1, "hull": 1, "core": 1, "weapons": 1, "collector": 1})
    trail: list[tuple[float, float]] = field(default_factory=list)

    # Hollow Sovereign Exo-Rig (attachable, breakable armor frame; keeps player.radius identical!)
    exo_active: bool = False
    exo_hp: float = 0.0
    exo_max_hp: float = 0.0
    exo_broken: bool = False
    exo_skill_cd: float = 0.0
    exo_skill_cd_max: float = 9.0
    exo_skill_chip: str | None = None
    exo_dmg_bonus: float = 0.0
    exo_fr_bonus: float = 0.0
    exo_spd_bonus: float = 0.0
    exo_armor_bonus: float = 0.0
    exo_frame_id: str = "hollow_aegis"
    exo_wing_id: str = "arc_pylons"
    exo_thruster_id: str = "ion_halo"


@dataclass
class Enemy:
    x: float
    y: float
    kind: str
    hp: float
    max_hp: float
    speed: float
    radius: float
    exp_val: int
    score_val: int
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    fire_cd: float = 1.2
    ai_timer: float = 0.0
    state: str = "chase"
    telegraph: float = 0.0
    hit_flash: float = 0.0
    slow_timer: float = 0.0
    burn_timer: float = 0.0
    burn_dps: float = 0.0
    nanite_timer: float = 0.0
    nanite_dps: float = 0.0
    shred_timer: float = 0.0
    mutation: str | None = None
    blink_cd: float = 0.0
    dodge_cd: float = 0.0
    flank_sign: float = 1.0
    heal_target_pos: tuple[float, float] | None = None
    alive: bool = True


@dataclass
class TelegraphLance:
    """Terraria Empress of Light Ethereal Lance: telegraphed laser line -> blazing spear."""
    x0: float
    y0: float
    dx: float
    dy: float
    length: float
    warn_timer: float
    max_warn: float
    active_timer: float = 0.0
    fired: bool = False
    damage: float = 22.0
    col: tuple[float, float, float] = (2.75, 0.35, 1.45)
    alive: bool = True


@dataclass
class ArenaHazard:
    """Planet-specific interactive cover, volatile plasma barrel, or gravity anomaly well."""
    x: float
    y: float
    kind: str  # 'crystal_pylon' | 'plasma_barrel' | 'grav_well'
    hp: float = 120.0
    max_hp: float = 120.0
    radius: float = 26.0
    timer: float = 0.0
    col: tuple[float, float, float] = (0.45, 2.25, 2.55)
    alive: bool = True


@dataclass
class Boss:
    x: float
    y: float
    boss_id: str
    name: str
    hp: float
    max_hp: float
    radius: float
    score_val: int
    subtitle: str = "PRIME GUARDIAN"
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    phase: int = 1
    prev_phase: int = 1
    phase_bars_left: int = 2
    rainbow_phase: bool = False
    attack_cd: float = 1.5
    pattern_idx: int = 0
    hit_flash: float = 0.0
    slow_timer: float = 0.0
    burn_timer: float = 0.0
    burn_dps: float = 0.0
    nanite_timer: float = 0.0
    nanite_dps: float = 0.0
    shred_timer: float = 0.0
    mutations: list[str] = field(default_factory=list)
    # Multi-phase bullet-hell & cutscene state
    phase_trans_timer: float = 0.0
    invuln_timer: float = 0.0
    sun_dance_timer: float = 0.0
    sun_dance_warn: float = 0.0
    sun_dance_angle: float = 0.0
    sun_dance_rays: int = 6
    sun_dance_dir: float = 1.0
    dash_warn_timer: float = 0.0
    dash_timer: float = 0.0
    dash_vx: float = 0.0
    dash_vy: float = 0.0
    bullet_hell_timer: float = 0.0
    bullet_hell_tick: float = 0.0
    bullet_hell_step: int = 0
    # Deterministic choreography sub-steps (pendulum / alternating rings / dash end-nova)
    sub_burst_kind: str = ""
    sub_burst_left: int = 0
    sub_burst_timer: float = 0.0
    dash_end_nova: bool = False
    current_move: str = ""
    afterimages: list[tuple[float, float, float, float]] = field(default_factory=list)
    alive: bool = True


@dataclass
class Bullet:
    x: float
    y: float
    vx: float
    vy: float
    damage: float
    radius: float
    life: float
    friendly: bool
    col: tuple[float, float, float]
    kind: str = "bolt"  # bolt, missile, rail, mortar, scythe, cryo, mine, flame, flak, chakram, enemy_*
    pierce: int = 0
    bounces: int = 0
    knockback: float = 0.0
    burn_sec: float = 0.0
    nanite_sec: float = 0.0
    crit: bool = False
    aoe: float = 0.0
    homing_player: float = 0.0
    boomerang: bool = False
    max_life: float = 3.0
    split_timer: float = 0.0
    slow_sec: float = 0.0
    hit_ids: set[int] = field(default_factory=set)
    alive: bool = True


@dataclass
class OrbitalBeacon:
    """Delayed Orbital Strike target zone -> blazing HDR vertical beam."""
    x: float
    y: float
    radius: float
    warn_timer: float
    max_warn: float
    active_timer: float = 0.0
    fired: bool = False
    damage: float = 65.0
    col: tuple[float, float, float] = (2.65, 1.85, 0.35)
    alive: bool = True


@dataclass
class Pickup:
    x: float
    y: float
    vx: float
    vy: float
    kind: str  # exp, aetherium, starlight, med
    value: float
    life: float = 22.0
    alive: bool = True


@dataclass
class Singularity:
    x: float
    y: float
    radius: float
    life: float
    damage_dps: float
    friendly: bool = True


@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    col: tuple[int, int, int]
    life: float = 0.75
    max_life: float = 0.75
    scale: float = 1.0
