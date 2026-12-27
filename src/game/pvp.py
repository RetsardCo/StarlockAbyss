"""STARLOCK ABYSS — PVP LAN / Hotspot / Ace Bot Arena Duel Engine (+Y UP).

Supports:
- Configurable Best-Of Rounds (BO3 / BO5 / BO7) with automatic module level scaling
  guaranteed to hit MAX Level 5 on the final round.
- Optional Module Ban phase + up to 5 picked modules per pilot.
- Optional round Time Limit (None / 60s / 90s / 120s).
- Environment toggle: Bounded Room (enclosed chamber + 4 tactical cover pillars) vs. Open Space (borderless).
- Solo vs. Adaptive Ace Bot OR 2P LAN / WAN / Mobile Hotspot UDP sync.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from src import config
from src.engine.audio import SoundEngine
from src.engine.camera import Camera
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.engine.renderer import Renderer2D
from src.engine.vfx_art import draw_bullet, draw_chamber_walls, draw_player_ship
from src.game.data import SHIPS, UPGRADES, compute_meta_bonuses
from src.game.entities import Bullet, FloatingText


def pvp_module_level_for_round(round_num: int, max_rounds: int) -> int:
    """Scale picked module level across rounds, guaranteeing Lv 5 MAX on the final round."""
    mr = max(1, int(max_rounds))
    r = max(1, min(mr, int(round_num)))
    if mr == 1 or r >= mr:
        return 5
    return max(1, min(5, 1 + round(4.0 * (r - 1) / max(1, mr - 1))))


@dataclass
class PvpConfig:
    max_rounds: int = 5          # 3 (BO3), 5 (BO5), or 7 (BO7)
    team_size: int = 1           # 1 (1v1), 2 (2v2), or 3 (3v3)
    bans_enabled: bool = True
    banned_modules: list[str] = field(default_factory=list)
    p1_ship_id: str | None = None
    p2_ship_id: str | None = None
    p1_modules: list[str] = field(default_factory=lambda: ["twin_cannon", "overclock_core", "shield_matrix"])
    p2_modules: list[str] = field(default_factory=lambda: ["homing_missiles", "phase_thrusters", "kinetic_coil"])
    time_limit: int = 90         # 0 = Unlimited, or 60 / 90 / 120 seconds
    bounded_room: bool = True    # True = Bounded Room w/ cover, False = Borderless Open Space
    mode: str = "BOT"            # "BOT" | "HOST" | "CLIENT"
    join_ip: str = "127.0.0.1"


@dataclass
class PvpDraftState:
    """Mobile Legends-style In-Game Draft Phase: Public Bans -> Secret Blind Ship + 5-Module Pick!"""
    phase: str = "BAN"           # "BAN" | "PICK" | "READY"
    timer: float = 15.0
    max_bans_each: int = 2
    p1_bans: list[str] = field(default_factory=list)
    p2_bans: list[str] = field(default_factory=list)
    p1_ship_id: str = "vex_09"
    p2_ship_id: str = "kestrel_iv"
    p1_modules: list[str] = field(default_factory=list)
    p2_modules: list[str] = field(default_factory=list)
    p1_locked: bool = False
    p2_locked: bool = False
    bot_ban_timer: float = 2.2
    bot_lock_timer: float = 4.5

    def start(self, cfg: PvpConfig, save_data: dict, net: object | None = None) -> None:
        if net is not None and hasattr(net, "reset_draft_sync"):
            net.reset_draft_sync()
        self.p1_bans = []
        self.p2_bans = []
        cfg.banned_modules = []
        self.p1_ship_id = str(save_data.get("selected_ship", "vex_09"))
        rival_pool = [sid for sid in SHIPS.keys() if sid != self.p1_ship_id]
        self.p2_ship_id = random.choice(rival_pool) if rival_pool else "kestrel_iv"
        self.p1_modules = [m for m in cfg.p1_modules if m in UPGRADES][:5]
        self.p2_modules = []
        self.p1_locked = False
        self.p2_locked = False
        self.bot_ban_timer = 1.8
        self.bot_lock_timer = 3.8
        if cfg.bans_enabled:
            self.phase = "BAN"
            self.timer = 15.0
        else:
            self.phase = "PICK"
            self.timer = 25.0

    def all_bans(self) -> list[str]:
        out: list[str] = []
        for m in self.p1_bans + self.p2_bans:
            if m not in out:
                out.append(m)
        return out

    def toggle_p1_ban(self, mid: str, cfg: PvpConfig, net: object | None = None) -> bool:
        if self.phase != "BAN" or mid not in UPGRADES or mid in self.p2_bans:
            return False
        if mid in self.p1_bans:
            self.p1_bans.remove(mid)
        elif len(self.p1_bans) < self.max_bans_each:
            self.p1_bans.append(mid)
            if net is not None and cfg.mode != "BOT" and hasattr(net, "send_draft_ban"):
                net.send_draft_ban(mid)
        else:
            return False
        cfg.banned_modules = self.all_bans()
        return True

    def advance_to_pick(self, cfg: PvpConfig) -> None:
        if cfg.mode == "BOT" and len(self.p2_bans) < self.max_bans_each:
            avail = [u for u in UPGRADES.keys() if u not in self.all_bans()]
            random.shuffle(avail)
            while len(self.p2_bans) < self.max_bans_each and avail:
                self.p2_bans.append(avail.pop())
        cfg.banned_modules = self.all_bans()
        banned_set = set(cfg.banned_modules)
        self.p1_modules = [m for m in self.p1_modules if m not in banned_set][:5]
        self.phase = "PICK"
        self.timer = 25.0
        self.bot_lock_timer = 3.2

    def toggle_p1_module(self, mid: str, cfg: PvpConfig) -> bool:
        if self.phase != "PICK" or self.p1_locked or mid not in UPGRADES:
            return False
        if mid in self.all_bans():
            return False
        if mid in self.p1_modules:
            self.p1_modules.remove(mid)
            return True
        if len(self.p1_modules) < 5:
            self.p1_modules.append(mid)
            return True
        return False

    def lock_p1(self, cfg: PvpConfig, net: object | None = None) -> None:
        if self.phase != "PICK":
            return
        banned = set(self.all_bans())
        if not self.p1_modules:
            avail = [u for u in UPGRADES.keys() if u not in banned]
            self.p1_modules = avail[:3]
        self.p1_locked = True
        if net is not None and cfg.mode != "BOT" and hasattr(net, "send_draft_lock"):
            net.send_draft_lock(self.p1_ship_id, self.p1_modules)
        if cfg.mode == "BOT":
            self._finalize_bot_secret_pick(cfg)
            self._commit_to_config(cfg)
            self.phase = "READY"
        elif self.p2_locked:
            self._commit_to_config(cfg)
            self.phase = "READY"

    def _finalize_bot_secret_pick(self, cfg: PvpConfig) -> None:
        if self.p2_locked:
            return
        banned = set(self.all_bans())
        avail = [u for u in UPGRADES.keys() if u not in banned]
        random.shuffle(avail)
        self.p2_modules = avail[:max(3, min(5, len(self.p1_modules) or 4))]
        self.p2_locked = True

    def _commit_to_config(self, cfg: PvpConfig) -> None:
        cfg.banned_modules = self.all_bans()
        cfg.p1_ship_id = self.p1_ship_id
        cfg.p2_ship_id = self.p2_ship_id
        cfg.p1_modules = list(self.p1_modules[:5])
        cfg.p2_modules = list(self.p2_modules[:5])

    def update(self, dt: float, cfg: PvpConfig, net: object | None = None) -> None:
        if self.phase == "READY":
            return
        # Tick lossless reliable UDP retransmit + poll public LAN bans & secret LAN lock-in
        if net is not None and cfg.mode != "BOT":
            if hasattr(net, "tick_reliable"):
                net.tick_reliable()
            if hasattr(net, "poll_draft_bans"):
                for bid in net.poll_draft_bans():
                    if bid in UPGRADES and bid not in self.all_bans() and len(self.p2_bans) < self.max_bans_each:
                        self.p2_bans.append(bid)
                        cfg.banned_modules = self.all_bans()
            if hasattr(net, "poll_peer_lock"):
                pl = net.poll_peer_lock()
                if pl is not None and not self.p2_locked:
                    if pl.get("ship_id") in SHIPS:
                        self.p2_ship_id = str(pl["ship_id"])
                    self.p2_modules = [m for m in pl.get("modules", []) if m in UPGRADES and m not in self.all_bans()][:5]
                    self.p2_locked = True
                    if self.p1_locked:
                        self._commit_to_config(cfg)
                        self.phase = "READY"
                        return
        self.timer = max(0.0, self.timer - dt)
        if self.phase == "BAN":
            if cfg.mode == "BOT" and len(self.p2_bans) < self.max_bans_each:
                self.bot_ban_timer -= dt
                if self.bot_ban_timer <= 0.0:
                    self.bot_ban_timer = 2.0
                    avail = [u for u in UPGRADES.keys() if u not in self.all_bans()]
                    if avail:
                        self.p2_bans.append(random.choice(avail))
                        cfg.banned_modules = self.all_bans()
            if self.timer <= 0.0:
                self.advance_to_pick(cfg)
        elif self.phase == "PICK":
            if cfg.mode == "BOT" and not self.p2_locked:
                self.bot_lock_timer -= dt
                if self.bot_lock_timer <= 0.0:
                    self._finalize_bot_secret_pick(cfg)
            if self.timer <= 0.0:
                if not self.p1_locked:
                    self.lock_p1(cfg, net)
                if not self.p2_locked:
                    self._finalize_bot_secret_pick(cfg)
                self._commit_to_config(cfg)
                self.phase = "READY"


@dataclass
class PvpFighter:
    slot: int
    name: str
    ship_id: str
    paint_id: str
    skin_id: str
    parts: dict[str, int]
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    radius: float = 18.0
    hp: float = 240.0
    max_hp: float = 240.0
    shield: int = 1
    speed: float = 360.0
    damage: float = 24.0
    fire_rate: float = 4.2
    crit_chance: float = 0.16
    armor: float = 0.10
    life_steal: float = 0.0
    fire_cd: float = 0.0
    missile_cd: float = 0.0
    rail_cd: float = 0.0
    lightning_cd: float = 0.0
    dash_cd: float = 0.0
    dash_cd_max: float = 1.4
    dash_time: float = 0.0
    invuln: float = 0.0
    hit_flash: float = 0.0
    damage_dealt: float = 0.0
    hits_landed: int = 0
    modules: dict[str, int] = field(default_factory=dict)
    trail: list[tuple[float, float]] = field(default_factory=list)


class PvpArenaWorld:
    """Complete multi-round PVP Arena state machine and combat simulation."""

    ROOM_HALF_W = 680.0
    ROOM_HALF_H = 420.0
    # 4 symmetrical cover pillars when bounded_room is True: (x, y, radius)
    PILLARS: list[tuple[float, float, float]] = [
        (-250.0, 150.0, 44.0),
        (250.0, 150.0, 44.0),
        (-250.0, -150.0, 44.0),
        (250.0, -150.0, 44.0),
    ]

    def __init__(self, save_data: dict, sound: SoundEngine, cam: Camera, renderer: Renderer2D) -> None:
        self.save_data = save_data
        self.sound = sound
        self.cam = cam
        self.r = renderer
        self.cfg = PvpConfig()
        self.net = None  # Optional PvpNetSession

        self.p1: PvpFighter | None = None
        self.p2: PvpFighter | None = None
        self.team1: list[PvpFighter] = []
        self.team2: list[PvpFighter] = []
        self.bullets: list[Bullet] = []
        self.texts: list[FloatingText] = []
        self.lightning_arcs: list[tuple[float, float, float, float, float, tuple[float, float, float]]] = []

        self.round_num: int = 1
        self.scores: list[int] = [0, 0]
        self.total_dmg: list[float] = [0.0, 0.0]
        self.total_taken: list[float] = [0.0, 0.0]
        self.total_healed: list[float] = [0.0, 0.0]
        self.total_hits: list[int] = [0, 0]
        self.round_dmg: list[float] = [0.0, 0.0]
        self.round_timer: float = 0.0
        self.between_round_timer: float = 0.0
        self.match_over: bool = False
        self.match_winner: int = 0  # 1 or 2
        self.banner_text: str = ""
        self.banner_col: tuple[int, int, int] = config.UI_CYAN
        self.banner_timer: float = 0.0
        self.time_sec: float = 0.0
        self._bot_strafe: float = 1.0
        self._bot_strafe_t: float = 1.2
        self._net_send_t: float = 0.0

    def start_match(self, cfg: PvpConfig, net_session: object | None = None) -> None:
        self.cfg = cfg
        self.net = net_session
        self.round_num = 1
        self.scores = [0, 0]
        self.total_dmg = [0.0, 0.0]
        self.total_taken = [0.0, 0.0]
        self.total_healed = [0.0, 0.0]
        self.total_hits = [0, 0]
        self.round_dmg = [0.0, 0.0]
        self.match_over = False
        self.match_winner = 0
        self.between_round_timer = 0.0
        self.time_sec = 0.0
        self.r.particles.clear()
        self._setup_round()
        self.sound.set_bgm("boss")

    def _build_fighter(self, slot: int, mod_ids: list[str], mod_lv: int) -> PvpFighter:
        if slot == 1:
            bon = compute_meta_bonuses(self.save_data)
            callsign = str(self.save_data.get("profile", {}).get("callsign", "PILOT 1"))[:14]
            ship_id = self.cfg.p1_ship_id if (self.cfg.p1_ship_id in SHIPS) else bon["ship_id"]
            owned = self.save_data.get("owned_ships", {}).get(ship_id, {})
            paint_id = owned.get("paint", bon.get("paint", "default"))
            skin_id = owned.get("skin", bon.get("skin", "standard"))
            parts = dict(owned.get("parts", bon["parts"]))
        else:
            # Fair competitive baseline for P2 / Ace Bot matching P1's tier
            bon = compute_meta_bonuses(self.save_data)
            callsign = "ACE BOT" if self.cfg.mode == "BOT" else "PILOT 2"
            rival_pool = [sid for sid in SHIPS.keys() if sid != (self.cfg.p1_ship_id or bon["ship_id"])]
            ship_id = self.cfg.p2_ship_id if (self.cfg.p2_ship_id in SHIPS) else (random.choice(rival_pool) if rival_pool else "kestrel_iv")
            paint_id = "crimson_overdrive"
            skin_id = "standard"
            parts = dict(bon["parts"])

        # Normalize base PVP hull stats so skill & chosen modules decide the duel!
        f = PvpFighter(
            slot=slot,
            name=callsign,
            ship_id=ship_id,
            paint_id=paint_id,
            skin_id=skin_id,
            parts=parts,
            x=-360.0 if slot == 1 else 360.0,
            y=0.0,
            angle=0.0 if slot == 1 else math.pi,
            hp=260.0,
            max_hp=260.0,
            shield=1,
            speed=365.0,
            damage=22.0,
            fire_rate=4.2,
            crit_chance=0.15,
            armor=0.10,
            dash_cd_max=1.35,
            modules={mid: mod_lv for mid in mod_ids[:5] if mid in UPGRADES and (not self.cfg.bans_enabled or mid not in self.cfg.banned_modules)},
        )
        # Apply passive module bonuses scaled by mod_lv (Lv 1..5)
        for mid, lv in f.modules.items():
            if mid == "overclock_core":
                f.fire_rate *= (1.0 + 0.14 * lv)
            elif mid == "kinetic_coil":
                f.damage *= (1.0 + 0.16 * lv)
                f.crit_chance += 0.04 * lv
            elif mid == "phase_thrusters":
                f.speed *= (1.0 + 0.09 * lv)
                f.dash_cd_max = max(0.55, f.dash_cd_max * (1.0 - 0.10 * lv))
            elif mid == "shield_matrix":
                f.shield += 1 + (lv // 2)
                f.max_hp += 22.0 * lv
                f.hp = f.max_hp
            elif mid == "siphon_matrix":
                f.life_steal += 0.04 * lv
            elif mid == "chrono_coil":
                f.fire_rate *= (1.0 + 0.08 * lv)
                f.armor = min(0.38, f.armor + 0.04 * lv)
            elif mid == "echo_matrix":
                f.damage *= (1.0 + 0.10 * lv)
            elif mid == "gravity_core":
                f.max_hp += 18.0 * lv
                f.hp = f.max_hp
        return f

    def _setup_round(self) -> None:
        mod_lv = pvp_module_level_for_round(self.round_num, self.cfg.max_rounds)
        # Auto-pick fair non-banned modules for Bot if needed
        p2_mods = [m for m in self.cfg.p2_modules if (not self.cfg.bans_enabled or m not in self.cfg.banned_modules)]
        if self.cfg.mode == "BOT" and len(p2_mods) < max(1, len(self.cfg.p1_modules)):
            avail = [uid for uid in UPGRADES.keys() if not self.cfg.bans_enabled or uid not in self.cfg.banned_modules]
            random.shuffle(avail)
            p2_mods = avail[:max(3, min(5, len(self.cfg.p1_modules) or 3))]
        tsize = max(1, min(3, int(getattr(self.cfg, "team_size", 1))))
        self.p1 = self._build_fighter(1, self.cfg.p1_modules, mod_lv)
        self.p2 = self._build_fighter(2, p2_mods, mod_lv)
        self.team1 = [self.p1]
        self.team2 = [self.p2]
        y_offs = [0.0] if tsize == 1 else ([-110.0, 110.0] if tsize == 2 else [0.0, -145.0, 145.0])
        self.p1.y = y_offs[0]
        self.p2.y = y_offs[0]
        for wi in range(1, tsize):
            ally = self._build_fighter(1, self.cfg.p1_modules, mod_lv)
            ally.name = f"ALLY-{wi + 1}"
            ally.y = y_offs[wi]
            self.team1.append(ally)
            rival = self._build_fighter(2, p2_mods, mod_lv)
            rival.name = f"RIVAL-{wi + 1}"
            rival.y = y_offs[wi]
            self.team2.append(rival)
        self.round_dmg = [0.0, 0.0]
        self.bullets.clear()
        self.texts.clear()
        self.lightning_arcs.clear()
        self.round_timer = float(self.cfg.time_limit) if self.cfg.time_limit > 0 else 0.0
        is_final = (self.round_num >= self.cfg.max_rounds)
        tag = f"FINAL ROUND {self.round_num}/{self.cfg.max_rounds}  —  MODULES MAX LV 5!" if is_final else f"ROUND {self.round_num}/{self.cfg.max_rounds}  —  MODULES LV {mod_lv}"
        self.banner_text = tag
        self.banner_col = config.UI_GOLD if is_final else config.UI_CYAN
        self.banner_timer = 2.4
        self.cam.x, self.cam.y = 0.0, 0.0

    def _fire_fighter(self, f: PvpFighter, target: PvpFighter) -> None:
        mods = f.modules
        friendly = (f.slot == 1)
        col = (0.42, 2.65, 2.95) if friendly else (2.95, 0.48, 0.78)
        crit = (random.random() < f.crit_chance)
        dmg = f.damage * (1.65 if crit else 1.0)
        shots = 1 + (1 if mods.get("twin_cannon", 0) >= 1 else 0) + (1 if mods.get("twin_cannon", 0) >= 4 else 0)
        spread = 0.09 if shots > 1 else 0.0
        for i in range(shots):
            off = (i - (shots - 1) * 0.5) * spread
            ang = f.angle + off
            spd = 840.0
            self.bullets.append(Bullet(
                x=f.x + math.cos(ang) * 24.0,
                y=f.y + math.sin(ang) * 24.0,
                vx=math.cos(ang) * spd,
                vy=math.sin(ang) * spd,
                damage=dmg,
                radius=6.0,
                friendly=friendly,
                col=col,
                life=1.6,
                pierce=0,
                crit=crit,
                kind="bolt",
            ))
        # Flak Scattergun burst
        if mods.get("flak_scattergun", 0) > 0:
            fl_lv = mods["flak_scattergun"]
            for k in range(2 + fl_lv // 2):
                ang = f.angle + random.uniform(-0.28, 0.28)
                self.bullets.append(Bullet(
                    x=f.x + math.cos(ang) * 22.0, y=f.y + math.sin(ang) * 22.0,
                    vx=math.cos(ang) * 700.0, vy=math.sin(ang) * 700.0,
                    damage=dmg * 0.42, radius=4.5, friendly=friendly, col=(2.85, 1.95, 0.45),
                    life=0.85, kind="flak",
                ))
        # Cryo Shards
        if mods.get("cryo_shards", 0) > 0:
            ang = f.angle + random.uniform(-0.12, 0.12)
            self.bullets.append(Bullet(
                x=f.x + math.cos(ang) * 22.0, y=f.y + math.sin(ang) * 22.0,
                vx=math.cos(ang) * 760.0, vy=math.sin(ang) * 760.0,
                damage=dmg * 0.55, radius=5.5, friendly=friendly, col=(0.62, 2.55, 2.95),
                life=1.35, kind="cryo",
            ))
        # Homing Missiles
        if mods.get("homing_missiles", 0) > 0 and f.missile_cd <= 0.0:
            mlv = mods["homing_missiles"]
            f.missile_cd = max(0.75, 1.8 - mlv * 0.20)
            for side in (-1, 1) if mlv >= 3 else (1,):
                ang = f.angle + side * 0.45
                self.bullets.append(Bullet(
                    x=f.x + math.cos(ang) * 20.0, y=f.y + math.sin(ang) * 20.0,
                    vx=math.cos(ang) * 520.0, vy=math.sin(ang) * 520.0,
                    damage=f.damage * (0.95 + mlv * 0.15), radius=7.5, friendly=friendly,
                    col=(2.95, 1.45, 0.42), life=2.6, kind="missile",
                ))
        # Railgun Lance
        if mods.get("railgun_lance", 0) > 0 and f.rail_cd <= 0.0:
            rlv = mods["railgun_lance"]
            f.rail_cd = max(1.1, 2.4 - rlv * 0.25)
            self.bullets.append(Bullet(
                x=f.x + math.cos(f.angle) * 26.0, y=f.y + math.sin(f.angle) * 26.0,
                vx=math.cos(f.angle) * 1280.0, vy=math.sin(f.angle) * 1280.0,
                damage=f.damage * (1.45 + rlv * 0.22), radius=8.5, friendly=friendly,
                col=(2.65, 2.85, 2.95), life=1.2, pierce=2, kind="rail",
            ))
        # Chain Lightning zap at medium range
        if mods.get("chain_lightning", 0) > 0 and f.lightning_cd <= 0.0:
            llv = mods["chain_lightning"]
            if math.hypot(target.x - f.x, target.y - f.y) < 340.0 + llv * 25.0:
                f.lightning_cd = max(1.2, 2.6 - llv * 0.25)
                self.lightning_arcs.append((f.x, f.y, target.x, target.y, 0.24, (0.72, 2.55, 2.95)))
                self._hit_fighter(target, f, f.damage * (0.65 + llv * 0.14), False)
        if f.slot == 1:
            self.sound.play("shoot", 0.35)

    def _hit_fighter(self, victim: PvpFighter, attacker: PvpFighter, raw_dmg: float, crit: bool) -> None:
        if victim.invuln > 0.0 or self.between_round_timer > 0.0 or self.match_over:
            return
        if victim.shield > 0:
            victim.shield -= 1
            victim.invuln = 0.42
            self.cam.add_shockwave(victim.x, victim.y, 0.025, 0.9)
            self.texts.append(FloatingText(victim.x, victim.y + 26, "SHIELD!", config.UI_CYAN, 0.65, 0.65))
            return
        dmg = max(6.0, raw_dmg * (1.0 - victim.armor))
        victim.hp = max(0.0, victim.hp - dmg)
        victim.hit_flash = 0.12
        attacker.damage_dealt += dmg
        self.round_dmg[attacker.slot - 1] += dmg
        self.total_dmg[attacker.slot - 1] += dmg
        self.total_taken[victim.slot - 1] += dmg
        if attacker.life_steal > 0.0:
            prev_hp = attacker.hp
            attacker.hp = min(attacker.max_hp, attacker.hp + dmg * attacker.life_steal * 0.45)
            self.total_healed[attacker.slot - 1] += max(0.0, attacker.hp - prev_hp)
        self.r.particles.burst(victim.x, victim.y, (2.95, 0.62, 0.72), count=10, speed_min=60, speed_max=220, size=7.0, life=0.30, shape=3.0)
        self.texts.append(FloatingText(victim.x + random.uniform(-10, 10), victim.y + 22, f"-{int(dmg)}", config.UI_GOLD if crit else config.UI_CRIMSON, 0.55, 0.55))
        self.sound.play("player_hit", 0.55)
        v_team = self.team1 if victim.slot == 1 else self.team2
        if all(f.hp <= 0.0 for f in v_team):
            self._end_round(winner_slot=attacker.slot)

    def _end_round(self, winner_slot: int) -> None:
        if self.between_round_timer > 0.0 or self.match_over:
            return
        self.scores[winner_slot - 1] += 1
        wins_needed = (self.cfg.max_rounds // 2) + 1
        wname = self.p1.name if winner_slot == 1 else self.p2.name
        self.sound.play("level_up", 0.92)
        if self.scores[winner_slot - 1] >= wins_needed or self.round_num >= self.cfg.max_rounds:
            self.match_over = True
            self.match_winner = 1 if self.scores[0] >= self.scores[1] else 2
            mname = self.p1.name if self.match_winner == 1 else self.p2.name
            self.banner_text = f"MATCH VICTORY — {mname} ({self.scores[0]} - {self.scores[1]})"
            self.banner_col = config.UI_GOLD
            self.banner_timer = 5.0
        else:
            self.round_num += 1
            nxt_lv = pvp_module_level_for_round(self.round_num, self.cfg.max_rounds)
            self.between_round_timer = 2.2
            self.banner_text = f"{wname} WINS ROUND!  NEXT: R{self.round_num} (MOD LV {nxt_lv})"
            self.banner_col = config.UI_GOLD if winner_slot == 1 else config.UI_CRIMSON
            self.banner_timer = 2.2

    def _move_fighter(self, f: PvpFighter, mx: float, my: float, dash_pressed: bool, dt: float) -> None:
        if f.dash_cd > 0.0:
            f.dash_cd = max(0.0, f.dash_cd - dt)
        if f.dash_time > 0.0:
            f.dash_time = max(0.0, f.dash_time - dt)
        if f.invuln > 0.0:
            f.invuln = max(0.0, f.invuln - dt)
        if f.hit_flash > 0.0:
            f.hit_flash = max(0.0, f.hit_flash - dt)
        if f.fire_cd > 0.0:
            f.fire_cd -= dt
        if f.missile_cd > 0.0:
            f.missile_cd -= dt
        if f.rail_cd > 0.0:
            f.rail_cd -= dt
        if f.lightning_cd > 0.0:
            f.lightning_cd -= dt

        mag = math.hypot(mx, my)
        if dash_pressed and f.dash_cd <= 0.0:
            dx, dy = (mx / mag, my / mag) if mag > 0.05 else (math.cos(f.angle), math.sin(f.angle))
            f.vx = dx * f.speed * 2.45
            f.vy = dy * f.speed * 2.45
            f.dash_time = 0.18
            f.invuln = max(f.invuln, 0.24)
            f.dash_cd = f.dash_cd_max
            self.sound.play("dash", 0.55)
        elif f.dash_time <= 0.0:
            if mag > 0.02:
                nx, ny = mx / mag, my / mag
                f.vx += (nx * f.speed - f.vx) * min(1.0, dt * 13.0)
                f.vy += (ny * f.speed - f.vy) * min(1.0, dt * 13.0)
            else:
                damp = math.exp(-9.0 * dt)
                f.vx *= damp
                f.vy *= damp

        f.x += f.vx * dt
        f.y += f.vy * dt

        if self.cfg.bounded_room:
            pad = f.radius + 14.0
            f.x = max(-self.ROOM_HALF_W + pad, min(self.ROOM_HALF_W - pad, f.x))
            f.y = max(-self.ROOM_HALF_H + pad, min(self.ROOM_HALF_H - pad, f.y))
            for px, py, pr in self.PILLARS:
                dx, dy = f.x - px, f.y - py
                d = math.hypot(dx, dy) or 1.0
                min_d = pr + f.radius
                if d < min_d:
                    f.x = px + (dx / d) * min_d
                    f.y = py + (dy / d) * min_d

        f.trail.append((f.x, f.y))
        if len(f.trail) > 12:
            f.trail.pop(0)

    def update(
        self,
        dt: float,
        move_x: float,
        move_y: float,
        mouse_world: tuple[float, float],
        firing: bool,
        dash_pressed: bool,
    ) -> None:
        if self.p1 is None or self.p2 is None:
            return
        self.time_sec += dt
        if self.banner_timer > 0.0:
            self.banner_timer = max(0.0, self.banner_timer - dt)
        self.lightning_arcs = [(x1, y1, x2, y2, lt - dt, c) for (x1, y1, x2, y2, lt, c) in self.lightning_arcs if lt - dt > 0.0]

        if self.match_over:
            mx, my = (self.p1.x + self.p2.x) * 0.5, (self.p1.y + self.p2.y) * 0.5
            self.cam.follow(mx, my, mx, my, dt, lookahead=0.0)
            return

        if self.between_round_timer > 0.0:
            self.between_round_timer -= dt
            if self.between_round_timer <= 0.0:
                self._setup_round()
            return

        # Optional Round Time Limit (If HP% is tied / both full HP, winner is decided by Damage Dealt!)
        if self.cfg.time_limit > 0:
            self.round_timer = max(0.0, self.round_timer - dt)
            if self.round_timer <= 0.0:
                t1_pct = sum(f.hp for f in self.team1) / max(1.0, sum(f.max_hp for f in self.team1))
                t2_pct = sum(f.hp for f in self.team2) / max(1.0, sum(f.max_hp for f in self.team2))
                if abs(t1_pct - t2_pct) < 0.005:
                    self._end_round(1 if self.round_dmg[0] >= self.round_dmg[1] else 2)
                else:
                    self._end_round(1 if t1_pct > t2_pct else 2)
                return

        # 1. Local Player (P1)
        self.p1.angle = math.atan2(mouse_world[1] - self.p1.y, mouse_world[0] - self.p1.x)
        self._move_fighter(self.p1, move_x, move_y, dash_pressed, dt)
        if firing and self.p1.fire_cd <= 0.0:
            self.p1.fire_cd = 1.0 / max(0.8, self.p1.fire_rate)
            self._fire_fighter(self.p1, self.p2)

        # 2. Opponent (P2): Jitter-Resilient LAN/Hotspot UDP Peer OR Adaptive Ace Bot
        if self.cfg.mode in ("HOST", "CLIENT") and self.net is not None and getattr(self.net, "peer_connected", False):
            if hasattr(self.net, "tick_reliable"):
                self.net.tick_reliable()
            self._net_send_t += dt
            if self._net_send_t >= 0.033:
                self._net_send_t = 0.0
                self.net.send_state({
                    "x": round(self.p1.x, 1), "y": round(self.p1.y, 1),
                    "vx": round(self.p1.vx, 1), "vy": round(self.p1.vy, 1),
                    "ang": round(self.p1.angle, 3), "hp": round(self.p1.hp, 1),
                    "sh": self.p1.shield, "fire": bool(firing),
                })
            # Sample smoothly interpolated / bounded dead-reckoned peer snapshot
            pkt = self.net.sample_interpolated_peer() if hasattr(self.net, "sample_interpolated_peer") else self.net.poll_peer_state()
            if pkt:
                blend = 1.0 - math.exp(-dt * 22.0)
                self.p2.x += (float(pkt.get("x", self.p2.x)) - self.p2.x) * blend
                self.p2.y += (float(pkt.get("y", self.p2.y)) - self.p2.y) * blend
                self.p2.vx = float(pkt.get("vx", self.p2.vx))
                self.p2.vy = float(pkt.get("vy", self.p2.vy))
                tgt_ang = float(pkt.get("ang", self.p2.angle))
                diff_a = (tgt_ang - self.p2.angle + math.pi) % math.tau - math.pi
                self.p2.angle += diff_a * blend
                if pkt.get("fire") and self.p2.fire_cd <= 0.0:
                    self.p2.fire_cd = 1.0 / max(0.8, self.p2.fire_rate)
                    self._fire_fighter(self.p2, self.p1)
            # Keep cooldowns/trail/bounds synced without overwriting interpolated velocity
            self.p2.fire_cd = max(0.0, self.p2.fire_cd - dt)
            self.p2.dash_cd = max(0.0, self.p2.dash_cd - dt)
            self.p2.invuln = max(0.0, self.p2.invuln - dt)
            self.p2.hit_flash = max(0.0, self.p2.hit_flash - dt)
            self.p2.trail.append((self.p2.x, self.p2.y))
            if len(self.p2.trail) > 12:
                self.p2.trail.pop(0)
        else:
            # Adaptive Ace Bot AI: strafes, dodges incoming bolts, leads target
            self._bot_strafe_t -= dt
            if self._bot_strafe_t <= 0.0:
                self._bot_strafe_t = random.uniform(0.9, 1.9)
                self._bot_strafe *= -1.0
            dx, dy = self.p1.x - self.p2.x, self.p1.y - self.p2.y
            dist = math.hypot(dx, dy) or 1.0
            self.p2.angle = math.atan2(dy + self.p1.vy * 0.16, dx + self.p1.vx * 0.16)
            desired = 310.0
            rad_push = 1.0 if dist > desired + 70 else (-1.0 if dist < desired - 70 else 0.0)
            bx = (dx / dist) * rad_push + (-dy / dist) * self._bot_strafe * 0.9
            by = (dy / dist) * rad_push + (dx / dist) * self._bot_strafe * 0.9
            # Dash dodge if a P1 bullet is close
            bot_dash = False
            for bl in self.bullets:
                if bl.friendly and math.hypot(bl.x - self.p2.x, bl.y - self.p2.y) < 115.0:
                    bot_dash = True
                    break
            self._move_fighter(self.p2, bx, by, bot_dash, dt)
            if self.p2.fire_cd <= 0.0 and dist < 680.0:
                self.p2.fire_cd = 1.0 / max(0.8, self.p2.fire_rate * 0.92)
                self._fire_fighter(self.p2, self.p1)

        # 2B. 2v2 / 3v3 Extra Squad AI Fighters (Team 1 Allies & Team 2 Rivals)
        for team_idx, (own_team, opp_team) in enumerate(((self.team1[1:], self.team2), (self.team2[1:], self.team1))):
            alive_opps = [o for o in opp_team if o.hp > 0.0]
            if not alive_opps:
                continue
            for ai_f in own_team:
                if ai_f.hp <= 0.0:
                    continue
                tgt_f = min(alive_opps, key=lambda o: math.hypot(o.x - ai_f.x, o.y - ai_f.y))
                dx, dy = tgt_f.x - ai_f.x, tgt_f.y - ai_f.y
                dist = math.hypot(dx, dy) or 1.0
                ai_f.angle = math.atan2(dy, dx)
                push = 1.0 if dist > 330.0 else (-0.8 if dist < 210.0 else 0.0)
                st_dir = 1.0 if (team_idx == 0) else -1.0
                self._move_fighter(ai_f, (dx / dist) * push + (-dy / dist) * st_dir * 0.75, (dy / dist) * push + (dx / dist) * st_dir * 0.75, False, dt)
                if ai_f.fire_cd <= 0.0 and dist < 660.0:
                    ai_f.fire_cd = 1.0 / max(0.8, ai_f.fire_rate * 0.85)
                    self._fire_fighter(ai_f, tgt_f)

        # 3. Update Bullets & Pillar / Multi-Fighter Collisions
        for bl in self.bullets:
            if not bl.alive:
                continue
            bl.life -= dt
            if bl.life <= 0.0:
                bl.alive = False
                continue
            opp_alive = [o for o in (self.team2 if bl.friendly else self.team1) if o.hp > 0.0]
            atk = self.p1 if bl.friendly else self.p2
            if not opp_alive:
                bl.alive = False
                continue
            tgt = min(opp_alive, key=lambda o: math.hypot(o.x - bl.x, o.y - bl.y))
            if bl.kind == "missile":
                ang_t = math.atan2(tgt.y - bl.y, tgt.x - bl.x)
                spd = math.hypot(bl.vx, bl.vy) or 520.0
                cur_a = math.atan2(bl.vy, bl.vx)
                diff_a = (ang_t - cur_a + math.pi) % math.tau - math.pi
                cur_a += max(-3.8 * dt, min(3.8 * dt, diff_a))
                bl.vx, bl.vy = math.cos(cur_a) * spd, math.sin(cur_a) * spd
            bl.x += bl.vx * dt
            bl.y += bl.vy * dt
            if self.cfg.bounded_room:
                if abs(bl.x) > self.ROOM_HALF_W or abs(bl.y) > self.ROOM_HALF_H:
                    bl.alive = False
                    continue
                hit_pillar = False
                for px, py, pr in self.PILLARS:
                    if math.hypot(bl.x - px, bl.y - py) < pr + bl.radius:
                        hit_pillar = True
                        break
                if hit_pillar:
                    bl.alive = False
                    self.r.particles.burst(bl.x, bl.y, bl.col, count=4, speed_min=40, speed_max=120, size=4.0, life=0.18)
                    continue
            for cand in opp_alive:
                if math.hypot(bl.x - cand.x, bl.y - cand.y) < cand.radius + bl.radius:
                    bl.alive = False
                    atk.hits_landed += 1
                    self.total_hits[atk.slot - 1] += 1
                    self._hit_fighter(cand, atk, bl.damage, bl.crit)
                    break

        self.bullets = [b for b in self.bullets if b.alive]
        for ft in self.texts:
            ft.y += 42.0 * dt
            ft.life -= dt
        self.texts = [ft for ft in self.texts if ft.life > 0.0]

        # Smooth camera centered between fighters in bounded room, or tracking P1 in open space
        if self.cfg.bounded_room:
            tx = self.p1.x * 0.45 + self.p2.x * 0.25
            ty = self.p1.y * 0.45 + self.p2.y * 0.25
            self.cam.follow(tx, ty, tx, ty, dt, lookahead=0.0, half_w_bound=self.ROOM_HALF_W, half_h_bound=self.ROOM_HALF_H)
        else:
            self.cam.follow(self.p1.x, self.p1.y, self.p2.x, self.p2.y, dt, lookahead=0.08, half_w_bound=None, half_h_bound=None)

    def render(self, r: Renderer2D) -> None:
        if self.p1 is None or self.p2 is None:
            return
        t = self.time_sec
        if self.cfg.bounded_room:
            draw_chamber_walls(r, self.ROOM_HALF_W, self.ROOM_HALF_H, (0.55, 2.15, 2.75), t, open_doors={}, cleared=True)
            for px, py, pr in self.PILLARS:
                r.solid.add_circle_fill(px, py, pr, (0.06, 0.09, 0.16), 0.94, 6)
                r.glow.add_ring(px, py, pr, 2.8, (0.48, 2.05, 2.55), 0.82, 6)
                r.glow.add_ring(px, py, pr * 0.52, 1.6, (2.45, 1.85, 0.55), 0.48, 6, t * 0.8, t * 0.8 + math.tau)
        else:
            # Subtle directional pointer toward P2 in Open Space so duelists never lose each other
            dx, dy = self.p2.x - self.p1.x, self.p2.y - self.p1.y
            dist = math.hypot(dx, dy)
            if dist > 420.0:
                ang = math.atan2(dy, dx)
                ix, iy = self.p1.x + math.cos(ang) * 140.0, self.p1.y + math.sin(ang) * 140.0
                r.glow.add_circle_fill(ix, iy, 6.0, (2.95, 0.48, 0.78), 0.92, 3)

        for x1, y1, x2, y2, lt, col in self.lightning_arcs:
            r.glow.add_line(x1, y1, x2, y2, 3.2, col, min(1.0, lt * 4.5))

        for bl in self.bullets:
            draw_bullet(r, bl.x, bl.y, bl.vx, bl.vy, bl.radius, bl.col, bl.friendly, bl.kind)

        # Render all alive fighters across Team 1 (Cyan/Mint) and Team 2 (Crimson/Gold)
        for idx, f in enumerate(self.team1):
            if f.hp > 0.0:
                draw_player_ship(
                    r, f.x, f.y, f.angle, f.ship_id, f.parts, t,
                    trail_pts=f.trail, shield_alpha=0.85 if f.shield > 0 else 0.0,
                    invuln=f.invuln > 0.0, paint_id=f.paint_id, skin_id=f.skin_id,
                    player_slot=0 if idx == 0 else 1,
                )
        for idx, f in enumerate(self.team2):
            if f.hp > 0.0:
                draw_player_ship(
                    r, f.x, f.y, f.angle, f.ship_id, f.parts, t,
                    trail_pts=f.trail, shield_alpha=0.85 if f.shield > 0 else 0.0,
                    invuln=f.invuln > 0.0, paint_id=f.paint_id, skin_id=f.skin_id,
                    player_slot=3 if idx == 0 else 2,
                )
