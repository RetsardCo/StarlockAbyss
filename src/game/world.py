"""STARLOCK ABYSS — Core Combat, Open-Space Bullet-Hell Bosses & Orbital Dungeons (+Y UP).

Features:
- Open-Space Free-Roam Boss Arena (no walls! Boss pursues/orbits player across open space)
- Cinematic Boss Intro Cutscene + 3-Phase Boss Transition Animations
- Terraria Empress of Light / Calamity Bullet-Hell patterns (Sun Dance, Ethereal Lances,
  Everlasting Starburst, Prismatic Homing Bolts, Calamity Curtains, Afterimage Dash)
- 20 Tactical Modules (10 Weapons + 10 Passives) + 10 Survivor.io Evolutions
- Rebalanced fire rate, nerfed Chain Lightning with ICD, tougher enemies, rarer Cores
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import random

from src import config
from src.engine.audio import SoundEngine
from src.engine.camera import Camera
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.engine.renderer import Renderer2D
from src.engine.vfx_art import (
    draw_black_hole_portal,
    draw_boss,
    draw_chamber_walls,
    draw_eclipse_singularity,
    draw_enemy,
    draw_enemy_projectile,
    draw_exo_rig_frame,
    draw_pickup,
    draw_player_ship,
    draw_room_pedestal,
)
from datetime import date, datetime
from src.game.adaptation import ArchivistAI
from src.game.data import (
    ACHIEVEMENTS,
    ANOMALY_SHRINES,
    BOSS_TYPES,
    DIFFICULTY_TIERS,
    DRAFT_RARITIES,
    DUAL_FUSIONS,
    ENDLESS_SECTOR,
    ENEMY_TYPES,
    EVOLUTIONS,
    EXO_RIG_SKILL_CHIPS,
    HULL_MUTATORS,
    MAJOR_TEAM_BUFFS,
    RUN_MODIFIERS,
    SECTORS,
    SHIP_ROLE_MAP,
    SHIPS,
    TEAM_BUFFS,
    UPGRADES,
    compute_exo_rig_stats,
    compute_meta_bonuses,
    roll_exo_rig_boss_drops,
)
from src.game.dungeon import OPPOSITE, SpaceDungeon
from src.game.entities import (
    ArenaHazard,
    Boss,
    Bullet,
    Enemy,
    FloatingText,
    OrbitalBeacon,
    Pickup,
    Player,
    Singularity,
    TelegraphLance,
)


def _door_portal_pos(dname: str) -> tuple[float, float]:
    if dname == "N":
        return (0.0, config.ARENA_HALF_H - 44.0)
    if dname == "S":
        return (0.0, -config.ARENA_HALF_H + 44.0)
    if dname == "E":
        return (config.ARENA_HALF_W - 44.0, 0.0)
    return (-config.ARENA_HALF_W + 44.0, 0.0)


def _entry_spawn_pos(entered_from_dir: str) -> tuple[float, float]:
    opp = OPPOSITE[entered_from_dir]
    if opp == "N":
        return (0.0, config.ARENA_HALF_H - 125.0)
    if opp == "S":
        return (0.0, -config.ARENA_HALF_H + 125.0)
    if opp == "E":
        return (config.ARENA_HALF_W - 125.0, 0.0)
    return (-config.ARENA_HALF_W + 125.0, 0.0)


def _point_seg_dist(px: float, py: float, x0: float, y0: float, x1: float, y1: float) -> float:
    vx, vy = x1 - x0, y1 - y0
    l2 = vx * vx + vy * vy
    if l2 <= 1e-6:
        return math.hypot(px - x0, py - y0)
    t = max(0.0, min(1.0, ((px - x0) * vx + (py - y0) * vy) / l2))
    return math.hypot(px - (x0 + t * vx), py - (y0 + t * vy))


@dataclass
class CoopAlly:
    slot: int
    name: str
    ship_id: str = "vex_09"
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    hp: float = 200.0
    max_hp: float = 200.0
    fire_cd: float = 0.0
    is_remote: bool = False
    trail: list[tuple[float, float]] = field(default_factory=list)


class GameWorld:
    def __init__(self, save_data: dict, sound: SoundEngine, cam: Camera, renderer: Renderer2D) -> None:
        self.save_data = save_data
        self.sound = sound
        self.cam = cam
        self.r = renderer
        self.ai = ArchivistAI(save_data)

        self.attract_mode = True
        self.time_sec = 0.0
        self.run_time = 0.0
        self.score = 0
        self.aether_earned = 0
        self.cores_earned = 0
        self.kills = 0
        self.combo = 0
        self.combo_timer = 0.0
        self.freeze_timer = 0.0
        self.portal_lock_timer = 0.0

        # Open-space boss, cutscene & Endless Abyss state
        self.is_open_boss_arena = False
        self.endless_mode = False
        self.endless_wave = 0
        self.endless_wave_delay = 0.0
        self.cutscene_timer = 0.0
        self.cutscene_max = 2.6
        self.cutscene_title = ""
        self.cutscene_sub = ""

        self.dungeon = SpaceDungeon(0)
        self.sector = SECTORS[0]
        self.player = Player()
        self.enemies: list[Enemy] = []
        self.boss: Boss | None = None
        self.bullets: list[Bullet] = []
        self.lances: list[TelegraphLance] = []
        self.pickups: list[Pickup] = []
        self.singularities: list[Singularity] = []
        self.hazards: list[ArenaHazard] = []
        self.orbital_beacons: list[OrbitalBeacon] = []
        self.tether_links: list[tuple[float, float, float, float, bool]] = []
        self.texts: list[FloatingText] = []
        self.lightning_arcs: list[tuple[float, float, float, float, float]] = []
        self.prism_beams: list[tuple[float, float, float, float, float]] = []
        self.ascension_heat: int = 0
        self.daily_mode: bool = False
        self.daily_date: str = ""
        self.pending_anomaly: dict | None = None
        self.pending_mutator: list[dict] | None = None
        self.run_rank: str = "B"
        self.is_miniboss: bool = False
        self.minibosses_defeated: int = 0
        self.boss_sigs_drafted: int = 0
        self.orbit_portal_active: bool = False
        self.pending_wave_delay: float = 0.0
        self.room_pedestal: dict | None = None
        self.boss_fight_timer: float = 0.0
        self.boss_kill_time: float = 0.0
        self.lifesteal_pool_sec: float = 0.0
        self.lifesteal_pool_timer: float = 0.0
        self.anti_heal_timer: float = 0.0
        self.boss_dps_window_timer: float = 0.0
        self.boss_dps_window_dmg: float = 0.0
        self.stationary_timer: float = 0.0
        self.active_counter_tag: str = ""
        self.newly_unlocked_achievements: list[str] = []
        # v2.6: Difficulty Tiers, Run Modifiers, Co-Op Scaling, Multi-Boss, Sovereign Hunt & Endless Loops
        self.difficulty_idx: int = int(save_data.get("difficulty_idx", 0))
        self.active_modifiers: set[str] = set()
        self.coop_players: int = 1
        self.coop_session: object | None = None
        self.coop_allies: list[CoopAlly] = []
        self._coop_net_send_t: float = 0.0
        self.sovereign_hunt_mode: bool = False
        self.hunt_stage: int = 0
        self.hunt_loop: int = 1
        self.hunt_bosses_slain: int = 0
        self.pending_hunt_continue: bool = False
        self.endless_loop: int = 1
        self.endless_boss_idx: int = 0
        self.endless_phase: int = 0
        self.endless_room_active: bool = False
        self.endless_room_waves: list[list[str]] = []
        self.endless_bosses_slain: int = 0
        self.shards_earned: int = 0
        self.extra_bosses: list[Boss] = []
        self.pending_team_buff: list[dict] | None = None
        self.team_bullet_size_mul: float = 1.0
        self.team_bullet_spd_mul: float = 1.0
        self.role_tick_timer: float = 0.0
        self.ghost_alpha: float = 1.0

        # Sub-weapon & Boss Signature timers
        self.missile_cd = 0.0
        self.rail_cd = 0.0
        self.mortar_cd = 0.0
        self.drone_cd = 0.0
        self.scythe_cd = 0.0
        self.cryo_cd = 0.0
        self.prism_cd = 0.0
        self.mine_cd = 0.0
        self.flamer_cd = 0.0
        self.flak_cd = 0.0
        self.chakram_cd = 0.0
        self.orbital_cd = 0.0
        self.nanite_cd = 0.0
        self.sig_helios_cd = 0.0
        self.sig_leviathan_cd = 0.0
        self.sig_kronos_cd = 0.0
        self.sig_seraph_cd = 0.0
        self.sig_archivist_cd = 0.0
        self.kronos_sweep_timer = 0.0
        self.kronos_sweep_angle = 0.0
        self.phase_siphon_count = 0
        self.saw_angle = 0.0
        self.saw_hit_cd: dict[int, float] = {}

        # Draft & run-end state
        self.pending_draft: list[dict] | None = None
        self.run_over: bool = False
        self.run_victory: bool = False
        self.ai_report: str = ""
        self.banner_text: str = ""
        self.banner_timer: float = 0.0
        self.banner_col: tuple[int, int, int] = config.UI_CYAN
        self.aim_x: float = 0.0
        self.aim_y: float = 0.0

        self.start_attract_mode()

    # -----------------------------------------------------------------------
    # LIFECYCLE: ATTRACT MODE & REAL RUNS
    # -----------------------------------------------------------------------
    def start_attract_mode(self) -> None:
        self.attract_mode = True
        self.is_open_boss_arena = False
        self.endless_mode = False
        self.endless_wave = 0
        self.cutscene_timer = 0.0
        self.run_over = False
        self.run_victory = False
        self.pending_draft = None
        self.r.particles.clear()
        self.dungeon = SpaceDungeon(0)
        self.sector = SECTORS[0]
        self._init_player_from_save()
        self.player.x, self.player.y = 0.0, 0.0
        self.player.upgrades = {"twin_cannon": 2, "orbit_saw": 2, "homing_missiles": 2}
        self.enemies.clear()
        self.boss = None
        self.bullets.clear()
        self.lances.clear()
        self.pickups.clear()
        self.singularities.clear()
        self.texts.clear()
        self.prism_beams.clear()
        for _ in range(8):
            self._spawn_enemy(random.choice(["chaser", "splitter", "orbit", "shooter"]), edge_spawn=True)

    def _diff_spec(self) -> dict:
        idx = max(0, min(len(DIFFICULTY_TIERS) - 1, int(self.difficulty_idx)))
        return DIFFICULTY_TIERS[idx]

    def _coop_hp_mul(self) -> float:
        return {1: 1.0, 2: 1.65, 3: 2.25, 4: 2.80}.get(self.coop_players, 1.0)

    def _coop_buff_mul(self) -> float:
        """Attenuates squadron-wide buff magnitude in Co-Op so 2P-4P teams stay balanced with Solo."""
        return {1: 1.0, 2: 0.78, 3: 0.66, 4: 0.58}.get(self.coop_players, 1.0)

    def _shard_multiplier(self) -> float:
        mod_bonus = sum(m["shard_mul"] for m in RUN_MODIFIERS if m["id"] in self.active_modifiers)
        return round(1.0 + mod_bonus + (self.coop_players - 1) * 0.15, 2)

    def _all_bosses(self) -> list[Boss]:
        out: list[Boss] = []
        if self.boss is not None and self.boss.alive:
            out.append(self.boss)
        for eb in self.extra_bosses:
            if eb.alive:
                out.append(eb)
        return out

    def start_run(
        self,
        sector_idx: int,
        ascension_heat: int = 0,
        daily_seed: int | None = None,
        daily_date: str = "",
        difficulty_idx: int | None = None,
        modifiers: set[str] | list[str] | None = None,
        coop_players: int = 1,
        coop_session: object | None = None,
    ) -> None:
        self.attract_mode = False
        self.is_open_boss_arena = False
        self.endless_mode = False
        self.sovereign_hunt_mode = False
        self.hunt_stage = 0
        self.hunt_loop = 1
        self.hunt_bosses_slain = 0
        self.pending_hunt_continue = False
        self.endless_loop = 1
        self.endless_boss_idx = 0
        self.endless_phase = 0
        self.endless_room_active = False
        self.endless_room_waves = []
        self.endless_bosses_slain = 0
        self.endless_wave = 0
        self.endless_wave_delay = 0.0
        self.cutscene_timer = 0.0
        self.run_over = False
        self.run_victory = False
        self.pending_draft = None
        self.pending_anomaly = None
        self.pending_mutator = None
        self.pending_team_buff = None
        self.is_miniboss = False
        self.minibosses_defeated = 0
        self.boss_sigs_drafted = 0
        self.orbit_portal_active = False
        self.pending_wave_delay = 0.0
        self.room_pedestal = None
        self.boss_fight_timer = 0.0
        self.boss_kill_time = 0.0
        self.lifesteal_pool_sec = 0.0
        self.lifesteal_pool_timer = 0.0
        self.anti_heal_timer = 0.0
        self.boss_dps_window_timer = 0.0
        self.boss_dps_window_dmg = 0.0
        self.stationary_timer = 0.0
        self.active_counter_tag = ""
        self.newly_unlocked_achievements = []
        self.shards_earned = 0
        self.exo_drops_earned: list[dict] = []
        self.team_bullet_size_mul = 1.0
        self.team_bullet_spd_mul = 1.0
        self.role_tick_timer = 0.0
        self.ghost_alpha = 1.0
        self.ascension_heat = max(0, min(5, int(ascension_heat)))
        self.difficulty_idx = int(self.save_data.get("difficulty_idx", 0)) if difficulty_idx is None else max(0, min(len(DIFFICULTY_TIERS) - 1, int(difficulty_idx)))
        self.active_modifiers = set(modifiers or ())
        self.coop_players = max(1, min(4, int(coop_players)))
        self.coop_session = coop_session
        self._coop_net_send_t = 0.0
        self._spawn_coop_allies()
        self.daily_mode = daily_seed is not None
        self.daily_date = daily_date
        self.run_rank = "B"
        self.r.particles.clear()
        self.ai.reset_run_telemetry()
        self.ai.compute_active_mutations()

        self.dungeon = SpaceDungeon(sector_idx, seed=daily_seed, orbit=1, total_orbits=5)
        self.sector = self.dungeon.sector
        self.run_time = 0.0
        self.score = 0
        self.aether_earned = 0
        self.cores_earned = 0
        self.kills = 0
        self.combo = 0
        self.combo_timer = 0.0
        self.freeze_timer = 0.0
        self.portal_lock_timer = 0.5

        self._init_player_from_save()
        # Apply 5 Ship Class Role passive baselines
        role = SHIP_ROLE_MAP.get(self.player.ship_id, "ASSASSIN")
        if role == "VANGUARD":
            self.player.armor = min(0.65, self.player.armor + 0.18)
            self.player.shield = max(self.player.shield, 1)
        elif role == "ARTILLERY":
            self.player.aoe_mul += 0.24
        if self.ascension_heat > 0:
            self.player.gold_mul += self.ascension_heat * 0.14
            self.player.luck += self.ascension_heat * 0.04
        self.player.x, self.player.y = 0.0, 0.0
        self.enemies.clear()
        self.boss = None
        self.extra_bosses.clear()
        self.bullets.clear()
        self.lances.clear()
        self.pickups.clear()
        self.singularities.clear()
        self.hazards.clear()
        self.orbital_beacons.clear()
        self.tether_links.clear()
        self.texts.clear()
        self.lightning_arcs.clear()
        self.prism_beams.clear()
        self.kronos_sweep_timer = 0.0
        self.phase_siphon_count = 0

        self.cam.x, self.cam.y = 0.0, 0.0
        self.sound.set_bgm("combat")
        diff = self._diff_spec()
        if self.daily_mode:
            self._show_banner(f"DAILY ORRERY {self.daily_date}  |  HEAT {self.ascension_heat}", config.UI_GOLD, 2.6)
        else:
            self._show_banner(f"{self.sector['code']}  {self.sector['name']}  |  {diff['name']}", diff["col"], 2.4)

    def start_daily(self, ascension_heat: int = 1) -> None:
        """Launch today's deterministic Daily Seeded Orrery run."""
        today = date.today().isoformat()
        seed_val = int(today.replace("-", "")) * 31 + 7
        sec_idx = seed_val % len(SECTORS)
        self.start_run(sec_idx, ascension_heat=max(1, ascension_heat), daily_seed=seed_val, daily_date=today)

    HUNT_SECTOR_SEQUENCE: tuple[int, ...] = (0, 1, 3, 6, 9)

    def start_sovereign_hunt(self, modifiers: set[str] | list[str] | None = None, coop_players: int = 1, difficulty_idx: int | None = None, coop_session: object | None = None) -> None:
        """Launch SOVEREIGN HUNT: Continuous 5-Sector room-by-room Campaign hunting all 5 Final Bosses, with optional 2x Loop continuation!"""
        first_sec = self.HUNT_SECTOR_SEQUENCE[0]
        self.start_run(first_sec, ascension_heat=0, difficulty_idx=difficulty_idx, modifiers=modifiers, coop_players=coop_players, coop_session=coop_session)
        self.sovereign_hunt_mode = True
        self.is_open_boss_arena = False
        self.hunt_stage = 0
        self.hunt_loop = 1
        self.hunt_bosses_slain = 0
        self.pending_hunt_continue = False
        self._show_banner(f"SOVEREIGN HUNT  —  LOOP 1  |  BOSS 1/5: {self.sector['name']}", config.UI_GOLD, 2.8)

    def _advance_hunt_sector(self) -> None:
        """Warp player into the starting room of the next Campaign sector in Sovereign Hunt, keeping all upgrades."""
        sec_idx = self.HUNT_SECTOR_SEQUENCE[self.hunt_stage % len(self.HUNT_SECTOR_SEQUENCE)]
        self.dungeon = SpaceDungeon(sec_idx, orbit=1)
        self.sector = SECTORS[sec_idx]
        self.player.x, self.player.y = 0.0, 0.0
        self.player.vx, self.player.vy = 0.0, 0.0
        self.player.trail.clear()
        self.player.hp = min(self.player.max_hp, self.player.hp + self.player.max_hp * 0.25)
        self.bullets.clear()
        self.lances.clear()
        self.pickups.clear()
        self.singularities.clear()
        self.hazards.clear()
        self.enemies.clear()
        self.boss = None
        self.extra_bosses.clear()
        self.is_open_boss_arena = False
        self.is_miniboss = False
        self.orbit_portal_active = False
        self.room_pedestal = None
        self.pending_wave_delay = 0.0
        self.portal_lock_timer = 1.1
        self.cam.add_shockwave(0.0, 0.0, 0.09, 2.2)
        self.cam.add_shake(8.0)
        self.sound.play("level_up", 0.95)
        self.sound.set_bgm("combat")
        mul = 2 ** (self.hunt_loop - 1)
        lp_tag = f"LOOP {self.hunt_loop} ({mul}X)" if self.hunt_loop > 1 else "LOOP 1"
        self._show_banner(f"HUNT {lp_tag}  —  BOSS {self.hunt_stage + 1}/5: {self.sector['name']}", config.UI_GOLD, 2.8)

    def continue_hunt_next_loop(self) -> None:
        """Player chose to continue Sovereign Hunt after defeating all 5 bosses: double enemies, bosses & difficulty!"""
        if not self.sovereign_hunt_mode or not self.pending_hunt_continue:
            return
        self.pending_hunt_continue = False
        self.hunt_loop += 1
        self.hunt_stage = 0
        self._advance_hunt_sector()
        self.save_active_run_checkpoint()
        mul = 2 ** (self.hunt_loop - 1)
        self._show_banner(f"HUNT LOOP {self.hunt_loop}  —  {mul}X ENEMIES, BOSSES & DIFFICULTY!", config.UI_CRIMSON, 3.0)

    def extract_hunt(self) -> None:
        """Player chose to extract & claim victory after completing a 5-boss Hunt cycle."""
        if not self.sovereign_hunt_mode:
            return
        self.pending_hunt_continue = False
        self._finish_run(victory=True)

    def start_endless(self, ascension_heat: int = 0, modifiers: set[str] | list[str] | None = None, coop_players: int = 1, difficulty_idx: int | None = None, coop_session: object | None = None) -> None:
        """Launch ENDLESS ABYSS: Infinite looping full run (Combat Room -> Vanguard Semi-Boss -> Loop-N Simultaneous Final Bosses) with all power intact!"""
        self.start_run(0, ascension_heat=ascension_heat, difficulty_idx=difficulty_idx, modifiers=modifiers, coop_players=coop_players, coop_session=coop_session)
        self.endless_mode = True
        self.is_open_boss_arena = True
        self.sector = dict(ENDLESS_SECTOR)
        self.endless_loop = 1
        self.endless_boss_idx = 0
        self.endless_phase = 0
        self.endless_room_active = False
        self.endless_room_waves = []
        self.endless_bosses_slain = 0
        self.endless_wave = 0
        self.endless_wave_delay = 0.5
        self._show_banner(f"ENDLESS ABYSS  —  LOOP 1  |  ROOMS -> SEMI-BOSS -> SOVEREIGNS", ENDLESS_SECTOR["accent_ui"], 2.8)

    def _spawn_endless_wave(self) -> None:
        """Spawn next Endless Abyss stage: Phase 0 = Combat Room waves, Phase 1 = Vanguard Semi-Boss, Phase 2 = Loop-N Simultaneous Final Bosses!"""
        boss_cycle = ["boss_helios", "boss_leviathan", "boss_kronos", "boss_seraph", "boss_archivist"]
        self.endless_wave += 1
        loop_n = self.endless_loop
        stage_i = self.endless_boss_idx
        bid = boss_cycle[stage_i % len(boss_cycle)]

        # PHASE 0: MULTI-WAVE COMBAT GAUNTLET (4 escalating groups of normal enemies like Campaign!)
        if self.endless_phase == 0:
            pools = [
                ["chaser", "shooter", "charger", "splitter"],
                ["shooter", "charger", "sniper", "bulwark", "splitter"],
                ["sniper", "bulwark", "artillery", "mine_layer", "aegis_medic"],
                ["artillery", "aegis_medic", "phantom_blink", "sentinel", "mine_layer"],
                ["phantom_blink", "sentinel", "aegis_medic", "bulwark", "artillery", "sniper"],
            ]
            pool = pools[min(len(pools) - 1, stage_i + (loop_n - 1))]
            swarm_mul = 2.4 if "mod_big_swarm" in self.active_modifiers else 1.0
            wave_counts = [
                min(32, int((7 + stage_i + (loop_n - 1) * 2) * swarm_mul)),
                min(34, int((9 + stage_i + (loop_n - 1) * 2) * swarm_mul)),
                min(36, int((10 + stage_i + (loop_n - 1) * 2) * swarm_mul)),
                min(38, int((12 + stage_i + (loop_n - 1) * 3) * swarm_mul)),
            ]
            waves = [[random.choice(pool) for _ in range(cnt)] for cnt in wave_counts]
            for kind in waves[0]:
                self._spawn_enemy(kind, edge_spawn=True)
            self.endless_room_waves = waves[1:]
            self.endless_room_active = True
            self.sound.set_bgm("combat")
            sw_tag = " [SWARM x2.4]" if swarm_mul > 1.0 else ""
            self._show_banner(f"LOOP {loop_n}  —  SECTOR {stage_i + 1}/5  |  4 WAVES{sw_tag}", config.UI_CYAN, 2.4)
            return

        # PHASE 1: VANGUARD SEMI-BOSS (plus escorts on Loop 2+)
        if self.endless_phase == 1:
            self.extra_bosses.clear()
            self.boss = None
            self.is_miniboss = True
            scale = 0.72 + (loop_n - 1) * 0.70 + stage_i * 0.14
            self._spawn_boss(bid, is_miniboss=True, extra_scale=scale)
            if self.boss is not None:
                self.boss.x = self.player.x
                self.boss.y = self.player.y + 340.0
                if loop_n >= 2:
                    escorts = ["shooter", "aegis_medic", "sniper", "phantom_blink"]
                    for _ in range(min(5, loop_n)):
                        self._spawn_enemy(random.choice(escorts), edge_spawn=True)
                self.cutscene_max = 1.75
                self.cutscene_timer = 1.75
                self.cutscene_title = f"LOOP {loop_n}  —  VANGUARD {stage_i + 1}/5"
                self.cutscene_sub = self.boss.name
                self.sound.set_bgm("boss")
                self.sound.play("cutscene_boom", 0.90)
                self._show_banner(f"LOOP {loop_n} SEMI-BOSS: {self.boss.name}", config.UI_ORANGE, 2.4)
            return

        # PHASE 2: FINAL BOSSES (Loop 1 = 1 Boss, Loop 2 = 2 Simultaneous Bosses, Loop 3 = 3 Bosses, etc.!)
        b_count = min(5, loop_n + (1 if "mod_double_boss" in self.active_modifiers else 0))
        scale = 0.74 + (loop_n - 1) * 0.62 + stage_i * 0.12
        self.extra_bosses.clear()
        self.boss = None
        self.is_miniboss = False
        names: list[str] = []
        for k in range(b_count):
            cur_bid = boss_cycle[(stage_i + k) % len(boss_cycle)]
            ang = (math.pi * 0.5) + (k - (b_count - 1) * 0.5) * 0.85
            bx = self.player.x + math.cos(ang) * 390.0
            by = self.player.y + math.sin(ang) * 390.0
            b = self._create_boss_instance(cur_bid, is_miniboss=False, x=bx, y=by, extra_scale=scale)
            b.pattern_idx = k * 2
            b.attack_cd = 0.65 + k * 0.55
            if k == 0:
                self.boss = b
            else:
                self.extra_bosses.append(b)
            names.append(b.name)
        self.cutscene_max = 2.0
        self.cutscene_timer = 2.0
        self.cutscene_title = f"LOOP {loop_n}  —  {' & '.join(names[:2])}" if b_count > 1 else f"LOOP {loop_n}  —  {names[0]}"
        self.cutscene_sub = f"{b_count} SIMULTANEOUS SOVEREIGNS  |  SECTOR {stage_i + 1}/5"
        self.sound.set_bgm("boss")
        self.sound.play("cutscene_boom", 1.0)
        self._show_banner(self.cutscene_title, config.UI_CRIMSON, 2.6)

    def _init_player_from_save(self) -> None:
        bon = compute_meta_bonuses(self.save_data)
        self.player = Player(
            ship_id=bon["ship_id"],
            paint_id=bon.get("paint", "default"),
            skin_id=bon.get("skin", "standard"),
            parts=dict(bon["parts"]),
            hp=bon["max_hp"],
            max_hp=bon["max_hp"],
            speed=bon["speed"],
            damage=bon["damage"],
            fire_rate=bon["fire_rate"],
            crit_chance=bon["crit"],
            armor=bon["armor"],
            pierce=bon["pierce"],
            magnet_range=140.0 * bon["magnet_mul"],
            gold_mul=bon["gold_mul"],
            exp_mul=bon["exp_mul"],
            ult_charge_mul=bon["ult_charge"],
            ability_pwr=bon["ability_pwr"],
            dash_cd_max=1.40 * bon["dash_cd_mul"],
            shield=bon["start_shield"],
            room_heal=bon["room_heal"],
            life_steal=bon["life_steal"],
            multishot=bon["multishot"],
            boss_dmg_mul=bon["boss_dmg_mul"],
            luck=bon["luck"],
            combo_bonus=bon["combo_bonus"],
            vent_pwr=bon["vent_pwr"],
        )
        # Attach Auto-Repaired Hollow Sovereign Exo-Rig (keeps player.radius 100% unchanged!)
        exo = compute_exo_rig_stats(self.save_data)
        if exo["active"]:
            p = self.player
            p.exo_active = True
            p.exo_broken = False
            p.exo_max_hp = exo["max_hp"]
            p.exo_hp = exo["max_hp"]
            p.exo_dmg_bonus = exo["dmg_bonus"]
            p.exo_fr_bonus = exo["fr_bonus"]
            p.exo_spd_bonus = exo["spd_bonus"]
            p.exo_armor_bonus = exo["armor_bonus"]
            p.exo_frame_id = exo["frame_id"]
            p.exo_wing_id = exo["wing_id"]
            p.exo_thruster_id = exo["thruster_id"]
            p.exo_skill_chip = exo["skill_chip"]
            chip_def = EXO_RIG_SKILL_CHIPS.get(p.exo_skill_chip or "")
            p.exo_skill_cd_max = float(chip_def["cd"]) if chip_def else 9.0
            p.exo_skill_cd = 2.0
            p.damage += p.exo_dmg_bonus
            p.fire_rate += p.exo_fr_bonus
            p.speed += p.exo_spd_bonus
            p.armor = min(0.70, p.armor + p.exo_armor_bonus)

    def _show_banner(self, text: str, col: tuple[int, int, int], dur: float = 2.0) -> None:
        self.banner_text = text
        self.banner_col = col
        self.banner_timer = dur

    # -----------------------------------------------------------------------
    # ROOM TRANSITIONS & BOSS CUTSCENE
    # -----------------------------------------------------------------------
    def _enter_room(self, direction: str) -> None:
        room = self.dungeon.move(direction)
        if room is None:
            return
        sx, sy = _entry_spawn_pos(direction)
        self.player.x, self.player.y = sx, sy
        self.player.vx *= 0.2
        self.player.vy *= 0.2
        self.player.trail.clear()
        self.bullets.clear()
        self.lances.clear()
        self.pickups.clear()
        self.singularities.clear()
        self.hazards.clear()
        self.enemies.clear()
        self.boss = None
        self.extra_bosses.clear()
        self.portal_lock_timer = 0.85
        self.is_open_boss_arena = False
        self.is_miniboss = False
        self.orbit_portal_active = False
        self.pending_wave_delay = 0.0
        self.room_pedestal = None

        self.cam.add_shockwave(sx, sy, 0.045, 1.5)
        self.sound.play("dash", 0.9)

        if room.cleared:
            if room.room_type in ("WARP_EXIT", "MINIBOSS") and self.dungeon.orbit < self.dungeon.total_orbits:
                self.orbit_portal_active = True
            return

        if room.room_type == "ANOMALY":
            room.cleared = True
            shrine = self.dungeon.rng.choice(ANOMALY_SHRINES)
            self.room_pedestal = {"kind": "anomaly", "x": 0.0, "y": 0.0, "used": False, "shrine": dict(shrine)}
            self._show_banner("COSMIC ANOMALY SHRINE  -  APPROACH CENTER ALTAR", config.UI_VIOLET, 2.4)
            self.sound.play("level_up", 0.85)
        elif room.room_type == "TREASURE":
            room.cleared = True
            for _ in range(7):
                a = random.uniform(0, math.tau)
                sp = random.uniform(60, 140)
                self.pickups.append(Pickup(0.0, 0.0, math.cos(a) * sp, math.sin(a) * sp, "aetherium", 16.0))
            self.pickups.append(Pickup(0.0, 58.0, 0.0, 0.0, "med", round(24.0 * self._diff_spec().get("heal_mul", 0.90), 1)))
            if random.random() < 0.25:
                self.pickups.append(Pickup(0.0, -58.0, 0.0, 0.0, "starlight", 1.0))
            if not self.player.hull_mutator:
                self.room_pedestal = {"kind": "mutator", "x": 0.0, "y": 0.0, "used": False}
                self._show_banner("TREASURE VAULT  -  FLY TO CENTER PEDESTAL TO EVOLVE HULL", config.UI_GOLD, 2.6)
            else:
                self._show_banner("TREASURE VAULT", config.UI_GOLD, 2.0)
            self.sound.play("level_up", 0.85)
        elif room.room_type == "MINIBOSS":
            self.is_miniboss = True
            self.is_open_boss_arena = False
            self.player.x, self.player.y = 0.0, -240.0
            alt_bosses = [bid for bid in BOSS_TYPES if bid != self.sector["boss_id"]] or [self.sector["boss_id"]]
            mb_id = alt_bosses[(self.dungeon.sector_idx + self.dungeon.orbit) % len(alt_bosses)]
            self._spawn_boss(mb_id, is_miniboss=True)
            self.cutscene_timer = self.cutscene_max * 0.85
            self.cutscene_title = self.boss.name
            self.cutscene_sub = f"ORBIT {self.dungeon.orbit_code}  —  VANGUARD MINI-BOSS"
            self.sound.play("boss_warn", 0.95)
            self.sound.play("cutscene_boom", 0.80)
            self.sound.set_bgm("boss")
            self.cam.add_shockwave(self.boss.x, self.boss.y, 0.08, 2.0)
            self.r.particles.burst(self.boss.x, self.boss.y, config.COL_ENEMY_SOLAR, count=42, speed_min=90, speed_max=380, size=12.0, life=0.75, shape=3.0, ring=True)
        elif room.room_type == "BOSS":
            self.is_open_boss_arena = True
            self.is_miniboss = False
            self.player.x, self.player.y = 0.0, -320.0
            self._spawn_boss(self.sector["boss_id"], is_miniboss=False)
            self.cutscene_timer = self.cutscene_max
            self.cutscene_title = self.boss.name
            self.cutscene_sub = self.boss.subtitle
            self.sound.play("boss_warn", 0.95)
            self.sound.play("cutscene_boom", 0.85)
            self.sound.set_bgm("boss")
            self.cam.add_shockwave(self.boss.x, self.boss.y, 0.09, 2.2)
            self.r.particles.burst(self.boss.x, self.boss.y, config.COL_ENEMY_PRISM, count=48, speed_min=90, speed_max=420, size=13.0, life=0.85, shape=3.0, ring=True)
        else:
            if room.room_type == "WARP_EXIT":
                label, col = f"ORBIT {self.dungeon.orbit_code} WARP GATE  -  CLEAR VANGUARD", config.UI_VIOLET
            elif room.room_type == "ELITE":
                label, col = "ELITE CHAMBER  (2 WAVES)", config.UI_ORANGE
            else:
                label, col = f"HOSTILE CHAMBER  |  ORBIT {self.dungeon.orbit_code}", config.UI_CYAN
            self._spawn_room_hazards()
            first_wave = list(room.waves.pop(0) if room.waves else list(room.squad))
            if self.sovereign_hunt_mode and self.hunt_loop > 1 and first_wave:
                hunt_mul = 2 ** (self.hunt_loop - 1)
                target_cnt = min(28, len(first_wave) * hunt_mul)
                if target_cnt > len(first_wave):
                    first_wave.extend(random.choices(first_wave, k=target_cnt - len(first_wave)))
            if "mod_big_swarm" in self.active_modifiers and first_wave:
                extra_cnt = max(1, int(round(len(first_wave) * 0.6)))
                first_wave.extend(random.choices(first_wave, k=min(12, extra_cnt)))
            counter_note = self._apply_module_counters(first_wave)
            if counter_note:
                label = f"{label}  |  {counter_note}"
                col = config.UI_ORANGE
            self._show_banner(label, col, 2.1)
            for kind in first_wave:
                self._spawn_enemy(kind, edge_spawn=False)

    def _advance_orbit(self) -> None:
        """Warp to the next Orbit (Soul Knight X-1..X-5 / Hades depth escalation)."""
        if not self.dungeon.advance_orbit():
            return
        self.player.x, self.player.y = 0.0, 0.0
        self.player.vx, self.player.vy = 0.0, 0.0
        self.player.trail.clear()
        self.player.hp = min(self.player.max_hp, self.player.hp + self.player.max_hp * 0.15)
        self.bullets.clear()
        self.lances.clear()
        self.pickups.clear()
        self.singularities.clear()
        self.hazards.clear()
        self.enemies.clear()
        self.boss = None
        self.orbit_portal_active = False
        self.room_pedestal = None
        self.is_open_boss_arena = False
        self.is_miniboss = False
        self.portal_lock_timer = 1.0
        self.cam.add_shockwave(0.0, 0.0, 0.085, 2.0)
        self.cam.add_shake(7.0)
        self.sound.play("level_up", 0.95)
        self.sound.set_bgm("combat")
        self._show_banner(f"ORBIT {self.dungeon.orbit_code}  -  {self.dungeon.orbit_name}", config.UI_GOLD, 2.6)

    def _apply_module_counters(self, wave: list[str]) -> str:
        """Archivist Adaptive Counter Director: inspects active modules and deploys counter hostiles."""
        if self.attract_mode:
            return ""
        p = self.player
        up = p.upgrades
        counters: list[tuple[str, str]] = []
        if up.get("vampiric_siphon", 0) > 0 or p.life_steal >= 0.01:
            counters.append(("siphon", "COUNTER: NULL-LEECH DISRUPTORS"))
        if up.get("overclock_core", 0) >= 2 or up.get("crit_optics", 0) >= 2 or p.hull_mutator == "phase_phantom":
            counters.append(("bulwark", "COUNTER: KINETIC AEGIS WALL"))
        if up.get("orbit_saw", 0) >= 2 or up.get("flak_cannon", 0) >= 2:
            counters.append(("mine_layer", "COUNTER: RIFT DENIAL MINES"))
        if up.get("homing_missiles", 0) >= 2 or up.get("prism_laser", 0) >= 2:
            counters.append(("phantom_blink", "COUNTER: PHASE FLANKERS"))
        if not counters:
            self.active_counter_tag = ""
            return ""
        ekind, tag = random.choice(counters)
        wave.append(ekind)
        if self.dungeon.orbit >= 3 or self.dungeon.sector_idx >= 2:
            wave.append("artillery" if ekind != "artillery" else "sniper")
        self.active_counter_tag = tag
        return tag

    def _spawn_enemy(self, kind: str, edge_spawn: bool = False) -> None:
        spec = ENEMY_TYPES.get(kind, ENEMY_TYPES["chaser"])
        sec_scale = 1.0 + self.dungeon.sector_idx * 0.52
        orbit_scale = 1.0 + (self.dungeon.orbit - 1) * 0.28
        for _ in range(12):
            if self.is_open_boss_arena:
                ang = random.uniform(0, math.tau)
                dist = random.uniform(350.0, 470.0)
                x = self.player.x + math.cos(ang) * dist
                y = self.player.y + math.sin(ang) * dist
                break
            elif edge_spawn:
                ang = random.uniform(0, math.tau)
                x = max(-config.ARENA_HALF_W + 70, min(config.ARENA_HALF_W - 70, self.player.x + math.cos(ang) * 420))
                y = max(-config.ARENA_HALF_H + 70, min(config.ARENA_HALF_H - 70, self.player.y + math.sin(ang) * 340))
            else:
                x = random.uniform(-config.ARENA_HALF_W + 120, config.ARENA_HALF_W - 120)
                y = random.uniform(-config.ARENA_HALF_H + 120, config.ARENA_HALF_H - 120)
            if math.hypot(x - self.player.x, y - self.player.y) > 230.0:
                break

        mut = None
        if not self.attract_mode and kind == "siphon" and (self.player.life_steal > 0.0 or self.player.upgrades.get("vampiric_siphon", 0) > 0):
            mut = "leech_bane"
        elif not self.attract_mode and self.ai.active_mutations and random.random() < (0.45 + self.dungeon.sector_idx * 0.14 + (self.dungeon.orbit - 1) * 0.06):
            mut = random.choice(self.ai.active_mutations)

        diff = self._diff_spec()
        heat_hp = (1.0 + self.ascension_heat * 0.22) * diff["hp_mul"] * self._coop_hp_mul()
        heat_spd = (1.0 + self.ascension_heat * 0.06) * diff["spd_mul"]
        if "mod_x2_diff" in self.active_modifiers:
            heat_hp *= 2.0
        if "mod_titan_hulls" in self.active_modifiers:
            heat_hp *= 1.45
        if "mod_fast_enemies" in self.active_modifiers:
            heat_spd *= 1.35
        # Smooth Early Curve: Orbit-1 is snappier without modules (1.12x), scaling steeper on Orbits 2-5!
        orbit_base = 1.12 if self.dungeon.orbit == 1 else (1.28 + (self.dungeon.orbit - 2) * 0.16)
        endless_hp = (1.0 + (self.endless_loop - 1) * 0.85 + self.endless_boss_idx * 0.14) if self.endless_mode else 1.0
        hunt_hp = float(2 ** (self.hunt_loop - 1)) if (self.sovereign_hunt_mode and self.hunt_loop > 1) else 1.0
        if self.endless_mode:
            heat_spd *= (1.0 + (self.endless_loop - 1) * 0.08)
        elif self.sovereign_hunt_mode and self.hunt_loop > 1:
            heat_spd *= (1.0 + min(0.45, (self.hunt_loop - 1) * 0.10))
        hp = spec["hp"] * sec_scale * orbit_scale * heat_hp * orbit_base * endless_hp * hunt_hp
        rad = spec["radius"] * (1.45 if "mod_titan_hulls" in self.active_modifiers else 1.0)
        self.enemies.append(Enemy(
            x=x, y=y, kind=kind, hp=hp, max_hp=hp,
            speed=spec["speed"] * (1.0 + min(self.dungeon.sector_idx, 11) * 0.055 + (self.dungeon.orbit - 1) * 0.05) * heat_spd,
            radius=rad, exp_val=spec["exp"], score_val=spec["score"],
            fire_cd=random.uniform(0.42, 1.15) * (0.75 if "mod_fast_enemies" in self.active_modifiers else 1.0),
            mutation=mut,
            flank_sign=random.choice((-1.0, 1.0)),
        ))
        if not self.attract_mode:
            seen = self.save_data.setdefault("codex", {}).setdefault("enemies_seen", [])
            if kind not in seen:
                seen.append(kind)

    def _create_boss_instance(self, boss_id: str, is_miniboss: bool = False, x: float = 0.0, y: float = 220.0, extra_scale: float = 1.0) -> Boss:
        spec = BOSS_TYPES.get(boss_id, BOSS_TYPES["boss_helios"])
        diff = self._diff_spec()
        sec_scale = 1.0 + self.dungeon.sector_idx * 0.50
        # Final Bosses have 3 full HP bars (phase_bars_left=2) so each bar is 0.78x base -> 2.34x total effective HP!
        bar_mul = 0.85 if is_miniboss else 0.78
        mod_hp = (2.0 if "mod_x2_diff" in self.active_modifiers else 1.0) * (1.45 if "mod_titan_hulls" in self.active_modifiers else 1.0)
        hunt_hp = float(2 ** (self.hunt_loop - 1)) if (self.sovereign_hunt_mode and self.hunt_loop > 1) else 1.0
        hp = spec["hp"] * sec_scale * bar_mul * (1.0 + self.ascension_heat * 0.24) * diff["hp_mul"] * self._coop_hp_mul() * mod_hp * hunt_hp * extra_scale
        bname = f"VANGUARD {spec['name']}" if is_miniboss else spec["name"]
        bsub = "VANGUARD MINI-BOSS" if is_miniboss else spec.get("subtitle", "PRIME GUARDIAN")
        b = Boss(
            x=x, y=y, boss_id=boss_id, name=bname,
            subtitle=bsub,
            hp=hp, max_hp=hp,
            radius=spec["radius"] * (0.86 if is_miniboss else 1.0) * (1.25 if "mod_titan_hulls" in self.active_modifiers else 1.0),
            score_val=int(spec["score"] * (0.55 if is_miniboss else 1.0)),
            mutations=list(self.ai.active_mutations),
            phase_bars_left=0 if is_miniboss else 2,
            rainbow_phase=False,
        )
        if not self.attract_mode:
            b_seen = self.save_data.setdefault("codex", {}).setdefault("bosses_seen", [])
            if boss_id not in b_seen:
                b_seen.append(boss_id)
        return b

    def _spawn_boss(self, boss_id: str, is_miniboss: bool = False, extra_scale: float = 1.0) -> None:
        self.extra_bosses.clear()
        base_y = 185.0 if is_miniboss else 220.0
        boss_count = (2 ** (self.hunt_loop - 1)) if (self.sovereign_hunt_mode and self.hunt_loop > 1) else 1
        if "mod_double_boss" in self.active_modifiers:
            boss_count += 1
        boss_count = max(1, min(4, boss_count))
        if boss_count == 1:
            self.boss = self._create_boss_instance(boss_id, is_miniboss=is_miniboss, x=0.0, y=base_y, extra_scale=extra_scale)
        else:
            boss_cycle = ["boss_helios", "boss_leviathan", "boss_kronos", "boss_seraph", "boss_archivist"]
            base_idx = boss_cycle.index(boss_id) if boss_id in boss_cycle else 0
            spread = 220.0 if boss_count == 2 else 175.0
            for k in range(boss_count):
                cur_id = boss_id if k == 0 else (boss_id if (self.sovereign_hunt_mode and self.hunt_loop > 1 and k == 1) else boss_cycle[(base_idx + k) % len(boss_cycle)])
                bx = (k - (boss_count - 1) * 0.5) * spread
                by = base_y + (26.0 if (k % 2 == 1) else 0.0)
                sc = extra_scale if k == 0 else (extra_scale * (0.95 if self.sovereign_hunt_mode else 0.85))
                inst = self._create_boss_instance(cur_id, is_miniboss=is_miniboss, x=bx, y=by, extra_scale=sc)
                inst.pattern_idx = k * 2
                inst.attack_cd = 0.65 + k * 0.50
                if k == 0:
                    self.boss = inst
                else:
                    self.extra_bosses.append(inst)
        if not is_miniboss:
            self.boss_fight_timer = 0.0
            self.boss_kill_time = 0.0
        self.boss_dps_window_timer = 0.0
        self.boss_dps_window_dmg = 0.0

    # -----------------------------------------------------------------------
    # MAIN UPDATE LOOP
    # -----------------------------------------------------------------------
    def update(
        self,
        dt: float,
        move_x: float,
        move_y: float,
        mouse_world: tuple[float, float],
        firing: bool,
        dash_pressed: bool,
        ult_pressed: bool,
    ) -> None:
        self.time_sec += dt
        self.aim_x, self.aim_y = mouse_world
        if self.banner_timer > 0.0:
            self.banner_timer = max(0.0, self.banner_timer - dt)
        if self.portal_lock_timer > 0.0:
            self.portal_lock_timer = max(0.0, self.portal_lock_timer - dt)
        if self.freeze_timer > 0.0:
            self.freeze_timer = max(0.0, self.freeze_timer - dt)
        if self.combo_timer > 0.0:
            self.combo_timer -= dt
            if self.combo_timer <= 0.0:
                self.combo = 0

        # Cinematic Boss Intro Cutscene (pauses combat while camera pans to Boss!)
        if self.cutscene_timer > 0.0:
            self.cutscene_timer = max(0.0, self.cutscene_timer - dt)
            if self.boss is not None:
                self.boss.angle = math.atan2(self.player.y - self.boss.y, self.player.x - self.boss.x)
                if random.random() < 0.35:
                    ang = random.uniform(0, math.tau)
                    self.r.particles.spawn(
                        self.boss.x + math.cos(ang) * 140.0, self.boss.y + math.sin(ang) * 140.0,
                        -math.cos(ang) * 180.0, -math.sin(ang) * 180.0,
                        7.0, 2.2, config.COL_ENEMY_PRISM, 0.45, shape=3.0, drag=1.5,
                    )
            return

        if self.attract_mode:
            move_x, move_y, mouse_world, firing, dash_pressed, ult_pressed = self._attract_ai_controls()
        else:
            if self.run_over or self.pending_draft is not None or self.pending_anomaly is not None or self.pending_mutator is not None or self.pending_team_buff is not None or self.pending_hunt_continue:
                return
            self.run_time += dt
            self._autosave_timer = getattr(self, "_autosave_timer", 0.0) + dt
            if self._autosave_timer >= 12.0:
                self._autosave_timer = 0.0
                self.save_active_run_checkpoint()
            if self._all_bosses() and (not self.is_miniboss) and not self.endless_mode:
                self.boss_fight_timer += dt
            self.lifesteal_pool_timer += dt
            if self.lifesteal_pool_timer >= 1.0:
                self.lifesteal_pool_timer -= 1.0
                self.lifesteal_pool_sec = self.player.max_hp * 0.026 * self._diff_spec().get("heal_mul", 0.90)
            if self.anti_heal_timer > 0.0:
                self.anti_heal_timer = max(0.0, self.anti_heal_timer - dt)
            self.boss_dps_window_timer += dt
            if self.boss_dps_window_timer >= 0.25:
                self.boss_dps_window_timer -= 0.25
                self.boss_dps_window_dmg = 0.0
            # Ghost Phase Modifier: periodically phases ship invisible!
            if "mod_ghost_coop" in self.active_modifiers:
                phase_t = self.run_time % 6.7
                self.ghost_alpha = 0.10 if phase_t >= 4.5 else 1.0
            else:
                self.ghost_alpha = 1.0
            # Live Ship Class Role Periodic Perks (SUPPORT repair pulse & VANGUARD auto-barrier)
            role = SHIP_ROLE_MAP.get(self.player.ship_id, "ASSASSIN")
            self.role_tick_timer += dt
            if role == "SUPPORT" and self.role_tick_timer >= 5.5:
                self.role_tick_timer = 0.0
                heal_pct = (0.032 if self.player.ship_id == "chronos_zero" else 0.024) * self._diff_spec().get("heal_mul", 0.90)
                if self.player.hp < self.player.max_hp:
                    gain = max(3.0, self.player.max_hp * heal_pct)
                    self.player.hp = min(self.player.max_hp, self.player.hp + gain)
                    self.texts.append(FloatingText(self.player.x, self.player.y + 28, f"REPAIR +{int(gain)}", config.UI_MINT, 0.65, 0.65))
            elif role == "VANGUARD" and self.role_tick_timer >= (7.0 if self.player.ship_id == "aegis_prime" else 9.0):
                self.role_tick_timer = 0.0
                cap = 3 if self.player.ship_id == "aegis_prime" else 2
                if self.player.shield < cap:
                    self.player.shield += 1
                    self.texts.append(FloatingText(self.player.x, self.player.y + 28, "AEGIS BARRIER", config.UI_MINT, 0.65, 0.65))
            # Active Hollow Exo-Rig Sovereign Boss Skill Chip (auto-triggers while intact!)
            if self.player.exo_active and not self.player.exo_broken and self.player.exo_skill_chip:
                self.player.exo_skill_cd -= dt
                if self.player.exo_skill_cd <= 0.0 and (self.enemies or self._all_bosses()):
                    self.player.exo_skill_cd = self.player.exo_skill_cd_max
                    self._trigger_exo_skill_chip()
            # Standing-Still Siege Lock ONLY when opt-in modifier 'mod_siege_laser' is active!
            if "mod_siege_laser" in self.active_modifiers and (self.enemies or self._all_bosses()) and math.hypot(move_x, move_y) < 0.12:
                self.stationary_timer += dt
                if self.stationary_timer >= 1.55:
                    self.stationary_timer = 0.45
                    ang = random.uniform(0.0, math.tau)
                    sx = self.player.x + math.cos(ang) * 420.0
                    sy = self.player.y + math.sin(ang) * 420.0
                    dx = (self.player.x - sx) / 420.0
                    dy = (self.player.y - sy) / 420.0
                    self.lances.append(TelegraphLance(sx, sy, dx, dy, 880.0, 0.72, 0.72, 22.0, config.COL_ENEMY_SOLAR))
                    self.texts.append(FloatingText(self.player.x, self.player.y + 34, "SIEGE LOCK! MOVE!", config.UI_ORANGE, 0.75, 0.75))
            else:
                self.stationary_timer = max(0.0, self.stationary_timer - dt * 1.6)

        if self.player.combo_timer > 0.0:
            self.player.combo_timer -= dt
            if self.player.combo_timer <= 0.0:
                self.player.combo_count = 0
                self.player.combo_mult = 1.0

        self._update_player(dt, move_x, move_y, mouse_world, firing, dash_pressed, ult_pressed)
        self._update_coop_allies(dt, firing)
        self._update_subweapons(dt)
        self._update_status_and_beacons(dt)
        self._update_hazards(dt)
        self._update_enemies(dt)
        self._update_boss(dt)
        self._update_lances(dt)
        self._update_bullets(dt)
        self._update_singularities(dt)
        self._update_pickups(dt)
        self._update_texts_and_arcs(dt)
        self._check_room_clear_and_portals(dt)

        if self.attract_mode and len(self.enemies) < 6:
            self._spawn_enemy(random.choice(["chaser", "splitter", "orbit", "shooter", "charger"]), edge_spawn=True)
        if self.attract_mode and self.player.hp < self.player.max_hp * 0.6:
            self.player.hp = self.player.max_hp

    def _attract_ai_controls(self) -> tuple[float, float, tuple[float, float], bool, bool, bool]:
        p = self.player
        target = min(self.enemies, key=lambda e: math.hypot(e.x - p.x, e.y - p.y), default=None)
        orbit_a = self.time_sec * 0.85
        tx = math.cos(orbit_a) * 280.0
        ty = math.sin(orbit_a * 1.3) * 190.0
        dx, dy = tx - p.x, ty - p.y
        if target is not None:
            mw = (target.x, target.y)
            d = math.hypot(target.x - p.x, target.y - p.y)
            if d < 160.0:
                dx -= (target.x - p.x) * 2.2
                dy -= (target.y - p.y) * 2.2
        else:
            mw = (p.x + math.cos(orbit_a) * 100.0, p.y + math.sin(orbit_a) * 100.0)
        return dx, dy, mw, True, False, False

    def _spawn_coop_allies(self) -> None:
        self.coop_allies.clear()
        if self.coop_players <= 1:
            return
        remote_peers = list(getattr(self.coop_session, "peers", [])) if self.coop_session is not None else []
        fallback_ships = ["kestrel_iv", "bastion_vii", "solaris_ix"]
        for idx in range(self.coop_players - 1):
            slot = idx + 2
            rp = remote_peers[idx] if idx < len(remote_peers) else None
            ang = idx * (math.tau / max(1, self.coop_players - 1))
            self.coop_allies.append(CoopAlly(
                slot=slot,
                name=str(rp.get("name", f"P{slot}")) if rp else f"WINGMAN-{slot}",
                ship_id=str(rp.get("ship", fallback_ships[idx % len(fallback_ships)])) if rp else fallback_ships[idx % len(fallback_ships)],
                x=self.player.x + math.cos(ang) * 95.0,
                y=self.player.y + math.sin(ang) * 95.0,
                is_remote=(rp is not None),
            ))

    def _update_coop_allies(self, dt: float, firing: bool) -> None:
        if dt <= 0.0:
            return
        # 1. Stream local player state at 30 Hz + tick lossless reliable Co-Op events when networked
        net = self.coop_session
        remote_samples: dict[int, dict] = {}
        if net is not None and getattr(net, "mode", "SOLO") in ("HOST", "CLIENT"):
            if hasattr(net, "tick_reliable"):
                net.tick_reliable()
            self._coop_net_send_t += dt
            if self._coop_net_send_t >= 0.033:
                self._coop_net_send_t = 0.0
                if hasattr(net, "send_player_state"):
                    net.send_player_state(
                        self.player.x, self.player.y, self.player.vx, self.player.vy,
                        self.player.angle, self.player.hp, self.player.max_hp, bool(firing),
                        ship_id=self.player.ship_id,
                    )
            if hasattr(net, "poll_reliable_events"):
                for ev in net.poll_reliable_events():
                    kind = ev.get("kind", "")
                    if kind == "team_buff":
                        self._show_banner(f"SQUAD SYNC: {ev.get('buff', 'TEAM BUFF')}", config.UI_MINT, 1.8)
                    elif kind == "revive_ping":
                        self.player.hp = min(self.player.max_hp, self.player.hp + self.player.max_hp * 0.25)
                        self.texts.append(FloatingText(self.player.x, self.player.y + 34, "SQUAD REPAIR +25%", config.UI_MINT, 0.9, 0.9))
            if hasattr(net, "sample_interpolated_peers"):
                remote_samples = net.sample_interpolated_peers()
                # Auto-add any newly joined remote peer slot
                existing_slots = {al.slot for al in self.coop_allies}
                for rslot, rsmp in remote_samples.items():
                    if rslot not in existing_slots:
                        self.coop_allies.append(CoopAlly(
                            slot=rslot, name=str(rsmp.get("name", f"P{rslot}")),
                            ship_id=str(rsmp.get("ship_id", "vex_09")),
                            x=float(rsmp.get("x", self.player.x)), y=float(rsmp.get("y", self.player.y)),
                            is_remote=True,
                        ))

        if not self.coop_allies:
            return

        # 2. Update each squadmate: interpolated remote peer OR smooth orbital AI wingman
        targets = list(self.enemies) + self._all_bosses()
        blend = 1.0 - math.exp(-dt * 22.0)
        for idx, al in enumerate(self.coop_allies):
            al.fire_cd = max(0.0, al.fire_cd - dt)
            smp = remote_samples.get(al.slot)
            if smp is not None:
                al.is_remote = True
                al.x += (float(smp.get("x", al.x)) - al.x) * blend
                al.y += (float(smp.get("y", al.y)) - al.y) * blend
                al.vx = float(smp.get("vx", al.vx))
                al.vy = float(smp.get("vy", al.vy))
                tgt_ang = float(smp.get("ang", al.angle))
                diff_a = (tgt_ang - al.angle + math.pi) % math.tau - math.pi
                al.angle += diff_a * blend
                al.hp = float(smp.get("hp", al.hp))
                al.max_hp = float(smp.get("max_hp", al.max_hp))
                if smp.get("ship_id"):
                    al.ship_id = str(smp["ship_id"])
                if smp.get("fire") and al.fire_cd <= 0.0:
                    al.fire_cd = 0.24
                    spd = 780.0 * self.team_bullet_spd_mul
                    self.bullets.append(Bullet(
                        al.x + math.cos(al.angle) * 20.0, al.y + math.sin(al.angle) * 20.0,
                        math.cos(al.angle) * spd, math.sin(al.angle) * spd,
                        max(8.0, self.player.damage * 0.45), 5.0 * self.team_bullet_size_mul,
                        1.4, True, config.COL_PLAYER_BOLT, "bolt",
                    ))
            else:
                # Orbital AI Wingman support flight
                orbit_a = self.time_sec * 1.15 + idx * (math.tau / max(1, len(self.coop_allies)))
                tx = self.player.x + math.cos(orbit_a) * 105.0
                ty = self.player.y + math.sin(orbit_a) * 105.0
                al.vx = (tx - al.x) * 4.5
                al.vy = (ty - al.y) * 4.5
                al.x += al.vx * dt
                al.y += al.vy * dt
                tgt = min(targets, key=lambda e: math.hypot(e.x - al.x, e.y - al.y), default=None)
                if tgt is not None:
                    al.angle = math.atan2(tgt.y - al.y, tgt.x - al.x)
                    if al.fire_cd <= 0.0 and math.hypot(tgt.x - al.x, tgt.y - al.y) < 580.0:
                        al.fire_cd = 0.42
                        spd = 740.0 * self.team_bullet_spd_mul
                        self.bullets.append(Bullet(
                            al.x + math.cos(al.angle) * 18.0, al.y + math.sin(al.angle) * 18.0,
                            math.cos(al.angle) * spd, math.sin(al.angle) * spd,
                            max(7.0, self.player.damage * 0.35), 4.8 * self.team_bullet_size_mul,
                            1.3, True, config.COL_ALLY_DRONE, "bolt",
                        ))
                else:
                    al.angle = math.atan2(al.vy, al.vx) if math.hypot(al.vx, al.vy) > 10.0 else self.player.angle
            al.trail.append((al.x, al.y))
            if len(al.trail) > 10:
                al.trail.pop(0)

    def _update_player(
        self, dt: float, move_x: float, move_y: float,
        mouse_world: tuple[float, float], firing: bool, dash_pressed: bool, ult_pressed: bool,
    ) -> None:
        p = self.player
        p.fire_cd = max(0.0, p.fire_cd - dt)
        p.chain_lightning_cd = max(0.0, p.chain_lightning_cd - dt)
        p.graze_arc_cd = max(0.0, p.graze_arc_cd - dt)
        p.dash_cd = max(0.0, p.dash_cd - dt)
        p.invuln = max(0.0, p.invuln - dt)
        p.vent_cd = max(0.0, p.vent_cd - dt)
        if p.overcharge_timer > 0.0:
            p.overcharge_timer = max(0.0, p.overcharge_timer - dt)
        if not firing:
            p.heat = max(0.0, p.heat - 28.0 * dt)
        if p.ult_active_timer > 0.0:
            p.ult_active_timer = max(0.0, p.ult_active_timer - dt)

        if p.hull_mutator == "halo_fortress" and p.shield < 2:
            p.halo_shield_cd += dt
            if p.halo_shield_cd >= 9.0:
                p.halo_shield_cd = 0.0
                p.shield += 1
                self.sound.play("graze", 0.75)
                self.texts.append(FloatingText(p.x, p.y + 28, "HALO SHIELD", config.UI_MINT, 0.7, 0.7))

        shield_cap = 2 if p.ship_id == "warden_16" else 1
        if (p.ship_id in ("bastion_vii", "warden_16") or p.upgrades.get("shield_matrix", 0) > 0) and p.shield < shield_cap:
            p.shield_regen_timer += dt
            regen_t = 10.0 if p.ship_id == "bastion_vii" else (14.0 if p.ship_id == "warden_16" else max(8.5, 16.0 - p.upgrades.get("shield_matrix", 0) * 1.4))
            if p.shield_regen_timer >= regen_t:
                p.shield_regen_timer = 0.0
                p.shield = min(shield_cap, p.shield + 1)
                self.sound.play("graze", 0.7)
                self.texts.append(FloatingText(p.x, p.y + 26, "SHIELD REGEN", config.UI_MINT, 0.65, 0.65))

        p.angle = math.atan2(mouse_world[1] - p.y, mouse_world[0] - p.x)

        if dash_pressed and p.dash_cd <= 0.0 and p.dash_timer <= 0.0:
            mag = math.hypot(move_x, move_y)
            if mag > 0.01:
                p.dash_dir_x, p.dash_dir_y = move_x / mag, move_y / mag
            else:
                p.dash_dir_x, p.dash_dir_y = math.cos(p.angle), math.sin(p.angle)
            p.dash_timer = 0.18
            p.dash_cd = p.dash_cd_max
            p.invuln = max(p.invuln, 0.28)
            self.ai.record("dash_spam", 12.0)
            self.sound.play("dash", 0.9)
            self.r.particles.burst(p.x, p.y, config.COL_VEX_CORE, count=14, speed_min=90, speed_max=280, size=8.0, life=0.30, shape=3.0)
            if p.ship_id == "umbra_ix":
                for b in self.bullets:
                    if not b.friendly and b.alive and math.hypot(b.x - p.x, b.y - p.y) <= 150.0:
                        b.alive = False
                self._radial_explosion(p.x, p.y, 155.0, p.damage * 2.2, (1.85, 0.72, 2.75))
            elif p.ship_id == "dart_02":
                for off in (-0.18, 0.0, 0.18):
                    da = p.angle + off
                    self.bullets.append(Bullet(
                        p.x, p.y, math.cos(da) * 1020.0, math.sin(da) * 1020.0,
                        p.damage * 1.4, 5.5, 1.1, True, config.COL_ALLY_RAIL, "rail", pierce=3, crit=True,
                    ))
            elif p.ship_id == "anvil_05":
                self._radial_explosion(p.x, p.y, 145.0, p.damage * 1.9, (2.35, 1.35, 0.42))
            elif p.ship_id == "vector_07":
                p.ult_active_timer = max(p.ult_active_timer, 1.8)
            elif p.ship_id == "tempest_14":
                tgts = sorted(self._all_hostiles(), key=lambda h: math.hypot(h.x - p.x, h.y - p.y))[:3]
                px0, py0 = p.x, p.y
                for tgt in tgts:
                    if math.hypot(tgt.x - px0, tgt.y - py0) <= 340.0:
                        self.lightning_arcs.append((px0, py0, tgt.x, tgt.y, 0.22))
                        self._damage_hostile(tgt, p.damage * 1.8, crit=True, source="lightning_aoe")
                        px0, py0 = tgt.x, tgt.y
            # CONTROLLER Role Perk: Dash erases nearby enemy bullets & slows hostiles!
            if SHIP_ROLE_MAP.get(p.ship_id) == "CONTROLLER":
                for bl in self.bullets:
                    if not bl.friendly and bl.alive and math.hypot(bl.x - p.x, bl.y - p.y) <= 135.0:
                        bl.alive = False
                for h in self._all_hostiles():
                    if math.hypot(h.x - p.x, h.y - p.y) <= 200.0:
                        h.slow_timer = max(h.slow_timer, 2.0)
                self.cam.add_shockwave(p.x, p.y, 0.04, 1.35)

        if p.dash_timer > 0.0:
            p.dash_timer -= dt
            dash_spd = p.speed * 2.85
            p.vx = p.dash_dir_x * dash_spd
            p.vy = p.dash_dir_y * dash_spd
        else:
            drag_eff = self.sector["drag_mul"] * (0.38 if "mod_zero_g" in self.active_modifiers else 1.0)
            mag = math.hypot(move_x, move_y)
            if mag > 0.01:
                nx, ny = move_x / mag, move_y / mag
                accel = 13.5 * drag_eff
                p.vx += (nx * p.speed - p.vx) * min(1.0, dt * accel)
                p.vy += (ny * p.speed - p.vy) * min(1.0, dt * accel)
                if not self.attract_mode:
                    self.ai.record("kiting", dt * 3.5)
            else:
                damp = math.exp(-8.5 * drag_eff * dt)
                p.vx *= damp
                p.vy *= damp

            if not self.is_open_boss_arena:
                gpull = self.sector.get("gravity_pull", 0.0)
                if gpull > 0.0:
                    dist = math.hypot(p.x, p.y)
                    if dist > 45.0:
                        p.vx -= (p.x / dist) * gpull * dt
                        p.vy -= (p.y / dist) * gpull * dt

        p.x += p.vx * dt
        p.y += p.vy * dt

        # Clamp ONLY in walled chambers; Boss Arena is OPEN SPACE with soft tether!
        if self.is_open_boss_arena:
            if self.boss is not None and self.boss.alive:
                dx = p.x - self.boss.x
                dy = p.y - self.boss.y
                d = math.hypot(dx, dy)
                if d > config.BOSS_TETHER_RADIUS:
                    # Gentle elastic tether back inside grand open-space fight radius
                    pull = (d - config.BOSS_TETHER_RADIUS) * 4.0
                    p.x -= (dx / d) * pull * dt
                    p.y -= (dy / d) * pull * dt
        else:
            pad = p.radius + 12.0
            p.x = max(-config.ARENA_HALF_W + pad, min(config.ARENA_HALF_W - pad, p.x))
            p.y = max(-config.ARENA_HALF_H + pad, min(config.ARENA_HALF_H - pad, p.y))

        p.trail.append((p.x, p.y))
        if len(p.trail) > 16:
            p.trail.pop(0)

        if ult_pressed and p.ult_charge >= 100.0:
            self._trigger_ultimate()

        if firing and p.fire_cd <= 0.0:
            self._fire_primary()

    def _effective_damage(self) -> float:
        p = self.player
        dmg = p.damage
        if "mod_glass" in self.active_modifiers:
            dmg *= 1.55
        if p.ship_id == "kestrel_iv" and math.hypot(p.vx, p.vy) > p.speed * 0.72:
            dmg *= 1.25
        b_lv = p.upgrades.get("berserk_core", 0)
        if b_lv > 0:
            missing = max(0.0, 1.0 - p.hp / max(1.0, p.max_hp))
            dmg *= 1.0 + missing * (0.25 + b_lv * 0.08)
        return dmg

    def trigger_pulse_vent(self) -> bool:
        """Active Overheat / Pulse-Vent Rhythm ([R]): sweet spot 55%-94% clears bullets + grants Overcharge!"""
        p = self.player
        if self.attract_mode or self.run_over or p.vent_cd > 0.0 or p.heat < 15.0:
            return False
        if 55.0 <= p.heat <= 94.0:
            p.heat = 0.0
            p.vent_cd = 1.6
            p.overcharge_timer = 3.5
            clear_r = 280.0 + p.vent_pwr * 120.0
            cleared_b = 0
            for bl in self.bullets:
                if not bl.friendly and bl.alive and math.hypot(bl.x - p.x, bl.y - p.y) <= clear_r:
                    bl.alive = False
                    cleared_b += 1
            blast_dmg = p.damage * 2.2 * p.vent_pwr
            self._radial_explosion(p.x, p.y, 240.0, blast_dmg, config.COL_VEX_GOLD)
            self.cam.add_shockwave(p.x, p.y, 0.075, 1.8)
            self.cam.add_shake(8.0)
            self.sound.play("level_up", 0.9)
            self.texts.append(FloatingText(p.x, p.y + 34, "PERFECT VENT!", config.UI_GOLD, 0.95, 0.95, 1.25))
            if cleared_b > 0:
                self.texts.append(FloatingText(p.x, p.y + 56, f"+{cleared_b} CLEARED", config.UI_CYAN, 0.75, 0.75))
            return True
        p.heat = max(0.0, p.heat * 0.45)
        p.vent_cd = 1.1
        self.sound.play("dash", 0.65)
        self.texts.append(FloatingText(p.x, p.y + 30, "VENTED", config.UI_CYAN, 0.6, 0.6))
        return True

    def _fire_primary(self) -> None:
        p = self.player
        overclock = p.upgrades.get("overclock_core", 0)
        blood = p.upgrades.get("pact_blood_forge", 0)
        rate = p.fire_rate * (1.0 + overclock * 0.15 + blood * 0.20)
        if p.hull_mutator == "interceptor_wings":
            rate *= 1.15
        if p.overcharge_timer > 0.0:
            rate *= 1.25
        if p.ship_id == "kestrel_iv" and math.hypot(p.vx, p.vy) > p.speed * 0.72:
            rate *= 1.15
        if p.ult_active_timer > 0.0:
            if p.ship_id == "kestrel_iv":
                rate *= 2.2
            elif p.ship_id == "vector_07":
                rate *= 1.85
            elif p.ship_id == "tempest_14":
                rate *= 1.8
        prev_heat = p.heat
        if p.overcharge_timer <= 0.0 and not (p.ult_active_timer > 0.0 and p.ship_id in ("kestrel_iv", "vector_07", "tempest_14")):
            p.heat = min(100.0, p.heat + 4.0)
            if p.heat >= 100.0:
                rate *= 0.62
                if prev_heat < 100.0:
                    self.texts.append(FloatingText(p.x, p.y + 28, "OVERHEAT! [R]", config.UI_CRIMSON, 0.75, 0.75))
        p.fire_cd = 1.0 / max(1.2, rate)
        p.shot_counter += 1

        dmg = self._effective_damage()
        twin_lv = p.upgrades.get("twin_cannon", 0)
        is_evo = "evo_gatling" in p.evolutions
        streams = 5 if is_evo else (1 + min(3, twin_lv) + min(2, p.multishot))
        if p.ship_id == "kestrel_iv" and p.ult_active_timer > 0.0:
            streams = max(streams, 3)

        spread_step = 0.085 if streams <= 3 else 0.068
        col = config.COL_VEX_GOLD if p.overcharge_timer > 0.0 else (config.COL_ALLY_EVO if is_evo else config.COL_ALLY_BULLET)
        spd = 920.0 if is_evo else 820.0
        eff_crit = min(0.95, p.crit_chance + (0.35 if p.overcharge_timer > 0.0 else 0.0))

        for i in range(streams):
            off = (i - (streams - 1) * 0.5) * spread_step
            ang = p.angle + off
            crit = random.random() < eff_crit
            d = dmg * (p.crit_mult if crit else 1.0)
            bcol = config.COL_ALLY_CRIT if crit else col
            bx = p.x + math.cos(ang) * 20.0
            by = p.y + math.sin(ang) * 20.0
            eff_spd = spd * self.team_bullet_spd_mul
            eff_rad = (5.5 if not is_evo else 6.5) * self.team_bullet_size_mul
            self.bullets.append(Bullet(
                x=bx, y=by, vx=math.cos(ang) * eff_spd, vy=math.sin(ang) * eff_spd,
                damage=d, radius=eff_rad, life=1.45,
                friendly=True, col=bcol, kind="bolt", pierce=p.pierce, crit=crit,
            ))

        if p.hull_mutator == "phase_phantom" and p.shot_counter % 3 == 0:
            for side in (-0.22, 0.22):
                ang = p.angle + side
                self.bullets.append(Bullet(
                    x=p.x, y=p.y, vx=math.cos(ang) * 860.0, vy=math.sin(ang) * 860.0,
                    damage=dmg * 0.65, radius=5.2, life=1.15, friendly=True,
                    col=config.COL_VEX_CORE, kind="bolt", pierce=p.pierce + 1,
                ))

        # --- Playstyle-defining Ship Passives on Primary Fire ---
        if p.ship_id == "seraph_xii" and p.shot_counter % 3 == 0:
            for side in (-0.26, 0.26):
                ang = p.angle + side
                self.bullets.append(Bullet(
                    x=p.x, y=p.y, vx=math.cos(ang) * 900.0, vy=math.sin(ang) * 900.0,
                    damage=dmg * 0.95, radius=6.0, life=1.25, friendly=True,
                    col=config.COL_ALLY_RAIL, kind="bolt", pierce=p.pierce + 1,
                ))
        elif p.ship_id == "glint_01" and p.shot_counter % 4 == 0:
            self.bullets.append(Bullet(
                x=p.x, y=p.y, vx=math.cos(p.angle) * 1140.0, vy=math.sin(p.angle) * 1140.0,
                damage=dmg * 1.75, radius=7.0, life=1.15, friendly=True,
                col=config.COL_ALLY_RAIL, kind="rail", pierce=p.pierce + 2, crit=True,
            ))
        elif p.ship_id == "spark_04" and p.shot_counter % 4 == 0:
            tgts = sorted(self._all_hostiles(), key=lambda h: math.hypot(h.x - p.x, h.y - p.y))[:3]
            px0, py0 = p.x, p.y
            for tgt in tgts:
                if math.hypot(tgt.x - px0, tgt.y - py0) <= 360.0:
                    self.lightning_arcs.append((px0, py0, tgt.x, tgt.y, 0.20))
                    self._damage_hostile(tgt, dmg * 1.35, crit=False, source="lightning_aoe")
                    px0, py0 = tgt.x, tgt.y
        elif p.ship_id == "scout_10" and p.shot_counter % 6 == 0:
            self.bullets.append(Bullet(
                x=p.x, y=p.y, vx=math.cos(p.angle) * 460.0, vy=math.sin(p.angle) * 460.0,
                damage=dmg * 1.4, radius=6.5, life=2.6, friendly=True,
                col=config.COL_ALLY_MISSILE, kind="missile", aoe=48.0,
            ))
        elif p.ship_id == "prism_11" and p.shot_counter % 5 == 0:
            for off in (-0.34, -0.14, 0.14, 0.34):
                ang = p.angle + off
                self.bullets.append(Bullet(
                    x=p.x, y=p.y, vx=math.cos(ang) * 1020.0, vy=math.sin(ang) * 1020.0,
                    damage=dmg * 1.15, radius=6.0, life=1.1, friendly=True,
                    col=(1.95, 0.85, 2.85), kind="rail", pierce=p.pierce + 2, crit=True,
                ))
        elif p.ship_id == "mantis_03" and p.shot_counter % 5 == 0:
            self.bullets.append(Bullet(
                x=p.x, y=p.y, vx=math.cos(p.angle) * 620.0, vy=math.sin(p.angle) * 620.0,
                damage=dmg * 2.1, radius=13.0, life=1.6, friendly=True,
                col=(2.75, 0.38, 1.25), kind="scythe", pierce=4, crit=True,
            ))
        elif p.ship_id == "orrery_prime" and p.shot_counter % 6 == 0:
            for i in range(4):
                ang = p.angle + i * (math.tau / 4.0)
                self.bullets.append(Bullet(
                    x=p.x, y=p.y, vx=math.cos(ang) * 1080.0, vy=math.sin(ang) * 1080.0,
                    damage=dmg * 1.45, radius=6.5, life=1.1, friendly=True,
                    col=config.COL_VEX_GOLD, kind="rail", pierce=4, crit=True,
                ))
        elif p.ship_id == "vector_07" and p.ult_active_timer > 0.0 and p.shot_counter % 2 == 0:
            for side in (-0.32, 0.32):
                ang = p.angle + side
                self.bullets.append(Bullet(
                    x=p.x, y=p.y, vx=math.cos(ang) * 900.0, vy=math.sin(ang) * 900.0,
                    damage=dmg * 0.9, radius=5.5, life=1.2, friendly=True,
                    col=(0.38, 2.40, 2.15), kind="bolt", pierce=p.pierce + 1,
                ))

        self.ai.record("rapid_fire", 1.2)
        if not self.attract_mode:
            self.sound.play("shoot_hyper" if is_evo else "shoot", 0.48)

    def _trigger_ultimate(self) -> None:
        p = self.player
        p.ult_charge = 0.0
        self.cam.add_shake(12.0)
        self.cam.add_shockwave(p.x, p.y, 0.065, 1.8)
        self.sound.play("nova", 0.95)
        ship = SHIPS.get(p.ship_id, SHIPS["vex_09"])
        self._show_banner(ship["ult_name"], config.UI_GOLD, 1.8)

        if p.ship_id == "vex_09":
            self.freeze_timer = 3.0
            self._radial_explosion(p.x, p.y, 350.0, p.damage * 5.2 * p.ability_pwr, config.COL_VEX_GOLD)
        elif p.ship_id == "kestrel_iv":
            p.ult_active_timer = 4.5
            p.heat = 0.0
            self.r.particles.burst(p.x, p.y, (2.40, 0.55, 0.42), count=28, speed_min=120, speed_max=420, size=10.0, life=0.45, shape=3.0, ring=True)
        elif p.ship_id == "bastion_vii":
            p.shield = max(p.shield, 2)
            converted = 0
            for b in self.bullets:
                if not b.friendly and b.alive:
                    b.friendly = True
                    b.vx = -b.vx * 2.0
                    b.vy = -b.vy * 2.0
                    b.damage = p.damage * 2.6 * p.ability_pwr
                    b.col = config.COL_ALLY_CRIT
                    converted += 1
            self._radial_explosion(p.x, p.y, 280.0, p.damage * 3.5 + converted * 5.0, config.COL_SHIELD)
        elif p.ship_id == "seraph_xii":
            for i in range(16):
                ang = p.angle + i * (math.tau / 16.0)
                self.bullets.append(Bullet(
                    x=p.x, y=p.y, vx=math.cos(ang) * 1220.0, vy=math.sin(ang) * 1220.0,
                    damage=p.damage * 4.5 * p.ability_pwr, radius=8.5, life=1.15,
                    friendly=True, col=config.COL_ALLY_RAIL, kind="rail", pierce=7, crit=True,
                ))
        elif p.ship_id == "solaris_00":
            self.singularities.append(Singularity(p.x, p.y, 290.0, 2.8, p.damage * 4.8 * p.ability_pwr, True))
            self._radial_explosion(p.x, p.y, 380.0, p.damage * 5.6 * p.ability_pwr, config.COL_VEX_GOLD)
            for i in range(8):
                ang = p.angle + i * (math.tau / 8.0)
                self.bullets.append(Bullet(
                    p.x, p.y, math.cos(ang) * 480.0, math.sin(ang) * 480.0,
                    p.damage * 2.4 * p.ability_pwr, 7.0, 2.8, True, config.COL_VEX_GOLD, "missile", aoe=64.0,
                ))
        elif p.ship_id == "umbra_ix":
            tx = p.x + math.cos(p.angle) * 185.0
            ty = p.y + math.sin(p.angle) * 185.0
            self.singularities.append(Singularity(tx, ty, 270.0, 4.8, p.damage * 5.6 * p.ability_pwr, True))
            for i in range(6):
                ang = p.angle + (i - 2.5) * 0.14
                self.bullets.append(Bullet(
                    p.x, p.y, math.cos(ang) * 1160.0, math.sin(ang) * 1160.0,
                    p.damage * 3.2 * p.ability_pwr, 8.0, 1.1, True, (1.85, 0.72, 2.75), "rail", pierce=6, crit=True,
                ))
        elif p.ship_id == "dart_02":
            p.dash_cd = 0.0
            for i in range(20):
                ang = p.angle + (i - 9.5) * 0.095
                self.bullets.append(Bullet(
                    p.x, p.y, math.cos(ang) * 1160.0, math.sin(ang) * 1160.0,
                    p.damage * 2.6 * p.ability_pwr, 6.2, 1.25, True, config.COL_ALLY_RAIL, "rail", pierce=5, crit=True,
                ))
        elif p.ship_id == "spark_04":
            for b in self.bullets:
                if not b.friendly and b.alive and math.hypot(b.x - p.x, b.y - p.y) <= 220.0:
                    b.alive = False
            targets = sorted(self._all_hostiles(), key=lambda h: math.hypot(h.x - p.x, h.y - p.y))[:12]
            prev_x, prev_y = p.x, p.y
            for tgt in targets:
                self.lightning_arcs.append((prev_x, prev_y, tgt.x, tgt.y, 0.40))
                self._damage_hostile(tgt, p.damage * 5.6 * p.ability_pwr, crit=True, source="lightning_aoe")
                prev_x, prev_y = tgt.x, tgt.y
            self._radial_explosion(p.x, p.y, 260.0, p.damage * 3.4 * p.ability_pwr, config.COL_ALLY_LIGHTNING)
        elif p.ship_id == "pulse_08":
            for b in self.bullets:
                if not b.friendly:
                    b.alive = False
            p.overcharge_timer = max(p.overcharge_timer, 2.5)
            self._radial_explosion(p.x, p.y, 420.0, p.damage * 6.0 * p.ability_pwr, (2.65, 0.85, 0.45))
        elif p.ship_id == "hive_06":
            for i in range(16):
                ang = p.angle + i * (math.tau / 16.0)
                self.bullets.append(Bullet(
                    p.x, p.y, math.cos(ang) * 480.0, math.sin(ang) * 480.0,
                    p.damage * 2.4 * p.ability_pwr, 7.2, 3.4, True, (0.45, 2.55, 1.35), "missile", aoe=64.0,
                ))
        elif p.ship_id == "mantis_03":
            p.overcharge_timer = max(p.overcharge_timer, 2.8)
            for i in range(12):
                ang = p.angle + i * (math.tau / 12.0)
                self.bullets.append(Bullet(
                    p.x, p.y, math.cos(ang) * 560.0, math.sin(ang) * 560.0,
                    p.damage * 4.2 * p.ability_pwr, 15.5, 2.4, True, (2.75, 0.38, 1.25), "scythe", pierce=7, crit=True,
                ))
        elif p.ship_id == "orrery_prime":
            self.freeze_timer = 2.4
            p.shield = max(p.shield, 2)
            for b in self.bullets:
                if not b.friendly:
                    b.alive = False
            for i in range(12):
                ang = p.angle + i * (math.tau / 12.0)
                self.bullets.append(Bullet(
                    p.x, p.y, math.cos(ang) * 1200.0, math.sin(ang) * 1200.0,
                    p.damage * 4.8 * p.ability_pwr, 9.0, 1.2, True, config.COL_VEX_GOLD, "rail", pierce=7, crit=True,
                ))
        elif p.ship_id == "hyperion_omega":
            self.freeze_timer = 2.6
            for b in self.bullets:
                if not b.friendly:
                    b.alive = False
            self.singularities.append(Singularity(p.x, p.y, 310.0, 3.4, p.damage * 5.4 * p.ability_pwr, True))
            for i in range(16):
                ang = p.angle + i * (math.tau / 16.0)
                self.bullets.append(Bullet(
                    p.x, p.y, math.cos(ang) * 1240.0, math.sin(ang) * 1240.0,
                    p.damage * 5.0 * p.ability_pwr, 9.5, 1.25, True, config.COL_VEX_GOLD, "rail", pierce=8, crit=True,
                ))
        elif p.ship_id == "glint_01":
            for i in range(7):
                ang = p.angle + (i - 3) * 0.11
                self.bullets.append(Bullet(
                    p.x, p.y, math.cos(ang) * 1180.0, math.sin(ang) * 1180.0,
                    p.damage * 4.0 * p.ability_pwr, 7.8, 1.15, True, config.COL_ALLY_RAIL, "rail", pierce=6, crit=True,
                ))
        elif p.ship_id == "anvil_05":
            p.shield = max(p.shield, 2)
            for b in self.bullets:
                if not b.friendly and b.alive and math.hypot(b.x - p.x, b.y - p.y) <= 260.0:
                    b.alive = False
            self._radial_explosion(p.x, p.y, 200.0, p.damage * 3.5 * p.ability_pwr, (2.80, 1.95, 0.55))
            self._radial_explosion(p.x, p.y, 360.0, p.damage * 5.2 * p.ability_pwr, (2.45, 1.35, 0.42))
        elif p.ship_id == "vector_07":
            p.ult_active_timer = 4.0
            p.heat = 0.0
            self.r.particles.burst(p.x, p.y, (0.38, 2.40, 2.15), count=28, speed_min=110, speed_max=380, size=10.0, life=0.45, shape=3.0, ring=True)
        elif p.ship_id == "scout_10":
            for i in range(10):
                ang = p.angle + i * (math.tau / 10.0)
                self.bullets.append(Bullet(
                    p.x, p.y, math.cos(ang) * 460.0, math.sin(ang) * 460.0,
                    p.damage * 2.7 * p.ability_pwr, 7.0, 3.2, True, config.COL_ALLY_MISSILE, "missile", aoe=62.0,
                ))
        elif p.ship_id == "prism_11":
            self.singularities.append(Singularity(p.x + math.cos(p.angle) * 150.0, p.y + math.sin(p.angle) * 150.0, 200.0, 2.5, p.damage * 3.4 * p.ability_pwr, True))
            for i in range(14):
                ang = p.angle + i * (math.tau / 14.0)
                self.bullets.append(Bullet(
                    p.x, p.y, math.cos(ang) * 1180.0, math.sin(ang) * 1180.0,
                    p.damage * 4.1 * p.ability_pwr, 8.2, 1.15, True, (1.95, 0.85, 2.85), "rail", pierce=6, crit=True,
                ))
        elif p.ship_id == "tempest_14":
            p.ult_active_timer = 3.5
            for b in self.bullets:
                if not b.friendly and b.alive and math.hypot(b.x - p.x, b.y - p.y) <= 210.0:
                    b.alive = False
            targets = sorted(self._all_hostiles(), key=lambda h: math.hypot(h.x - p.x, h.y - p.y))[:8]
            px0, py0 = p.x, p.y
            for tgt in targets:
                self.lightning_arcs.append((px0, py0, tgt.x, tgt.y, 0.36))
                self._damage_hostile(tgt, p.damage * 4.8 * p.ability_pwr, crit=True, source="lightning_aoe")
                px0, py0 = tgt.x, tgt.y
        elif p.ship_id == "warden_16":
            p.shield = max(p.shield, 3)
            p.hp = min(p.max_hp, p.hp + p.max_hp * 0.15)
            for b in self.bullets:
                if not b.friendly:
                    b.alive = False
            self._radial_explosion(p.x, p.y, 380.0, p.damage * 4.8 * p.ability_pwr, config.COL_SHIELD)
        elif p.ship_id == "aegis_prime":
            p.shield = max(p.shield, 3)
            p.invuln = max(p.invuln, 3.0)
            for b in self.bullets:
                if not b.friendly:
                    b.alive = False
            self._radial_explosion(p.x, p.y, 440.0, p.damage * 5.8 * p.ability_pwr, (0.42, 2.80, 2.25))
        elif p.ship_id == "chronos_zero":
            p.hp = min(p.max_hp, p.hp + p.max_hp * 0.40)
            self.freeze_timer = max(self.freeze_timer, 3.2)
            for h in self._all_hostiles():
                h.slow_timer = max(h.slow_timer, 5.0)
            self._radial_explosion(p.x, p.y, 360.0, p.damage * 4.6 * p.ability_pwr, (1.95, 0.72, 2.95))

    def _update_subweapons(self, dt: float) -> None:
        p = self.player
        targets = self._all_hostiles()
        dmg_base = self._effective_damage()

        # 1. Homing Missiles / Tempest Swarm
        m_lv = p.upgrades.get("homing_missiles", 0)
        if m_lv > 0:
            self.missile_cd -= dt
            if self.missile_cd <= 0.0 and targets:
                is_evo = "evo_tempest" in p.evolutions
                self.missile_cd = max(0.55, 1.55 - m_lv * 0.16) * (0.82 if is_evo else 1.0)
                count = (3 + m_lv // 3) if is_evo else (1 + (m_lv >= 3))
                for i in range(count):
                    ang = p.angle + (i - (count - 1) * 0.5) * 0.45
                    self.bullets.append(Bullet(
                        x=p.x, y=p.y, vx=math.cos(ang) * 420.0, vy=math.sin(ang) * 420.0,
                        damage=dmg_base * (1.28 if is_evo else 1.15) * p.ability_pwr,
                        radius=7.5, life=2.8, friendly=True,
                        col=config.COL_ALLY_LIGHTNING if is_evo else config.COL_ALLY_MISSILE,
                        kind="missile", aoe=75.0 if is_evo else 46.0,
                    ))
                self.ai.record("missile", 5.0)
                if not self.attract_mode:
                    self.sound.play("missile", 0.50)

        # 2. Orbit Sawblades / Crimson Vortex
        s_lv = p.upgrades.get("orbit_saw", 0)
        if s_lv > 0:
            is_evo = "evo_vortex" in p.evolutions
            self.saw_angle += dt * (5.2 if is_evo else 3.6)
            count = 6 if is_evo else (1 + s_lv)
            orbit_r = 128.0 if is_evo else (92.0 + s_lv * 6.0)
            for k in list(self.saw_hit_cd.keys()):
                self.saw_hit_cd[k] -= dt
                if self.saw_hit_cd[k] <= 0.0:
                    del self.saw_hit_cd[k]
            for i in range(count):
                a = self.saw_angle + i * (math.tau / count)
                sx = p.x + math.cos(a) * orbit_r
                sy = p.y + math.sin(a) * orbit_r
                for h in targets:
                    hid = id(h)
                    if hid not in self.saw_hit_cd and math.hypot(h.x - sx, h.y - sy) < h.radius + (24.0 if is_evo else 17.0):
                        self.saw_hit_cd[hid] = 0.28
                        dmg = dmg_base * (1.65 if is_evo else 1.05) * (1.35 if is_evo else 1.0)
                        self._damage_hostile(h, dmg, crit=is_evo, source="lightning_aoe")

        # 3. Railgun Lance / Hyperlance Beam
        r_lv = p.upgrades.get("rail_beam", 0)
        if r_lv > 0:
            self.rail_cd -= dt
            if self.rail_cd <= 0.0 and targets:
                is_evo = "evo_hyper" in p.evolutions
                self.rail_cd = max(0.85, 2.35 - r_lv * 0.25) * (0.78 if is_evo else 1.0)
                angles = [p.angle - 0.12, p.angle, p.angle + 0.12] if is_evo else [p.angle]
                for ang in angles:
                    self.bullets.append(Bullet(
                        x=p.x, y=p.y, vx=math.cos(ang) * 1350.0, vy=math.sin(ang) * 1350.0,
                        damage=dmg_base * (2.8 if is_evo else 2.0) * p.ability_pwr,
                        radius=8.0, life=1.05, friendly=True, col=config.COL_ALLY_RAIL,
                        kind="rail", pierce=8, crit=True,
                    ))
                self.ai.record("pierce", 6.0)
                if not self.attract_mode:
                    self.sound.play("laser_fire", 0.50)

        # 4. Plasma Mortar / Singularity Nova
        pm_lv = p.upgrades.get("plasma_mortar", 0)
        if pm_lv > 0:
            self.mortar_cd -= dt
            if self.mortar_cd <= 0.0 and targets:
                is_evo = "evo_nova" in p.evolutions
                self.mortar_cd = max(1.15, 2.65 - pm_lv * 0.25)
                tgt = random.choice(targets)
                ang = math.atan2(tgt.y - p.y, tgt.x - p.x)
                self.bullets.append(Bullet(
                    x=p.x, y=p.y, vx=math.cos(ang) * 460.0, vy=math.sin(ang) * 460.0,
                    damage=dmg_base * (2.8 if is_evo else 1.95) * p.ability_pwr,
                    radius=11.0, life=1.5, friendly=True,
                    col=config.COL_ALLY_EVO if is_evo else config.COL_ALLY_MISSILE,
                    kind="mortar", aoe=(160.0 if is_evo else 105.0) * p.aoe_mul,
                ))
                self.ai.record("lightning_aoe", 5.5)

        # 5. Pulse Drones / Seraphim Fleet
        d_lv = p.upgrades.get("pulse_drone", 0)
        if d_lv > 0:
            self.drone_cd -= dt
            if self.drone_cd <= 0.0 and targets:
                is_evo = "evo_seraph" in p.evolutions
                self.drone_cd = max(0.38, 1.0 - d_lv * 0.11) * (0.75 if is_evo else 1.0)
                dcount = 4 if is_evo else min(3, 1 + d_lv // 2)
                for i in range(dcount):
                    a = self.time_sec * 1.9 + i * (math.tau / dcount)
                    dx = p.x + math.cos(a) * 68.0
                    dy = p.y + math.sin(a) * 68.0
                    tgt = min(targets, key=lambda h: math.hypot(h.x - dx, h.y - dy))
                    ang = math.atan2(tgt.y - dy, tgt.x - dx)
                    self.bullets.append(Bullet(
                        x=dx, y=dy, vx=math.cos(ang) * 780.0, vy=math.sin(ang) * 780.0,
                        damage=dmg_base * (0.72 if is_evo else 0.58),
                        radius=4.8, life=1.25, friendly=True, col=config.COL_ALLY_DRONE, kind="bolt",
                    ))

        # 6. NEW: Void Scythe / Astral Reaper (Boomerang piercing scythe!)
        sc_lv = p.upgrades.get("void_scythe", 0)
        if sc_lv > 0:
            self.scythe_cd -= dt
            if self.scythe_cd <= 0.0 and targets:
                is_evo = "evo_reaper" in p.evolutions
                self.scythe_cd = max(0.95, 2.2 - sc_lv * 0.22)
                cnt = 2 if is_evo else 1
                for i in range(cnt):
                    ang = p.angle + (0.28 if i == 0 else -0.28) if cnt == 2 else p.angle
                    self.bullets.append(Bullet(
                        x=p.x, y=p.y, vx=math.cos(ang) * 560.0, vy=math.sin(ang) * 560.0,
                        damage=dmg_base * (2.4 if is_evo else 1.65) * p.ability_pwr,
                        radius=14.0 if is_evo else 11.0, life=1.7, max_life=1.7, friendly=True,
                        col=config.COL_ALLY_EVO if is_evo else config.COL_ALLY_VOID,
                        kind="scythe", pierce=12, boomerang=True,
                    ))

        # 7. NEW: Cryo Shards / Absolute Zero (Chilling fan / 360 shatter ring!)
        cr_lv = p.upgrades.get("cryo_shard", 0)
        if cr_lv > 0:
            self.cryo_cd -= dt
            if self.cryo_cd <= 0.0 and targets:
                is_evo = "evo_glacier" in p.evolutions
                self.cryo_cd = max(0.85, 2.0 - cr_lv * 0.18)
                cnt = 12 if is_evo else (3 + cr_lv)
                for i in range(cnt):
                    ang = (i * math.tau / cnt) if is_evo else (p.angle + (i - (cnt - 1) * 0.5) * 0.16)
                    self.bullets.append(Bullet(
                        x=p.x, y=p.y, vx=math.cos(ang) * 680.0, vy=math.sin(ang) * 680.0,
                        damage=dmg_base * (1.25 if is_evo else 0.88),
                        radius=6.0, life=1.1, friendly=True, col=config.COL_ALLY_CRYO,
                        kind="cryo", pierce=2 if is_evo else 0, slow_sec=2.6 if is_evo else 1.6,
                    ))

        # 8. NEW: Prism Beam / Solar Prismatica (Auto-lock instant laser pulses!)
        pr_lv = p.upgrades.get("prism_laser", 0)
        if pr_lv > 0:
            self.prism_cd -= dt
            if self.prism_cd <= 0.0 and targets:
                is_evo = "evo_prism" in p.evolutions
                self.prism_cd = max(0.65, 1.75 - pr_lv * 0.18)
                sorted_t = sorted(targets, key=lambda h: math.hypot(h.x - p.x, h.y - p.y))
                for tgt in sorted_t[: (3 if is_evo else 1)]:
                    self.prism_beams.append((p.x, p.y, tgt.x, tgt.y, 0.18))
                    self._damage_hostile(tgt, dmg_base * (2.5 if is_evo else 1.75) * p.ability_pwr, crit=is_evo, source="pierce")
                if not self.attract_mode:
                    self.sound.play("laser_fire", 0.40)

        # 9. Nova Mines / Cataclysm Core (Proximity blast mines!)
        mn_lv = p.upgrades.get("nova_mine", 0)
        if mn_lv > 0:
            self.mine_cd -= dt
            if self.mine_cd <= 0.0:
                is_evo = "evo_cataclysm" in p.evolutions
                self.mine_cd = max(1.1, 2.6 - mn_lv * 0.25) * p.subweapon_cd_mul
                self.bullets.append(Bullet(
                    x=p.x, y=p.y, vx=0.0, vy=0.0,
                    damage=dmg_base * (3.2 if is_evo else 2.2) * p.ability_pwr,
                    radius=13.0, life=6.5, friendly=True,
                    col=config.COL_ALLY_EVO if is_evo else config.COL_ALLY_MISSILE,
                    kind="mine", aoe=(165.0 if is_evo else 110.0) * p.aoe_mul,
                ))

        # --- WAVE 1: SIX NEW WEAPON ARCHETYPES ---
        # 10. Solar Flamer / Solar Inferno (Plasma Cone + Burn DoT!)
        fl_lv = p.upgrades.get("solar_flamer", 0)
        if fl_lv > 0:
            self.flamer_cd -= dt
            if self.flamer_cd <= 0.0 and targets:
                is_evo = "evo_inferno" in p.evolutions
                self.flamer_cd = max(0.16, 0.34 - fl_lv * 0.03) * p.subweapon_cd_mul
                cnt = 8 if is_evo else (2 + fl_lv // 2)
                for i in range(cnt):
                    ang = (self.time_sec * 3.5 + i * math.tau / cnt) if is_evo else (p.angle + random.uniform(-0.34, 0.34))
                    spd = random.uniform(360.0, 480.0)
                    self.bullets.append(Bullet(
                        x=p.x + math.cos(ang) * 16.0, y=p.y + math.sin(ang) * 16.0,
                        vx=math.cos(ang) * spd, vy=math.sin(ang) * spd,
                        damage=dmg_base * (0.42 if is_evo else 0.45) * p.ability_pwr,
                        radius=11.0 if is_evo else 9.0, life=0.48 if is_evo else 0.42,
                        friendly=True, col=(2.65, 1.35, 0.25),
                        kind="flame", pierce=3, burn_sec=3.2,
                    ))

        # 11. Flak Scattergun / Starburst Flak (Wide Shotgun + Knockback!)
        fk_lv = p.upgrades.get("flak_cannon", 0)
        if fk_lv > 0:
            self.flak_cd -= dt
            if self.flak_cd <= 0.0 and targets:
                is_evo = "evo_shrapnel" in p.evolutions
                self.flak_cd = max(0.75, 1.65 - fk_lv * 0.16) * p.subweapon_cd_mul
                pellets = 11 if is_evo else (5 + fk_lv)
                for i in range(pellets):
                    spread = (i - (pellets - 1) * 0.5) * 0.11 + random.uniform(-0.03, 0.03)
                    ang = p.angle + spread
                    spd = random.uniform(680.0, 840.0)
                    self.bullets.append(Bullet(
                        x=p.x, y=p.y, vx=math.cos(ang) * spd, vy=math.sin(ang) * spd,
                        damage=dmg_base * (1.10 if is_evo else 0.72),
                        radius=5.2, life=0.58, friendly=True,
                        col=config.COL_ALLY_EVO if is_evo else (2.45, 1.85, 0.55),
                        kind="flak", pierce=1 if is_evo else 0,
                        knockback=230.0 * p.knockback_mul,
                        aoe=(48.0 * p.aoe_mul) if is_evo else 0.0,
                    ))
                if not self.attract_mode:
                    self.sound.play("shot", 0.55)

        # 12. Ricochet Chakram / Astral Chakram (Bouncing Energy Disc!)
        ch_lv = p.upgrades.get("ricochet_chakram", 0)
        if ch_lv > 0:
            self.chakram_cd -= dt
            if self.chakram_cd <= 0.0 and targets:
                is_evo = "evo_astral_chakram" in p.evolutions
                is_fus = "fusion_void_chakram" in p.evolutions
                self.chakram_cd = max(0.85, 1.95 - ch_lv * 0.18) * p.subweapon_cd_mul
                cnt = 2 if (is_evo or is_fus) else 1
                bounces = (8 if is_evo else (3 + ch_lv)) + p.extra_bounces + (4 if is_fus else 0)
                for i in range(cnt):
                    ang = p.angle + (0.22 if i == 0 else -0.22) if cnt == 2 else p.angle
                    self.bullets.append(Bullet(
                        x=p.x, y=p.y, vx=math.cos(ang) * 720.0, vy=math.sin(ang) * 720.0,
                        damage=dmg_base * (1.95 if (is_evo or is_fus) else 1.35) * p.ability_pwr,
                        radius=12.0 if is_evo else 9.5, life=3.6, friendly=True,
                        col=config.COL_ALLY_VOID if is_fus else (config.COL_ALLY_EVO if is_evo else (0.55, 2.55, 2.25)),
                        kind="chakram", bounces=bounces, crit=is_evo,
                    ))

        # 13. MYTHIC Gravity Tether / Eclipse Tether (Soul-Knight-style steady low-DPS lock-on beam!)
        self.tether_links.clear()
        gt_lv = p.upgrades.get("gravity_tether", 0)
        if gt_lv > 0 and targets:
            is_evo = "evo_void_tether" in p.evolutions
            max_tethers = 3 if is_evo else (1 + (gt_lv >= 4))
            sorted_t = sorted(targets, key=lambda h: math.hypot(h.x - p.x, h.y - p.y))
            for tgt in sorted_t[:max_tethers]:
                if math.hypot(tgt.x - p.x, tgt.y - p.y) <= (440.0 if is_evo else 340.0):
                    self.tether_links.append((p.x, p.y, tgt.x, tgt.y, is_evo))
                    tgt.slow_timer = max(tgt.slow_timer, 0.35)
                    # Modest steady Soul-Knight beam tick DPS so boss fights still require real dodging!
                    dps = dmg_base * (0.52 if is_evo else (0.18 + gt_lv * 0.05)) * min(2.2, p.ability_pwr)
                    self._damage_hostile(tgt, dps * dt, crit=False, source="lightning_aoe")
                    # Pull nearby enemies toward the tethered target
                    pull_r = (190.0 if is_evo else 135.0) * p.aoe_mul
                    for other in self.enemies:
                        if other is not tgt and other.alive:
                            ox, oy = tgt.x - other.x, tgt.y - other.y
                            od = math.hypot(ox, oy)
                            if 12.0 < od < pull_r:
                                other.x += (ox / od) * (145.0 if is_evo else 95.0) * dt
                                other.y += (oy / od) * (145.0 if is_evo else 95.0) * dt

        # 14. Orbital Strike Beacon / Solar Judgment (Delayed Orbital Laser Pillar!)
        ob_lv = p.upgrades.get("orbital_beacon", 0)
        if ob_lv > 0:
            self.orbital_cd -= dt
            if self.orbital_cd <= 0.0 and targets:
                is_evo = "evo_exterminatus" in p.evolutions
                self.orbital_cd = max(1.6, 3.6 - ob_lv * 0.35) * p.subweapon_cd_mul
                strikes = 3 if is_evo else 1
                chosen = random.sample(targets, min(strikes, len(targets)))
                for tgt in chosen:
                    self.orbital_beacons.append(OrbitalBeacon(
                        x=tgt.x, y=tgt.y,
                        radius=(125.0 if is_evo else (76.0 + ob_lv * 7.0)) * p.aoe_mul,
                        warn_timer=0.62, max_warn=0.62,
                        damage=dmg_base * (4.2 if is_evo else (2.4 + ob_lv * 0.32)) * p.ability_pwr,
                        col=config.COL_ALLY_EVO if is_evo else (0.55, 2.35, 2.75),
                    ))

        # 15. Swarm Nanites / Apex Swarm (Contagious DoT Micro-Drones!)
        sn_lv = p.upgrades.get("swarm_nanites", 0)
        if sn_lv > 0:
            self.nanite_cd -= dt
            if self.nanite_cd <= 0.0 and targets:
                is_evo = "evo_grey_goo" in p.evolutions
                self.nanite_cd = max(0.70, 1.55 - sn_lv * 0.14) * p.subweapon_cd_mul
                cnt = 4 if is_evo else (1 + sn_lv // 2)
                for _ in range(cnt):
                    tgt = random.choice(targets)
                    ang = math.atan2(tgt.y - p.y, tgt.x - p.x) + random.uniform(-0.35, 0.35)
                    self.bullets.append(Bullet(
                        x=p.x, y=p.y, vx=math.cos(ang) * 520.0, vy=math.sin(ang) * 520.0,
                        damage=dmg_base * (0.95 if is_evo else 0.65) * p.ability_pwr,
                        radius=5.5, life=2.2, friendly=True,
                        col=(0.35, 2.65, 1.45), kind="nanite", nanite_sec=4.5,
                    ))

        # --- WAVE 5: FIVE BOSS-DROP SIGNATURE MODULES ---
        # A. Helios Corona (Radiating Solar Flare Rings)
        sh_lv = p.upgrades.get("sig_helios", 0)
        if sh_lv > 0:
            self.sig_helios_cd -= dt
            if self.sig_helios_cd <= 0.0 and targets:
                self.sig_helios_cd = max(1.8, 3.2 - sh_lv * 0.4) * p.subweapon_cd_mul
                rays = 8 + sh_lv * 2
                for k in range(rays):
                    a = k * (math.tau / rays) + self.time_sec
                    self.bullets.append(Bullet(
                        x=p.x, y=p.y, vx=math.cos(a) * 520.0, vy=math.sin(a) * 520.0,
                        damage=dmg_base * (1.45 + sh_lv * 0.25) * p.ability_pwr,
                        radius=7.5, life=1.35, friendly=True, col=config.COL_ALLY_EVO,
                        kind="flame", pierce=2, burn_sec=3.0,
                    ))

        # B. Leviathan Prism (Boomerang Frost Starburst)
        sl_lv = p.upgrades.get("sig_leviathan", 0)
        if sl_lv > 0:
            self.sig_leviathan_cd -= dt
            if self.sig_leviathan_cd <= 0.0 and targets:
                self.sig_leviathan_cd = max(2.0, 3.4 - sl_lv * 0.4) * p.subweapon_cd_mul
                cnt = 6 + sl_lv * 2
                for k in range(cnt):
                    a = k * (math.tau / cnt) + self.time_sec * 0.7
                    self.bullets.append(Bullet(
                        x=p.x, y=p.y, vx=math.cos(a) * 540.0, vy=math.sin(a) * 540.0,
                        damage=dmg_base * (1.35 + sl_lv * 0.25) * p.ability_pwr,
                        radius=7.0, life=1.8, max_life=1.8, friendly=True, col=config.COL_ALLY_CRYO,
                        kind="cryo", pierce=4, boomerang=True, slow_sec=2.6,
                    ))

        # C. Kronos Clockwork (Twin Sweeping Golden Time-Shear Lasers!)
        sk_lv = p.upgrades.get("sig_kronos", 0)
        if sk_lv > 0:
            if self.kronos_sweep_timer > 0.0:
                self.kronos_sweep_timer = max(0.0, self.kronos_sweep_timer - dt)
                self.kronos_sweep_angle += dt * (2.6 + sk_lv * 0.45)
                for side in (0.0, math.pi):
                    a = self.kronos_sweep_angle + side
                    ex, ey = p.x + math.cos(a) * 420.0, p.y + math.sin(a) * 420.0
                    for h in targets:
                        if _point_seg_dist(h.x, h.y, p.x, p.y, ex, ey) < h.radius + 12.0:
                            h.slow_timer = max(h.slow_timer, 0.5)
                            self._damage_hostile(h, dmg_base * (2.4 + sk_lv * 0.5) * dt * p.ability_pwr, crit=False, source="pierce")
            else:
                self.sig_kronos_cd -= dt
                if self.sig_kronos_cd <= 0.0 and targets:
                    self.sig_kronos_cd = max(2.4, 4.2 - sk_lv * 0.5) * p.subweapon_cd_mul
                    self.kronos_sweep_timer = 1.65 + sk_lv * 0.25
                    self.kronos_sweep_angle = p.angle

        # D. Seraphim Lances (Converging Astral Spear Volley!)
        ss_lv = p.upgrades.get("sig_seraph", 0)
        if ss_lv > 0:
            self.sig_seraph_cd -= dt
            if self.sig_seraph_cd <= 0.0 and targets:
                self.sig_seraph_cd = max(1.6, 3.0 - ss_lv * 0.4) * p.subweapon_cd_mul
                tgt = max(targets, key=lambda h: h.max_hp)
                base_a = math.atan2(tgt.y - p.y, tgt.x - p.x)
                cnt = 3 + ss_lv
                for k in range(cnt):
                    a = base_a + (k - (cnt - 1) * 0.5) * 0.14
                    self.bullets.append(Bullet(
                        x=p.x, y=p.y, vx=math.cos(a) * 1250.0, vy=math.sin(a) * 1250.0,
                        damage=dmg_base * (1.85 + ss_lv * 0.35) * p.ability_pwr,
                        radius=7.5, life=1.1, friendly=True, col=(1.95, 0.85, 2.85),
                        kind="rail", pierce=8, crit=True,
                    ))

        # E. Archivist Protocol (Auto-Singularity + Void Star Barrage!)
        sa_lv = p.upgrades.get("sig_archivist", 0)
        if sa_lv > 0:
            self.sig_archivist_cd -= dt
            if self.sig_archivist_cd <= 0.0 and targets:
                self.sig_archivist_cd = max(2.8, 4.8 - sa_lv * 0.6) * p.subweapon_cd_mul
                tgt = random.choice(targets)
                self.singularities.append(Singularity(
                    tgt.x, tgt.y, (135.0 + sa_lv * 22.0) * p.aoe_mul, 2.4,
                    dmg_base * (1.4 + sa_lv * 0.4) * p.ability_pwr, True,
                ))
                for k in range(6):
                    a = k * (math.tau / 6) + self.time_sec
                    self.bullets.append(Bullet(
                        x=tgt.x, y=tgt.y, vx=math.cos(a) * 480.0, vy=math.sin(a) * 480.0,
                        damage=dmg_base * 1.25 * p.ability_pwr, radius=6.5, life=1.1,
                        friendly=True, col=config.COL_ALLY_VOID, kind="bolt", pierce=2,
                    ))

    def _update_status_and_beacons(self, dt: float) -> None:
        """Tick elemental DoTs (Burn, Swarm Nanites, Armor Shred) & Orbital Strike Beacons."""
        p = self.player
        for h in self._all_hostiles():
            if not h.alive:
                continue
            if h.shred_timer > 0.0:
                h.shred_timer = max(0.0, h.shred_timer - dt)
            if h.burn_timer > 0.0:
                h.burn_timer = max(0.0, h.burn_timer - dt)
                self._damage_hostile(h, h.burn_dps * p.dot_mul * dt, crit=False, source="lightning_aoe", show_num=False)
                if random.random() < 0.16:
                    self.r.particles.spawn(h.x + random.uniform(-10, 10), h.y + random.uniform(-10, 10),
                                           random.uniform(-25, 25), random.uniform(30, 80), 4.5, 1.0, (2.65, 1.25, 0.22), 0.28, shape=3.0)
            if h.nanite_timer > 0.0 and h.alive:
                h.nanite_timer = max(0.0, h.nanite_timer - dt)
                self._damage_hostile(h, h.nanite_dps * p.dot_mul * dt, crit=False, source="lightning_aoe", show_num=False)
                if random.random() < 0.18:
                    self.r.particles.spawn(h.x + random.uniform(-12, 12), h.y + random.uniform(-12, 12),
                                           random.uniform(-45, 45), random.uniform(-45, 45), 3.8, 1.0, (0.35, 2.65, 1.45), 0.26, shape=3.0)

        for ob in self.orbital_beacons:
            if not ob.alive:
                continue
            if not ob.fired:
                ob.warn_timer -= dt
                if ob.warn_timer <= 0.0:
                    ob.fired = True
                    ob.active_timer = 0.42
                    self.cam.add_shake(7.5)
                    self.cam.add_shockwave(ob.x, ob.y, 0.045, 1.55)
                    self.r.particles.burst(ob.x, ob.y, ob.col, count=30, speed_min=90, speed_max=340, size=11.0, life=0.46, shape=3.0, ring=True)
                    if not self.attract_mode:
                        self.sound.play("laser_fire", 0.72)
                    for h in self._all_hostiles():
                        if math.hypot(h.x - ob.x, h.y - ob.y) <= ob.radius + h.radius:
                            self._damage_hostile(h, ob.damage, crit=True, source="lightning_aoe")
            else:
                ob.active_timer -= dt
                if ob.active_timer <= 0.0:
                    ob.alive = False
        self.orbital_beacons = [ob for ob in self.orbital_beacons if ob.alive]

    # -----------------------------------------------------------------------
    # ENEMIES
    # -----------------------------------------------------------------------
    def _update_enemies(self, dt: float) -> None:
        """Tactical Squad AI: Zero-clumping Boids separation, encirclement flank slots,
        velocity-intercept cutoffs, vanguard body-blocking, bullet-dodge reflexes,
        blind-spot teleports, hazard mines, artillery, and medic healing beams."""
        p = self.player
        frozen = self.freeze_timer > 0.0
        alive_enemies = [e for e in self.enemies if e.alive]
        n_alive = max(1, len(alive_enemies))
        friendly_bullets = [b for b in self.bullets if b.friendly and b.alive]
        ranged_allies = [o for o in alive_enemies if o.kind in ("sniper", "artillery", "carrier", "aegis_medic", "shooter")]

        for idx, e in enumerate(alive_enemies):
            e.hit_flash = max(0.0, e.hit_flash - dt)
            e.blink_cd = max(0.0, e.blink_cd - dt)
            e.dodge_cd = max(0.0, e.dodge_cd - dt)
            e.slow_timer = max(0.0, e.slow_timer - dt)
            e.heal_target_pos = None
            if frozen:
                continue

            dx, dy = p.x - e.x, p.y - e.y
            dist = math.hypot(dx, dy) or 1.0
            nx, ny = dx / dist, dy / dist
            e.angle = math.atan2(dy, dx)

            # Predictive intercept angle (leads moving players so kiting in circles fails!)
            lead_t = min(0.55, dist / 460.0)
            pred_x = p.x + p.vx * lead_t
            pred_y = p.y + p.vy * lead_t
            pred_ang = math.atan2(pred_y - e.y, pred_x - e.x)

            slow_mul = 0.52 if e.slow_timer > 0.0 else 1.0
            spd = e.speed * slow_mul * (1.28 if (e.mutation == "snare" and dist > 260.0) else 1.0)

            # 1. ROLE-SPECIFIC TACTICAL POSITIONING (replaces dumb straight-line clumping!)
            slot_ang = (idx / n_alive) * math.tau + self.time_sec * 0.35 * e.flank_sign
            des_vx, des_vy = 0.0, 0.0

            if e.kind in ("shooter", "sniper", "artillery", "sentinel"):
                pref_r = 410.0 if e.kind in ("sniper", "artillery") else 300.0
                # Spread along distinct angular quadrants around player so ranged units form crossfire!
                tx = p.x + math.cos(slot_ang) * pref_r
                ty = p.y + math.sin(slot_ang) * pref_r
                tdx, tdy = tx - e.x, ty - e.y
                td = math.hypot(tdx, tdy) or 1.0
                if dist < pref_r * 0.58:
                    # Actively kite away if player rushes them!
                    des_vx = (-nx * 0.85 - ny * 0.50 * e.flank_sign) * spd * 1.15
                    des_vy = (-ny * 0.85 + nx * 0.50 * e.flank_sign) * spd * 1.15
                else:
                    des_vx = (tdx / td) * spd
                    des_vy = (tdy / td) * spd

            elif e.kind == "carrier":
                # Backline summoner: stays far away in safe corner
                tx = p.x + math.cos(slot_ang) * 460.0
                ty = p.y + math.sin(slot_ang) * 460.0
                tdx, tdy = tx - e.x, ty - e.y
                td = math.hypot(tdx, tdy) or 1.0
                if dist < 290.0:
                    des_vx, des_vy = -nx * spd * 1.1, -ny * spd * 1.1
                else:
                    des_vx, des_vy = (tdx / td) * spd, (tdy / td) * spd

            elif e.kind == "bulwark":
                # Vanguard Shield Wall: actively body-blocks between player & fragile ranged allies!
                if ranged_allies:
                    ally = min(ranged_allies, key=lambda o: math.hypot(o.x - e.x, o.y - e.y))
                    bx = ally.x + (p.x - ally.x) * 0.38
                    by = ally.y + (p.y - ally.y) * 0.38
                    bdx, bdy = bx - e.x, by - e.y
                    bd = math.hypot(bdx, bdy) or 1.0
                    des_vx, des_vy = (bdx / bd) * spd * 1.12, (bdy / bd) * spd * 1.12
                else:
                    des_vx, des_vy = nx * spd, ny * spd

            elif e.kind == "aegis_medic":
                # Support Medic: stays behind the most injured squadmate & heals them!
                injured = [o for o in alive_enemies if o is not e and o.hp < o.max_hp * 0.96]
                if injured:
                    ally = min(injured, key=lambda o: o.hp / max(1.0, o.max_hp))
                    # Hide on opposite side of ally from player
                    adx, ady = ally.x - p.x, ally.y - p.y
                    ad = math.hypot(adx, ady) or 1.0
                    tx = ally.x + (adx / ad) * 95.0
                    ty = ally.y + (ady / ad) * 95.0
                    tdx, tdy = tx - e.x, ty - e.y
                    td = math.hypot(tdx, tdy) or 1.0
                    des_vx, des_vy = (tdx / td) * spd, (tdy / td) * spd
                    if math.hypot(ally.x - e.x, ally.y - e.y) < 280.0:
                        ally.hp = min(ally.max_hp, ally.hp + ally.max_hp * 0.14 * dt)
                        e.heal_target_pos = (ally.x, ally.y)
                else:
                    des_vx = (-ny * e.flank_sign * 0.8 + (-nx if dist < 280 else nx * 0.4)) * spd
                    des_vy = (nx * e.flank_sign * 0.8 + (-ny if dist < 280 else ny * 0.4)) * spd

            elif e.kind == "mine_layer":
                # Zone Controller: cuts across the player's escape path ahead of them
                tx = p.x + p.vx * 0.75 + math.cos(slot_ang) * 190.0
                ty = p.y + p.vy * 0.75 + math.sin(slot_ang) * 190.0
                tdx, tdy = tx - e.x, ty - e.y
                td = math.hypot(tdx, tdy) or 1.0
                des_vx, des_vy = (tdx / td) * spd, (tdy / td) * spd

            elif e.kind == "phantom_blink":
                # Assassin: orbits fast and teleports to player's blind spot (behind player aim!)
                des_vx = (nx * 0.35 - ny * 0.92 * e.flank_sign) * spd
                des_vy = (ny * 0.35 + nx * 0.92 * e.flank_sign) * spd
                if e.blink_cd <= 0.0 and dist < 560.0:
                    e.blink_cd = 4.2
                    blind_ang = p.angle + math.pi + random.uniform(-0.45, 0.45)
                    nx_pos = p.x + math.cos(blind_ang) * 195.0
                    ny_pos = p.y + math.sin(blind_ang) * 195.0
                    if not self.is_open_boss_arena:
                        nx_pos = max(-config.ARENA_HALF_W + 40, min(config.ARENA_HALF_W - 40, nx_pos))
                        ny_pos = max(-config.ARENA_HALF_H + 40, min(config.ARENA_HALF_H - 40, ny_pos))
                    ox, oy = e.x, e.y
                    self.r.particles.burst(ox, oy, config.COL_ENEMY_PRISM, count=18, speed_min=70, speed_max=230, size=8.0, life=0.38, shape=3.0, ring=True)
                    e.x, e.y = nx_pos, ny_pos
                    self.lightning_arcs.append((ox, oy, e.x, e.y, 0.28))
                    self.r.particles.burst(e.x, e.y, config.COL_ENEMY_PRISM, count=24, speed_min=70, speed_max=280, size=9.0, life=0.40, shape=3.0, ring=True)
                    # Immediate 3-shot ambush burst from blind spot!
                    ang_amb = math.atan2(p.y - e.y, p.x - e.x)
                    for off in (-0.18, 0.0, 0.18):
                        a = ang_amb + off
                        self.bullets.append(Bullet(e.x, e.y, math.cos(a) * 340.0, math.sin(a) * 340.0, 16.0, 7.0, 2.8, False, config.COL_ENEMY_PRISM, "enemy_dart"))

            elif e.kind == "orbit":
                des_vx = (nx * 0.40 - ny * 0.92 * e.flank_sign) * spd
                des_vy = (ny * 0.40 + nx * 0.92 * e.flank_sign) * spd

            elif e.kind == "charger":
                e.ai_timer += dt
                if e.ai_timer > 1.9:
                    # Intercept charge toward predicted player position!
                    cx_dir, cy_dir = math.cos(pred_ang), math.sin(pred_ang)
                    des_vx, des_vy = cx_dir * spd * 2.65, cy_dir * spd * 2.65
                    if e.ai_timer > 2.65:
                        e.ai_timer = 0.0
                else:
                    # Flank-circle while winding up charge
                    des_vx = (nx * 0.45 - ny * 0.85 * e.flank_sign) * spd * 0.85
                    des_vy = (ny * 0.45 + nx * 0.85 * e.flank_sign) * spd * 0.85
            else:
                # Melee flankers (chaser, splitter, siphon): pincer-encircle using flank slots + velocity cutoff!
                flank_r = 165.0 if dist > 220.0 else 0.0
                tx = pred_x + math.cos(slot_ang) * flank_r
                ty = pred_y + math.sin(slot_ang) * flank_r
                tdx, tdy = tx - e.x, ty - e.y
                td = math.hypot(tdx, tdy) or 1.0
                des_vx, des_vy = (tdx / td) * spd, (tdy / td) * spd

            # 2. STRONG BOIDS SEPARATION (prevents clumping / 'nagkukumpulan'!)
            sep_x, sep_y = 0.0, 0.0
            for o in alive_enemies:
                if o is e:
                    continue
                odx, ody = e.x - o.x, e.y - o.y
                od = math.hypot(odx, ody)
                min_sep = (e.radius + o.radius) * 3.4
                if 0.001 < od < min_sep:
                    push = ((min_sep - od) / min_sep) ** 1.4
                    sep_x += (odx / od) * push * 340.0
                    sep_y += (ody / od) * push * 340.0
                elif od <= 0.001:
                    ang_r = random.uniform(0.0, math.tau)
                    sep_x += math.cos(ang_r) * 260.0
                    sep_y += math.sin(ang_r) * 260.0

            # 3. BULLET-DODGE REFLEX (elite enemies sidestep incoming player shots!)
            if e.kind in ("sniper", "sentinel", "phantom_blink") and e.dodge_cd <= 0.0:
                for b in friendly_bullets:
                    bdx, bdy = e.x - b.x, e.y - b.y
                    bd = math.hypot(bdx, bdy)
                    if 25.0 < bd < 170.0:
                        bspd = math.hypot(b.vx, b.vy) or 1.0
                        dot = (bdx * b.vx + bdy * b.vy) / (bd * bspd)
                        if dot > 0.90:
                            # Sidestep perpendicular to bullet velocity
                            side = 1.0 if (bdx * b.vy - bdy * b.vx) >= 0.0 else -1.0
                            e.vx += (-b.vy / bspd) * side * 320.0
                            e.vy += (b.vx / bspd) * side * 320.0
                            e.dodge_cd = 1.65
                            break

            # Smooth steering blend
            steer = min(1.0, 7.5 * dt)
            e.vx += (des_vx + sep_x - e.vx) * steer
            e.vy += (des_vy + sep_y - e.vy) * steer
            cur_spd = math.hypot(e.vx, e.vy)
            max_spd = spd * (2.75 if (e.kind == "charger" and e.ai_timer > 1.9) else 1.55)
            if cur_spd > max_spd and cur_spd > 1.0:
                e.vx = e.vx / cur_spd * max_spd
                e.vy = e.vy / cur_spd * max_spd

            if self.is_open_boss_arena:
                e.x += e.vx * dt
                e.y += e.vy * dt
            else:
                e.x = max(-config.ARENA_HALF_W + e.radius + 14, min(config.ARENA_HALF_W - e.radius - 14, e.x + e.vx * dt))
                e.y = max(-config.ARENA_HALF_H + e.radius + 14, min(config.ARENA_HALF_H - e.radius - 14, e.y + e.vy * dt))

            # 4. ATTACK PATTERNS (with predictive aim & new strategic abilities!)
            if e.kind in ("shooter", "sniper", "orbit", "siphon", "sentinel", "carrier", "artillery", "mine_layer"):
                e.fire_cd -= dt * slow_mul
                if e.fire_cd <= 0.0:
                    if e.kind == "carrier" and len(self.enemies) < 16:
                        e.fire_cd = 4.0
                        self._spawn_enemy("chaser", edge_spawn=False)
                        self.enemies[-1].x = e.x + random.uniform(-35, 35)
                        self.enemies[-1].y = e.y + random.uniform(-35, 35)
                    elif e.kind == "sniper":
                        e.fire_cd = 2.05
                        for off in (-0.06, 0.06):
                            a = pred_ang + off
                            self.bullets.append(Bullet(
                                e.x, e.y, math.cos(a) * 560.0, math.sin(a) * 560.0, 18.0, 6.5, 2.8, False, config.COL_ENEMY_BULLET, "enemy_dart"
                            ))
                    elif e.kind == "artillery":
                        e.fire_cd = 2.6
                        self.r.particles.burst(e.x + math.cos(pred_ang) * 18.0, e.y + math.sin(pred_ang) * 18.0, config.COL_ENEMY_SOLAR, count=12, speed_min=60, speed_max=210, size=7.0, life=0.28, shape=3.0)
                        self.bullets.append(Bullet(
                            e.x, e.y, math.cos(pred_ang) * 285.0, math.sin(pred_ang) * 285.0,
                            18.0, 10.5, 3.0, False, config.COL_ENEMY_SOLAR, "enemy_gigablast", split_timer=1.15
                        ))
                    elif e.kind == "mine_layer":
                        e.fire_cd = 2.8
                        self.r.particles.burst(e.x, e.y, (2.55, 0.42, 0.88), count=10, speed_min=45, speed_max=140, size=6.0, life=0.30, shape=3.0, ring=True)
                        self.bullets.append(Bullet(
                            e.x, e.y, (p.vx * 0.12), (p.vy * 0.12),
                            18.0, 11.0, 5.2, False, config.COL_ENEMY_SOLAR, "enemy_mine", split_timer=4.8
                        ))
                    elif e.kind == "sentinel":
                        e.fire_cd = 1.85
                        for off in (-0.34, -0.17, 0.0, 0.17, 0.34):
                            a = pred_ang + off
                            self.bullets.append(Bullet(
                                e.x, e.y, math.cos(a) * 355.0, math.sin(a) * 355.0, 16.0, 7.5, 3.2, False, config.COL_ENEMY_ORB, "enemy_orb"
                            ))
                    elif e.kind == "orbit":
                        e.fire_cd = 1.75
                        for i in range(4):
                            a = e.angle + i * (math.tau / 4)
                            self.bullets.append(Bullet(
                                e.x, e.y, math.cos(a) * 290.0, math.sin(a) * 290.0, 15.0, 7.2, 3.2, False, config.COL_ENEMY_BULLET, "enemy_star"
                            ))
                    else:
                        e.fire_cd = 1.80
                        for off in (-0.16, 0.0, 0.16):
                            a = pred_ang + off
                            self.bullets.append(Bullet(
                                e.x, e.y, math.cos(a) * 335.0, math.sin(a) * 335.0, 15.0, 7.0, 3.2, False, config.COL_ENEMY_BULLET, "enemy_dart"
                            ))

            if math.hypot(e.x - p.x, e.y - p.y) < e.radius + p.radius - 2.0:
                self._damage_player(18.0)

        # 5. HARD ANTI-OVERLAP PASS (guarantees enemies NEVER stack on the same pixel!)
        for i in range(len(alive_enemies)):
            a = alive_enemies[i]
            for j in range(i + 1, len(alive_enemies)):
                b = alive_enemies[j]
                dx, dy = b.x - a.x, b.y - a.y
                d = math.hypot(dx, dy)
                min_d = a.radius + b.radius + 14.0
                if 0.001 < d < min_d:
                    ov = (min_d - d) * 0.5
                    ux, uy = dx / d, dy / d
                    a.x -= ux * ov
                    a.y -= uy * ov
                    b.x += ux * ov
                    b.y += uy * ov

        self.enemies = [e for e in self.enemies if e.alive]

    # -----------------------------------------------------------------------
    # GRAND OPEN-SPACE TERRARIA BULLET-HELL BOSS AI + PHASE TRANSITIONS
    # -----------------------------------------------------------------------
    def _update_boss(self, dt: float) -> None:
        bosses = self._all_bosses()
        if not bosses:
            return
        for idx, b in enumerate(bosses):
            self._update_single_boss(b, dt, idx, len(bosses))

    def _update_single_boss(self, b: Boss, dt: float, boss_idx: int = 0, total_bosses: int = 1) -> None:
        b.hit_flash = max(0.0, b.hit_flash - dt)
        b.invuln_timer = max(0.0, b.invuln_timer - dt)

        # Fade boss dash afterimages
        b.afterimages = [(ax, ay, aa, al - dt) for (ax, ay, aa, al) in b.afterimages if al - dt > 0.0]

        if self.freeze_timer > 0.0:
            return

        p = self.player
        b.angle = math.atan2(p.y - b.y, p.x - b.x)

        # Single-bar mini-bosses enrage at 50%; Final Bosses use full 3-Bar Refill Cutscenes in _damage_hostile!
        hp_frac = b.hp / max(1.0, b.max_hp)
        target_phase = (2 if (b.phase_bars_left == 0 and self.is_miniboss and hp_frac <= 0.50) else b.phase)
        if target_phase > b.phase:
            b.phase = target_phase
            b.phase_trans_timer = 1.65
            b.invuln_timer = 1.75
            b.sun_dance_timer = 0.0
            b.sun_dance_warn = 0.0
            b.dash_timer = 0.0
            b.dash_warn_timer = 0.0
            b.bullet_hell_timer = 0.0
            b.sub_burst_left = 0
            b.pattern_idx = 0  # Reset to start of phase choreography so players learn cleanly!
            b.attack_cd = 0.9
            b.current_move = ""
            for bl in self.bullets:
                if not bl.friendly:
                    bl.alive = False
            self.lances.clear()
            self.cam.add_shake(16.0)
            self.cam.add_shockwave(b.x, b.y, 0.095, 2.2)
            self.r.particles.burst(b.x, b.y, config.COL_ENEMY_PRISM if b.phase == 2 else config.COL_ENEMY_SOLAR, count=64, speed_min=110, speed_max=520, size=14.0, life=0.85, shape=3.0, ring=True)
            self.sound.play("boss_phase", 1.0)
            title = "PHASE II — PRISMATIC OVERDRIVE" if b.phase == 2 else "PHASE III — APOCALYPSE BULLET HELL"
            self._show_banner(title, config.UI_VIOLET if b.phase == 2 else config.UI_CRIMSON, 2.6)
            return

        # Phase Transition Animation (boss charges up with converging energy rings!)
        if b.phase_trans_timer > 0.0:
            b.phase_trans_timer -= dt
            if random.random() < 0.65:
                ang = random.uniform(0, math.tau)
                self.r.particles.spawn(
                    b.x + math.cos(ang) * 180.0, b.y + math.sin(ang) * 180.0,
                    -math.cos(ang) * 260.0, -math.sin(ang) * 260.0,
                    8.0, 2.5, config.COL_ENEMY_SOLAR, 0.38, shape=3.0, drag=1.2,
                )
            return

        # Active Pattern 1: SUN DANCE / CLOCKWORK HANDS (Readable Rotating Laser Rays!)
        if b.sun_dance_warn > 0.0:
            b.sun_dance_warn -= dt
            if b.sun_dance_warn <= 0.0:
                b.sun_dance_timer = 2.8 + b.phase * 0.35
                self.sound.play("laser_fire", 0.95)
                self.cam.add_shake(8.0)
        elif b.sun_dance_timer > 0.0:
            b.sun_dance_timer -= dt
            rot_spd = (0.42 + b.phase * 0.10) * b.sun_dance_dir
            b.sun_dance_angle += rot_spd * dt
            for k in range(b.sun_dance_rays):
                a = b.sun_dance_angle + k * (math.tau / b.sun_dance_rays)
                ex = b.x + math.cos(a) * 1250.0
                ey = b.y + math.sin(a) * 1250.0
                if _point_seg_dist(p.x, p.y, b.x, b.y, ex, ey) < p.radius + 10.0:
                    self._damage_player(22.0)

        # Active Pattern 2: TELEGRAPHED SIGNATURE DASH (+ Optional Endpoint Star Nova!)
        if b.dash_warn_timer > 0.0:
            b.dash_warn_timer -= dt
            if b.dash_warn_timer <= 0.0:
                ang = math.atan2(p.y - b.y, p.x - b.x)
                spd = 880.0 + b.phase * 110.0
                b.dash_vx = math.cos(ang) * spd
                b.dash_vy = math.sin(ang) * spd
                b.dash_timer = 0.56
                self.sound.play("dash", 0.95)
        elif b.dash_timer > 0.0:
            b.dash_timer -= dt
            b.afterimages.append((b.x, b.y, b.angle, 0.35))
            b.x += b.dash_vx * dt
            b.y += b.dash_vy * dt
            if random.random() < 0.35:
                self.bullets.append(Bullet(
                    b.x, b.y, -b.dash_vy * 0.12, b.dash_vx * 0.12, 16.0, 7.5, 3.0, False, config.COL_ENEMY_PRISM, "enemy_star"
                ))
            if b.dash_timer <= 0.0 and b.dash_end_nova:
                b.dash_end_nova = False
                cnt = 10 + b.phase * 2
                for i in range(cnt):
                    a = i * (math.tau / cnt)
                    self.bullets.append(Bullet(
                        b.x, b.y, math.cos(a) * 265.0, math.sin(a) * 265.0,
                        17.0, 8.0, 3.8, False, config.COL_ENEMY_PRISM, "enemy_star",
                        boomerang=(b.boss_id == "boss_archivist"), max_life=3.8,
                    ))
                self.sound.play("nova", 0.7)
        else:
            # Deliberate Open-Space Orbit around Player (spreads cleanly when multiple bosses are active!)
            orbit_r = (360.0 if b.sun_dance_timer <= 0.0 else 280.0) + (boss_idx * 45.0)
            ang_off = boss_idx * (math.tau / max(1, total_bosses))
            orbit_a = self.time_sec * (0.55 + b.phase * 0.12) * (1.0 if boss_idx % 2 == 0 else -0.88) + ang_off
            tx = p.x + math.cos(orbit_a) * orbit_r
            ty = p.y + math.sin(orbit_a) * (orbit_r * 0.82)
            follow_rate = 1.45 + b.phase * 0.25
            b.x += (tx - b.x) * min(1.0, dt * follow_rate)
            b.y += (ty - b.y) * min(1.0, dt * follow_rate)

        # Active Pattern 3: DETERMINISTIC BULLET-HELL CURTAIN (Clean alternating safe corridors!)
        if b.bullet_hell_timer > 0.0:
            b.bullet_hell_timer -= dt
            b.bullet_hell_tick -= dt
            if b.bullet_hell_tick <= 0.0:
                b.bullet_hell_tick = max(0.55, 0.82 - b.phase * 0.10)
                horiz = (b.bullet_hell_step % 2 == 0)
                # Deterministic shifting safe corridor (players can read & step cleanly!)
                gap_idx = 3 + ((b.bullet_hell_step * 2) % 3)
                b.bullet_hell_step += 1
                for i in range(9):
                    if i in (gap_idx, gap_idx + 1):
                        continue
                    off = (i - 4) * 112.0
                    if horiz:
                        sx, sy = p.x - 680.0, p.y + off
                        self.bullets.append(Bullet(sx, sy, 310.0 + b.phase * 35.0, 0.0, 17.0, 8.2, 4.4, False, config.COL_ENEMY_ORB, "enemy_orb"))
                    else:
                        sx, sy = p.x + off, p.y + 540.0
                        self.bullets.append(Bullet(sx, sy, 0.0, -(300.0 + b.phase * 35.0), 17.0, 8.2, 4.4, False, config.COL_ENEMY_BULLET, "enemy_dart"))

        # Active Pattern 4: RHYTHMIC SUB-BURSTS (Alternating Solar Rings / Kronos Pendulum / Seraph Wing Fan)
        if b.sub_burst_left > 0:
            b.sub_burst_timer -= dt
            if b.sub_burst_timer <= 0.0:
                step_i = b.sub_burst_left
                b.sub_burst_left -= 1
                if b.sub_burst_kind == "solar_rings":
                    cnt = 12 + b.phase * 2
                    half_step = (math.pi / cnt) if (step_i % 2 == 1) else 0.0
                    for i in range(cnt):
                        a = b.angle + half_step + i * (math.tau / cnt)
                        self.bullets.append(Bullet(b.x, b.y, math.cos(a) * 265.0, math.sin(a) * 265.0, 17.0, 8.2, 4.0, False, config.COL_ENEMY_SOLAR, "enemy_orb"))
                    self.sound.play("nova", 0.55)
                    b.sub_burst_timer = 0.62
                elif b.sub_burst_kind == "pendulum":
                    sweep = (-0.42 if step_i % 2 == 1 else 0.42)
                    cnt = 5 + b.phase
                    for i in range(cnt):
                        a = b.angle + sweep + (i - (cnt - 1) * 0.5) * 0.22
                        self.bullets.append(Bullet(b.x, b.y, math.cos(a) * 310.0, math.sin(a) * 310.0, 17.0, 8.0, 3.6, False, config.COL_ENEMY_SOLAR, "enemy_orb"))
                    self.sound.play("enemy_shot", 0.65)
                    b.sub_burst_timer = 0.58
                elif b.sub_burst_kind == "wing_fan":
                    # Symmetrical twin feather-arcs from Seraph's left & right wings
                    for side in (-1.0, 1.0):
                        wx = b.x + math.cos(b.angle + math.pi * 0.5 * side) * 62.0
                        wy = b.y + math.sin(b.angle + math.pi * 0.5 * side) * 62.0
                        base_a = math.atan2(p.y - wy, p.x - wx)
                        for k in range(3 + b.phase):
                            a = base_a + side * (0.14 + k * 0.14)
                            self.bullets.append(Bullet(wx, wy, math.cos(a) * 315.0, math.sin(a) * 315.0, 16.0, 7.2, 3.6, False, config.COL_ENEMY_PRISM, "enemy_dart"))
                    self.sound.play("enemy_shot", 0.65)
                    b.sub_burst_timer = 0.65

        # WAIT FOR PREVIOUS MOVE TO FINISH COMPLETELY BEFORE STARTING NEXT MOVE (Learnable Rhythm!)
        busy = (
            b.sun_dance_timer > 0.0
            or b.sun_dance_warn > 0.0
            or b.dash_timer > 0.0
            or b.dash_warn_timer > 0.0
            or b.bullet_hell_timer > 0.0
            or b.sub_burst_left > 0
            or len(self.lances) > 0
        )
        if not busy:
            b.attack_cd -= dt
            if b.attack_cd <= 0.0:
                self._execute_boss_choreography(b, p)

        if math.hypot(b.x - p.x, b.y - p.y) < b.radius + p.radius:
            self._damage_player(26.0)

    def _execute_boss_choreography(self, b: Boss, p: Player) -> None:
        """Each of the 5 Grand Bosses executes its own fixed, learnable signature rotation!"""
        rec = max(1.25, 2.05 - (b.phase - 1) * 0.35)  # Readable recovery window between attacks!
        bid = b.boss_id

        if bid == "boss_helios":
            # HELIOS SENTINEL: 1. Solar Flare Rings -> 2. Sun Dance -> 3. Coronal Dash -> 4. Solar Cross Lances
            step = b.pattern_idx % 4
            b.pattern_idx += 1
            if step == 0:
                b.current_move = "SOLAR FLARE RINGS"
                b.sub_burst_kind = "solar_rings"
                b.sub_burst_left = 2 if b.phase == 1 else 3
                b.sub_burst_timer = 0.05
                b.attack_cd = rec
            elif step == 1:
                b.current_move = "SUN DANCE"
                b.sun_dance_rays = 6 if b.phase == 1 else (8 if b.phase == 2 else 10)
                b.sun_dance_angle = b.angle + 0.35
                b.sun_dance_dir = 1.0 if b.phase != 3 else -1.0
                b.sun_dance_warn = 1.05
                self.sound.play("laser_charge", 0.90)
                b.attack_cd = rec + 0.25
            elif step == 2:
                b.current_move = "CORONAL DASH"
                b.dash_warn_timer = 0.85
                b.dash_end_nova = False
                self.sound.play("laser_charge", 0.70)
                b.attack_cd = rec + 0.20
            else:
                b.current_move = "SOLAR CROSS LANCES"
                # Crisp + (Phase 1) or + and X (Phase 2-3) centered on player with clear diagonal safe wedges
                angles = [0.0, math.pi * 0.5] if b.phase == 1 else [0.0, math.pi * 0.5, math.pi * 0.25, math.pi * 0.75]
                for ang in angles:
                    self.lances.append(TelegraphLance(
                        x0=p.x - math.cos(ang) * 760.0, y0=p.y - math.sin(ang) * 760.0,
                        dx=math.cos(ang), dy=math.sin(ang), length=1520.0,
                        warn_timer=0.95, max_warn=0.95, damage=22.0, col=config.COL_ENEMY_SOLAR,
                    ))
                self.sound.play("laser_charge", 0.80)
                b.attack_cd = rec

        elif bid == "boss_leviathan":
            # CRYO LEVIATHAN: 1. Glacial Walls -> 2. Everlasting Prisms -> 3. Frostbitten Homing -> 4. Shatter Lance Cage
            step = b.pattern_idx % 4
            b.pattern_idx += 1
            if step == 0:
                b.current_move = "GLACIAL WALLS"
                b.bullet_hell_timer = 2.4 + b.phase * 0.5
                b.bullet_hell_tick = 0.15
                b.bullet_hell_step = 0
                b.attack_cd = rec
            elif step == 1:
                b.current_move = "EVERLASTING PRISMS"
                cnt = 10 + b.phase * 3
                for i in range(cnt):
                    a = b.angle + i * (math.tau / cnt)
                    self.bullets.append(Bullet(
                        b.x, b.y, math.cos(a) * 295.0, math.sin(a) * 295.0,
                        17.0, 8.2, 4.4, False, config.COL_ENEMY_PRISM, "enemy_star",
                        boomerang=True, max_life=4.4,
                    ))
                self.sound.play("nova", 0.65)
                b.attack_cd = rec + 0.3
            elif step == 2:
                b.current_move = "FROSTBITTEN HOMING"
                cnt = 4 + b.phase * 2
                for i in range(cnt):
                    a = b.angle + (i - (cnt - 1) * 0.5) * 0.38
                    self.bullets.append(Bullet(
                        b.x, b.y, math.cos(a) * 245.0, math.sin(a) * 245.0,
                        16.0, 7.6, 3.6, False, config.COL_ENEMY_PRISM, "enemy_prism",
                        homing_player=1.45 + b.phase * 0.25,
                    ))
                self.sound.play("missile", 0.70)
                b.attack_cd = rec
            else:
                b.current_move = "SHATTER LANCE CAGE"
                # Hexagonal cage framing player at 195px radius with clear corner escape lanes!
                sides = 4 if b.phase == 1 else 6
                for k in range(sides):
                    na = k * (math.tau / sides)
                    tang = na + math.pi * 0.5
                    cx = p.x + math.cos(na) * 195.0
                    cy = p.y + math.sin(na) * 195.0
                    self.lances.append(TelegraphLance(
                        x0=cx - math.cos(tang) * 760.0, y0=cy - math.sin(tang) * 760.0,
                        dx=math.cos(tang), dy=math.sin(tang), length=1520.0,
                        warn_timer=1.0, max_warn=1.0, damage=22.0, col=config.COL_ENEMY_PRISM,
                    ))
                self.sound.play("laser_charge", 0.85)
                b.attack_cd = rec + 0.2

        elif bid == "boss_kronos":
            # KRONOS TITAN: 1. Clockwork Hands -> 2. Pendulum Volley -> 3. Chrono Bombs -> 4. Time-Shear Lance Grid
            step = b.pattern_idx % 4
            b.pattern_idx += 1
            if step == 0:
                b.current_move = "CLOCKWORK HANDS"
                b.sun_dance_rays = 2 if b.phase == 1 else (3 if b.phase == 2 else 4)
                b.sun_dance_angle = math.pi * 0.5  # Always starts at 12 o'clock!
                b.sun_dance_dir = -1.0  # Clockwise!
                b.sun_dance_warn = 1.05
                self.sound.play("laser_charge", 0.90)
                b.attack_cd = rec + 0.2
            elif step == 1:
                b.current_move = "PENDULUM VOLLEY"
                b.sub_burst_kind = "pendulum"
                b.sub_burst_left = 3 if b.phase < 3 else 4
                b.sub_burst_timer = 0.05
                b.attack_cd = rec
            elif step == 2:
                b.current_move = "CHRONO BOMBS"
                cnt = 3 if b.phase == 1 else (4 if b.phase == 2 else 5)
                for i in range(cnt):
                    a = b.angle + (i - (cnt - 1) * 0.5) * 0.42
                    self.bullets.append(Bullet(
                        b.x, b.y, math.cos(a) * 215.0, math.sin(a) * 215.0,
                        19.0, 13.0, 2.5, False, config.COL_ENEMY_SOLAR, "enemy_gigablast",
                        split_timer=1.35,
                    ))
                self.sound.play("nova", 0.70)
                b.attack_cd = rec + 0.35
            else:
                b.current_move = "TIME-SHEAR GRID"
                # Parallel alternating safe-alley lances!
                ang = 0.0 if (b.phase % 2 == 1) else math.pi * 0.5
                perp = ang + math.pi * 0.5
                for idx_l in (-2, -1, 1, 2):
                    cx = p.x + math.cos(perp) * (idx_l * 135.0)
                    cy = p.y + math.sin(perp) * (idx_l * 135.0)
                    self.lances.append(TelegraphLance(
                        x0=cx - math.cos(ang) * 760.0, y0=cy - math.sin(ang) * 760.0,
                        dx=math.cos(ang), dy=math.sin(ang), length=1520.0,
                        warn_timer=1.0, max_warn=1.0, damage=22.0, col=config.COL_ENEMY_SOLAR,
                    ))
                self.sound.play("laser_charge", 0.85)
                b.attack_cd = rec + 0.15

        elif bid == "boss_seraph":
            # SERAPHIM SOVEREIGN: 1. Seraphic Wing Fan -> 2. Astral Lance Waltz -> 3. Valkyrie Dive -> 4. Halo Starburst
            step = b.pattern_idx % 4
            b.pattern_idx += 1
            if step == 0:
                b.current_move = "SERAPHIC WING FAN"
                b.sub_burst_kind = "wing_fan"
                b.sub_burst_left = 2 if b.phase == 1 else 3
                b.sub_burst_timer = 0.05
                b.attack_cd = rec
            elif step == 1:
                b.current_move = "ASTRAL LANCE WALTZ"
                cnt = 3 + b.phase * 2
                for i in range(cnt):
                    ang = b.angle + (i - (cnt - 1) * 0.5) * 0.26
                    self.lances.append(TelegraphLance(
                        x0=b.x, y0=b.y, dx=math.cos(ang), dy=math.sin(ang),
                        length=1520.0, warn_timer=0.95, max_warn=0.95, damage=22.0,
                        col=config.COL_ENEMY_PRISM,
                    ))
                self.sound.play("laser_charge", 0.85)
                b.attack_cd = rec
            elif step == 2:
                b.current_move = "VALKYRIE DIVE"
                b.dash_warn_timer = 0.85
                b.dash_end_nova = True
                self.sound.play("laser_charge", 0.75)
                b.attack_cd = rec + 0.25
            else:
                b.current_move = "HALO STARBURST"
                cnt = 10 + b.phase * 2
                for i in range(cnt):
                    a = b.angle + i * (math.tau / cnt)
                    self.bullets.append(Bullet(
                        b.x, b.y, math.cos(a) * 285.0, math.sin(a) * 285.0,
                        17.0, 8.0, 4.2, False, config.COL_ENEMY_PRISM, "enemy_star",
                        boomerang=True, max_life=4.2,
                    ))
                for side in (-0.45, -0.15, 0.15, 0.45):
                    a = b.angle + side
                    self.bullets.append(Bullet(
                        b.x, b.y, math.cos(a) * 235.0, math.sin(a) * 235.0,
                        16.0, 7.2, 3.4, False, config.COL_ENEMY_PRISM, "enemy_prism",
                        homing_player=1.4,
                    ))
                self.sound.play("nova", 0.70)
                b.attack_cd = rec + 0.2

        else:
            # THE ARCHIVIST PRIME: 5-Move Grand Master Rotation!
            step = b.pattern_idx % 5
            b.pattern_idx += 1
            if step == 0:
                b.current_move = "VOID CURTAIN"
                b.bullet_hell_timer = 2.6 + b.phase * 0.5
                b.bullet_hell_tick = 0.15
                b.bullet_hell_step = 0
                b.attack_cd = rec
            elif step == 1:
                b.current_move = "SINGULARITY GIGABLASTS"
                cnt = 3 + b.phase
                for i in range(cnt):
                    a = b.angle + (i - (cnt - 1) * 0.5) * 0.36
                    self.bullets.append(Bullet(
                        b.x, b.y, math.cos(a) * 225.0, math.sin(a) * 225.0,
                        20.0, 14.0, 2.4, False, config.COL_ENEMY_SOLAR, "enemy_gigablast",
                        split_timer=1.35,
                    ))
                self.sound.play("nova", 0.75)
                b.attack_cd = rec + 0.25
            elif step == 2:
                b.current_move = "JUDGMENT LANCES"
                cnt = 4 + b.phase * 2
                for i in range(cnt):
                    ang = i * (math.pi / cnt)
                    self.lances.append(TelegraphLance(
                        x0=p.x - math.cos(ang) * 760.0, y0=p.y - math.sin(ang) * 760.0,
                        dx=math.cos(ang), dy=math.sin(ang), length=1520.0,
                        warn_timer=1.0, max_warn=1.0, damage=22.0, col=config.COL_ENEMY_PRISM,
                    ))
                self.sound.play("laser_charge", 0.85)
                b.attack_cd = rec + 0.15
            elif step == 3:
                b.current_move = "ECLIPSE SUN DANCE"
                b.sun_dance_rays = 6 if b.phase == 1 else (8 if b.phase == 2 else 10)
                b.sun_dance_angle = b.angle + 0.3
                b.sun_dance_dir = 1.0 if (b.phase % 2 == 1) else -1.0
                b.sun_dance_warn = 1.05
                self.sound.play("laser_charge", 0.95)
                b.attack_cd = rec + 0.25
            else:
                b.current_move = "APOCALYPSE DASH"
                b.dash_warn_timer = 0.85
                b.dash_end_nova = True
                self.sound.play("laser_charge", 0.80)
                b.attack_cd = rec + 0.35

    def _update_lances(self, dt: float) -> None:
        p = self.player
        for ln in self.lances:
            if not ln.alive:
                continue
            if not ln.fired:
                ln.warn_timer -= dt
                if ln.warn_timer <= 0.0:
                    ln.fired = True
                    ln.active_timer = 0.24
                    self.sound.play("laser_fire", 0.45)
            else:
                ln.active_timer -= dt
                ex = ln.x0 + ln.dx * ln.length
                ey = ln.y0 + ln.dy * ln.length
                if _point_seg_dist(p.x, p.y, ln.x0, ln.y0, ex, ey) < p.radius + 9.0:
                    self._damage_player(ln.damage)
                if ln.active_timer <= 0.0:
                    ln.alive = False
        self.lances = [ln for ln in self.lances if ln.alive]

    # -----------------------------------------------------------------------
    # BULLETS, COLLISIONS & DAMAGE
    # -----------------------------------------------------------------------
    def _update_bullets(self, dt: float) -> None:
        p = self.player
        hostiles = self._all_hostiles()

        for b in self.bullets:
            if not b.alive:
                continue
            b.life -= dt
            if b.life <= 0.0:
                if b.friendly and b.kind == "mine":
                    self._radial_explosion(b.x, b.y, b.aoe, b.damage, b.col)
                b.alive = False
                continue

            # Calamity Gigablast splits into 10 crimson darts mid-air!
            if not b.friendly and b.split_timer > 0.0:
                b.split_timer -= dt
                if b.split_timer <= 0.0:
                    b.alive = False
                    for k in range(10):
                        a = k * (math.tau / 10) + self.time_sec
                        self.bullets.append(Bullet(
                            b.x, b.y, math.cos(a) * 340.0, math.sin(a) * 340.0,
                            16.0, 7.0, 3.4, False, config.COL_ENEMY_BULLET, "enemy_dart",
                        ))
                    self.r.particles.burst(b.x, b.y, config.COL_ENEMY_SOLAR, count=16, speed_min=60, speed_max=220, size=9.0, life=0.35, shape=3.0)
                    continue

            # Everlasting Starburst / Void Scythe boomerang curve!
            if b.boomerang:
                if b.friendly:
                    # Return smoothly toward player in second half of life
                    if b.life < b.max_life * 0.55:
                        ang = math.atan2(p.y - b.y, p.x - b.x)
                        b.vx += (math.cos(ang) * 640.0 - b.vx) * min(1.0, dt * 6.5)
                        b.vy += (math.sin(ang) * 640.0 - b.vy) * min(1.0, dt * 6.5)
                else:
                    # Spiral curve inward after 1.6s
                    if b.life < b.max_life - 1.5:
                        b.vx, b.vy = b.vx * 0.96 - b.vy * 0.04, b.vy * 0.96 + b.vx * 0.04

            # Terraria Prismatic Homing Bolts (steers toward player for first 1.5s)
            if not b.friendly and b.homing_player > 0.0:
                b.homing_player -= dt
                ang = math.atan2(p.y - b.y, p.x - b.x)
                spd = min(460.0, math.hypot(b.vx, b.vy) + 120.0 * dt)
                b.vx += (math.cos(ang) * spd - b.vx) * min(1.0, dt * 3.2)
                b.vy += (math.sin(ang) * spd - b.vy) * min(1.0, dt * 3.2)

            # Homing missile & Swarm Nanite steering (countered by CHAFF mutation!)
            if b.friendly and b.kind in ("missile", "nanite") and hostiles:
                tgt = min(hostiles, key=lambda h: math.hypot(h.x - b.x, h.y - b.y))
                if b.kind == "missile" and isinstance(tgt, Enemy) and tgt.mutation == "chaff" and math.hypot(tgt.x - b.x, tgt.y - b.y) < 120.0:
                    b.vx, b.vy = -b.vy * 1.1, b.vx * 1.1
                else:
                    ang = math.atan2(tgt.y - b.y, tgt.x - b.x)
                    spd = math.hypot(b.vx, b.vy) or 480.0
                    turn = 9.5 if b.kind == "nanite" else 7.5
                    b.vx += (math.cos(ang) * spd - b.vx) * min(1.0, dt * turn)
                    b.vy += (math.sin(ang) * spd - b.vy) * min(1.0, dt * turn)

            b.x += b.vx * dt
            b.y += b.vy * dt

            # Wall collision ONLY in walled chambers (Ricochet Chakram bounces off walls!)
            if self.is_open_boss_arena:
                if math.hypot(b.x - p.x, b.y - p.y) > 2200.0:
                    b.alive = False
                    continue
            else:
                hit_wx = abs(b.x) > config.ARENA_HALF_W - 10
                hit_wy = abs(b.y) > config.ARENA_HALF_H - 10
                if hit_wx or hit_wy:
                    if b.friendly and b.bounces > 0:
                        b.bounces -= 1
                        if hit_wx:
                            b.vx = -b.vx
                            b.x = max(-config.ARENA_HALF_W + 14, min(config.ARENA_HALF_W - 14, b.x))
                        if hit_wy:
                            b.vy = -b.vy
                            b.y = max(-config.ARENA_HALF_H + 14, min(config.ARENA_HALF_H - 14, b.y))
                        b.hit_ids.clear()
                        self.r.particles.burst(b.x, b.y, b.col, count=6, speed_min=60, speed_max=160, size=6.0, life=0.22, shape=3.0)
                    elif (not b.friendly) and ("mod_ricochet" in self.active_modifiers) and b.bounces == 0:
                        b.bounces = -1
                        if hit_wx:
                            b.vx = -b.vx
                            b.x = max(-config.ARENA_HALF_W + 14, min(config.ARENA_HALF_W - 14, b.x))
                        if hit_wy:
                            b.vy = -b.vy
                            b.y = max(-config.ARENA_HALF_H + 14, min(config.ARENA_HALF_H - 14, b.y))
                    else:
                        if b.friendly and b.kind == "mortar":
                            self._mortar_detonate(b)
                        b.alive = False
                        continue

            if b.friendly:
                for h in hostiles:
                    hid = id(h)
                    if hid in b.hit_ids:
                        continue
                    hit_r = (h.radius + 42.0) if b.kind == "mine" else (h.radius + b.radius)
                    if math.hypot(h.x - b.x, h.y - b.y) < hit_r:
                        if isinstance(h, Enemy) and h.mutation == "blink" and b.kind == "rail" and h.blink_cd <= 0.0:
                            h.blink_cd = 3.0
                            if not self.is_open_boss_arena:
                                h.x = max(-config.ARENA_HALF_W + 60, min(config.ARENA_HALF_W - 60, h.x + random.choice([-95, 95])))
                                h.y = max(-config.ARENA_HALF_H + 60, min(config.ARENA_HALF_H - 60, h.y + random.choice([-75, 75])))
                            self.texts.append(FloatingText(h.x, h.y + 18, "BLINK!", config.UI_VIOLET, 0.55, 0.55))
                            continue

                        b.hit_ids.add(hid)
                        dmg = b.damage
                        if isinstance(h, Enemy) and h.mutation == "shield" and b.kind == "bolt":
                            dmg *= 0.62
                        if b.knockback > 0.0 and isinstance(h, Enemy):
                            bspd = math.hypot(b.vx, b.vy) or 1.0
                            h.vx += (b.vx / bspd) * b.knockback
                            h.vy += (b.vy / bspd) * b.knockback
                        if b.slow_sec > 0.0:
                            if h.burn_timer > 0.0:
                                h.burn_timer = 0.0
                                dmg *= 2.2
                                self.r.particles.burst(h.x, h.y, config.COL_ALLY_CRYO, count=14, speed_min=80, speed_max=260, size=8.5, life=0.35, shape=3.0, ring=True)
                                if not self.attract_mode:
                                    self.texts.append(FloatingText(h.x, h.y + 30, "THERMAL SHOCK!", config.UI_CYAN, 0.65, 0.65, 1.08))
                            h.slow_timer = max(h.slow_timer, b.slow_sec)
                        if b.burn_sec > 0.0:
                            if h.slow_timer > 0.0:
                                h.slow_timer = 0.0
                                dmg *= 2.2
                                self.r.particles.burst(h.x, h.y, config.COL_ALLY_EVO, count=14, speed_min=80, speed_max=260, size=8.5, life=0.35, shape=3.0, ring=True)
                                if not self.attract_mode:
                                    self.texts.append(FloatingText(h.x, h.y + 30, "THERMAL SHOCK!", config.UI_ORANGE, 0.65, 0.65, 1.08))
                            h.burn_timer = max(h.burn_timer, b.burn_sec)
                            h.burn_dps = max(h.burn_dps, dmg * 0.55)
                        if b.nanite_sec > 0.0:
                            h.nanite_timer = max(h.nanite_timer, b.nanite_sec)
                            h.nanite_dps = max(h.nanite_dps, dmg * 0.68)

                        if b.kind in ("mortar", "mine"):
                            if b.kind == "mortar":
                                self._mortar_detonate(b)
                            else:
                                self._radial_explosion(b.x, b.y, b.aoe, b.damage, b.col)
                            b.alive = False
                            break
                        else:
                            self._damage_hostile(h, dmg, crit=b.crit, source=("missile" if b.kind == "missile" else "rapid_fire"))
                            if b.aoe > 0.0:
                                self._radial_explosion(b.x, b.y, b.aoe, dmg * 0.60, b.col)
                            if b.kind == "rail" and "fusion_storm_rail" in p.evolutions:
                                self._chain_lightning(h, dmg * 0.45)
                            if p.upgrades.get("chain_lightning", 0) > 0 and p.chain_lightning_cd <= 0.0 and random.random() < 0.22:
                                p.chain_lightning_cd = 0.38
                                self._chain_lightning(h, dmg * 0.38)
                            if b.bounces > 0:
                                b.bounces -= 1
                                nxt = None
                                best_d = 420.0
                                for cand in hostiles:
                                    if cand is not h and cand.alive:
                                        cd = math.hypot(cand.x - b.x, cand.y - b.y)
                                        if cd < best_d:
                                            best_d = cd
                                            nxt = cand
                                spd = math.hypot(b.vx, b.vy) or 680.0
                                if nxt is not None:
                                    na = math.atan2(nxt.y - b.y, nxt.x - b.x)
                                    b.vx, b.vy = math.cos(na) * spd, math.sin(na) * spd
                                else:
                                    b.vx, b.vy = -b.vx, -b.vy
                                b.hit_ids = {hid}
                                self.r.particles.burst(b.x, b.y, b.col, count=6, speed_min=50, speed_max=150, size=6.0, life=0.20, shape=3.0)
                                break
                            if b.pierce > 0:
                                b.pierce -= 1
                            else:
                                b.alive = False
                                break
            else:
                d = math.hypot(p.x - b.x, p.y - b.y)
                ps_lv = p.upgrades.get("pact_phase_siphon", 0)
                if ps_lv > 0 and p.dash_timer > 0.0 and d < p.radius + b.radius + 36.0:
                    b.alive = False
                    p.ult_charge = min(100.0, p.ult_charge + (6.0 + ps_lv * 2.5) * p.ult_charge_mul)
                    self.phase_siphon_count += 1
                    self.r.particles.burst(b.x, b.y, config.COL_VEX_CORE, count=7, speed_min=60, speed_max=190, size=6.5, life=0.25, shape=3.0)
                    if self.phase_siphon_count >= max(2, 5 - ps_lv):
                        self.phase_siphon_count = 0
                        p.shield = min(3, p.shield + 1)
                        if not self.attract_mode:
                            self.texts.append(FloatingText(p.x, p.y + 28, "SIPHON +SHIELD", config.UI_CYAN, 0.7, 0.7))
                    continue
                eff_br = b.radius * (1.6 if "mod_big_bullets" in self.active_modifiers else 1.0)
                if d < p.radius + eff_br - 3.0:
                    b.alive = False
                    self._damage_player(b.damage)
                elif d < p.radius + b.radius + 34.0 and b.life > 0.2:
                    gr_lv = p.upgrades.get("pact_graze", 0)
                    graze_gain = (2.4 if p.ship_id == "vex_09" else 1.2) * (1.0 + gr_lv * 0.65) * p.ult_charge_mul * dt * 15.0
                    p.ult_charge = min(100.0, p.ult_charge + graze_gain)
                    if gr_lv > 0 and p.graze_arc_cd <= 0.0 and hostiles:
                        p.graze_arc_cd = max(0.18, 0.42 - gr_lv * 0.08)
                        tgt = min(hostiles, key=lambda h: math.hypot(h.x - p.x, h.y - p.y))
                        self.lightning_arcs.append((p.x, p.y, tgt.x, tgt.y, 0.16))
                        self._damage_hostile(tgt, self._effective_damage() * (1.4 + gr_lv * 0.45), crit=True, source="lightning_aoe")
                        if not self.attract_mode:
                            self.sound.play("graze", 0.55)

        self.bullets = [b for b in self.bullets if b.alive]

    def _mortar_detonate(self, b: Bullet) -> None:
        self._radial_explosion(b.x, b.y, b.aoe, b.damage, b.col)
        is_solar_fus = "fusion_solar_mortar" in self.player.evolutions
        if "evo_nova" in self.player.evolutions or is_solar_fus:
            self.singularities.append(Singularity(b.x, b.y, b.aoe * 0.95, 2.0, b.damage * 0.85, True))
        if is_solar_fus:
            for h in self._all_hostiles():
                if math.hypot(h.x - b.x, h.y - b.y) <= b.aoe + h.radius:
                    h.burn_timer = max(h.burn_timer, 3.5)
                    h.burn_dps = max(h.burn_dps, b.damage * 0.45)

    def _radial_explosion(self, x: float, y: float, radius: float, dmg: float, col: tuple[float, float, float]) -> None:
        self.r.particles.burst(x, y, col, count=20, speed_min=70, speed_max=300, size=10.0, life=0.40, shape=3.0, ring=True)
        self.cam.add_shockwave(x, y, 0.032, 1.3)
        for h in self._all_hostiles():
            if math.hypot(h.x - x, h.y - y) <= radius + h.radius:
                self._damage_hostile(h, dmg, crit=False, source="lightning_aoe")

    def _chain_lightning(self, first: Enemy | Boss, dmg: float) -> None:
        lv = max(1, self.player.upgrades.get("chain_lightning", 0))
        jumps = 1 + lv
        visited = {id(first)}
        cur = first
        cur_dmg = dmg
        for _ in range(jumps):
            nxt = None
            best = 210.0
            for h in self._all_hostiles():
                if id(h) not in visited:
                    d = math.hypot(h.x - cur.x, h.y - cur.y)
                    if d < best:
                        best = d
                        nxt = h
            if nxt is None:
                break
            visited.add(id(nxt))
            self.lightning_arcs.append((cur.x, cur.y, nxt.x, nxt.y, 0.14))
            if nxt.slow_timer > 0.0 and nxt.shred_timer <= 0.5:
                nxt.shred_timer = 4.5
                if not self.attract_mode:
                    self.texts.append(FloatingText(nxt.x, nxt.y + 30, "SUPERCONDUCT!", config.UI_VIOLET, 0.65, 0.65, 1.05))
            self._damage_hostile(nxt, cur_dmg, crit=False, source="lightning_aoe")
            cur_dmg *= 0.78
            cur = nxt
        self.ai.record("lightning_aoe", 3.5)

    def _damage_hostile(self, h: Enemy | Boss, dmg: float, crit: bool, source: str, show_num: bool = True) -> None:
        if not h.alive:
            return
        if isinstance(h, Boss) and h.invuln_timer > 0.0:
            return
        if h.shred_timer > 0.0:
            dmg *= 1.35
        if isinstance(h, Boss):
            dmg *= min(2.2, self.player.boss_dmg_mul)
            if SHIP_ROLE_MAP.get(self.player.ship_id) == "ASSASSIN" and (h.hp / max(1.0, h.max_hp)) <= 0.35:
                dmg *= 1.20
            # Strict anti-one-shot boss DPS window cap (~24-34s 3-bar boss fights so dodging always matters!)
            cap = h.max_hp * 0.036
            rem = max(0.0, cap - self.boss_dps_window_dmg)
            if dmg > rem:
                dmg = rem + (dmg - rem) * 0.015
            dmg = min(dmg, h.max_hp * 0.045)
            self.boss_dps_window_dmg += dmg
        if isinstance(h, Enemy) and h.mutation == "ground" and source == "lightning_aoe":
            dmg *= 0.55
        if isinstance(h, Enemy) and h.kind == "bulwark" and source in ("primary", "rapid_fire"):
            dmg *= 0.72
        h.hp -= dmg
        h.hit_flash = 0.10
        if self.player.life_steal > 0.0 and not self.attract_mode and self.lifesteal_pool_sec > 0.0:
            anti_mul = 0.25 if self.anti_heal_timer > 0.0 else 1.0
            raw_heal = dmg * self.player.life_steal * 0.10 * anti_mul
            actual_heal = min(raw_heal, self.lifesteal_pool_sec)
            if actual_heal > 0.0:
                self.lifesteal_pool_sec -= actual_heal
                self.player.hp = min(self.player.max_hp, self.player.hp + actual_heal)
        if show_num and not self.attract_mode and dmg >= 1.0:
            col = config.UI_GOLD if crit else (config.UI_VIOLET if h.shred_timer > 0.0 else config.UI_TEXT)
            self.texts.append(FloatingText(h.x + random.uniform(-10, 10), h.y + 18, f"{int(dmg)}", col, 0.45, 0.45, 1.15 if crit else 0.92))
        if h.hp <= 0.0:
            # 3-BAR FULL-REFILL FINAL BOSS PHASE TRANSITION + PRISMATIC RAINBOW FINAL PHASE!
            if isinstance(h, Boss) and h.phase_bars_left > 0:
                h.phase_bars_left -= 1
                h.phase = min(3, h.phase + 1)
                h.hp = h.max_hp
                h.invuln_timer = 1.65
                h.phase_trans_timer = 1.55
                h.sun_dance_timer = 0.0
                h.sun_dance_warn = 0.0
                h.dash_timer = 0.0
                h.dash_warn_timer = 0.0
                h.bullet_hell_timer = 0.0
                h.sub_burst_left = 0
                h.pattern_idx = 0
                h.attack_cd = 0.85
                for bl in self.bullets:
                    if not bl.friendly:
                        bl.alive = False
                self.lances.clear()
                self.cam.add_shake(18.0)
                self.cam.add_shockwave(h.x, h.y, 0.10, 2.3)
                self.sound.play("boss_phase", 1.0)
                self.cutscene_max = 1.55
                self.cutscene_timer = 1.55
                if h.phase >= 3:
                    h.rainbow_phase = True
                    self.cutscene_title = f"{h.name}  —  FINAL PHASE"
                    self.cutscene_sub = "PRISMATIC OVERDRIVE  |  FULL HULL RESTORED"
                    self._show_banner("FINAL PHASE — PRISMATIC OVERDRIVE!", config.UI_GOLD, 2.8)
                else:
                    self.cutscene_title = f"{h.name}  —  PHASE II"
                    self.cutscene_sub = "OVERDRIVE AWAKENING  |  FULL HULL RESTORED"
                    self._show_banner("PHASE II — HULL RESTORED!", config.UI_VIOLET, 2.5)
                self.r.particles.burst(h.x, h.y, config.COL_ENEMY_PRISM, count=68, speed_min=120, speed_max=540, size=14.0, life=0.85, shape=3.0, ring=True)
                return
            h.alive = False
            self._on_hostile_killed(h)

    def _on_hostile_killed(self, h: Enemy | Boss) -> None:
        p = self.player
        self.kills += 1
        self.combo += 1
        self.combo_timer = 4.2
        p.combo_count += 1
        p.max_combo = max(p.max_combo, p.combo_count)
        p.combo_timer = 4.2
        p.combo_mult = min(8.0, round(1.0 + p.combo_count * (0.15 * p.combo_bonus), 2))
        p.ult_charge = min(100.0, p.ult_charge + (14.0 if isinstance(h, Boss) else 3.8) * p.ult_charge_mul)

        if h.nanite_timer > 0.0:
            spread_cnt = 4 if "evo_grey_goo" in p.evolutions else (2 + (p.upgrades.get("hive_protocol", 0) >= 2))
            nearby = sorted([e for e in self._all_hostiles() if e.alive and e is not h and math.hypot(e.x - h.x, e.y - h.y) < 280.0], key=lambda e: math.hypot(e.x - h.x, e.y - h.y))
            for nb in nearby[:spread_cnt]:
                nb.nanite_timer = max(nb.nanite_timer, 4.2)
                nb.nanite_dps = max(nb.nanite_dps, h.nanite_dps * 1.05)
                self.lightning_arcs.append((h.x, h.y, nb.x, nb.y, 0.16))

        if p.ship_id == "solaris_00":
            for side in (-0.8, 0.8):
                a = random.uniform(0, math.tau) + side
                self.bullets.append(Bullet(
                    h.x, h.y, math.cos(a) * 460.0, math.sin(a) * 460.0,
                    p.damage * 1.2, 6.2, 2.1, True, config.COL_VEX_GOLD, "missile",
                ))
        elif p.ship_id == "pulse_08":
            self._radial_explosion(h.x, h.y, 138.0, p.damage * 1.35, (2.65, 0.82, 0.45))
        elif p.ship_id == "hive_06":
            for off in (-0.6, 0.6):
                a = random.uniform(0, math.tau) + off
                self.bullets.append(Bullet(
                    h.x, h.y, math.cos(a) * 440.0, math.sin(a) * 440.0,
                    p.damage * 1.15, 6.0, 2.4, True, (0.45, 2.55, 1.35), "missile",
                ))
        elif p.ship_id == "mantis_03":
            p.ult_charge = min(100.0, p.ult_charge + 5.0)
        elif p.ship_id == "hyperion_omega":
            p.hp = min(p.max_hp, p.hp + 2.0)
            self.r.particles.burst(h.x, h.y, config.COL_VEX_GOLD, count=8, speed_min=50, speed_max=170, size=6.0, life=0.25, shape=3.0)

        if isinstance(h, Boss):
            self.score += int(h.score_val * p.combo_mult)
            self.cam.add_shake(18.0)
            self.cam.add_shockwave(h.x, h.y, 0.10, 2.2)
            self.r.particles.burst(h.x, h.y, config.COL_VEX_GOLD, count=72, speed_min=100, speed_max=540, size=15.0, life=0.85, shape=3.0, ring=True)
            self.sound.play("kill_heavy", 1.0)
            if h is self.boss:
                self.boss = None
            self.extra_bosses = [eb for eb in self.extra_bosses if eb.alive]
            if self.boss is None and self.extra_bosses:
                self.boss = self.extra_bosses.pop(0)
            # If another simultaneous boss is still alive, keep fighting!
            if self._all_bosses():
                self.endless_bosses_slain += 1 if self.endless_mode else 0
                self._show_banner(f"{h.name} DOWN! {len(self._all_bosses())} REMAINING", config.UI_GOLD, 2.0)
                return
            self.lances.clear()
            for bl in self.bullets:
                if not bl.friendly:
                    bl.alive = False
            # 1. ENDLESS ABYSS FULL-LOOP PROGRESSION (Room -> Semi-Boss -> Loop-N Final Bosses -> Loop Again!)
            if self.endless_mode:
                smul = self._shard_multiplier()
                hmul = self._diff_spec().get("heal_mul", 0.90)
                # Lower Endless Aetherium gains on Easy & 0-mod runs to prevent trivial coin farming
                diff_coin = (0.35, 0.55, 0.85, 1.15)[min(3, max(0, self.difficulty_idx))]
                mod_coin = 1.0 + len(self.active_modifiers) * 0.12
                ec_mul = diff_coin * mod_coin
                if self.endless_phase == 1:
                    # Vanguard Semi-Boss defeated -> Team Buff + advance to Final Bosses!
                    self.is_miniboss = False
                    shard_gain = max(1, int(round((1 + self.endless_loop) * smul)))
                    self.shards_earned += shard_gain
                    self.aether_earned += max(4, int((26 + self.endless_loop * 8) * self.player.gold_mul * ec_mul))
                    self.player.hp = min(self.player.max_hp, self.player.hp + self.player.max_hp * 0.15 * hmul)
                    self.endless_phase = 2
                    self.endless_wave_delay = 1.3
                    self.pending_team_buff = random.sample(TEAM_BUFFS, min(3, len(TEAM_BUFFS)))
                    self._show_banner(f"VANGUARD SLAIN  +{shard_gain} SHARDS  —  SOVEREIGNS INCOMING", config.UI_ORANGE, 2.5)
                    return
                # Final Boss(es) defeated -> Roll 3 of 9 Major Squadron Blessings + Exo-Rig Drops
                self.endless_bosses_slain += 1
                shard_gain = max(2, int(round((3 + self.endless_loop * 2) * smul)))
                self.shards_earned += shard_gain
                self.cores_earned += 1
                edrops = roll_exo_rig_boss_drops(self.save_data, h.boss_id, self.difficulty_idx, mode="endless")
                if edrops:
                    self.exo_drops_earned.extend(edrops)
                    self.texts.append(FloatingText(h.x, h.y + 42, f"EXO DROP x{len(edrops)}!", config.UI_GOLD, 1.15, 1.15))
                self.aether_earned += max(8, int((48 + self.endless_loop * 16) * self.player.gold_mul * ec_mul))
                self.player.hp = min(self.player.max_hp, self.player.hp + self.player.max_hp * 0.22 * hmul)
                self.endless_phase = 0
                self.endless_boss_idx += 1
                loop_done = False
                if self.endless_boss_idx >= 5:
                    self.endless_boss_idx = 0
                    self.endless_loop += 1
                    loop_done = True
                self.endless_wave_delay = 1.5
                self.pending_team_buff = random.sample(MAJOR_TEAM_BUFFS, min(3, len(MAJOR_TEAM_BUFFS)))
                self.save_active_run_checkpoint()
                self._show_banner(f"LOOP {self.endless_loop} BEGINS! DIFFICULTY UP  +{shard_gain} SHARDS" if loop_done else f"SOVEREIGN SLAIN  +{shard_gain} SHARDS", config.UI_GOLD, 2.8)
                return
            # 2. CAMPAIGN & SOVEREIGN HUNT MINI-BOSS
            if self.is_miniboss:
                self.is_miniboss = False
                self.minibosses_defeated += 1
                self.dungeon.current_room.cleared = True
                self.orbit_portal_active = True
                self.portal_lock_timer = 1.1
                self.aether_earned += int(45 * self.player.gold_mul)
                self.pickups.append(Pickup(0.0, -70.0, 0.0, 0.0, "med", round(28.0 * self._diff_spec().get("heal_mul", 0.90), 1)))
                self.sound.set_bgm("combat")
                if self.sovereign_hunt_mode:
                    shard_gain = max(1, int(round(2 * self._shard_multiplier() * self.hunt_loop)))
                    self.shards_earned += shard_gain
                    self.save_active_run_checkpoint()
                    self._show_banner(f"MINI-BOSS SLAIN! +{shard_gain} SHARDS — WARP OPEN", config.UI_GOLD, 2.6)
                else:
                    self._show_banner("MINI-BOSS SLAIN! WARP PORTAL OPEN", config.UI_GOLD, 2.6)
                self.pending_draft = self._build_draft_cards(from_miniboss=True)
                return
            # 3. SOVEREIGN HUNT FINAL BOSS (CONTINUOUS 5-CAMPAIGN PROGRESSION + LOOP PROMPT)
            if self.sovereign_hunt_mode:
                self.dungeon.current_room.cleared = True
                smul = self._shard_multiplier()
                shard_gain = max(2, int(round(5 * smul * self.hunt_loop)))
                self.shards_earned += shard_gain
                self.aether_earned += int(120 * self.player.gold_mul * self.hunt_loop)
                bosses_codex = self.save_data.setdefault("codex", {}).setdefault("bosses_defeated", [])
                if self.sector["boss_id"] not in bosses_codex:
                    bosses_codex.append(self.sector["boss_id"])
                self.hunt_bosses_slain += 1
                self.hunt_stage += 1
                if self.hunt_stage >= len(self.HUNT_SECTOR_SEQUENCE):
                    self.boss_kill_time = self.boss_fight_timer
                    self.bullets.clear()
                    self.enemies.clear()
                    self.hazards.clear()
                    self.pending_hunt_continue = True
                    self.sound.play("level_up", 0.95)
                    self.save_active_run_checkpoint()
                    self._show_banner(f"ALL 5 BOSSES SLAIN! +{shard_gain} SHARDS — CONTINUE OR EXTRACT?", config.UI_GOLD, 3.0)
                    return
                self._advance_hunt_sector()
                self.pending_team_buff = random.sample(MAJOR_TEAM_BUFFS, min(3, len(MAJOR_TEAM_BUFFS)))
                self.save_active_run_checkpoint()
                self._show_banner(f"BOSS {self.hunt_stage}/5 SLAIN +{shard_gain} SHARDS — NEXT: {self.sector['name']}", config.UI_GOLD, 2.8)
                return
            # 4. CAMPAIGN FINAL BOSS
            self.dungeon.current_room.cleared = True
            self.boss_kill_time = self.boss_fight_timer
            self._finish_run(victory=True)
            return

        self.score += int(h.score_val * p.combo_mult)
        self.r.particles.burst(h.x, h.y, config.COL_ENEMY_ORB, count=18, speed_min=80, speed_max=300, size=9.0, life=0.40, shape=3.0, ring=True)
        if SHIP_ROLE_MAP.get(p.ship_id) == "ARTILLERY" and not self.attract_mode:
            for nb in self.enemies:
                if nb.alive and nb is not h and math.hypot(nb.x - h.x, nb.y - h.y) <= 95.0:
                    nb.hp -= p.damage * 0.45
                    nb.hit_flash = 0.08
        if not self.attract_mode:
            self.sound.play("kill", 0.55)
            kills_map = self.save_data.setdefault("codex", {}).setdefault("enemy_kills", {})
            kills_map[h.kind] = kills_map.get(h.kind, 0) + 1

        if h.kind == "splitter" and len(self.enemies) < 18:
            for ox in (-22.0, 22.0):
                self.enemies.append(Enemy(h.x + ox, h.y, "chaser", 34.0, 34.0, 200.0, 12.0, 8, 35))

        self.pickups.append(Pickup(h.x, h.y, random.uniform(-45, 45), random.uniform(-45, 45), "exp", float(h.exp_val)))
        # Economy Rebalance: Reined-in Aetherium drops so skill tree & upgrades feel earned
        if not self.attract_mode and math.hypot(h.x - p.x, h.y - p.y) < 185.0:
            self.pickups.append(Pickup(h.x, h.y, random.uniform(-80, 80), random.uniform(-80, 80), "aetherium", 4.0 * min(2.0, p.combo_mult * 0.4 + 0.6)))
            self.texts.append(FloatingText(h.x, h.y + 24, f"CLOSE x{p.combo_mult:.1f}", config.UI_GOLD, 0.55, 0.55))
        elif random.random() < 0.24 + min(0.20, (p.combo_mult - 1.0) * 0.04):
            self.pickups.append(Pickup(h.x, h.y, random.uniform(-65, 65), random.uniform(-65, 65), "aetherium", 3.0))
        diff = self._diff_spec()
        if random.random() < diff.get("med_drop", 0.032) and p.hp < p.max_hp * 0.72:
            self.pickups.append(Pickup(h.x, h.y, 0.0, 0.0, "med", diff.get("med_val", 16.0)))

    def _trigger_exo_skill_chip(self) -> None:
        """Fire the equipped Sovereign Boss Skill Chip while the Hollow Exo-Rig is intact."""
        p = self.player
        chip_id = p.exo_skill_chip
        chip = EXO_RIG_SKILL_CHIPS.get(chip_id or "")
        if not chip:
            return
        col = chip["hdr"]
        dmg = max(18.0, p.damage * 1.45 * p.ability_pwr)
        self.texts.append(FloatingText(p.x, p.y + 38, f"EXO: {chip['code']}!", chip["col"], 0.85, 0.85))
        self.sound.play("level_up", 0.55)
        if chip_id == "chip_helios":
            for i in range(12):
                a = p.angle + i * (math.tau / 12.0)
                self.bullets.append(Bullet(p.x, p.y, math.cos(a) * 620.0, math.sin(a) * 620.0, 7.0, dmg, True, col, 1.3, pierce=2))
        elif chip_id == "chip_leviathan":
            for i in range(8):
                a = p.angle + (i - 3.5) * 0.24
                self.bullets.append(Bullet(p.x, p.y, math.cos(a) * 540.0, math.sin(a) * 540.0, 6.5, dmg * 1.05, True, col, 1.7, kind="missile", pierce=1))
        elif chip_id == "chip_kronos":
            target = self._nearest_hostile(p.x, p.y)
            ang = math.atan2(target.y - p.y, target.x - p.x) if target else p.angle
            for off in (-0.06, 0.06):
                a = ang + off
                self.bullets.append(Bullet(p.x, p.y, math.cos(a) * 1120.0, math.sin(a) * 1120.0, 8.0, dmg * 2.2, True, col, 0.9, kind="rail", pierce=5))
        elif chip_id == "chip_seraph":
            for bl in self.bullets:
                if not bl.friendly and math.hypot(bl.x - p.x, bl.y - p.y) <= 270.0:
                    bl.alive = False
            self.cam.add_shockwave(p.x, p.y, 0.05, 1.5)
            for h in self._all_hostiles():
                if math.hypot(h.x - p.x, h.y - p.y) <= 270.0:
                    self._damage_hostile(h, dmg * 1.4, crit=False, source="lightning_aoe")
        else:
            target = self._nearest_hostile(p.x, p.y)
            sx = target.x if target else p.x + math.cos(p.angle) * 200.0
            sy = target.y if target else p.y + math.sin(p.angle) * 200.0
            self.singularities.append(Singularity(sx, sy, 185.0, 3.2, dmg * 1.15))

    def _damage_player(self, raw_dmg: float) -> None:
        p = self.player
        if p.invuln > 0.0 or self.attract_mode:
            return
        if p.shield > 0:
            p.shield -= 1
            p.invuln = 0.75
            self.cam.add_shockwave(p.x, p.y, 0.035, 1.2)
            self.sound.play("graze", 0.9)
            self.texts.append(FloatingText(p.x, p.y + 24, "SHIELD!", config.UI_CYAN, 0.65, 0.65))
            return

        p.hits_taken += 1
        p.combo_count = p.combo_count // 2
        p.combo_mult = max(1.0, min(8.0, round(1.0 + p.combo_count * (0.15 * p.combo_bonus), 2)))
        diff = self._diff_spec()
        mod_dmg = (1.5 if "mod_x2_diff" in self.active_modifiers else 1.0) * (1.55 if "mod_glass" in self.active_modifiers else 1.0)
        if self.endless_mode:
            loop_dmg = 1.0 + (self.endless_loop - 1) * 0.35
        elif self.sovereign_hunt_mode and self.hunt_loop > 1:
            loop_dmg = float(2 ** (self.hunt_loop - 1))
        else:
            loop_dmg = 1.0
        dmg_scale = (1.0 + self.dungeon.sector_idx * 0.15 + (self.dungeon.orbit - 1) * 0.09 + self.ascension_heat * 0.10) * diff["dmg_mul"] * mod_dmg * loop_dmg
        dmg = max(max(8.0, raw_dmg * 0.35), raw_dmg * dmg_scale * (1.0 - p.armor))

        # HOLLOW SOVEREIGN EXO-RIG: Absorbs damage first; temporarily breaks at 0 HP and auto-repairs at Base!
        if p.exo_active and not p.exo_broken and p.exo_hp > 0.0:
            p.exo_hp = max(0.0, p.exo_hp - dmg)
            p.invuln = 0.55
            self.cam.add_shake(7.5)
            self.sound.play("player_hit", 0.75)
            if p.exo_hp <= 0.0:
                p.exo_broken = True
                p.invuln = 0.90
                p.damage = max(6.0, p.damage - p.exo_dmg_bonus)
                p.fire_rate = max(1.0, p.fire_rate - p.exo_fr_bonus)
                p.speed = max(180.0, p.speed - p.exo_spd_bonus)
                p.armor = max(0.0, p.armor - p.exo_armor_bonus)
                self.cam.add_shake(15.0)
                self.cam.add_shockwave(p.x, p.y, 0.08, 1.9)
                self.r.particles.burst(p.x, p.y, (0.45, 2.55, 2.95), count=46, speed_min=90, speed_max=420, size=11.0, life=0.65, shape=3.0, ring=True)
                self.sound.play("kill_heavy", 0.85)
                self.texts.append(FloatingText(p.x, p.y + 34, "EXO-RIG SHATTERED!", config.UI_ORANGE, 1.15, 1.15))
                self._show_banner("EXO-RIG DESTROYED — AUTO-REPAIRS AT BASE", config.UI_ORANGE, 2.4)
            else:
                self.texts.append(FloatingText(p.x, p.y + 24, f"EXO -{int(dmg)}", config.UI_CYAN, 0.65, 0.65))
            return

        p.hp = max(0.0, p.hp - dmg)
        p.invuln = 0.55
        if p.life_steal > 0.0 and (any(e.kind == "siphon" or e.mutation == "leech_bane" for e in self.enemies) or self.boss is not None):
            self.anti_heal_timer = max(self.anti_heal_timer, 4.5)
            self.texts.append(FloatingText(p.x, p.y + 42, "NULL-HEAL 4.5s", config.UI_ORANGE, 0.75, 0.75))
        self.cam.add_shake(9.0)
        self.cam.damage_flash = 0.85
        self.sound.play("player_hit", 0.85)
        self.texts.append(FloatingText(p.x, p.y + 24, f"-{int(dmg)}", config.UI_CRIMSON, 0.65, 0.65))
        if p.hp <= 0.0:
            self._finish_run(victory=False)

    # -----------------------------------------------------------------------
    # SINGULARITIES, PICKUPS, LEVEL-UP & EVOLUTIONS
    # -----------------------------------------------------------------------
    def _update_singularities(self, dt: float) -> None:
        for s in self.singularities:
            s.life -= dt
            for h in self._all_hostiles():
                dx, dy = s.x - h.x, s.y - h.y
                d = math.hypot(dx, dy) or 1.0
                if d < s.radius:
                    h.x += (dx / d) * 180.0 * dt
                    h.y += (dy / d) * 180.0 * dt
                    self._damage_hostile(h, s.damage_dps * dt, crit=False, source="lightning_aoe")
        self.singularities = [s for s in self.singularities if s.life > 0.0]

    def _update_pickups(self, dt: float) -> None:
        p = self.player
        for pk in self.pickups:
            if not pk.alive:
                continue
            pk.life -= dt
            if pk.life <= 0.0:
                pk.alive = False
                continue
            pk.vx *= math.exp(-4.5 * dt)
            pk.vy *= math.exp(-4.5 * dt)

            dx, dy = p.x - pk.x, p.y - pk.y
            d = math.hypot(dx, dy) or 1.0
            if d < p.magnet_range:
                pull = 560.0 * (1.0 - d / (p.magnet_range * 1.15))
                pk.vx += (dx / d) * pull * dt * 8.0
                pk.vy += (dy / d) * pull * dt * 8.0

            pk.x += pk.vx * dt
            pk.y += pk.vy * dt

            if d < p.radius + 16.0:
                pk.alive = False
                if pk.kind == "exp":
                    p.exp += pk.value * p.exp_mul
                    if not self.attract_mode:
                        self.sound.play_shard(self.combo)
                        if p.exp >= p.exp_next:
                            self._trigger_level_up()
                elif pk.kind == "aetherium":
                    gain = int(pk.value * p.gold_mul)
                    self.aether_earned += gain
                    self.sound.play("ui_hover", 0.65)
                elif pk.kind == "starlight":
                    self.cores_earned += int(pk.value)
                    self.sound.play("level_up", 0.8)
                    self.texts.append(FloatingText(p.x, p.y + 26, "+1 CORE", config.UI_VIOLET, 0.9, 0.9))
                elif pk.kind == "med":
                    p.hp = min(p.max_hp, p.hp + pk.value)
                    self.sound.play("graze", 0.7)
                    self.texts.append(FloatingText(p.x, p.y + 24, f"+{int(pk.value)} HP", config.UI_MINT, 0.7, 0.7))

        self.pickups = [pk for pk in self.pickups if pk.alive]

    def _roll_card_rarity(self, kind: str) -> str:
        if kind in ("evolution", "fusion", "pact", "boss_sig"):
            return "STANDARD"
        luck = max(0.0, self.player.luck)
        proto_chance = min(0.35, 0.03 + luck * 0.28)
        over_chance = min(0.50, 0.14 + luck * 0.35)
        rv = random.random()
        if rv < proto_chance:
            return "PROTOTYPE"
        if rv < proto_chance + over_chance:
            return "OVERCLOCKED"
        return "STANDARD"

    def _build_draft_cards(self, exclude_ids: set[str] | None = None, from_miniboss: bool = False) -> list[dict]:
        p = self.player
        luck = max(0.0, p.luck)
        excl = exclude_ids or set()
        defeated_bosses = set(self.save_data.get("codex", {}).get("bosses_defeated", []))
        cards: list[dict] = []

        # 1. Eligible Dual-Weapon Fusions (Wave 4)
        for fid, fus in DUAL_FUSIONS.items():
            if fid not in p.evolutions and fid not in excl and p.upgrades.get(fus["weapon_a"], 0) >= 3 and p.upgrades.get(fus["weapon_b"], 0) >= 3:
                cards.append({
                    "id": fid, "name": fus["name"], "kind": "fusion", "rarity": "PROTOTYPE",
                    "next_lv": "FUSION", "short": fus["short"],
                    "pair_label": f"{UPGRADES[fus['weapon_a']]['name']} + {UPGRADES[fus['weapon_b']]['name']}",
                })

        # 2. Eligible Standard Evolutions
        for eid, evo in EVOLUTIONS.items():
            if eid not in p.evolutions and eid not in excl and p.upgrades.get(evo["weapon"], 0) >= 3 and p.upgrades.get(evo["passive"], 0) >= 1:
                cards.append({
                    "id": eid, "name": evo["name"], "kind": "evolution", "rarity": "PROTOTYPE",
                    "next_lv": "MAX", "short": evo["short"], "pair_label": "EVOLVED",
                })

        # 3. Eligible Modules with 10-Module Build Cap + Super-Rare MYTHIC Gate (Gravity Tether)!
        at_mod_cap = len(p.upgrades) >= 10
        normal_pool: list[dict] = []
        mythic_pool: list[dict] = []
        pact_pool: list[dict] = []
        boss_sig_pool: list[dict] = []
        for uid, u in UPGRADES.items():
            if uid in p.banished_modules or uid in excl:
                continue
            if p.upgrades.get(uid, 0) >= u["max_lv"]:
                continue
            # Enforce 10-module build cap: once you own 10 unique modules, only upgrade owned ones!
            if at_mod_cap and uid not in p.upgrades:
                continue
            if u["kind"] == "boss_sig":
                if u.get("boss_req") in defeated_bosses:
                    boss_sig_pool.append(u)
            elif u["kind"] == "pact":
                pact_pool.append(u)
            elif u.get("mythic") and uid not in p.upgrades:
                mythic_pool.append(u)
            else:
                normal_pool.append(u)

        random.shuffle(normal_pool)
        random.shuffle(mythic_pool)
        random.shuffle(pact_pool)
        random.shuffle(boss_sig_pool)

        chosen: list[dict] = []
        # Super-Rare MYTHIC roll (~5% base + small luck scaling) for unowned Mythic weapons like Gravity Tether
        if len(cards) + len(chosen) < 3 and mythic_pool and random.random() < min(0.11, 0.045 + luck * 0.05):
            chosen.append(mythic_pool.pop())
        # Boss Signature: 55% trophy roll on Mini-Boss kill; otherwise ONLY Orbit 3+ at rare 3%..9% (max 1 per run)
        if len(cards) + len(chosen) < 3 and boss_sig_pool:
            if from_miniboss and random.random() < 0.55:
                chosen.append(boss_sig_pool.pop())
            elif (not from_miniboss) and self.dungeon.orbit >= 3 and self.boss_sigs_drafted < 1 and random.random() < min(0.09, 0.03 + luck * 0.04):
                chosen.append(boss_sig_pool.pop())
        # Rare Risk/Reward Pact roll (8% base + 12% of Luck, max 1 per draft)
        if len(cards) + len(chosen) < 3 and pact_pool and random.random() < min(0.28, 0.08 + luck * 0.12):
            chosen.append(pact_pool.pop())

        for u in normal_pool:
            if len(cards) + len(chosen) >= 3:
                break
            chosen.append(u)
        for u in pact_pool:
            if len(cards) + len(chosen) >= 3:
                break
            chosen.append(u)

        random.shuffle(chosen)
        for u in chosen:
            if len(cards) >= 3:
                break
            pair_u = UPGRADES.get(u.get("pair", ""))
            rarity = "MYTHIC" if u.get("mythic") else self._roll_card_rarity(u["kind"])
            pair_lbl = pair_u["name"] if pair_u else ("BOSS SIGNATURE" if u["kind"] == "boss_sig" else ("RISK / REWARD PACT" if u["kind"] == "pact" else ""))
            cards.append({
                "id": u["id"], "name": u["name"], "kind": u["kind"], "rarity": rarity,
                "next_lv": p.upgrades.get(u["id"], 0) + 1,
                "short": u["short"],
                "pair_label": pair_lbl,
            })
        return cards[:3]

    def _trigger_level_up(self) -> None:
        p = self.player
        p.exp -= p.exp_next
        p.level += 1
        p.exp_next = int(p.exp_next * 1.35 + 28)
        self.sound.play("level_up", 0.9)
        cards = self._build_draft_cards()
        if cards:
            self.pending_draft = cards

    def reroll_draft(self) -> None:
        p = self.player
        if not self.pending_draft or p.draft_rerolls <= 0:
            return
        p.draft_rerolls -= 1
        prev_ids = {c["id"] for c in self.pending_draft}
        new_cards = self._build_draft_cards(exclude_ids=prev_ids)
        if not new_cards:
            new_cards = self._build_draft_cards()
        self.pending_draft = new_cards
        self.sound.play("ui_click", 0.85)

    def banish_draft_card(self, idx: int) -> None:
        p = self.player
        if not self.pending_draft or p.draft_banishes <= 0 or idx < 0 or idx >= len(self.pending_draft):
            return
        card = self.pending_draft[idx]
        if card["kind"] in ("evolution", "fusion"):
            return
        p.draft_banishes -= 1
        p.banished_modules.add(card["id"])
        cur_ids = {c["id"] for c in self.pending_draft}
        repl = self._build_draft_cards(exclude_ids=cur_ids)
        if repl:
            self.pending_draft[idx] = repl[0]
        else:
            self.pending_draft.pop(idx)
        self.sound.play("ui_click", 0.80)

    def apply_draft_choice(self, idx: int) -> None:
        if not self.pending_draft or idx < 0 or idx >= len(self.pending_draft):
            return
        card = self.pending_draft[idx]
        p = self.player
        cid = card["id"]
        rarity = card.get("rarity", "STANDARD")
        if card["kind"] in ("evolution", "fusion"):
            p.evolutions.add(cid)
            evos = self.save_data.setdefault("codex", {}).setdefault("evolutions_discovered", [])
            if cid not in evos:
                evos.append(cid)
            tag = "DUAL FUSION" if card["kind"] == "fusion" else "EVOLVED"
            self._show_banner(f"{tag}: {card['name']}", config.UI_GOLD, 2.4)
        else:
            p.upgrades[cid] = p.upgrades.get(cid, 0) + 1
            if card.get("kind") == "boss_sig":
                self.boss_sigs_drafted += 1
            # Balanced additive-style damage boost (prevents exponential 40,000+ one-shot inflation!)
            base_d = max(14.0, compute_meta_bonuses(self.save_data)["damage"])
            dmg_cap = base_d * 4.2
            def _boost_dmg(pct: float) -> None:
                p.damage = min(dmg_cap, p.damage + base_d * pct)

            if rarity == "OVERCLOCKED":
                _boost_dmg(0.05)
                p.crit_chance = min(0.85, p.crit_chance + 0.03)
            elif rarity in ("PROTOTYPE", "MYTHIC"):
                _boost_dmg(0.09)
                p.crit_chance = min(0.85, p.crit_chance + 0.05)
                p.max_hp += 15.0
                p.hp = min(p.max_hp, p.hp + 15.0)

            if cid == "crit_optics":
                p.crit_chance = min(0.85, p.crit_chance + 0.08)
                p.crit_mult = min(3.2, p.crit_mult + 0.18)
            elif cid == "phase_thrusters":
                p.speed = min(620.0, p.speed * 1.08)
                p.dash_cd_max = max(0.48, p.dash_cd_max * 0.88)
            elif cid == "gravity_core":
                p.aoe_mul = min(2.4, p.aoe_mul + 0.18)
                p.ability_pwr = min(2.4, p.ability_pwr + 0.12)
            elif cid == "shield_matrix":
                p.max_hp += 25.0
                p.hp = min(p.max_hp, p.hp + 25.0)
                p.shield = max(1, p.shield)
            elif cid == "vampiric_siphon":
                p.life_steal = min(0.10, p.life_steal + 0.012)
                _boost_dmg(0.05)
            elif cid == "chrono_coil":
                p.ult_charge_mul = min(2.8, p.ult_charge_mul + 0.16)
            elif cid == "echo_matrix":
                _boost_dmg(0.07)
                p.pierce = min(6, p.pierce + 1)
            elif cid == "thermal_core":
                p.dot_mul = min(2.8, p.dot_mul + 0.22)
                _boost_dmg(0.06)
            elif cid == "kinetic_coil":
                p.knockback_mul = min(2.4, p.knockback_mul + 0.22)
                _boost_dmg(0.07)
            elif cid == "vector_lens":
                p.extra_bounces = min(6, p.extra_bounces + 1)
                p.crit_chance = min(0.85, p.crit_chance + 0.06)
            elif cid == "singularity_lens":
                p.boss_dmg_mul = min(2.2, p.boss_dmg_mul + 0.12)
                p.aoe_mul = min(2.4, p.aoe_mul + 0.10)
            elif cid == "targeting_array":
                p.subweapon_cd_mul = max(0.50, p.subweapon_cd_mul * 0.91)
                p.crit_chance = min(0.85, p.crit_chance + 0.05)
            elif cid == "hive_protocol":
                p.dot_mul = min(2.8, p.dot_mul + 0.18)
                p.ability_pwr = min(2.4, p.ability_pwr + 0.10)
            elif cid == "pact_glass_overdrive":
                _boost_dmg(0.24)
                p.max_hp = max(40.0, p.max_hp * 0.86)
                p.hp = min(p.hp, p.max_hp)
            elif cid == "pact_blood_forge":
                p.crit_chance = min(0.85, p.crit_chance + 0.12)
                p.max_hp = max(40.0, p.max_hp - 12.0)
                p.hp = min(p.hp, p.max_hp)
        self.pending_draft = None
        self.save_active_run_checkpoint()
        self.sound.play("ui_click", 0.9)

    def apply_team_buff(self, idx: int) -> None:
        if not self.pending_team_buff or idx < 0 or idx >= len(self.pending_team_buff):
            return
        b = self.pending_team_buff[idx]
        bid = b["id"]
        p = self.player
        base_d = max(14.0, compute_meta_bonuses(self.save_data)["damage"])
        dmg_cap = base_d * 3.8
        cm = self._coop_buff_mul()  # Attenuated in 2P-4P Co-Op so squadron-wide buffs stay balanced!
        if bid == "tb_big_shots":
            self.team_bullet_size_mul = min(2.0, self.team_bullet_size_mul + 0.20 * cm)
            p.damage = min(dmg_cap, p.damage + base_d * 0.06 * cm)
        elif bid == "tb_hyper_rof":
            p.fire_rate = min(13.0, p.fire_rate * (1.0 + 0.10 * cm))
        elif bid == "tb_fast_proj":
            self.team_bullet_spd_mul = min(1.85, self.team_bullet_spd_mul + 0.20 * cm)
            p.pierce = min(6, p.pierce + 1)
        elif bid == "tb_aegis_wave":
            p.shield = min(5, p.shield + 1)
            hp_gain = round(38.0 * cm, 1)
            p.max_hp = min(1250.0, p.max_hp + hp_gain)
            p.hp = min(p.max_hp, p.hp + hp_gain)
        elif bid == "tb_crit_surge":
            p.crit_chance = min(0.85, p.crit_chance + 0.07 * cm)
            p.crit_mult = min(3.0, p.crit_mult + 0.16 * cm)
        elif bid == "mtb_nova_core":
            p.damage = min(dmg_cap, p.damage + base_d * 0.08 * cm)
            p.pierce = min(6, p.pierce + 1)
            p.hp = min(p.max_hp, p.hp + p.max_hp * 0.25 * cm)
        elif bid == "mtb_chrono_flux":
            p.fire_rate = min(13.0, p.fire_rate * (1.0 + 0.10 * cm))
            p.dash_cd_max = max(0.45, p.dash_cd_max * (1.0 - 0.14 * cm))
            p.ult_charge_mul = min(2.6, p.ult_charge_mul + 0.15 * cm)
        elif bid == "mtb_immortal":
            hp_gain = round(55.0 * cm, 1)
            p.max_hp = min(1250.0, p.max_hp + hp_gain)
            p.hp = min(p.max_hp, p.hp + hp_gain)
            p.shield = min(5, p.shield + 1)
            p.armor = min(0.62, p.armor + 0.06 * cm)
        elif bid == "mtb_phantom":
            p.speed = min(620.0, p.speed * (1.0 + 0.12 * cm))
            p.dash_cd_max = max(0.42, p.dash_cd_max * (1.0 - 0.16 * cm))
            p.shield = min(5, p.shield + 1)
        elif bid == "mtb_precision":
            p.crit_chance = min(0.85, p.crit_chance + 0.08 * cm)
            p.crit_mult = min(3.1, p.crit_mult + 0.20 * cm)
            p.pierce = min(6, p.pierce + 1)
        elif bid == "mtb_siphon":
            p.life_steal = min(0.11, p.life_steal + 0.015 * cm)
            p.room_heal += max(6, int(round(12 * cm)))
            hp_gain = round(40.0 * cm, 1)
            p.max_hp = min(1250.0, p.max_hp + hp_gain)
            p.hp = min(p.max_hp, p.hp + hp_gain)
        elif bid == "mtb_cataclysm":
            p.aoe_mul = min(2.4, p.aoe_mul + 0.16 * cm)
            p.ability_pwr = min(2.3, p.ability_pwr + 0.14 * cm)
            p.dot_mul = min(2.7, p.dot_mul + 0.14 * cm)
        elif bid == "mtb_ricochet":
            p.extra_bounces = min(6, p.extra_bounces + 1)
            self.team_bullet_spd_mul = min(1.9, self.team_bullet_spd_mul + 0.16 * cm)
            p.pierce = min(6, p.pierce + 1)
        elif bid == "mtb_vanguard":
            p.boss_dmg_mul = min(2.1, p.boss_dmg_mul + 0.12 * cm)
            p.vent_pwr = min(2.4, p.vent_pwr + 0.15 * cm)
            p.shield = min(5, p.shield + 1)
        self.pending_team_buff = None
        self.save_active_run_checkpoint()
        self.sound.play("level_up", 0.92)
        self._show_banner(f"SQUADRON BUFF: {b['name']}", b["col"], 2.2)

    def _check_room_clear_and_portals(self, dt: float) -> None:
        if self.attract_mode:
            return
        if self.endless_mode:
            if not self.enemies and not self._all_bosses():
                if self.endless_room_waves:
                    if self.pending_wave_delay <= 0.0:
                        self.pending_wave_delay = 0.65
                        self._show_banner("REINFORCEMENTS INCOMING!", config.UI_ORANGE, 0.9)
                    else:
                        self.pending_wave_delay -= dt
                        if self.pending_wave_delay <= 0.0:
                            nxt_wave = self.endless_room_waves.pop(0)
                            for kind in nxt_wave:
                                self._spawn_enemy(kind, edge_spawn=True)
                            self.sound.play("boss_warn", 0.55)
                    return
                if self.endless_room_active:
                    self.endless_room_active = False
                    diff_coin = (0.35, 0.55, 0.85, 1.15)[min(3, max(0, self.difficulty_idx))]
                    mod_coin = 1.0 + len(self.active_modifiers) * 0.12
                    self.aether_earned += max(3, int((14 + self.endless_loop * 6) * self.player.gold_mul * diff_coin * mod_coin))
                    if self.player.room_heal > 0:
                        rheal = self.player.room_heal * self._diff_spec().get("heal_mul", 0.90)
                        self.player.hp = min(self.player.max_hp, self.player.hp + rheal)
                    self.endless_phase = 1
                    self.endless_wave_delay = 1.2
                    self.pending_draft = self._build_draft_cards()
                    self.save_active_run_checkpoint()
                    self.sound.play("graze", 0.85)
                    self._show_banner(f"ROOM CLEARED  —  VANGUARD SEMI-BOSS INCOMING", config.UI_MINT, 2.0)
                    return
                if self.endless_wave_delay > 0.0:
                    self.endless_wave_delay -= dt
                else:
                    self._spawn_endless_wave()
            return
        if self.is_open_boss_arena:
            return
        room = self.dungeon.current_room
        if not room.cleared and not self.enemies and not self._all_bosses():
            if room.waves:
                if self.pending_wave_delay <= 0.0:
                    self.pending_wave_delay = 0.65
                    self._show_banner("REINFORCEMENTS INCOMING!", config.UI_ORANGE, 0.9)
                else:
                    self.pending_wave_delay -= dt
                    if self.pending_wave_delay <= 0.0:
                        nxt_wave = list(room.waves.pop(0))
                        if self.sovereign_hunt_mode and self.hunt_loop > 1 and nxt_wave:
                            hunt_mul = 2 ** (self.hunt_loop - 1)
                            target_cnt = min(28, len(nxt_wave) * hunt_mul)
                            if target_cnt > len(nxt_wave):
                                nxt_wave.extend(random.choices(nxt_wave, k=target_cnt - len(nxt_wave)))
                        for kind in nxt_wave:
                            self._spawn_enemy(kind, edge_spawn=True)
                        self.sound.play("boss_warn", 0.55)
                return
            room.cleared = True
            self.aether_earned += int(8 * self.player.gold_mul)
            if self.player.room_heal > 0:
                rheal = self.player.room_heal * self._diff_spec().get("heal_mul", 0.90)
                self.player.hp = min(self.player.max_hp, self.player.hp + rheal)
            if room.room_type == "WARP_EXIT" and self.dungeon.orbit < self.dungeon.total_orbits:
                self.orbit_portal_active = True
                self.portal_lock_timer = 0.85
                self._show_banner(f"WARP GATE OPEN  —  ENTER CENTER FOR ORBIT {self.dungeon.sector_idx + 1}-{self.dungeon.orbit + 1}", config.UI_GOLD, 2.6)
            elif room.room_type == "ELITE" and not self.player.hull_mutator:
                self.room_pedestal = {"kind": "mutator", "x": 0.0, "y": 0.0, "used": False}
                self._show_banner("ELITE CLEARED  -  APPROACH CENTER PEDESTAL TO EVOLVE HULL", config.UI_GOLD, 2.4)
            else:
                self._show_banner("PORTALS OPEN", config.UI_MINT, 1.5)
            self.sound.play("graze", 0.85)

        if self.room_pedestal is not None and (not self.room_pedestal["used"]) and self.portal_lock_timer <= 0.0:
            if math.hypot(self.player.x - self.room_pedestal["x"], self.player.y - self.room_pedestal["y"]) < 56.0:
                self.room_pedestal["used"] = True
                if self.room_pedestal["kind"] == "mutator":
                    self.pending_mutator = list(HULL_MUTATORS.values())
                else:
                    self.pending_anomaly = dict(self.room_pedestal["shrine"])
                self.sound.play("level_up", 0.88)
                return

        if self.orbit_portal_active and self.portal_lock_timer <= 0.0:
            if math.hypot(self.player.x, self.player.y) < 58.0:
                self._advance_orbit()
                return

        if room.cleared and self.portal_lock_timer <= 0.0:
            for dname in room.doors:
                px, py = _door_portal_pos(dname)
                if math.hypot(self.player.x - px, self.player.y - py) < 52.0:
                    self._enter_room(dname)
                    break

    def _spawn_room_hazards(self) -> None:
        """Spawn planet-specific neon vector hazards: destructible cover pylons, explosive barrels, gravity wells."""
        self.hazards.clear()
        sid = self.dungeon.sector_idx
        rng = self.dungeon.rng
        positions = [(-260.0, 140.0), (260.0, 140.0), (-260.0, -140.0), (260.0, -140.0), (0.0, 0.0)]
        rng.shuffle(positions)
        if sid % 3 == 0:
            for hx, hy in positions[:3]:
                self.hazards.append(ArenaHazard(hx, hy, "crystal_pylon", 95.0, 95.0, 26.0, 0.0, (0.35, 1.9, 2.4)))
        elif sid % 3 == 1:
            for hx, hy in positions[:3]:
                self.hazards.append(ArenaHazard(hx, hy, "plasma_barrel", 42.0, 42.0, 22.0, 0.0, (2.5, 0.9, 0.3)))
        else:
            for hx, hy in positions[:2]:
                self.hazards.append(ArenaHazard(hx, hy, "grav_well", 9999.0, 9999.0, 34.0, 0.0, (1.7, 0.65, 2.7)))
            hx, hy = positions[2]
            self.hazards.append(ArenaHazard(hx, hy, "plasma_barrel", 42.0, 42.0, 22.0, 0.0, (2.5, 0.9, 0.3)))

    def _update_hazards(self, dt: float) -> None:
        p = self.player
        for hz in self.hazards:
            if not hz.alive:
                continue
            hz.timer += dt
            if hz.kind == "grav_well":
                # Gentle orbital pull on player & enemies within 230px
                for ent in [p, *self.enemies]:
                    dx, dy = hz.x - ent.x, hz.y - ent.y
                    d = math.hypot(dx, dy)
                    if 28.0 < d < 230.0:
                        pull = (1.0 - d / 230.0) * 140.0 * dt
                        ent.x += (dx / d) * pull
                        ent.y += (dy / d) * pull
                continue
            # Bullet collisions with destructible crystal pylons & explosive plasma barrels
            for bl in self.bullets:
                if not bl.alive:
                    continue
                if math.hypot(bl.x - hz.x, bl.y - hz.y) < hz.radius + bl.radius:
                    bl.alive = False
                    hz.hp -= bl.damage if bl.friendly else 12.0
                    if hz.hp <= 0.0:
                        hz.alive = False
                        if hz.kind == "plasma_barrel":
                            self._radial_explosion(hz.x, hz.y, 215.0, p.damage * 4.5, (2.6, 1.1, 0.35))
                            self.cam.add_shockwave(hz.x, hz.y, 0.06, 1.5)
                            self.cam.add_shake(7.5)
                            self.sound.play("kill_heavy", 0.7)
                            self.texts.append(FloatingText(hz.x, hz.y + 20, "PLASMA BLAST!", config.UI_ORANGE, 0.75, 0.75))
                        else:
                            self.r.particles.burst(hz.x, hz.y, hz.col, count=22, speed_min=70, speed_max=260, size=8.0, life=0.45, shape=3.0)
                            self.pickups.append(Pickup(hz.x, hz.y, 0.0, 0.0, "aetherium", 10.0))
                        break
        self.hazards = [hz for hz in self.hazards if hz.alive]

    def resolve_anomaly(self, choice_idx: int) -> None:
        if not self.pending_anomaly:
            return
        p = self.player
        aid = self.pending_anomaly["id"]
        if choice_idx == 0:
            if aid == "blood_catalyst":
                p.hp = max(15.0, p.hp - p.max_hp * 0.25)
                p.damage *= 1.35
                p.crit_chance += 0.12
                self._show_banner("BLOOD CATALYST: +35% DMG", config.UI_CRIMSON, 2.0)
            elif aid == "chrono_gamble":
                p.shield = 0
                p.speed *= 1.18
                p.dash_cd_max = max(0.45, p.dash_cd_max * 0.75)
                p.vent_pwr += 0.45
                self._show_banner("CHRONO SURGE: +18% SPD & VENT", config.UI_CYAN, 2.0)
            elif aid == "void_forge":
                p.max_hp = max(50.0, p.max_hp - 25.0)
                p.hp = min(p.hp, p.max_hp)
                p.multishot += 1
                p.pierce += 1
                self._show_banner("VOID FORGE: +1 STREAM & PIERCE", config.UI_VIOLET, 2.0)
        else:
            p.hp = min(p.max_hp, p.hp + p.max_hp * 0.35)
            self.aether_earned += int(35 * p.gold_mul)
            self._show_banner("SHRINE HARVESTED: +HP & AETHER", config.UI_MINT, 1.8)
        self.pending_anomaly = None
        self.sound.play("level_up", 0.85)

    def apply_hull_mutator(self, mut_id: str) -> None:
        if mut_id not in HULL_MUTATORS:
            self.pending_mutator = None
            return
        p = self.player
        p.hull_mutator = mut_id
        if mut_id == "interceptor_wings":
            p.speed *= 1.16
            p.dash_cd_max = max(0.45, p.dash_cd_max * 0.80)
        elif mut_id == "halo_fortress":
            p.max_hp += 40.0
            p.hp = min(p.max_hp, p.hp + 40.0)
            p.shield = max(p.shield, 2)
        elif mut_id == "phase_phantom":
            p.crit_chance += 0.10
            p.pierce += 1
        self.pending_mutator = None
        self.cam.add_shockwave(p.x, p.y, 0.08, 1.9)
        self.sound.play("level_up", 0.95)
        self._show_banner(f"HULL EVOLVED: {HULL_MUTATORS[mut_id]['name']}", HULL_MUTATORS[mut_id]["col"], 2.4)

    def _finish_run(self, victory: bool) -> None:
        self.run_over = True
        self.run_victory = victory
        # Sector Rank (S / A / B / C)
        if victory:
            if self.player.hits_taken <= 2 and (self.player.max_combo >= 10 or self.ascension_heat >= 2):
                self.run_rank = "S"
            elif self.player.hits_taken <= 5:
                self.run_rank = "A"
            else:
                self.run_rank = "B"
        else:
            self.run_rank = "C"

        diff = self._diff_spec()
        if self.endless_mode:
            self.save_data["endless_best_wave"] = max(self.save_data.get("endless_best_wave", 0), self.endless_wave)
            self.save_data["endless_best_loop"] = max(self.save_data.get("endless_best_loop", 0), self.endless_loop)
            self.save_data["endless_best_bosses"] = max(self.save_data.get("endless_best_bosses", 0), self.endless_bosses_slain)
        elif self.sovereign_hunt_mode:
            if victory:
                self.save_data["hunt_clears"] = self.save_data.get("hunt_clears", 0) + 1
                prev_best = float(self.save_data.get("hunt_best_time", 0.0))
                if prev_best <= 0.0 or self.run_time < prev_best:
                    self.save_data["hunt_best_time"] = round(self.run_time, 1)
                self.shards_earned += max(4, int(round(10 * self._shard_multiplier())))
                self.cores_earned += 2
                edrops = roll_exo_rig_boss_drops(self.save_data, "boss_archivist", self.difficulty_idx, mode="hunt")
                if edrops:
                    self.exo_drops_earned.extend(edrops)
        elif victory:
            rank_mul = 1.35 if self.run_rank == "S" else (1.15 if self.run_rank == "A" else 1.0)
            heat_mul = 1.0 + self.ascension_heat * 0.20
            # Economy Rebalance: 0.45x base reward scaled by Difficulty Tier reward multiplier!
            self.aether_earned += int(self.sector["reward_gold"] * 0.45 * rank_mul * heat_mul * diff["rew_mul"])
            self.cores_earned += self.sector["reward_cores"] + (1 if self.ascension_heat >= 3 else 0)
            cleared = self.save_data.setdefault("cleared_sectors", [])
            was_p10_cleared_before = 9 in cleared
            if self.sector["id"] not in cleared:
                cleared.append(self.sector["id"])
            unlocked = self.save_data.setdefault("unlocked_sectors", [0])
            nxt = self.sector["id"] + 1
            if nxt < len(SECTORS) and nxt not in unlocked:
                unlocked.append(nxt)
            if self.sector["id"] >= len(SECTORS) - 1:
                self.save_data["endless_unlocked"] = True
            bosses = self.save_data.setdefault("codex", {}).setdefault("bosses_defeated", [])
            if self.sector["boss_id"] not in bosses:
                bosses.append(self.sector["boss_id"])
            # Roll Exo-Rig Boss Drops ONLY if Planet 10 was already cleared!
            if was_p10_cleared_before:
                edrops = roll_exo_rig_boss_drops(self.save_data, self.sector["boss_id"], self.difficulty_idx, mode="campaign")
                if edrops:
                    self.exo_drops_earned.extend(edrops)

        if self.daily_mode and self.daily_date:
            db = self.save_data.setdefault("daily_best", {})
            db[self.daily_date] = max(db.get(self.daily_date, 0), self.score)

        self.save_data["aetherium"] = self.save_data.get("aetherium", 0) + self.aether_earned
        self.save_data["starlight_cores"] = self.save_data.get("starlight_cores", 0) + self.cores_earned
        self.save_data["sovereign_shards"] = self.save_data.get("sovereign_shards", 0) + self.shards_earned
        self.save_data["total_runs"] = self.save_data.get("total_runs", 0) + 1
        self.save_data["best_score"] = max(self.save_data.get("best_score", 0), self.score)
        self.ai_report = self.ai.commit_run()
        hist = self.save_data.setdefault("run_history", [])
        ship_name = SHIPS.get(self.player.ship_id, {}).get("name", self.player.ship_id)
        top_mods = sorted(self.player.upgrades.items(), key=lambda kv: kv[1], reverse=True)[:4]
        mode_label = "ENDLESS ABYSS" if self.endless_mode else ("SOVEREIGN HUNT" if self.sovereign_hunt_mode else f"{self.sector['name']} ({diff['name']})")
        orbit_lbl = f"LOOP {self.endless_loop}" if self.endless_mode else (f"HUNT L{self.hunt_loop} {min(5, self.hunt_stage)}/5" if self.sovereign_hunt_mode else self.dungeon.orbit_code)
        hist.insert(0, {
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "sector": mode_label,
            "ship": ship_name,
            "victory": bool(victory),
            "rank": self.run_rank,
            "score": int(self.score),
            "kills": int(self.kills),
            "orbit": orbit_lbl,
            "run_time": round(self.run_time, 1),
            "boss_time": round(self.boss_kill_time, 1) if victory and self.boss_kill_time > 0 else 0.0,
            "heat": int(self.ascension_heat),
            "modules": [f"{UPGRADES.get(k, {}).get('name', k)} L{v}" for k, v in top_mods],
        })
        del hist[30:]
        self._evaluate_achievements(victory)
        self.save_data.pop("active_run", None)
        config.write_save_data(self.save_data)

    # -----------------------------------------------------------------------
    # ENDLESS EXTRACTION & CRASH / EXIT AUTO-SAVE CHECKPOINT SYSTEM
    # -----------------------------------------------------------------------
    def extract_endless(self) -> None:
        """Cleanly end an Endless Abyss run and bank all earned rewards & records."""
        if self.endless_mode and not self.run_over:
            self._finish_run(victory=True)

    def export_run_state(self) -> dict | None:
        """Serialize complete active run state for crash/exit recovery (Campaign, Endless, or Hunt)."""
        if self.attract_mode or self.run_over:
            return None
        p = self.player
        mode = "endless" if self.endless_mode else ("hunt" if self.sovereign_hunt_mode else "campaign")
        return {
            "version": 1,
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "mode": mode,
            "sector_idx": int(self.dungeon.sector_idx),
            "orbit": int(self.dungeon.orbit),
            "current_coord": list(self.dungeon.current_coord),
            "difficulty_idx": int(self.difficulty_idx),
            "ascension_heat": int(self.ascension_heat),
            "active_modifiers": sorted(list(self.active_modifiers)),
            "coop_players": int(self.coop_players),
            "daily_mode": bool(self.daily_mode),
            "daily_date": str(self.daily_date),
            "endless_loop": int(self.endless_loop),
            "endless_phase": int(self.endless_phase),
            "endless_boss_idx": int(self.endless_boss_idx),
            "endless_wave": int(self.endless_wave),
            "endless_bosses_slain": int(self.endless_bosses_slain),
            "hunt_stage": int(self.hunt_stage),
            "hunt_loop": int(self.hunt_loop),
            "hunt_bosses_slain": int(self.hunt_bosses_slain),
            "run_time": round(float(self.run_time), 2),
            "score": int(self.score),
            "kills": int(self.kills),
            "aether_earned": int(self.aether_earned),
            "cores_earned": int(self.cores_earned),
            "shards_earned": int(self.shards_earned),
            "minibosses_defeated": int(self.minibosses_defeated),
            "boss_sigs_drafted": int(self.boss_sigs_drafted),
            "team_bullet_size_mul": round(float(self.team_bullet_size_mul), 3),
            "team_bullet_spd_mul": round(float(self.team_bullet_spd_mul), 3),
            "player": {
                "ship_id": p.ship_id,
                "hp": round(float(p.hp), 2),
                "max_hp": round(float(p.max_hp), 2),
                "shield": int(p.shield),
                "level": int(p.level),
                "exp": round(float(p.exp), 2),
                "exp_next": round(float(p.exp_next), 2),
                "damage": round(float(p.damage), 3),
                "fire_rate": round(float(p.fire_rate), 3),
                "speed": round(float(p.speed), 2),
                "crit_chance": round(float(p.crit_chance), 4),
                "crit_mult": round(float(p.crit_mult), 3),
                "armor": round(float(p.armor), 4),
                "dash_cd_max": round(float(p.dash_cd_max), 3),
                "ult_charge": round(float(p.ult_charge), 2),
                "ult_charge_mul": round(float(p.ult_charge_mul), 3),
                "ability_pwr": round(float(p.ability_pwr), 3),
                "aoe_mul": round(float(p.aoe_mul), 3),
                "dot_mul": round(float(p.dot_mul), 3),
                "knockback_mul": round(float(p.knockback_mul), 3),
                "extra_bounces": int(p.extra_bounces),
                "subweapon_cd_mul": round(float(p.subweapon_cd_mul), 3),
                "boss_dmg_mul": round(float(p.boss_dmg_mul), 3),
                "vent_pwr": round(float(p.vent_pwr), 3),
                "life_steal": round(float(p.life_steal), 4),
                "room_heal": int(p.room_heal),
                "magnet_range": round(float(p.magnet_range), 2),
                "gold_mul": round(float(p.gold_mul), 3),
                "exp_mul": round(float(p.exp_mul), 3),
                "pierce": int(p.pierce),
                "multishot": int(p.multishot),
                "luck": round(float(p.luck), 3),
                "combo_bonus": round(float(p.combo_bonus), 3),
                "hits_taken": int(p.hits_taken),
                "max_combo": int(p.max_combo),
                "upgrades": dict(p.upgrades),
                "evolutions": sorted(list(p.evolutions)),
                "banished": sorted(list(p.banished_modules)),
                "hull_mutator": p.hull_mutator,
                "draft_rerolls": int(p.draft_rerolls),
                "draft_banishes": int(p.draft_banishes),
                "exo_active": bool(p.exo_active),
                "exo_broken": bool(p.exo_broken),
                "exo_hp": round(float(p.exo_hp), 2),
                "exo_max_hp": round(float(p.exo_max_hp), 2),
            },
        }

    def save_active_run_checkpoint(self) -> None:
        state = self.export_run_state()
        if state is not None:
            self.save_data["active_run"] = state
            config.write_save_data(self.save_data)

    def clear_active_run_checkpoint(self) -> None:
        if "active_run" in self.save_data:
            self.save_data.pop("active_run", None)
            config.write_save_data(self.save_data)

    def resume_from_checkpoint(self, state: dict, coop_session: object | None = None) -> bool:
        """Restore a previously auto-saved Campaign, Endless, or Sovereign Hunt adventure."""
        if not isinstance(state, dict) or "player" not in state:
            return False
        mode = state.get("mode", "campaign")
        mods = set(state.get("active_modifiers", []))
        diff_i = int(state.get("difficulty_idx", 0))
        heat = int(state.get("ascension_heat", 0))
        coop_n = max(1, min(4, int(state.get("coop_players", 1))))

        if mode == "endless":
            self.start_endless(ascension_heat=heat, modifiers=mods, coop_players=coop_n, difficulty_idx=diff_i, coop_session=coop_session)
            self.endless_loop = max(1, int(state.get("endless_loop", 1)))
            self.endless_phase = max(0, min(2, int(state.get("endless_phase", 0))))
            self.endless_boss_idx = max(0, min(4, int(state.get("endless_boss_idx", 0))))
            self.endless_wave = max(0, int(state.get("endless_wave", 0)))
            self.endless_bosses_slain = max(0, int(state.get("endless_bosses_slain", 0)))
            self.endless_room_active = False
            self.endless_room_waves = []
            self.endless_wave_delay = 0.6
        elif mode == "hunt":
            self.start_sovereign_hunt(modifiers=mods, coop_players=coop_n, difficulty_idx=diff_i, coop_session=coop_session)
            self.hunt_loop = max(1, int(state.get("hunt_loop", 1)))
            self.hunt_stage = max(0, min(len(self.HUNT_SECTOR_SEQUENCE) - 1, int(state.get("hunt_stage", 0))))
            self.hunt_bosses_slain = max(0, int(state.get("hunt_bosses_slain", 0)))
            sec_i = self.HUNT_SECTOR_SEQUENCE[self.hunt_stage % len(self.HUNT_SECTOR_SEQUENCE)]
            tgt_orbit = max(1, min(5, int(state.get("orbit", 1))))
            self.dungeon = SpaceDungeon(sec_i, orbit=tgt_orbit)
            self.sector = SECTORS[sec_i]
            self.enemies.clear()
            self.boss = None
            self.extra_bosses.clear()
            self.player.x, self.player.y = 0.0, 0.0
        else:
            sec_i = max(0, min(len(SECTORS) - 1, int(state.get("sector_idx", 0))))
            self.start_run(sec_i, ascension_heat=heat, difficulty_idx=diff_i, modifiers=mods, coop_players=coop_n, coop_session=coop_session)
            self.daily_mode = bool(state.get("daily_mode", False))
            self.daily_date = str(state.get("daily_date", ""))
            tgt_orbit = max(1, min(5, int(state.get("orbit", 1))))
            if tgt_orbit != self.dungeon.orbit:
                self.dungeon = SpaceDungeon(sec_i, orbit=tgt_orbit)
            self.enemies.clear()
            self.boss = None
            self.extra_bosses.clear()
            self.player.x, self.player.y = 0.0, 0.0

        # Restore run counters & banked loot
        self.run_time = float(state.get("run_time", 0.0))
        self.score = int(state.get("score", 0))
        self.kills = int(state.get("kills", 0))
        self.aether_earned = int(state.get("aether_earned", 0))
        self.cores_earned = int(state.get("cores_earned", 0))
        self.shards_earned = int(state.get("shards_earned", 0))
        self.minibosses_defeated = int(state.get("minibosses_defeated", 0))
        self.boss_sigs_drafted = int(state.get("boss_sigs_drafted", 0))
        self.team_bullet_size_mul = float(state.get("team_bullet_size_mul", 1.0))
        self.team_bullet_spd_mul = float(state.get("team_bullet_spd_mul", 1.0))

        # Restore full player stats & build
        ps = state["player"]
        p = self.player
        p.ship_id = str(ps.get("ship_id", p.ship_id))
        p.max_hp = max(40.0, float(ps.get("max_hp", p.max_hp)))
        p.hp = max(1.0, min(p.max_hp, float(ps.get("hp", p.max_hp))))
        p.shield = int(ps.get("shield", p.shield))
        p.level = max(1, int(ps.get("level", p.level)))
        p.exp = float(ps.get("exp", 0.0))
        p.exp_next = max(30.0, float(ps.get("exp_next", p.exp_next)))
        p.damage = max(8.0, float(ps.get("damage", p.damage)))
        p.fire_rate = max(1.5, float(ps.get("fire_rate", p.fire_rate)))
        p.speed = max(180.0, float(ps.get("speed", p.speed)))
        p.crit_chance = float(ps.get("crit_chance", p.crit_chance))
        p.crit_mult = float(ps.get("crit_mult", p.crit_mult))
        p.armor = float(ps.get("armor", p.armor))
        p.dash_cd_max = float(ps.get("dash_cd_max", p.dash_cd_max))
        p.ult_charge = float(ps.get("ult_charge", 0.0))
        p.ult_charge_mul = float(ps.get("ult_charge_mul", p.ult_charge_mul))
        p.ability_pwr = float(ps.get("ability_pwr", p.ability_pwr))
        p.aoe_mul = float(ps.get("aoe_mul", p.aoe_mul))
        p.dot_mul = float(ps.get("dot_mul", p.dot_mul))
        p.knockback_mul = float(ps.get("knockback_mul", p.knockback_mul))
        p.extra_bounces = int(ps.get("extra_bounces", p.extra_bounces))
        p.subweapon_cd_mul = float(ps.get("subweapon_cd_mul", p.subweapon_cd_mul))
        p.boss_dmg_mul = float(ps.get("boss_dmg_mul", p.boss_dmg_mul))
        p.vent_pwr = float(ps.get("vent_pwr", p.vent_pwr))
        p.life_steal = float(ps.get("life_steal", p.life_steal))
        p.room_heal = int(ps.get("room_heal", p.room_heal))
        p.magnet_range = float(ps.get("magnet_range", p.magnet_range))
        p.gold_mul = float(ps.get("gold_mul", p.gold_mul))
        p.exp_mul = float(ps.get("exp_mul", p.exp_mul))
        p.pierce = int(ps.get("pierce", p.pierce))
        p.multishot = int(ps.get("multishot", p.multishot))
        p.luck = float(ps.get("luck", p.luck))
        p.combo_bonus = float(ps.get("combo_bonus", p.combo_bonus))
        p.hits_taken = int(ps.get("hits_taken", 0))
        p.max_combo = int(ps.get("max_combo", 0))
        p.upgrades = {str(k): int(v) for k, v in ps.get("upgrades", {}).items()}
        p.evolutions = set(ps.get("evolutions", []))
        p.banished_modules = set(ps.get("banished", []))
        p.hull_mutator = ps.get("hull_mutator", None)
        p.draft_rerolls = int(ps.get("draft_rerolls", 2))
        p.draft_banishes = int(ps.get("draft_banishes", 2))
        p.exo_active = bool(ps.get("exo_active", False))
        p.exo_broken = bool(ps.get("exo_broken", False))
        p.exo_hp = float(ps.get("exo_hp", 0.0))
        p.exo_max_hp = float(ps.get("exo_max_hp", 0.0))
        self._show_banner("ADVENTURE RESUMED!", config.UI_MINT, 2.4)
        return True

    def _evaluate_achievements(self, victory: bool) -> None:
        unlocked = set(self.save_data.setdefault("achievements", []))
        cleared = set(self.save_data.get("cleared_sectors", []))
        owned = self.save_data.get("owned_ships", {})
        checks = {
            "first_blood":      victory and not self.endless_mode,
            "vanguard_slayer":  self.minibosses_defeated > 0,
            "untouchable":      victory and self.run_rank == "S",
            "boss_speedrun":    victory and self.boss_kill_time > 0.0 and self.boss_kill_time <= 45.0,
            "evolutionist":     len(self.player.evolutions) > 0,
            "counter_breaker":  victory and bool(self.active_counter_tag),
            "fleet_commander":  len(owned) >= 6,
            "starforged":       any(int(s.get("stars", 1)) >= 5 for s in owned.values()),
            "heat_survivor":    victory and self.ascension_heat >= 3,
            "sector_conqueror": len(cleared) >= 4,
            "grand_orrery":     len(cleared) >= len(SECTORS),
            "endless_diver":    self.save_data.get("endless_best_loop", 0) >= 2,
        }
        for ach in ACHIEVEMENTS:
            aid = ach["id"]
            if aid not in unlocked and checks.get(aid, False):
                unlocked.add(aid)
                self.save_data["achievements"].append(aid)
                self.save_data["aetherium"] = self.save_data.get("aetherium", 0) + ach["aether"]
                self.save_data["starlight_cores"] = self.save_data.get("starlight_cores", 0) + ach["cores"]
                self.newly_unlocked_achievements.append(ach["name"])

    def _update_texts_and_arcs(self, dt: float) -> None:
        for ft in self.texts:
            ft.life -= dt
            ft.y += 38.0 * dt
        self.texts = [ft for ft in self.texts if ft.life > 0.0]
        self.lightning_arcs = [(x0, y0, x1, y1, t - dt) for (x0, y0, x1, y1, t) in self.lightning_arcs if t - dt > 0.0]
        self.prism_beams = [(x0, y0, x1, y1, t - dt) for (x0, y0, x1, y1, t) in self.prism_beams if t - dt > 0.0]

    def _all_hostiles(self) -> list[Enemy | Boss]:
        out: list[Enemy | Boss] = [e for e in self.enemies if e.alive]
        out.extend(self._all_bosses())
        return out

    def get_gravity_wells(self) -> list[tuple[float, float, float, float]]:
        wells: list[tuple[float, float, float, float]] = []
        for s in self.singularities[:4]:
            wells.append((s.x, s.y, 1.5, s.radius * 1.4))
        if not self.attract_mode and not self.is_open_boss_arena and self.dungeon.current_room.cleared:
            for dname in self.dungeon.current_room.doors:
                px, py = _door_portal_pos(dname)
                wells.append((px, py, 0.95, 220.0))
        for b in self._all_bosses():
            wells.append((b.x, b.y, 1.35 if b.phase >= 2 else 0.95, 340.0))
        return wells[:12]

    # -----------------------------------------------------------------------
    # HDR RENDERING PASS
    # -----------------------------------------------------------------------
    def render(self, show_reticle: bool = True) -> None:
        r = self.r
        t = self.time_sec
        room = self.dungeon.current_room
        open_doors = {} if self.attract_mode else self.dungeon.open_door_types()

        # 1. Chamber walls OR Grand Open-Space Event Horizon Tether Ring!
        if self.is_open_boss_arena:
            if self.boss is not None and self.boss.alive:
                r.glow.add_ring(
                    self.boss.x, self.boss.y, config.BOSS_TETHER_RADIUS, 4.0,
                    config.COL_ENEMY_PRISM if self.boss.phase >= 2 else config.COL_VEX_GOLD,
                    0.35, 96, t * 0.15, t * 0.15 + math.tau,
                )
        else:
            draw_chamber_walls(r, config.ARENA_HALF_W, config.ARENA_HALF_H, self.sector["accent_hdr"], t, open_doors, room.cleared)

        # 2. Color-Coded Warp Portals at open doorways + Distinct Center Next-Orbit Warp Gate!
        if not self.attract_mode and not self.is_open_boss_arena and room.cleared:
            for dname, dest_type in open_doors.items():
                px, py = _door_portal_pos(dname)
                ptheme = {
                    "BOSS": "boss",
                    "MINIBOSS": "miniboss",
                    "TREASURE": "treasure",
                    "ANOMALY": "anomaly",
                    "WARP_EXIT": "next_orbit",
                }.get(dest_type, "normal")
                draw_black_hole_portal(r, px, py, 46.0, t, theme=ptheme, emit_particles=True)
        if not self.attract_mode and self.orbit_portal_active:
            draw_black_hole_portal(r, 0.0, 0.0, 64.0, t * 1.4, theme="next_orbit", emit_particles=True)
        if not self.attract_mode and self.room_pedestal is not None:
            draw_room_pedestal(r, self.room_pedestal["x"], self.room_pedestal["y"], self.room_pedestal["kind"], t, used=self.room_pedestal["used"])

        # 3. Active Eclipse Singularities (Distinct Shattered Eclipse Nova!) & Hazards
        for s in self.singularities:
            draw_eclipse_singularity(r, s.x, s.y, min(72.0, s.radius * 0.46), t * 1.5, emit_particles=True)
        for hz in self.hazards:
            if hz.kind == "crystal_pylon":
                r.glow.add_ring(hz.x, hz.y, hz.radius, 3.2, hz.col, 0.90, 6, t * 0.6, t * 0.6 + math.tau)
                r.solid.add_circle_fill(hz.x, hz.y, hz.radius * 0.55, (0.08, 0.20, 0.28), 0.92, 6)
            elif hz.kind == "plasma_barrel":
                pulse = 1.0 + 0.12 * math.sin(t * 7.0)
                r.glow.add_ring(hz.x, hz.y, hz.radius * pulse, 3.4, hz.col, 0.95, 8, -t * 1.4, -t * 1.4 + math.tau)
                r.glow.add_circle_fill(hz.x, hz.y, hz.radius * 0.46, hz.col, 0.92, 8)
            elif hz.kind == "grav_well":
                r.glow.add_ring(hz.x, hz.y, hz.radius * 1.35, 2.2, hz.col, 0.50, 24, t * 2.2, t * 2.2 + math.tau)
                r.glow.add_ring(hz.x, hz.y, hz.radius * 0.68, 2.8, (2.2, 1.2, 2.9), 0.85, 16, -t * 3.0, -t * 3.0 + math.tau)

        # 4. Friendly Pickups
        for pk in self.pickups:
            draw_pickup(r, pk.x, pk.y, pk.kind, t)

        # 5. Orbiting Sawblades, Pulse Drones, Hull Mutator Aura & Overcharge Halo
        p = self.player
        if p.hull_mutator == "interceptor_wings":
            r.glow.add_ring(p.x, p.y, p.radius + 14.0, 2.4, config.COL_VEX_CORE, 0.72, 3, p.angle, p.angle + math.tau)
        elif p.hull_mutator == "halo_fortress":
            r.glow.add_ring(p.x, p.y, p.radius + 16.0, 2.8, (0.4, 2.4, 1.5), 0.78, 6, t * 1.2, t * 1.2 + math.tau)
        elif p.hull_mutator == "phase_phantom":
            r.glow.add_ring(p.x, p.y, p.radius + 15.0, 2.6, (1.8, 0.7, 2.8), 0.80, 4, -t * 2.4, -t * 2.4 + math.tau)
        if p.overcharge_timer > 0.0:
            r.glow.add_ring(p.x, p.y, p.radius + 22.0, 3.2, config.COL_VEX_GOLD, 0.90, 12, t * 5.0, t * 5.0 + math.tau)
        s_lv = p.upgrades.get("orbit_saw", 0)
        if s_lv > 0:
            is_evo = "evo_vortex" in p.evolutions
            count = 6 if is_evo else (1 + s_lv)
            orbit_r = 128.0 if is_evo else (92.0 + s_lv * 6.0)
            col = config.COL_ALLY_EVO if is_evo else config.COL_ALLY_SAW
            for i in range(count):
                a = self.saw_angle + i * (math.tau / count)
                sx, sy = p.x + math.cos(a) * orbit_r, p.y + math.sin(a) * orbit_r
                r.glow.add_ring(sx, sy, 16.0 if is_evo else 12.0, 3.2, col, 0.95, 6, t * 9.0, t * 9.0 + math.tau)
                r.glow.add_circle_fill(sx, sy, 5.5, col, 0.9, 8)

        d_lv = p.upgrades.get("pulse_drone", 0)
        if d_lv > 0:
            is_evo = "evo_seraph" in p.evolutions
            dcount = 4 if is_evo else min(3, 1 + d_lv // 2)
            for i in range(dcount):
                a = t * 1.9 + i * (math.tau / dcount)
                dx, dy = p.x + math.cos(a) * 68.0, p.y + math.sin(a) * 68.0
                r.solid.add_circle_fill(dx, dy, 8.0, (0.08, 0.14, 0.18), 0.95, 6)
                r.glow.add_ring(dx, dy, 9.0, 2.4, config.COL_ALLY_DRONE, 0.95, 6)

        # 6. Terraria Boss Telegraphs (Ethereal Lances & Sun Dance Warning/Active Beams!)
        for ln in self.lances:
            ex = ln.x0 + ln.dx * ln.length
            ey = ln.y0 + ln.dy * ln.length
            if not ln.fired:
                pulse = 0.35 + 0.55 * (1.0 - ln.warn_timer / max(0.01, ln.max_warn))
                r.glow_line(ln.x0, ln.y0, ex, ey, 2.2, ln.col, pulse)
            else:
                r.glow_line(ln.x0, ln.y0, ex, ey, 14.0, ln.col, 0.95)
                r.glow_line(ln.x0, ln.y0, ex, ey, 5.0, config.COL_ENEMY_CORE, 1.0)

        for b in self._all_bosses():
            # Sun Dance warning & sweeping HDR lasers!
            if b.sun_dance_warn > 0.0:
                for k in range(b.sun_dance_rays):
                    a = b.sun_dance_angle + k * (math.tau / b.sun_dance_rays)
                    r.glow_line(b.x, b.y, b.x + math.cos(a) * 1250.0, b.y + math.sin(a) * 1250.0, 2.4, config.COL_ENEMY_SOLAR, 0.55)
            elif b.sun_dance_timer > 0.0:
                for k in range(b.sun_dance_rays):
                    a = b.sun_dance_angle + k * (math.tau / b.sun_dance_rays)
                    ex, ey = b.x + math.cos(a) * 1250.0, b.y + math.sin(a) * 1250.0
                    col = config.COL_ENEMY_PRISM if k % 2 == 0 else config.COL_ENEMY_SOLAR
                    r.glow_line(b.x, b.y, ex, ey, 16.0, col, 0.92)
                    r.glow_line(b.x, b.y, ex, ey, 5.5, config.COL_ENEMY_CORE, 1.0)
            # Boss dash telegraph lane
            if b.dash_warn_timer > 0.0:
                ang = math.atan2(p.y - b.y, p.x - b.x)
                r.glow_line(b.x, b.y, b.x + math.cos(ang) * 900.0, b.y + math.sin(ang) * 900.0, 4.0, config.COL_ENEMY_TELEGRAPH, 0.72)
            # Boss dash afterimages
            for ax, ay, _, al in b.afterimages:
                r.glow.add_ring(ax, ay, b.radius * 0.92, 2.8, config.COL_ENEMY_PRISM, al * 1.4, 16)
            # Phase Transition aura rings
            if b.phase_trans_timer > 0.0:
                rad = b.radius * (1.2 + (1.65 - b.phase_trans_timer) * 1.6)
                r.glow.add_ring(b.x, b.y, rad, 5.0, config.COL_ENEMY_SOLAR, 0.95, 32)

        # 7. Enemies & Bosses (with custom silhouettes + multi-strand Medic Repair Beams!)
        kind_map = {
            "chaser": "swarmer", "shooter": "striker", "bulwark": "aegis",
            "orbit": "stalker", "siphon": "suppressor", "charger": "mortar",
        }
        mut_map = {"shield": "front_shield", "ground": "grounding"}
        for e in self.enemies:
            if e.heal_target_pos is not None:
                hx, hy = e.heal_target_pos
                r.glow_line(e.x, e.y, hx, hy, 7.2, (0.20, 1.85, 1.15), 0.42)
                r.glow_line(e.x, e.y, hx, hy, 2.6, (0.75, 2.95, 2.15), 0.96)
                r.glow.add_ring(hx, hy, 24.0 + 5.0 * math.sin(t * 11.0), 2.6, (0.45, 2.85, 1.75), 0.88, 16)
                mx, my = (e.x + hx) * 0.5, (e.y + hy) * 0.5
                r.glow.add_circle_fill(mx, my, 4.2 + 1.5 * math.sin(t * 14.0), (0.85, 2.95, 2.25), 0.9, 8)
            v_kind = kind_map.get(e.kind, e.kind)
            v_muts = [mut_map.get(e.mutation, e.mutation)] if e.mutation else None
            draw_enemy(
                r, e.x, e.y, e.angle, e.radius, v_kind, t,
                hit_flash=e.hit_flash, mutations=v_muts,
                hp_ratio=e.hp / max(1.0, e.max_hp),
            )
        b_map = {
            "boss_helios": "helios_warden",
            "boss_leviathan": "cryo_matriarch",
            "boss_kronos": "kronos_titan",
            "boss_seraph": "seraph_sovereign",
        }
        for b in self._all_bosses():
            draw_boss(
                r, b.x, b.y, b.angle, b.radius,
                b_map.get(b.boss_id, b.boss_id), b.phase, t,
                hit_flash=b.hit_flash,
                rainbow_phase=b.rainbow_phase,
            )

        # 8. Player Ship & Interpolated Co-Op Squadmates (+ Attachable Hollow Sovereign Exo-Rig Frame)
        for al in self.coop_allies:
            draw_player_ship(
                r, al.x, al.y, al.angle, al.ship_id, {"hull": 1, "thrusters": 1, "weapons": 1, "core": 1}, t,
                trail_pts=al.trail, shield_alpha=0.0, invuln=False,
                paint_id="default", skin_id="standard", player_slot=(al.slot - 1) % 4, ghost_alpha=1.0,
            )
        draw_player_ship(
            r, p.x, p.y, p.angle, p.ship_id, p.parts, t,
            trail_pts=p.trail, shield_alpha=(0.85 if p.shield > 0 else 0.0), invuln=(p.invuln > 0.0),
            paint_id=p.paint_id, skin_id=p.skin_id, player_slot=0, ghost_alpha=self.ghost_alpha,
        )
        if p.exo_active and not p.exo_broken and p.exo_hp > 0.0:
            draw_exo_rig_frame(
                r, p.x, p.y, p.angle, t,
                integrity_ratio=p.exo_hp / max(1.0, p.exo_max_hp),
                frame_id=p.exo_frame_id,
                wing_id=p.exo_wing_id,
                scale=1.0,
                ghost_alpha=self.ghost_alpha,
            )

        # 9. Bullets (distinct ally streams + Wave 1/5 HDR weapons vs unmistakable enemy projectiles)
        for b in self.bullets:
            ang = math.atan2(b.vy, b.vx)
            if b.friendly:
                if b.kind == "rail":
                    r.glow_line(b.x - math.cos(ang) * 34.0, b.y - math.sin(ang) * 34.0, b.x + math.cos(ang) * 14.0, b.y + math.sin(ang) * 14.0, 5.2, b.col, 0.98)
                elif b.kind in ("mortar", "mine"):
                    r.glow.add_circle_fill(b.x, b.y, b.radius, b.col, 0.95, 12)
                    r.glow.add_ring(b.x, b.y, b.radius * (1.5 + 0.2 * math.sin(t * 10.0)), 2.2, b.col, 0.65, 14)
                elif b.kind == "scythe":
                    r.glow.add_ring(b.x, b.y, b.radius, 3.8, b.col, 0.96, 6, t * 14.0, t * 14.0 + 4.2)
                elif b.kind == "flame":
                    r.glow.add_circle_fill(b.x, b.y, b.radius * (0.7 + 0.5 * (b.life / 0.48)), b.col, 0.78, 8)
                elif b.kind == "flak":
                    r.glow_line(b.x - math.cos(ang) * 10.0, b.y - math.sin(ang) * 10.0, b.x + math.cos(ang) * 5.0, b.y + math.sin(ang) * 5.0, 4.4, b.col, 0.96)
                elif b.kind == "chakram":
                    r.glow.add_ring(b.x, b.y, b.radius, 3.4, b.col, 0.96, 8, t * 18.0, t * 18.0 + math.tau)
                    r.glow.add_circle_fill(b.x, b.y, b.radius * 0.35, (2.7, 2.7, 2.7), 0.92, 6)
                elif b.kind == "nanite":
                    r.glow.add_circle_fill(b.x, b.y, b.radius, b.col, 0.94, 6)
                    r.glow.add_ring(b.x, b.y, b.radius * 1.7, 1.6, b.col, 0.60, 6, t * 10.0, t * 10.0 + math.tau)
                else:
                    r.glow_line(b.x - math.cos(ang) * 14.0, b.y - math.sin(ang) * 14.0, b.x + math.cos(ang) * 6.0, b.y + math.sin(ang) * 6.0, 3.6, b.col, 0.96)
            else:
                if b.kind == "enemy_gigablast":
                    r.glow.add_circle_fill(b.x, b.y, b.radius, config.COL_ENEMY_SOLAR, 0.95, 14)
                    r.glow.add_ring(b.x, b.y, b.radius * 1.45, 2.8, config.COL_ENEMY_BULLET, 0.85, 16)
                elif b.kind == "enemy_mine":
                    pulse = 1.0 + 0.28 * math.sin(t * 13.0)
                    for k in range(4):
                        ma = t * 2.4 + k * (math.pi * 0.5)
                        r.glow.add_line(b.x + math.cos(ma) * b.radius * 0.5, b.y + math.sin(ma) * b.radius * 0.5,
                                        b.x + math.cos(ma) * b.radius * 1.45, b.y + math.sin(ma) * b.radius * 1.45, 2.6, (2.55, 0.42, 0.88), 0.92)
                    r.glow.add_circle_fill(b.x, b.y, b.radius * 0.65, config.COL_ENEMY_SOLAR, 0.95, 8)
                    r.glow.add_ring(b.x, b.y, b.radius * 1.75 * pulse, 2.0, config.COL_ENEMY_BULLET, 0.78, 12)
                else:
                    p_style = "star" if b.kind in ("enemy_star", "enemy_prism") else ("orb" if b.kind == "enemy_orb" else "dart")
                    draw_enemy_projectile(r, b.x, b.y, b.vx, b.vy, b.radius, p_style, t)

        # 10. Chain Lightning, Prism Beams, Gravity Tethers, Orbital Strikes & Kronos Sweep
        for x0, y0, x1, y1, _ in self.lightning_arcs:
            r.draw_lightning(x0, y0, x1, y1, config.COL_ALLY_LIGHTNING, alpha=0.95)
        for x0, y0, x1, y1, al in self.prism_beams:
            a_fade = min(1.0, al * 6.0)
            # Nova Drift tapered hollow-core neon beam with white-hot inner filament
            r.glow_line(x0, y0, x1, y1, 11.0 * a_fade, config.COL_ALLY_RAIL, 0.38 * a_fade)
            r.glow_line(x0, y0, x1, y1, 5.4 * a_fade, (2.45, 0.55, 2.85), 0.92 * a_fade)
            r.glow_line(x0, y0, x1, y1, 2.0 * a_fade, (2.95, 2.95, 2.95), 0.98 * a_fade)
            r.glow.add_circle_fill(x1, y1, 8.0 * a_fade, (2.95, 2.95, 2.95), 0.90 * a_fade, 10)
        for x0, y0, x1, y1, is_evo in self.tether_links:
            tcol = config.COL_ALLY_EVO if is_evo else config.COL_ALLY_VOID
            r.glow_line(x0, y0, x1, y1, 7.5 if is_evo else 5.2, tcol, 0.55)
            r.glow_line(x0, y0, x1, y1, 2.4, (2.6, 2.6, 2.9), 0.92)
            r.glow.add_ring(x1, y1, 26.0 + 5.0 * math.sin(t * 10.0), 2.4, tcol, 0.85, 16)
        for ob in self.orbital_beacons:
            if not ob.fired:
                frac = 1.0 - ob.warn_timer / max(0.01, ob.max_warn)
                r.glow.add_ring(ob.x, ob.y, ob.radius, 2.2, ob.col, 0.45 + 0.45 * frac, 28)
                r.glow.add_ring(ob.x, ob.y, max(6.0, ob.radius * (1.0 - frac)), 2.6, (2.7, 2.7, 2.7), 0.85, 24)
            else:
                fade = min(1.0, ob.active_timer / 0.42)
                r.glow_line(ob.x, ob.y, ob.x, ob.y + 920.0, ob.radius * 0.72 * fade, ob.col, 0.78 * fade)
                r.glow_line(ob.x, ob.y, ob.x, ob.y + 920.0, ob.radius * 0.28 * fade, (2.9, 2.9, 2.9), 0.95 * fade)
                r.glow.add_ring(ob.x, ob.y, ob.radius * (1.15 - 0.15 * fade), 4.0, ob.col, 0.90 * fade, 28)
        if self.kronos_sweep_timer > 0.0:
            for side in (0.0, math.pi):
                a = self.kronos_sweep_angle + side
                ex, ey = p.x + math.cos(a) * 420.0, p.y + math.sin(a) * 420.0
                r.glow_line(p.x, p.y, ex, ey, 11.0, config.COL_ALLY_EVO, 0.82)
                r.glow_line(p.x, p.y, ex, ey, 3.6, (2.9, 2.9, 2.8), 0.98)

        # 11. V1 HDR Target Reticle (active combat only)
        if show_reticle and not self.attract_mode and not self.run_over and self.pending_draft is None and self.cutscene_timer <= 0.0:
            self._render_reticle(r)

    def _render_reticle(self, r: Renderer2D) -> None:
        ax, ay = self.aim_x, self.aim_y
        col = config.COL_ALLY_EVO if self.player.ult_charge >= 100.0 else config.COL_VEX_CORE
        r.glow.add_ring(ax, ay, 13.0, 1.8, col, 0.78, segments=16)
        r.glow.add_circle_fill(ax, ay, 2.4, config.COL_VEX_GOLD, 0.95, segments=8)
        for i in range(4):
            a = i * math.pi * 0.5 + self.time_sec * 1.2
            r.glow.add_line(
                ax + math.cos(a) * 16.0, ay + math.sin(a) * 16.0,
                ax + math.cos(a) * 22.0, ay + math.sin(a) * 22.0,
                1.8, col, 0.78,
            )
