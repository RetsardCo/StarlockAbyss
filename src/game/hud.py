"""AAA Icon-Driven Minimal-Text HUD, Settings, Cutscenes, Gacha Anim & Draggable Skill Tree."""
from __future__ import annotations

import math
import pygame

from src import config
from src.engine.camera import Camera
from src.game import icons
import colorsys
from src.game.data import (
    ACHIEVEMENTS,
    BOSS_TYPES,
    DIFFICULTY_TIERS,
    DRAFT_RARITIES,
    DUAL_FUSIONS,
    ENEMY_TYPES,
    EVOLUTIONS,
    EXO_RIG_BLUEPRINT,
    EXO_RIG_FRAMES,
    EXO_RIG_SKILL_CHIPS,
    EXO_RIG_THRUSTERS,
    EXO_RIG_WINGS,
    GACHA_BANNERS,
    GACHA_PITY_SR,
    GACHA_PITY_SSR,
    GACHA_SOFT_PITY_SSR,
    HULL_MUTATORS,
    MAJOR_TEAM_BUFFS,
    PAINT_ORDER,
    RELICS,
    RUN_MODIFIERS,
    SECTORS,
    SHARD_EXCLUSIVE_SHIPS,
    SHIP_ORDER,
    SHIP_PAINTS,
    SHIP_PARTS,
    SHIP_ROLE_MAP,
    SHIP_ROLES,
    SHIP_SKINS,
    SHIPS,
    SKILL_TREE,
    SKIN_ORDER,
    TEAM_BUFFS,
    UPGRADES,
    WINGMATE_ROLE_BONUSES,
    compute_exo_rig_stats,
    compute_meta_bonuses,
    get_active_banner_rotation,
    is_exo_rig_blueprint_complete,
    is_exo_rig_unlocked,
    part_upgrade_cost,
)
from src.game.hub import HUB_ROOMS, HUB_STATIONS, AnchorageHub
from src.game.world import GameWorld

RARITY_COLS = {
    "COMMON": config.UI_CYAN,
    "RARE": config.UI_MINT,
    "EPIC": config.UI_VIOLET,
    "MYTHIC": config.UI_GOLD,
}


def _rainbow_col(t: float, offset: float = 0.0) -> tuple[int, int, int]:
    r, g, b = colorsys.hsv_to_rgb((t * 0.45 + offset) % 1.0, 0.88, 1.0)
    return (int(r * 255), int(g * 255), int(b * 255))


class HUD:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.surface = pygame.Surface((width, height), pygame.SRCALPHA)
        self.buttons: list[tuple[pygame.Rect, str, object]] = []
        self.sliders: list[tuple[pygame.Rect, str, float]] = []
        self.last_gacha_result: str = ""
        self.hovered_skill_id: str | None = None
        self.selected_skill_id: str | None = None
        self.skill_unlock_anim: dict | None = None
        self.refit_anim: dict | None = None
        self.warp_drop_anim: dict | None = None
        self.ui_ripples: list[dict] = []
        self._last_hover_key: str | None = None
        self.ui_time: float = 0.0

        # Vast Draggable & Zoomable Skill Tree state
        self.skill_pan_x: float = 0.0
        self.skill_pan_y: float = 0.0
        self.skill_zoom: float = 0.72
        self.skill_dragging: bool = False
        self.skill_canvas_rect: pygame.Rect = pygame.Rect(0, 0, 100, 100)

        # Relic Vault filter & scroll state
        self.relic_tab: str = "all"  # all | core | tactical | aux
        self.relic_scroll: int = 0

        # Animated Genshin Wish & Cosmetic Fabricator Reveal state
        self.gacha_anim_active: bool = False
        self.gacha_anim_time: float = 0.0
        self.gacha_mode: str = "wish"  # 'wish' | 'cosmetic' | 'ship'
        self.gacha_results: list[tuple[str, bool, str]] = []  # (ship_id, is_new, tier)
        self.wish_results: list[dict] = []
        self.cosmetic_results: list[dict] = []
        self.hangar_tab: str = "all"  # 'all' | 'display'
        self.hangar_page: int = 0
        self.warp_page: int = 0
        self.warp_selected_sector: int = 0
        self.ascension_heat: int = 0
        self.codex_tab: str = "hostiles"  # 'hostiles' | 'bosses' | 'ai'
        self.codex_evo_page: int = 0
        self.codex_selected_enemy: str = "chaser"
        self.codex_selected_boss: str = "boss_helios"

        self.safe_x: int = config.compute_safe_inset_x(self.width, self.height)
        self._init_fonts()

    @staticmethod
    def _load_font(size: int, bold: bool = False) -> pygame.font.Font:
        """Android-safe font loader: uses SysFont on desktop and falls back cleanly to built-in Font(None)."""
        if not config.IS_ANDROID:
            try:
                return pygame.font.SysFont("bahnschrift,segoeui,arial", size, bold=bold)
            except Exception:
                pass
        try:
            f = pygame.font.Font(None, max(12, int(round(size * 1.18))))
            f.set_bold(bold)
            return f
        except Exception:
            return pygame.font.SysFont(None, max(12, int(round(size * 1.18))), bold=bold)

    def _init_fonts(self) -> None:
        pygame.font.init()
        self.f_title = self._load_font(58, bold=True)
        self.f_cut = self._load_font(44, bold=True)
        self.f_h1 = self._load_font(26, bold=True)
        self.f_h2 = self._load_font(18, bold=True)
        self.f_body = self._load_font(14, bold=False)
        self.f_bold = self._load_font(14, bold=True)
        self.f_small = self._load_font(12, bold=True)

    def resize(self, width: int, height: int) -> None:
        if width > 0 and height > 0:
            self.safe_x = config.compute_safe_inset_x(width, height)
            if width != self.width or height != self.height:
                self.width = width
                self.height = height
                self.surface = pygame.Surface((width, height), pygame.SRCALPHA)

    def clear(self) -> None:
        self.surface.fill((0, 0, 0, 0))
        self.buttons.clear()
        self.sliders.clear()

    def hit_test(self, mx: int, my: int) -> tuple[str, object] | None:
        for rect, action, payload in reversed(self.buttons):
            if rect.collidepoint(mx, my):
                return (action, payload)
        # Generous thumb hit slop on touch devices so small buttons never miss
        if config.USE_TOUCH_CONTROLS:
            for rect, action, payload in reversed(self.buttons):
                if rect.inflate(14, 14).collidepoint(mx, my):
                    return (action, payload)
        return None

    def slider_hit_test(self, mx: int, my: int) -> tuple[str, float] | None:
        for rect, key, max_val in self.sliders:
            if rect.inflate(8, 12).collidepoint(mx, my):
                frac = max(0.0, min(1.0, (mx - rect.x) / max(1, rect.w)))
                return (key, frac * max_val)
        return None

    def start_gacha_anim(self, results: list[tuple[str, bool, str]]) -> None:
        self.gacha_mode = "ship"
        self.gacha_anim_active = True
        self.gacha_anim_time = 0.0
        self.gacha_results = results

    def start_wish_anim(self, results: list[dict]) -> None:
        self.gacha_mode = "wish"
        self.gacha_anim_active = True
        self.gacha_anim_time = 0.0
        self.wish_results = results

    def start_cosmetic_anim(self, results: list[dict]) -> None:
        self.gacha_mode = "cosmetic"
        self.gacha_anim_active = True
        self.gacha_anim_time = 0.0
        self.cosmetic_results = results

    def start_refit_anim(
        self,
        kind: str,
        accent: tuple[int, int, int],
        label: str,
        prev_skin: str = "standard",
        prev_paint: str = "default",
    ) -> None:
        self.refit_anim = {
            "kind": kind,
            "t": 0.0,
            "dur": 1.15,
            "accent": accent,
            "label": label,
            "prev_skin": prev_skin,
            "prev_paint": prev_paint,
        }

    def start_skill_unlock_anim(self, nid: str, col: tuple[int, int, int]) -> None:
        self.skill_unlock_anim = {"nid": nid, "t": 0.0, "dur": 1.15, "col": col}

    def start_warp_drop_cinematic(
        self,
        title: str,
        subtitle: str,
        accent: tuple[int, int, int],
        save_data: dict,
        squad_count: int = 1,
        is_pvp: bool = False,
    ) -> None:
        sid = save_data.get("selected_ship", "vex_09")
        sdata = save_data.get("owned_ships", {}).get(sid, {})
        self.warp_drop_anim = {
            "title": title,
            "subtitle": subtitle,
            "accent": accent,
            "t": 0.0,
            "dur": 1.85,
            "ship_id": sid,
            "parts": dict(sdata.get("parts", {})),
            "paint": sdata.get("paint", "default"),
            "skin": sdata.get("skin", "standard"),
            "squad_count": max(1, min(4, int(squad_count))),
            "is_pvp": bool(is_pvp),
        }

    def spawn_ui_ripple(self, x: int, y: int, col: tuple[int, int, int] = config.UI_CYAN) -> None:
        self.ui_ripples.append({"x": x, "y": y, "t": 0.0, "dur": 0.34, "col": col})

    def check_hover_changed(self, mx: int, my: int) -> bool:
        hit = self.hit_test(mx, my)
        key = f"{hit[0]}:{hit[1]}" if hit is not None else None
        changed = (key is not None and key != self._last_hover_key)
        self._last_hover_key = key
        return changed

    def draw_ui_ripples(self) -> None:
        for rp in self.ui_ripples:
            p = min(1.0, rp["t"] / rp["dur"])
            inv = 1.0 - p
            rad = int(8 + p * 34)
            col = rp["col"]
            alpha = int(220 * inv)
            if alpha <= 4:
                continue
            ov = pygame.Surface((rad * 2 + 8, rad * 2 + 8), pygame.SRCALPHA)
            c = rad + 4
            pygame.draw.circle(ov, (*col[:3], alpha), (c, c), rad, 2)
            for k in range(6):
                a = k * (math.tau / 6.0) + p * 0.9
                r0 = max(2, int(rad * 0.55))
                r1 = int(rad + 4)
                pygame.draw.line(ov, (*col[:3], int(alpha * 0.8)), (c + int(math.cos(a) * r0), c + int(math.sin(a) * r0)), (c + int(math.cos(a) * r1), c + int(math.sin(a) * r1)), 2)
            self.surface.blit(ov, (rp["x"] - c, rp["y"] - c))

    def draw_warp_drop_cinematic(self) -> None:
        wd = self.warp_drop_anim
        if wd is None:
            return
        t = wd["t"]
        dur = wd["dur"]
        prog = min(1.0, t / dur)
        fade = 1.0 if prog < 0.74 else max(0.0, (1.0 - prog) / 0.26)
        cx, cy = self.width // 2, self.height // 2
        col = wd["accent"]

        ov = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        ov.fill((4, 7, 16, int(218 * fade)))

        # Radial hyperspace warp star-streaks rushing outward from portal vortex
        for k in range(28):
            a = k * (math.tau / 28.0) + prog * 0.45
            r0 = 36 + ((k * 37 + int(t * 580)) % 360)
            r1 = r0 + int(68 + 80 * (1.0 - min(1.0, prog * 1.4)))
            x0, y0 = cx + int(math.cos(a) * r0), cy + int(math.sin(a) * r0)
            x1, y1 = cx + int(math.cos(a) * r1), cy + int(math.sin(a) * r1)
            pygame.draw.line(ov, (*col[:3], int(165 * fade)), (x0, y0), (x1, y1), 2)

        # Expanding portal vortex rings + floor drop shockwave
        ring_p = min(1.0, prog / 0.55)
        ring_r = int(42 + ring_p * 250)
        pygame.draw.circle(ov, (*col[:3], int(210 * fade)), (cx, cy), ring_r, 3)
        pygame.draw.circle(ov, (255, 255, 255, int(145 * fade)), (cx, cy), max(8, int(ring_r * 0.62)), 2)

        # Cinematic letterbox bars
        bar_h = int(68 * fade)
        if bar_h > 2:
            pygame.draw.rect(ov, (6, 9, 18, int(245 * fade)), (0, 0, self.width, bar_h))
            pygame.draw.rect(ov, (6, 9, 18, int(245 * fade)), (0, self.height - bar_h, self.width, bar_h))
            pygame.draw.line(ov, (*col[:3], int(210 * fade)), (0, bar_h), (self.width, bar_h), 2)
            pygame.draw.line(ov, (*col[:3], int(210 * fade)), (0, self.height - bar_h), (self.width, self.height - bar_h), 2)

        # Formation Warp-In Ships (Solo, Multi-Pilot Co-op V-Formation, or 1v1 PVP Clash!)
        drop_e = min(1.0, prog / 0.52)
        ease = 1.0 - (1.0 - drop_e) ** 3
        if wd["is_pvp"]:
            p1x = int(cx - 420 + ease * 270)
            p2x = int(cx + 420 - ease * 270)
            pygame.draw.line(ov, (82, 232, 255, int(190 * fade)), (p1x - 160, cy - 18), (p1x, cy - 18), 4)
            pygame.draw.line(ov, (255, 86, 126, int(190 * fade)), (p2x + 160, cy - 18), (p2x, cy - 18), 4)
            icons.draw_ship_preview(ov, p1x, cy - 18, 1.9, wd["ship_id"], wd["parts"], paint_id=wd["paint"], skin_id=wd["skin"])
            icons.draw_ship_preview(ov, p2x, cy - 18, 1.9, "kestrel_iv", wd["parts"], paint_id="crimson_overdrive", skin_id="standard")
            vs_s = self.f_cut.render("VS", True, config.UI_GOLD)
            vs_s.set_alpha(int(255 * fade))
            ov.blit(vs_s, vs_s.get_rect(center=(cx, cy - 18)))
        else:
            sq = wd["squad_count"]
            sq_cols = [config.UI_CYAN, config.UI_MINT, config.UI_GOLD, config.UI_CRIMSON]
            sq_offs = [(0, 0)] if sq == 1 else ([(-86, 24), (86, 24)] if sq == 2 else ([(0, -20), (-118, 34), (118, 34)] if sq == 3 else [(-54, -18), (54, -18), (-150, 38), (150, 38)]))
            for i, (ox, oy) in enumerate(sq_offs):
                sx_s = cx + ox
                sy_s = int(self.height + 90 - ease * (self.height * 0.5 + 112 - oy))
                scol = sq_cols[i % len(sq_cols)]
                pygame.draw.line(ov, (*scol[:3], int(185 * fade)), (sx_s, sy_s + 18), (sx_s, sy_s + 145), 4)
                icons.draw_ship_preview(ov, sx_s, sy_s, 1.85 if i == 0 else 1.45, wd["ship_id"], wd["parts"], paint_id=wd["paint"], skin_id=wd["skin"])
                if sq > 1:
                    pt = self.f_small.render(f"P{i + 1}", True, scol)
                    pt.set_alpha(int(240 * fade))
                    ov.blit(pt, pt.get_rect(center=(sx_s, sy_s + 46)))

        # Mode & Floor Title Reveal Banner
        if prog >= 0.24:
            bp = min(1.0, (prog - 0.24) / 0.28)
            ba = int(255 * min(bp, fade))
            ts = self.f_cut.render(wd["title"], True, (255, 255, 255))
            ss = self.f_h2.render(wd["subtitle"], True, col)
            ts.set_alpha(ba)
            ss.set_alpha(ba)
            ov.blit(ts, ts.get_rect(center=(cx, cy + 92)))
            ov.blit(ss, ss.get_rect(center=(cx, cy + 132)))

        self.surface.blit(ov, (0, 0))

    def step_animations(self, dt: float) -> None:
        self.ui_time += dt
        if self.gacha_anim_active:
            self.gacha_anim_time += dt
        if self.refit_anim is not None:
            self.refit_anim["t"] += dt
            if self.refit_anim["t"] >= self.refit_anim["dur"]:
                self.refit_anim = None
        if self.skill_unlock_anim is not None:
            self.skill_unlock_anim["t"] += dt
            if self.skill_unlock_anim["t"] >= self.skill_unlock_anim["dur"]:
                self.skill_unlock_anim = None
        if self.warp_drop_anim is not None:
            self.warp_drop_anim["t"] += dt
            if self.warp_drop_anim["t"] >= self.warp_drop_anim["dur"]:
                self.warp_drop_anim = None
        for rp in self.ui_ripples:
            rp["t"] += dt
        self.ui_ripples = [rp for rp in self.ui_ripples if rp["t"] < rp["dur"]]

    # -----------------------------------------------------------------------
    # PRIMITIVE UI HELPERS
    # -----------------------------------------------------------------------
    def _panel(self, rect: pygame.Rect, border_col=config.UI_BORDER, fill=config.UI_PANEL, radius: int = 10) -> None:
        pygame.draw.rect(self.surface, fill, rect, border_radius=radius)
        pygame.draw.rect(self.surface, border_col, rect, 2, border_radius=radius)

    def _button(
        self, rect: pygame.Rect, label: str, action: str, payload: object = None,
        accent=config.UI_CYAN, mouse_pos: tuple[int, int] = (0, 0), disabled: bool = False,
    ) -> None:
        hov = (not disabled) and rect.collidepoint(mouse_pos)
        if disabled:
            bg = (22, 26, 38, 210)
            bcol = (52, 60, 82)
            tcol = (105, 118, 140)
        elif hov:
            bg = (min(255, accent[0] // 3 + 28), min(255, accent[1] // 3 + 28), min(255, accent[2] // 3 + 28), 245)
            bcol = accent
            tcol = (255, 255, 255)
        else:
            bg = (18, 25, 42, 232)
            bcol = (accent[0] // 2 + 40, accent[1] // 2 + 40, accent[2] // 2 + 40)
            tcol = config.UI_TEXT

        pygame.draw.rect(self.surface, bg, rect, border_radius=7)
        pygame.draw.rect(self.surface, bcol, rect, 2, border_radius=7)
        txt = self.f_bold.render(label, True, tcol)
        self.surface.blit(txt, txt.get_rect(center=rect.center))
        if not disabled:
            self.buttons.append((rect, action, payload))

    def _draw_shard_glyph(self, cx: int, cy: int, r: int = 8, col: tuple[int, int, int] = (255, 92, 188)) -> None:
        pts = [(cx, cy - r), (cx + int(r * 0.72), cy), (cx, cy + r), (cx - int(r * 0.72), cy)]
        pygame.draw.polygon(self.surface, col, pts)
        pygame.draw.polygon(self.surface, (255, 235, 250), pts, 1)
        pygame.draw.line(self.surface, (255, 255, 255), (cx, cy - r + 2), (cx, cy + r - 2), 1)

    def _draw_stat_glyph(self, kind: str, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
        if kind == "HP":
            pygame.draw.rect(self.surface, col, (cx - r // 3, cy - r + 1, r * 2 // 3, r * 2 - 2), border_radius=1)
            pygame.draw.rect(self.surface, col, (cx - r + 1, cy - r // 3, r * 2 - 2, r * 2 // 3), border_radius=1)
        elif kind == "DMG":
            pygame.draw.polygon(self.surface, col, [(cx, cy - r), (cx + r - 1, cy + r - 2), (cx, cy + r // 3), (cx - r + 1, cy + r - 2)], 2)
        elif kind == "ROF":
            for dx in (-4, 0, 4):
                pygame.draw.line(self.surface, col, (cx + dx, cy - r + 2), (cx + dx, cy + r - 2), 2)
        elif kind == "CRIT":
            pygame.draw.circle(self.surface, col, (cx, cy), r - 2, 1)
            pygame.draw.line(self.surface, col, (cx - r, cy), (cx + r, cy), 1)
            pygame.draw.line(self.surface, col, (cx, cy - r), (cx, cy + r), 1)
        elif kind == "SPD":
            pygame.draw.polygon(self.surface, col, [(cx - r + 1, cy - r + 2), (cx + 2, cy), (cx - r + 1, cy + r - 2)], 2)
            pygame.draw.polygon(self.surface, col, [(cx, cy - r + 2), (cx + r - 1, cy), (cx, cy + r - 2)], 2)
        elif kind == "LEECH":
            pygame.draw.polygon(self.surface, col, [(cx, cy - r), (cx + r - 2, cy + 2), (cx, cy + r), (cx - r + 2, cy + 2)], 2)
        elif kind == "ARMOR":
            pygame.draw.polygon(self.surface, col, [(cx - r + 1, cy - r + 2), (cx + r - 1, cy - r + 2), (cx + r - 2, cy + 2), (cx, cy + r), (cx - r + 2, cy + 2)], 2)
        else:  # PIERCE
            pygame.draw.line(self.surface, col, (cx - r, cy + r - 2), (cx + r, cy - r + 2), 2)
            pygame.draw.circle(self.surface, col, (cx + r - 2, cy - r + 3), 2)

    def _draw_mod_glyph(self, mod_id: str, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
        if mod_id == "mod_fog":
            pygame.draw.circle(self.surface, col, (cx, cy), r, 1)
            pygame.draw.circle(self.surface, col, (cx, cy), max(3, r // 2), 2)
            pygame.draw.circle(self.surface, (255, 255, 255), (cx, cy), 2)
        elif mod_id == "mod_siege_laser":
            pygame.draw.line(self.surface, col, (cx - r, cy), (cx + r, cy), 3)
            pygame.draw.circle(self.surface, (255, 255, 255), (cx, cy), 4)
        elif mod_id == "mod_ghost_coop":
            pygame.draw.circle(self.surface, col, (cx, cy - 2), r - 2, 1)
            pygame.draw.line(self.surface, col, (cx - r + 3, cy + r - 2), (cx + r - 3, cy + r - 2), 2)
        elif mod_id == "mod_big_bullets":
            pygame.draw.circle(self.surface, col, (cx, cy), r - 1, 2)
            pygame.draw.circle(self.surface, col, (cx, cy), max(3, r // 2))
        elif mod_id == "mod_fast_enemies":
            pygame.draw.polygon(self.surface, col, [(cx - r + 1, cy - r + 3), (cx + 1, cy), (cx - r + 1, cy + r - 3)], 2)
            pygame.draw.polygon(self.surface, col, [(cx + 1, cy - r + 3), (cx + r, cy), (cx + 1, cy + r - 3)], 2)
        elif mod_id == "mod_big_swarm":
            for ox, oy in [(-5, -4), (5, -4), (0, 2), (-5, 6), (5, 6)]:
                pygame.draw.circle(self.surface, col, (cx + ox, cy + oy), 2)
        elif mod_id == "mod_titan_hulls":
            pts = [(cx, cy - r), (cx + r, cy - r // 2), (cx + r, cy + r // 2), (cx, cy + r), (cx - r, cy + r // 2), (cx - r, cy - r // 2)]
            pygame.draw.polygon(self.surface, col, pts, 2)
        elif mod_id == "mod_double_boss":
            pygame.draw.polygon(self.surface, col, [(cx - 5, cy - 6), (cx - 1, cy + 5), (cx - 9, cy + 5)], 2)
            pygame.draw.polygon(self.surface, col, [(cx + 5, cy - 6), (cx + 9, cy + 5), (cx + 1, cy + 5)], 2)
        elif mod_id == "mod_x2_diff":
            pygame.draw.line(self.surface, col, (cx - r + 2, cy - r + 2), (cx + r - 2, cy + r - 2), 2)
            pygame.draw.line(self.surface, col, (cx + r - 2, cy - r + 2), (cx - r + 2, cy + r - 2), 2)
            pygame.draw.circle(self.surface, col, (cx, cy), r, 1)
        elif mod_id == "mod_glass":
            pygame.draw.polygon(self.surface, col, [(cx, cy - r), (cx + r - 2, cy), (cx, cy + r), (cx - r + 2, cy)], 2)
            pygame.draw.line(self.surface, col, (cx - 3, cy - 4), (cx + 3, cy + 4), 1)
        elif mod_id == "mod_ricochet":
            pygame.draw.lines(self.surface, col, False, [(cx - r + 2, cy + r - 3), (cx, cy - r + 3), (cx + r - 2, cy + r - 3)], 2)
        else:  # mod_zero_g
            pygame.draw.ellipse(self.surface, col, (cx - r, cy - r // 2, r * 2, r), 2)
            pygame.draw.circle(self.surface, (255, 255, 255), (cx, cy), 3)

    def _draw_emblem_glyph(self, emblem_id: int, cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
        if emblem_id == 0:
            icons.draw_star5(self.surface, cx, cy, r, col, filled=True)
        elif emblem_id == 1:
            pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
            pygame.draw.polygon(self.surface, col, pts, 2)
            pygame.draw.circle(self.surface, col, (cx, cy), max(3, r // 3))
        elif emblem_id == 2:
            pts = [(cx, cy - r), (cx + r, cy + r - 2), (cx, cy + r // 3), (cx - r, cy + r - 2)]
            pygame.draw.polygon(self.surface, col, pts, 2)
        else:
            pygame.draw.circle(self.surface, col, (cx, cy), r, 2)
            pygame.draw.circle(self.surface, col, (cx, cy), max(3, r // 2), 1)

    def _draw_currency_pills(self, right_x: int, cy: int, save_data: dict) -> int:
        cores = save_data.get("starlight_cores", 0)
        aeth = save_data.get("aetherium", 0)
        shards = save_data.get("sovereign_shards", 0)

        c_txt = self.f_bold.render(str(cores), True, config.UI_VIOLET)
        cw = c_txt.get_width() + 36
        c_rect = pygame.Rect(right_x - cw, cy - 15, cw, 30)
        pygame.draw.rect(self.surface, (24, 18, 42, 235), c_rect, border_radius=15)
        pygame.draw.rect(self.surface, config.UI_VIOLET, c_rect, 1, border_radius=15)
        icons.draw_core_icon(self.surface, c_rect.x + 15, cy, 8)
        self.surface.blit(c_txt, (c_rect.x + 28, cy - c_txt.get_height() // 2))

        a_txt = self.f_bold.render(str(aeth), True, config.UI_GOLD)
        aw = a_txt.get_width() + 36
        a_rect = pygame.Rect(c_rect.x - 10 - aw, cy - 15, aw, 30)
        pygame.draw.rect(self.surface, (38, 30, 14, 235), a_rect, border_radius=15)
        pygame.draw.rect(self.surface, config.UI_GOLD, a_rect, 1, border_radius=15)
        icons.draw_aether_icon(self.surface, a_rect.x + 15, cy, 8)
        self.surface.blit(a_txt, (a_rect.x + 28, cy - a_txt.get_height() // 2))

        s_col = (255, 92, 188)
        s_txt = self.f_bold.render(str(shards), True, s_col)
        sw = s_txt.get_width() + 36
        s_rect = pygame.Rect(a_rect.x - 10 - sw, cy - 15, sw, 30)
        pygame.draw.rect(self.surface, (38, 16, 36, 235), s_rect, border_radius=15)
        pygame.draw.rect(self.surface, s_col, s_rect, 1, border_radius=15)
        self._draw_shard_glyph(s_rect.x + 15, cy, 7, s_col)
        self.surface.blit(s_txt, (s_rect.x + 28, cy - s_txt.get_height() // 2))
        return s_rect.x

    def _modal_frame(self, title: str, station_id: str, accent, save_data: dict, mouse_pos: tuple[int, int]) -> pygame.Rect:
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((4, 7, 14, 178))
        self.surface.blit(dim, (0, 0))

        mw = min(1080, self.width - 48 - self.safe_x * 2)
        mh = min(630, self.height - 48)
        rect = pygame.Rect((self.width - mw) // 2, (self.height - mh) // 2, mw, mh)
        self._panel(rect, border_col=accent, fill=(10, 14, 24, 246), radius=14)

        hy = rect.y + 30
        icons.draw_station_icon(self.surface, station_id, rect.x + 32, hy, 14, accent)
        t_surf = self.f_h1.render(title, True, accent)
        self.surface.blit(t_surf, (rect.x + 56, hy - t_surf.get_height() // 2))

        close_rect = pygame.Rect(rect.right - 92, hy - 15, 76, 30)
        self._button(close_rect, "ESC", "close_modal", None, config.UI_CRIMSON, mouse_pos)
        self._draw_currency_pills(close_rect.x - 14, hy, save_data)

        pygame.draw.line(self.surface, (42, 56, 86), (rect.x + 18, rect.y + 60), (rect.right - 18, rect.y + 60), 1)
        return rect

    # -----------------------------------------------------------------------
    # 1. TITLE SCREEN (Endless Space 2 Curved Orbital UI over Live Action)
    # -----------------------------------------------------------------------
    def _draw_title_menu_icon(self, kind: str, cx: int, cy: int, col: tuple[int, int, int]) -> None:
        if kind == "dock":
            # Orbital station hex + docking bracket
            pts = [(cx + int(math.cos(i * math.tau / 6 - math.pi / 6) * 9), cy + int(math.sin(i * math.tau / 6 - math.pi / 6) * 9)) for i in range(6)]
            pygame.draw.polygon(self.surface, col, pts, 2)
            pygame.draw.circle(self.surface, col, (cx, cy), 3)
        elif kind == "launch":
            # Forward launch arrow / ship chevron
            pts = [(cx + 9, cy), (cx - 6, cy - 8), (cx - 2, cy), (cx - 6, cy + 8)]
            pygame.draw.polygon(self.surface, col, pts, 2)
        elif kind == "coop":
            # Linked squad network nodes
            pygame.draw.line(self.surface, col, (cx - 6, cy - 5), (cx + 6, cy), 2)
            pygame.draw.line(self.surface, col, (cx - 6, cy + 5), (cx + 6, cy), 2)
            for nx, ny in [(cx - 6, cy - 5), (cx - 6, cy + 5), (cx + 6, cy)]:
                pygame.draw.circle(self.surface, (8, 16, 28), (nx, ny), 3)
                pygame.draw.circle(self.surface, col, (nx, ny), 3, 2)
        elif kind == "profile":
            # Pilot crest diamond + visor bar
            pts = [(cx, cy - 9), (cx + 8, cy), (cx, cy + 9), (cx - 8, cy)]
            pygame.draw.polygon(self.surface, col, pts, 2)
            pygame.draw.line(self.surface, col, (cx - 4, cy), (cx + 4, cy), 2)
        elif kind == "settings":
            icons.draw_gear_icon(self.surface, cx, cy, 9, col)
        elif kind == "exit":
            # Door frame + exit arrow
            pygame.draw.lines(self.surface, col, False, [(cx + 2, cy - 8), (cx - 7, cy - 8), (cx - 7, cy + 8), (cx + 2, cy + 8)], 2)
            pygame.draw.line(self.surface, col, (cx - 2, cy), (cx + 8, cy), 2)
            pygame.draw.lines(self.surface, col, False, [(cx + 4, cy - 4), (cx + 8, cy), (cx + 4, cy + 4)], 2)

    def draw_title(self, save_data: dict, mouse_pos: tuple[int, int], time_sec: float) -> None:
        self.clear()
        w, h = self.width, self.height
        if not hasattr(self, "_title_hover_prog"):
            self._title_hover_prog: dict[str, float] = {}

        # 1. Responsive full-screen left orbital horizon scrim (notch safe-area aware!)
        min_icon_x = max(56 + self.safe_x, int(w * 0.055) + self.safe_x)
        arc_r = int(h * 1.08)
        rail_r = arc_r - max(82, int(w * 0.072))
        outer_r = arc_r + max(42, int(w * 0.036))
        y_top = h * 0.22
        y_bot = h * 0.78
        arc_cy = h // 2
        max_dy = max(abs(y_top - arc_cy), abs(y_bot - arc_cy))
        rail_edge_x = math.sqrt(max(1.0, rail_r * rail_r - max_dy * max_dy))
        arc_cx = int(min_icon_x - rail_edge_x)

        def _arc_x(y_val: float, radius: float) -> float:
            dy = y_val - arc_cy
            rem = max(0.0, radius * radius - dy * dy)
            return arc_cx + math.sqrt(rem)

        steps = 48
        curve_pts = [(_arc_x(i * h / steps, arc_r), i * h / steps) for i in range(steps + 1)]
        poly_pts = [(0.0, 0.0)] + curve_pts + [(0.0, float(h))]
        scrim = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.polygon(scrim, (5, 11, 22, 168), poly_pts)
        if len(curve_pts) >= 2:
            pygame.draw.lines(scrim, (64, 198, 245, 32), False, curve_pts, 14)
            pygame.draw.lines(scrim, (112, 225, 255, 86), False, curve_pts, 4)
            pygame.draw.lines(scrim, (200, 244, 255, 190), False, curve_pts, 2)
        outer_pts = [(_arc_x(i * h / steps, outer_r), i * h / steps) for i in range(steps + 1)]
        rail_pts = [(_arc_x(i * h / steps, rail_r), i * h / steps) for i in range(steps + 1)]
        pygame.draw.lines(scrim, (140, 212, 245, 64), False, outer_pts, 1)
        pygame.draw.lines(scrim, (125, 208, 248, 88), False, rail_pts, 1)
        self.surface.blit(scrim, (0, 0))

        # 2. Curved Orbital Menu Items (Clean 4-Node Arc: Anchorage, Quick Launch, Settings, Exit)
        menu_items = [
            ("ENTER ANCHORAGE", "enter_hub",     "dock",     "Dock at Anchorage Hub: Hangar, Skill Tree, Co-op, Hunt & Endless"),
            ("QUICK LAUNCH",    "quick_launch",  "launch",   "Deploy immediately into Campaign Sector 1 with your active hull"),
            ("SETTINGS",        "open_settings", "settings", "Audio mix, neon bloom strength, controls, and display"),
            ("EXIT",            "quit",          "exit",     "Save pilot telemetry and exit Starlock Abyss"),
        ]
        n_items = len(menu_items)
        hovered_tip: tuple[int, int, str] | None = None

        for idx, (label, action, icon_kind, tip) in enumerate(menu_items):
            frac = idx / max(1, n_items - 1)
            by = int(y_top + (y_bot - y_top) * frac)
            base_bx = int(_arc_x(by, rail_r))
            hit_rect = pygame.Rect(base_bx - 26, by - 24, 290, 48)
            is_hov = hit_rect.collidepoint(mouse_pos)
            self.buttons.append((hit_rect, action, None))

            # Smooth spring-eased hover progress (0.0 -> 1.0)
            prev_p = self._title_hover_prog.get(action, 0.0)
            hp = prev_p + ((1.0 if is_hov else 0.0) - prev_p) * 0.24
            if abs(hp) < 0.005:
                hp = 0.0
            self._title_hover_prog[action] = hp

            slide_x = int(hp * 14.0)
            bx = base_bx + slide_x
            circ_col = config.UI_GOLD if action == "enter_hub" else (config.UI_CRIMSON if action == "quit" else config.UI_CYAN)
            idle_col = (92, 188, 224)
            draw_col = (
                int(idle_col[0] + (circ_col[0] - idle_col[0]) * hp),
                int(idle_col[1] + (circ_col[1] - idle_col[1]) * hp),
                int(idle_col[2] + (circ_col[2] - idle_col[2]) * hp),
            )

            # Animated horizontal glow bar behind label
            bar_w = int(226 + hp * 46)
            bar_h = int(34 + hp * 6)
            bar_surf = pygame.Surface((bar_w, bar_h), pygame.SRCALPHA)
            br_r = int(14 + (draw_col[0] * 0.34 - 14) * hp)
            br_g = int(28 + (draw_col[1] * 0.34 - 28) * hp)
            br_b = int(48 + (draw_col[2] * 0.34 - 48) * hp)
            max_a = int(84 + hp * 88)
            for seg in range(12):
                sa = int(max_a * (1.0 - seg / 12.0) ** 1.25)
                sx0 = int(seg * (bar_w / 12.0))
                sw = int(bar_w / 12.0) + 1
                pygame.draw.rect(bar_surf, (br_r, br_g, br_b, sa), (sx0, 0, sw, bar_h))
            if hp > 0.05:
                pygame.draw.rect(bar_surf, (*draw_col, int(215 * hp)), (0, 0, 4, bar_h))
                pygame.draw.line(bar_surf, (*draw_col, int(140 * hp)), (0, 0), (int(bar_w * 0.72), 0), 1)
                pygame.draw.line(bar_surf, (*draw_col, int(140 * hp)), (0, bar_h - 1), (int(bar_w * 0.72), bar_h - 1), 1)
            self.surface.blit(bar_surf, (bx + 10, by - bar_h // 2))

            # Animated connector tick from orbital rail to shifted medallion
            if hp > 0.05:
                pygame.draw.line(self.surface, (*draw_col, int(185 * hp)), (base_bx, by), (bx - 21, by), 2)
                pygame.draw.circle(self.surface, draw_col, (base_bx, by), 3)

            # Circular orbital medallion + pulsing rotating reticle on hover
            med_r = int(21 + hp * 3.5)
            if hp > 0.04:
                pulse_r = med_r + 4 + int(3.0 * math.sin(time_sec * 7.5 + idx))
                pygame.draw.circle(self.surface, (*draw_col, int(72 * hp)), (bx, by), pulse_r, 2)
                ret_a = time_sec * 2.4 + idx
                for seg_k in range(4):
                    a0 = ret_a + seg_k * (math.pi * 0.5)
                    a1 = a0 + 0.55
                    pts = [
                        (bx + int(math.cos(a0 + (a1 - a0) * t / 4.0) * (med_r + 7)),
                         by + int(math.sin(a0 + (a1 - a0) * t / 4.0) * (med_r + 7)))
                        for t in range(5)
                    ]
                    pygame.draw.lines(self.surface, draw_col, False, pts, 2)
            pygame.draw.circle(self.surface, (8, 16, 30, 236), (bx, by), med_r)
            pygame.draw.circle(self.surface, draw_col, (bx, by), med_r, 2 if hp > 0.3 else 1)
            self._draw_title_menu_icon(icon_kind, bx, by, draw_col)

            # Uppercase menu label (slides & brightens smoothly)
            txt_col = (
                int(198 + 52 * hp),
                int(218 + 36 * hp),
                int(236 + 19 * hp),
            )
            lbl_surf = self.f_bold.render(label, True, txt_col)
            self.surface.blit(lbl_surf, (bx + 32, by - lbl_surf.get_height() // 2))

            if is_hov:
                hovered_tip = (bx + 230, by - 16, tip)

        # 3. Center-Right Circular Orbital Title Emblem (scaled cleanly to full screen)
        em_cx = int(w * 0.635)
        em_cy = int(h * 0.465)
        main_r = max(112, min(172, int(min(w, h) * 0.225)))

        # Subtle circular dark radial scrim so title reads crisply over live combat
        em_scrim = pygame.Surface((main_r * 2 + 70, main_r * 2 + 70), pygame.SRCALPHA)
        es_c = main_r + 35
        pygame.draw.circle(em_scrim, (5, 11, 22, 118), (es_c, es_c), main_r + 14)
        pygame.draw.circle(em_scrim, (5, 11, 22, 152), (es_c, es_c), main_r - 12)
        self.surface.blit(em_scrim, (em_cx - es_c, em_cy - es_c))

        # Main luminous cyan-white orbital ring
        pygame.draw.circle(self.surface, (88, 214, 252, 55), (em_cx, em_cy), main_r, 6)
        pygame.draw.circle(self.surface, (168, 238, 255, 220), (em_cx, em_cy), main_r, 2)

        # Two opposing rotating radial tick-mark gauge arcs
        rot_a = time_sec * 0.14
        for band_start in (rot_a - 0.95, rot_a + math.pi - 0.95):
            for k in range(34):
                ang = band_start + k * (1.28 / 34.0)
                r0 = main_r + 5
                r1 = main_r + (14 if k % 4 == 0 else 10)
                p0 = (em_cx + int(math.cos(ang) * r0), em_cy + int(math.sin(ang) * r0))
                p1 = (em_cx + int(math.cos(ang) * r1), em_cy + int(math.sin(ang) * r1))
                pygame.draw.line(self.surface, (152, 232, 255, 200), p0, p1, 1)

        # Inner counter-rotating dotted orbital ring
        dot_r = int(main_r * 0.69)
        dot_rot = -time_sec * 0.10
        for k in range(36):
            ang = dot_rot + k * (math.tau / 36.0)
            dx = em_cx + int(math.cos(ang) * dot_r)
            dy = em_cy + int(math.sin(ang) * dot_r)
            pygame.draw.circle(self.surface, (182, 238, 255, 185), (dx, dy), 2 if k % 6 == 0 else 1)

        # Secondary intersecting moon-ring (lower-right signature detail)
        moon_ang = 0.72 + math.sin(time_sec * 0.35) * 0.04
        mx = em_cx + int(math.cos(moon_ang) * main_r)
        my = em_cy + int(math.sin(moon_ang) * main_r)
        moon_r = int(main_r * 0.31)
        moon_s = pygame.Surface((moon_r * 2 + 12, moon_r * 2 + 12), pygame.SRCALPHA)
        mc = moon_r + 6
        pygame.draw.circle(moon_s, (10, 22, 40, 145), (mc, mc), moon_r)
        pygame.draw.circle(moon_s, (195, 242, 255, 220), (mc, mc), moon_r, 2)
        self.surface.blit(moon_s, (mx - mc, my - mc))

        # Wide-spaced futuristic title inside orbital emblem
        t1 = self.f_h1.render("S T A R L O C K", True, (242, 250, 255))
        t2 = self.f_h1.render("A B Y S S", True, config.UI_CYAN)
        t3 = self.f_small.render(config.SUBTITLE, True, config.UI_GOLD)
        self.surface.blit(t1, t1.get_rect(center=(em_cx, em_cy - 22)))
        self.surface.blit(t2, t2.get_rect(center=(em_cx, em_cy + 14)))
        self.surface.blit(t3, t3.get_rect(center=(em_cx, em_cy + 46)))

        # 4. Compact Active Hull Telemetry badge (bottom-right above ticker)
        ship_id = save_data.get("selected_ship", "vex_09")
        s_owned = save_data.get("owned_ships", {}).get(ship_id, {})
        parts = s_owned.get("parts", {})
        paint_id = s_owned.get("paint", "default")
        skin_id = s_owned.get("skin", "standard")
        ship_meta = SHIPS.get(ship_id, SHIPS["vex_09"])
        callsign = str(save_data.get("profile", {}).get("callsign", "COMMANDER"))[:16]
        diff_cur = DIFFICULTY_TIERS[max(0, min(len(DIFFICULTY_TIERS) - 1, int(save_data.get("difficulty_idx", 0))))]

        badge_r = pygame.Rect(w - 278, h - 102, 260, 62)
        self._panel(badge_r, border_col=(86, 178, 222), fill=(8, 15, 28, 205), radius=10)
        icons.draw_ship_preview(self.surface, badge_r.x + 32, badge_r.centery, 0.78, ship_id, parts, False, paint_id, skin_id)
        self.surface.blit(self.f_bold.render(ship_meta.get("short", ship_meta["name"]), True, (242, 250, 255)), (badge_r.x + 64, badge_r.y + 10))
        self.surface.blit(self.f_small.render(f"{callsign}  |  {diff_cur['name']}", True, diff_cur["col"]), (badge_r.x + 64, badge_r.y + 30))
        self.surface.blit(self.f_small.render(f"BEST {save_data.get('best_score', 0)}", True, config.UI_GOLD), (badge_r.right - 92, badge_r.y + 12))

        # 5. Hover Tooltip (drawn last so it sits cleanly above everything)
        if hovered_tip is not None:
            tx, ty, tip_str = hovered_tip
            tip_s = self.f_small.render(tip_str, True, (222, 236, 248))
            tr = pygame.Rect(tx, ty, tip_s.get_width() + 20, 30)
            pygame.draw.rect(self.surface, (12, 16, 26, 236), tr, border_radius=4)
            pygame.draw.rect(self.surface, (82, 146, 188), tr, 1, border_radius=4)
            self.surface.blit(tip_s, (tr.x + 10, tr.centery - tip_s.get_height() // 2))

        # 6. Sleek Bottom Ticker & Version Bar
        ticker_r = pygame.Rect(0, h - 28, w, 28)
        pygame.draw.rect(self.surface, (6, 10, 20, 205), ticker_r)
        pygame.draw.line(self.surface, (52, 108, 148), (0, h - 28), (w, h - 28), 1)
        bar = "WASD MOVE   |   MOUSE AIM & FIRE   |   SPACE DASH   |   Q ULT   |   ESC SETTINGS"
        self.surface.blit(self.f_small.render(bar, True, config.UI_MUTED), (20, h - 21))
        ver = self.f_small.render("v2.6  STARLOCK ABYSS  //  LIVE SECTOR FEED", True, (118, 198, 232))
        self.surface.blit(ver, (w - ver.get_width() - 18, h - 21))

    # -----------------------------------------------------------------------
    # 2. ANCHORAGE HUB HUD (Multi-Room Minimap + Player Dot + Settings Gear!)
    # -----------------------------------------------------------------------
    def draw_hub(self, hub: AnchorageHub, cam: Camera, save_data: dict, mouse_pos: tuple[int, int]) -> None:
        self.clear()

        for st in HUB_STATIONS:
            sx, sy = cam.world_to_screen(st["x"], st["y"] + (88.0 if st["is_portal"] else 76.0))
            if -120 < sx < self.width + 120 and -50 < sy < self.height + 50:
                active = hub.nearby_station is not None and hub.nearby_station["id"] == st["id"]
                lbl = self.f_small.render(st["label"], True, st["ui"] if active else config.UI_TEXT)
                pw = lbl.get_width() + 38
                prect = pygame.Rect(int(sx - pw // 2), int(sy - 14), pw, 28)
                pygame.draw.rect(self.surface, (10, 15, 26, 225 if active else 185), prect, border_radius=14)
                pygame.draw.rect(self.surface, st["ui"], prect, 2 if active else 1, border_radius=14)
                icons.draw_station_icon(self.surface, st["id"], prect.x + 15, prect.centery, 8, st["ui"])
                self.surface.blit(lbl, (prect.x + 28, prect.centery - lbl.get_height() // 2))

        # Firing Range Dummy Live DPS Pill + Floating Damage Numbers
        dx_s, dy_s = cam.world_to_screen(hub.dummy_x, hub.dummy_y + 54.0)
        if -140 < dx_s < self.width + 140 and -40 < dy_s < self.height + 40:
            dps_txt = f"DPS {int(hub.dummy_dps)}  |  HIT {int(hub.dummy_last_hit)}  |  TOT {int(hub.dummy_total_dmg)}"
            ds = self.f_small.render(dps_txt, True, config.UI_GOLD)
            dr = pygame.Rect(int(dx_s - ds.get_width() // 2 - 22), int(dy_s - 13), ds.get_width() + 34, 26)
            pygame.draw.rect(self.surface, (10, 14, 24, 224), dr, border_radius=13)
            pygame.draw.rect(self.surface, config.UI_ORANGE, dr, 1, border_radius=13)
            pygame.draw.circle(self.surface, config.UI_ORANGE, (dr.x + 12, dr.centery), 5, 2)
            pygame.draw.circle(self.surface, config.UI_CRIMSON, (dr.x + 12, dr.centery), 2)
            self.surface.blit(ds, (dr.x + 24, dr.centery - ds.get_height() // 2))
        for ft in getattr(hub, "texts", []):
            fx, fy = cam.world_to_screen(ft.x, ft.y)
            fs = self.f_bold.render(ft.text, True, ft.col)
            self.surface.blit(fs, fs.get_rect(center=(int(fx), int(fy))))
        # Lively NPC Proximity Callout Bubbles (compact icon + short bark)
        for npc in getattr(hub, "npcs", []):
            if math.hypot(hub.player.x - npc["x"], hub.player.y - npc["y"]) < 155.0:
                nx, ny = cam.world_to_screen(npc["x"], npc["y"] + 34.0)
                if -120 < nx < self.width + 120 and -40 < ny < self.height + 40:
                    ns = self.f_small.render(f"{npc['name']}: {npc['bark']}", True, npc["ui"])
                    nr = pygame.Rect(int(nx - ns.get_width() // 2 - 12), int(ny - 12), ns.get_width() + 24, 24)
                    pygame.draw.rect(self.surface, (10, 15, 28, 224), nr, border_radius=12)
                    pygame.draw.rect(self.surface, npc["ui"], nr, 1, border_radius=12)
                    self.surface.blit(ns, ns.get_rect(center=nr.center))
        if hub.in_firing_range():
            fr_s = self.f_small.render("FIRING RANGE  [LMB]", True, config.UI_ORANGE)
            fr_r = pygame.Rect(self.width // 2 - fr_s.get_width() // 2 - 14, 18, fr_s.get_width() + 28, 26)
            pygame.draw.rect(self.surface, (12, 16, 28, 220), fr_r, border_radius=13)
            pygame.draw.rect(self.surface, config.UI_ORANGE, fr_r, 1, border_radius=13)
            self.surface.blit(fr_s, fr_s.get_rect(center=fr_r.center))

        if hub.nearby_station is not None:
            px, py = cam.world_to_screen(hub.player.x, hub.player.y + 46.0)
            st = hub.nearby_station
            prompt = self.f_bold.render(f"[E] {st['label']}", True, (10, 14, 24))
            pr = pygame.Rect(int(px - prompt.get_width() // 2 - 14), int(py - 14), prompt.get_width() + 28, 28)
            pygame.draw.rect(self.surface, st["ui"], pr, border_radius=14)
            self.surface.blit(prompt, prompt.get_rect(center=pr.center))

        # Top-left compact Ship + Hub pill (notch safe-area aware)
        sx_pad = self.safe_x
        ship = SHIPS.get(hub.player.ship_id, SHIPS["vex_09"])
        tl = pygame.Rect(18 + sx_pad, 16, 236, 52)
        self._panel(tl, border_col=config.UI_GOLD, fill=(10, 14, 24, 220), radius=10)
        icons.draw_ship_preview(self.surface, tl.x + 28, tl.centery, 0.72, hub.player.ship_id, hub.player.parts)
        self.surface.blit(self.f_bold.render(ship["short"], True, config.UI_GOLD), (tl.x + 56, tl.y + 9))
        self.surface.blit(self.f_small.render("ANCHORAGE STATION", True, config.UI_CYAN), (tl.x + 56, tl.y + 28))

        # Top-right Settings Gear button + Currency pills
        set_r = pygame.Rect(self.width - 54 - sx_pad, 18, 36, 36)
        self._panel(set_r, border_col=config.UI_CYAN if set_r.collidepoint(mouse_pos) else config.UI_BORDER, fill=(14, 20, 34, 230), radius=9)
        icons.draw_gear_icon(self.surface, set_r.centerx, set_r.centery, 11, config.UI_CYAN)
        self.buttons.append((set_r, "open_settings", None))
        self._draw_currency_pills(set_r.x - 12, 36, save_data)

        # Bottom-right Anchorage Station Mini-Map (shifted up when Touch Controls are active)
        mm_y = (70 if config.USE_TOUCH_CONTROLS else self.height - 126)
        mm = pygame.Rect(self.width - 186 - sx_pad, mm_y, 168, 110)
        self._panel(mm, border_col=config.UI_CYAN, fill=(10, 14, 24, 215), radius=10)
        self.surface.blit(self.f_small.render("BASE MAP", True, config.UI_CYAN), (mm.x + 10, mm.y + 6))
        sx_scale = (mm.w - 24) / (config.HUB_HALF_W * 2.0)
        sy_scale = (mm.h - 28) / (config.HUB_HALF_H * 2.0)
        mcx, mcy = mm.centerx, mm.centery + 8

        for rm in HUB_ROOMS:
            rx = int(mcx + (rm["cx"] - rm["hw"]) * sx_scale)
            ry = int(mcy - (rm["cy"] + rm["hh"]) * sy_scale)
            rw = max(4, int(rm["hw"] * 2.0 * sx_scale))
            rh = max(4, int(rm["hh"] * 2.0 * sy_scale))
            pygame.draw.rect(self.surface, (28, 40, 66), (rx, ry, rw, rh), border_radius=2)
            pygame.draw.rect(self.surface, (76, 108, 152), (rx, ry, rw, rh), 1, border_radius=2)

        for st in HUB_STATIONS:
            stx = int(mcx + st["x"] * sx_scale)
            sty = int(mcy - st["y"] * sy_scale)
            pygame.draw.circle(self.surface, st["ui"], (stx, sty), 3)

        # Pulsing Player Dot!
        ppx = int(mcx + hub.player.x * sx_scale)
        ppy = int(mcy - hub.player.y * sy_scale)
        pulse = 4 + int(2 * abs(math.sin(hub.time_sec * 6.0)))
        pygame.draw.circle(self.surface, config.UI_GOLD, (ppx, ppy), pulse, 1)
        pygame.draw.circle(self.surface, (255, 255, 255), (ppx, ppy), 3)

    # -----------------------------------------------------------------------
    # 3. SETTINGS & PAUSE OVERLAY (ESC)
    # -----------------------------------------------------------------------
    def draw_settings(self, save_data: dict, in_combat: bool, fullscreen: bool, mouse_pos: tuple[int, int], world: GameWorld | None = None) -> None:
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((4, 7, 14, 205))
        self.surface.blit(dim, (0, 0))

        show_loadout = in_combat and world is not None
        mw, mh = (1020, 560) if show_loadout else (560, 540)
        rect = pygame.Rect((self.width - mw) // 2, (self.height - mh) // 2, mw, mh)
        self._panel(rect, border_col=config.UI_CYAN, fill=(10, 15, 26, 248), radius=14)

        hy = rect.y + 32
        icons.draw_gear_icon(self.surface, rect.x + 34, hy, 14, config.UI_CYAN)
        hdr_txt = "PAUSED  —  TACTICAL LOADOUT & SETTINGS" if show_loadout else "SETTINGS"
        self.surface.blit(self.f_h1.render(hdr_txt, True, config.UI_CYAN), (rect.x + 58, hy - 14))
        self._button(pygame.Rect(rect.right - 92, hy - 15, 76, 30), "ESC", "close_settings", None, config.UI_MINT, mouse_pos)
        pygame.draw.line(self.surface, (42, 56, 86), (rect.x + 20, rect.y + 62), (rect.right - 20, rect.y + 62), 1)

        left_w = 460 if show_loadout else rect.w
        s = save_data.get("settings", {})
        bloom_val = float(s.get("bloom_strength", 0.85 if s.get("bloom", True) else 0.0))
        slider_defs = [
            ("MASTER VOLUME", "master_volume", float(s.get("master_volume", 0.85)), 1.0, config.UI_GOLD),
            ("SFX VOLUME",    "sfx_volume",    float(s.get("sfx_volume", 0.78)),    1.0, config.UI_CYAN),
            ("BGM VOLUME",    "music_volume",  float(s.get("music_volume", 0.55)),  1.0, config.UI_VIOLET),
            ("NEON BLOOM",    "bloom_strength", bloom_val,                          1.5, config.UI_MINT),
        ]
        for i, (lbl, key, val, max_v, col) in enumerate(slider_defs):
            y = rect.y + 78 + i * 54
            self.surface.blit(self.f_bold.render(lbl, True, config.UI_TEXT), (rect.x + 24, y))
            val_txt = "OFF" if (key == "bloom_strength" and val <= 0.01) else f"{int(round(val * 100))}%"
            pct = self.f_bold.render(val_txt, True, col)
            self.surface.blit(pct, (rect.x + left_w - 24 - pct.get_width(), y))
            bar = pygame.Rect(rect.x + 24, y + 24, left_w - 48, 12)
            pygame.draw.rect(self.surface, (24, 32, 52), bar, border_radius=6)
            frac = max(0.0, min(1.0, val / max_v))
            fw = int(bar.w * frac)
            if fw > 0:
                pygame.draw.rect(self.surface, col, (bar.x, bar.y, fw, bar.h), border_radius=6)
            kx = bar.x + fw
            pygame.draw.circle(self.surface, (255, 255, 255), (kx, bar.centery), 8)
            pygame.draw.circle(self.surface, col, (kx, bar.centery), 5)
            self.sliders.append((bar, key, max_v))

        toggles = [
            ("SHAKE",      "toggle_shake",      s.get("screen_shake", True)),
            ("AUTO-FIRE",  "toggle_autofire",   s.get("auto_fire", False)),
            ("FULLSCREEN", "toggle_fullscreen", fullscreen),
        ]
        tw = (left_w - 48 - 20) // 3
        ty = rect.y + 312
        for i, (lbl, act, on) in enumerate(toggles):
            tx = rect.x + 24 + i * (tw + 10)
            self._button(
                pygame.Rect(tx, ty, tw, 38),
                f"{lbl}: {'ON' if on else 'OFF'}",
                act, None, config.UI_MINT if on else config.UI_MUTED, mouse_pos,
            )

        can_extract = bool(in_combat and world is not None and getattr(world, "endless_mode", False) and not getattr(world, "run_over", False))
        bw_half = (left_w - 60) // 2
        if can_extract:
            y_nav = rect.y + 362
            self._button(pygame.Rect(rect.x + 24, y_nav, left_w - 48, 40), "RESUME", "close_settings", None, config.UI_MINT, mouse_pos)
            self._button(pygame.Rect(rect.x + 24, y_nav + 48, left_w - 48, 40), "END & CLAIM LOOT (EXTRACT)", "extract_endless", None, config.UI_GOLD, mouse_pos)
            self._button(pygame.Rect(rect.x + 24, y_nav + 96, bw_half, 38), "ANCHORAGE", "return_hub", None, config.UI_CYAN, mouse_pos)
            self._button(pygame.Rect(rect.x + 36 + bw_half, y_nav + 96, bw_half, 38), "TITLE SCREEN", "to_title", None, config.UI_CRIMSON, mouse_pos)
        else:
            y_nav = rect.y + 382
            self._button(pygame.Rect(rect.x + 24, y_nav, left_w - 48, 42), "RESUME", "close_settings", None, config.UI_MINT, mouse_pos)
            if in_combat:
                self._button(pygame.Rect(rect.x + 24, y_nav + 54, bw_half, 38), "ANCHORAGE (SAVE)", "return_hub", None, config.UI_GOLD, mouse_pos)
                self._button(pygame.Rect(rect.x + 36 + bw_half, y_nav + 54, bw_half, 38), "TITLE SCREEN", "to_title", None, config.UI_CRIMSON, mouse_pos)
            else:
                self._button(pygame.Rect(rect.x + 24, y_nav + 54, bw_half, 38), "TITLE SCREEN", "to_title", None, config.UI_GOLD, mouse_pos)
                self._button(pygame.Rect(rect.x + 36 + bw_half, y_nav + 54, bw_half, 38), "QUIT GAME", "quit", None, config.UI_CRIMSON, mouse_pos)

        # Right Column: ICON-FIRST Tactical Loadout (Stat Icon Chips + Module Icon Grid + Visual Combo Icons!)
        if show_loadout and world is not None:
            p = world.player
            rx = rect.x + left_w + 10
            rw = rect.right - 20 - rx
            rpanel = pygame.Rect(rx, rect.y + 74, rw, rect.bottom - 20 - (rect.y + 74))
            self._panel(rpanel, border_col=config.UI_GOLD, fill=(14, 18, 34, 236), radius=10)

            # 1. Compact Header + Ship Role Pill + Vector-Icon Stat Chips
            rm_m, rm_s = divmod(int(world.run_time), 60)
            role_k = SHIP_ROLE_MAP.get(p.ship_id, "ASSASSIN")
            role_d = SHIP_ROLES.get(role_k, SHIP_ROLES["ASSASSIN"])
            mode_lbl = f"HUNT L{getattr(world, 'hunt_loop', 1)} {min(5, getattr(world, 'hunt_stage', 0) + 1)}/5 ({world.dungeon.orbit_code})" if getattr(world, "sovereign_hunt_mode", False) else (f"LOOP {getattr(world, 'endless_loop', 1)}" if world.endless_mode else f"ORBIT {world.dungeon.orbit_code}")
            self.surface.blit(self.f_bold.render(f"{mode_lbl}  |  {rm_m:02d}:{rm_s:02d}", True, config.UI_GOLD), (rpanel.x + 14, rpanel.y + 10))
            rp_pill = pygame.Rect(rpanel.right - 118, rpanel.y + 8, 104, 20)
            pygame.draw.rect(self.surface, (*role_d["col"], 38), rp_pill, border_radius=6)
            pygame.draw.rect(self.surface, role_d["col"], rp_pill, 1, border_radius=6)
            rt_s = self.f_small.render(role_k, True, role_d["col"])
            self.surface.blit(rt_s, rt_s.get_rect(center=rp_pill.center))

            stat_items = [
                ("HP", f"{int(p.hp)}/{int(p.max_hp)}", config.UI_MINT),
                ("DMG", f"{int(p.damage)}", config.UI_CYAN),
                ("ROF", f"{p.fire_rate:.1f}/s", config.UI_CYAN),
                ("CRIT", f"{int(p.crit_chance * 100)}%", config.UI_GOLD),
                ("SPD", f"{int(p.speed)}", config.UI_TEXT),
                ("LEECH", f"{p.life_steal * 100:.0f}%", config.UI_VIOLET),
                ("ARMOR", f"{int(p.armor * 100)}%", config.UI_MINT),
                ("PIERCE", f"{p.pierce}", config.UI_ORANGE),
            ]
            cw_s = (rpanel.w - 28 - 18) // 4
            for idx, (sk, sv, sc) in enumerate(stat_items):
                sx = rpanel.x + 14 + (idx % 4) * (cw_s + 6)
                sy = rpanel.y + 34 + (idx // 4) * 30
                chip = pygame.Rect(sx, sy, cw_s, 25)
                pygame.draw.rect(self.surface, (20, 26, 44, 220), chip, border_radius=6)
                pygame.draw.rect(self.surface, (*sc[:3], 120), chip, 1, border_radius=6)
                self._draw_stat_glyph(sk, chip.x + 13, chip.centery, 6, sc)
                self.surface.blit(self.f_small.render(sv, True, sc), (chip.x + 26, chip.centery - 7))

            # 2. Equipped Modules Icon Grid (2 Rows x 6 Columns with L# Badges + Hover Tooltip!)
            my = rpanel.y + 104
            pygame.draw.line(self.surface, (42, 56, 86), (rpanel.x + 12, my - 6), (rpanel.right - 12, my - 6), 1)
            hull_lbl = HULL_MUTATORS.get(p.hull_mutator, {}).get("name", "BASE") if p.hull_mutator else "BASE"
            self.surface.blit(self.f_small.render(f"MODULES ({len(p.upgrades)}/10)  |  HULL: {hull_lbl}", True, config.UI_CYAN), (rpanel.x + 14, my))
            mods = sorted(p.upgrades.items(), key=lambda kv: (-kv[1], kv[0]))
            hovered_mod: tuple[str, int, dict] | None = None
            if not mods:
                self.surface.blit(self.f_small.render("Level up to install combat module icons here.", True, config.UI_MUTED), (rpanel.x + 14, my + 28))
            else:
                tile_s = 56
                gap_m = 10
                cols_m = max(1, (rpanel.w - 28 + gap_m) // (tile_s + gap_m))
                for i, (mid, mlv) in enumerate(mods[:cols_m * 2]):
                    md = UPGRADES.get(mid, {})
                    mcol = config.UI_GOLD if md.get("kind") == "boss_sig" else (config.UI_VIOLET if md.get("kind") == "pact" else (config.UI_CYAN if md.get("kind") == "weapon" else config.UI_MINT))
                    tx = rpanel.x + 14 + (i % cols_m) * (tile_s + gap_m)
                    ty = my + 20 + (i // cols_m) * (tile_s + 8)
                    tr = pygame.Rect(tx, ty, tile_s, tile_s)
                    hov = tr.collidepoint(mouse_pos)
                    pygame.draw.rect(self.surface, (26, 36, 60) if hov else (18, 24, 42), tr, border_radius=9)
                    pygame.draw.rect(self.surface, config.UI_GOLD if hov else mcol, tr, 2 if hov else 1, border_radius=9)
                    icons.draw_upgrade_icon(self.surface, mid, tr.centerx, tr.centery - 4, 15, mcol)
                    badge = pygame.Rect(tr.right - 22, tr.bottom - 16, 20, 14)
                    pygame.draw.rect(self.surface, mcol, badge, border_radius=4)
                    bl = self.f_small.render(f"L{mlv}", True, (10, 14, 24))
                    self.surface.blit(bl, bl.get_rect(center=badge.center))
                    if hov:
                        hovered_mod = (mid, mlv, md)

            # 3. Visual Evolution & Fusion Icon Recipes ([Icon A] + [Icon B] -> [Evo Icon])
            cy = rpanel.y + 252
            pygame.draw.line(self.surface, (42, 56, 86), (rpanel.x + 12, cy - 6), (rpanel.right - 12, cy - 6), 1)
            self.surface.blit(self.f_small.render("SYNERGY MATRIX  (ICON RECIPES)", True, config.UI_GOLD), (rpanel.x + 14, cy))
            icon_combos: list[tuple[str, int, int, str, int, int, str, str, tuple[int, int, int]]] = []
            for eid, ev in EVOLUTIONS.items():
                w_lv = p.upgrades.get(ev["weapon"], 0)
                p_lv = p.upgrades.get(ev["passive"], 0)
                if eid in p.evolutions:
                    icon_combos.append((ev["weapon"], 5, 5, ev["passive"], 1, 1, eid, f"{ev['name']} [OK]", config.UI_GOLD))
                elif w_lv >= 5 and p_lv >= 1:
                    icon_combos.append((ev["weapon"], w_lv, 5, ev["passive"], p_lv, 1, eid, f"{ev['name']} [READY]", config.UI_MINT))
                elif w_lv > 0 or p_lv > 0:
                    icon_combos.append((ev["weapon"], w_lv, 5, ev["passive"], p_lv, 1, eid, ev["name"], config.UI_CYAN if (w_lv > 0 and p_lv > 0) else config.UI_MUTED))
            for fid, fu in DUAL_FUSIONS.items():
                a_lv = p.upgrades.get(fu["weapon_a"], 0)
                b_lv = p.upgrades.get(fu["weapon_b"], 0)
                if fid in p.evolutions:
                    icon_combos.append((fu["weapon_a"], 3, 3, fu["weapon_b"], 3, 3, fid, f"{fu['name']} [OK]", config.UI_GOLD))
                elif a_lv >= 3 and b_lv >= 3:
                    icon_combos.append((fu["weapon_a"], a_lv, 3, fu["weapon_b"], b_lv, 3, fid, f"{fu['name']} [READY]", config.UI_MINT))
                elif a_lv > 0 or b_lv > 0:
                    icon_combos.append((fu["weapon_a"], a_lv, 3, fu["weapon_b"], b_lv, 3, fid, fu["name"], config.UI_VIOLET))

            if not icon_combos:
                self.surface.blit(self.f_small.render("Draft any Weapon or Passive to reveal visual evolution paths.", True, config.UI_MUTED), (rpanel.x + 14, cy + 28))
            else:
                col_w_c = (rpanel.w - 28 - 10) // 2
                for i, (id_a, lva, ma, id_b, lvb, mb, id_res, rname, rcol) in enumerate(icon_combos[:10]):
                    cx_c = rpanel.x + 14 + (i % 2) * (col_w_c + 10)
                    cy_c = cy + 20 + (i // 2) * 36
                    row_r = pygame.Rect(cx_c, cy_c, col_w_c, 32)
                    pygame.draw.rect(self.surface, (18, 24, 42, 220), row_r, border_radius=7)
                    pygame.draw.rect(self.surface, (*rcol[:3], 130), row_r, 1, border_radius=7)
                    # Icon A
                    icons.draw_upgrade_icon(self.surface, id_a, row_r.x + 16, row_r.centery, 9, config.UI_CYAN if lva > 0 else (72, 82, 102))
                    self.surface.blit(self.f_small.render(f"{lva}/{ma}", True, config.UI_TEXT if lva >= ma else config.UI_MUTED), (row_r.x + 28, row_r.centery - 7))
                    self.surface.blit(self.f_small.render("+", True, config.UI_MUTED), (row_r.x + 50, row_r.centery - 7))
                    # Icon B
                    icons.draw_upgrade_icon(self.surface, id_b, row_r.x + 68, row_r.centery, 9, config.UI_MINT if lvb > 0 else (72, 82, 102))
                    self.surface.blit(self.f_small.render(f"{lvb}/{mb}", True, config.UI_TEXT if lvb >= mb else config.UI_MUTED), (row_r.x + 80, row_r.centery - 7))
                    self.surface.blit(self.f_small.render(">", True, rcol), (row_r.x + 102, row_r.centery - 7))
                    # Result Icon + Short Name
                    icons.draw_upgrade_icon(self.surface, id_res, row_r.x + 120, row_r.centery, 9, rcol)
                    short_nm = rname[:14]
                    self.surface.blit(self.f_small.render(short_nm, True, rcol), (row_r.x + 134, row_r.centery - 7))

            if hovered_mod is not None:
                mid, mlv, md = hovered_mod
                tip = pygame.Rect(rpanel.x + 14, rpanel.bottom - 36, rpanel.w - 28, 28)
                self._panel(tip, border_col=config.UI_GOLD, fill=(10, 14, 28, 248), radius=7)
                tt = self.f_small.render(f"{md.get('name', mid)}  LV {mlv}/{md.get('max_lv', 5)}  —  {md.get('short', '')}", True, config.UI_GOLD)
                self.surface.blit(tt, (tip.x + 10, tip.centery - tt.get_height() // 2))

    def draw_exit_prompt(self, mouse_pos: tuple[int, int]) -> None:
        """Confirmation modal before exiting Starlock Abyss."""
        self.buttons.clear()
        self.sliders.clear()
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((4, 7, 16, 212))
        self.surface.blit(dim, (0, 0))

        mw, mh = 440, 210
        rect = pygame.Rect((self.width - mw) // 2, (self.height - mh) // 2, mw, mh)
        self._panel(rect, border_col=config.UI_CRIMSON, fill=(10, 15, 28, 252), radius=14)

        hdr = self.f_h1.render("EXIT STARLOCK ABYSS?", True, config.UI_CRIMSON)
        self.surface.blit(hdr, hdr.get_rect(centerx=rect.centerx, y=rect.y + 26))
        sub = self.f_small.render("ALL PILOT PROGRESS & CHECKPOINTS ARE AUTO-SAVED", True, config.UI_MUTED)
        self.surface.blit(sub, sub.get_rect(centerx=rect.centerx, y=rect.y + 66))
        pygame.draw.line(self.surface, (42, 56, 86), (rect.x + 24, rect.y + 92), (rect.right - 24, rect.y + 92), 1)

        bw = (mw - 60) // 2
        b_cancel = pygame.Rect(rect.x + 22, rect.bottom - 66, bw, 44)
        b_exit = pygame.Rect(b_cancel.right + 16, rect.bottom - 66, bw, 44)
        self._button(b_cancel, "CANCEL", "cancel_quit", None, config.UI_CYAN, mouse_pos)
        self._button(b_exit, "CONFIRM EXIT", "confirm_quit", None, config.UI_CRIMSON, mouse_pos)

    def draw_resume_prompt(self, save_data: dict, mouse_pos: tuple[int, int]) -> None:
        """Modal prompt asking whether to continue an auto-saved Campaign, Endless, or Hunt adventure."""
        ar = save_data.get("active_run")
        if not isinstance(ar, dict):
            return
        self.buttons.clear()
        self.sliders.clear()
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((4, 7, 16, 210))
        self.surface.blit(dim, (0, 0))

        mw, mh = 560, 350
        rect = pygame.Rect((self.width - mw) // 2, (self.height - mh) // 2, mw, mh)
        mode = ar.get("mode", "campaign")
        accent = config.UI_CRIMSON if mode == "endless" else (config.UI_GOLD if mode == "hunt" else config.UI_CYAN)
        self._panel(rect, border_col=accent, fill=(10, 15, 28, 250), radius=14)

        hdr = self.f_h1.render("CONTINUE YOUR ADVENTURE?", True, accent)
        self.surface.blit(hdr, hdr.get_rect(centerx=rect.centerx, y=rect.y + 22))
        sub = self.f_small.render(f"UNFINISHED RUN DETECTED  |  SAVED {ar.get('saved_at', '')}", True, config.UI_MUTED)
        self.surface.blit(sub, sub.get_rect(centerx=rect.centerx, y=rect.y + 58))
        pygame.draw.line(self.surface, (42, 56, 86), (rect.x + 24, rect.y + 82), (rect.right - 24, rect.y + 82), 1)

        # Info Card: Ship preview + Mode / Stage + HP / Level / Loot
        ps = ar.get("player", {})
        sid = str(ps.get("ship_id", save_data.get("selected_ship", "vex_09")))
        ship_name = SHIPS.get(sid, {}).get("name", sid.upper())
        diff_i = max(0, min(len(DIFFICULTY_TIERS) - 1, int(ar.get("difficulty_idx", 0))))
        diff_nm = DIFFICULTY_TIERS[diff_i]["name"]
        if mode == "endless":
            stage_txt = f"ENDLESS ABYSS  //  LOOP {ar.get('endless_loop', 1)}  ({diff_nm})"
        elif mode == "hunt":
            stage_txt = f"SOVEREIGN HUNT  //  LOOP {int(ar.get('hunt_loop', 1))} BOSS {min(5, int(ar.get('hunt_stage', 0)) + 1)}/5  ({diff_nm})"
        else:
            sec_i = max(0, min(len(SECTORS) - 1, int(ar.get("sector_idx", 0))))
            stage_txt = f"{SECTORS[sec_i]['name']}  //  ORBIT {ar.get('orbit', 1)}  ({diff_nm})"

        card = pygame.Rect(rect.x + 24, rect.y + 96, rect.w - 48, 154)
        self._panel(card, border_col=(52, 68, 102), fill=(16, 22, 40, 236), radius=10)
        owned_ship = save_data.get("owned_ships", {}).get(sid, {})
        icons.draw_ship_preview(
            self.surface, card.x + 56, card.centery, 1.05, sid,
            owned_ship.get("parts"), locked=False,
            paint_id=owned_ship.get("paint", "default"),
            skin_id=owned_ship.get("skin", "standard"),
        )

        ix = card.x + 114
        self.surface.blit(self.f_bold.render(stage_txt, True, accent), (ix, card.y + 14))
        self.surface.blit(self.f_bold.render(f"{ship_name}   |   LV {ps.get('level', 1)}   |   MODS {len(ps.get('upgrades', {}))}/10", True, config.UI_TEXT), (ix, card.y + 40))

        # HP bar
        hp = float(ps.get("hp", 100.0))
        mhp = max(1.0, float(ps.get("max_hp", 100.0)))
        hbar = pygame.Rect(ix, card.y + 68, card.right - ix - 20, 14)
        pygame.draw.rect(self.surface, (26, 34, 54), hbar, border_radius=5)
        pygame.draw.rect(self.surface, config.UI_MINT, (hbar.x, hbar.y, int(hbar.w * max(0.0, min(1.0, hp / mhp))), hbar.h), border_radius=5)
        htxt = self.f_small.render(f"HULL {int(hp)}/{int(mhp)}   SHIELD {int(ps.get('shield', 0))}", True, config.UI_TEXT)
        self.surface.blit(htxt, (ix, card.y + 88))

        # Banked loot summary
        rm_m, rm_s = divmod(int(float(ar.get("run_time", 0.0))), 60)
        loot_txt = f"AETH +{ar.get('aether_earned', 0)}   SHARDS +{ar.get('shards_earned', 0)}   CORES +{ar.get('cores_earned', 0)}   TIME {rm_m:02d}:{rm_s:02d}"
        self.surface.blit(self.f_small.render(loot_txt, True, config.UI_GOLD), (ix, card.y + 116))

        # Action buttons
        bw = (rect.w - 60) // 2
        by = rect.bottom - 68
        self._button(pygame.Rect(rect.x + 24, by, bw, 46), "CONTINUE ADVENTURE", "resume_adventure", None, config.UI_MINT, mouse_pos)
        self._button(pygame.Rect(rect.x + 36 + bw, by, bw, 46), "ABANDON RUN", "discard_adventure", None, config.UI_CRIMSON, mouse_pos)

    # -----------------------------------------------------------------------
    # 4. MODALS (Hangar, Engineering, Skills, Relics, Codex, Warp, Hunt, Endless, Profile)
    # -----------------------------------------------------------------------
    def draw_modal(
        self,
        modal_id: str,
        save_data: dict,
        mouse_pos: tuple[int, int],
        selected_mods: set[str] | None = None,
        coop_session: object | None = None,
        editing_callsign: bool = False,
        pvp_cfg: object | None = None,
        pvp_net: object | None = None,
        pvp_ban_brush: bool = False,
        editing_pvp_ip: bool = False,
    ) -> None:
        self.clear()
        if self.gacha_anim_active:
            self._draw_gacha_animation(save_data, mouse_pos)
            return
        if modal_id == "hangar":
            self._draw_hangar(save_data, mouse_pos)
        elif modal_id == "engineering":
            self._draw_engineering(save_data, mouse_pos)
        elif modal_id == "skills":
            self._draw_skills(save_data, mouse_pos)
        elif modal_id == "armory":
            self._draw_armory(save_data, mouse_pos)
        elif modal_id == "codex":
            self._draw_codex(save_data, mouse_pos)
        elif modal_id == "warp_gate":
            self._draw_warp_gate(save_data, mouse_pos)
        elif modal_id in ("sovereign_hunt", "endless_abyss"):
            self._draw_mode_portal_modal(modal_id, save_data, selected_mods or set(), coop_session, mouse_pos)
        elif modal_id == "pvp_arena" and pvp_cfg is not None:
            self._draw_pvp_modal(pvp_cfg, pvp_net, pvp_ban_brush, editing_pvp_ip, save_data, mouse_pos)
        elif modal_id == "profile":
            self._draw_profile_modal(save_data, editing_callsign, mouse_pos)
        elif modal_id == "exo_rig":
            self._draw_exo_rig_modal(save_data, mouse_pos)

    def _draw_gacha_animation(self, save_data: dict, mouse_pos: tuple[int, int]) -> None:
        """Genshin-Style Shooting Star Meteor -> Astrolabe Convergence -> Staggered 1x/10x Reveal!"""
        t = self.gacha_anim_time
        cx, cy = self.width // 2, self.height // 2
        bg = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        bg.fill((5, 8, 18, 246))
        self.surface.blit(bg, (0, 0))

        tier_rank = {"BASE": 0, "R": 1, "SR": 2, "SSR": 3}
        if self.gacha_mode == "wish":
            best_tier = max((r.get("tier", "R") for r in self.wish_results), key=lambda x: tier_rank.get(x, 1), default="R")
        elif self.gacha_mode == "cosmetic":
            best_tier = max((r.get("tier", "R") for r in self.cosmetic_results), key=lambda x: tier_rank.get(x, 1), default="R")
        else:
            best_tier = max((r[2] for r in self.gacha_results), key=lambda x: tier_rank.get(x, 1), default="R")
        tcol = config.UI_GOLD if best_tier == "SSR" else (config.UI_VIOLET if best_tier == "SR" else config.UI_CYAN)

        # Phase 1: Genshin Shooting Star Meteor Streak + Astrolabe Convergence (0.0s -> 1.35s)
        if t < 1.35:
            prog = t / 1.35
            ease = prog * prog * (3.0 - 2.0 * prog)
            fx = pygame.Surface((self.width, self.height), pygame.SRCALPHA)

            if self.gacha_mode == "wish":
                # Diagonal shooting star streaking from top-left sky into the center!
                mx0, my0 = int(self.width * 0.08), int(self.height * 0.12)
                mx = int(mx0 + (cx - mx0) * ease)
                my = int(my0 + (cy - my0) * ease)
                tail_len = 260 if best_tier == "SSR" else (190 if best_tier == "SR" else 140)
                dx, dy = cx - mx0, cy - my0
                dlen = max(1.0, math.hypot(dx, dy))
                ux, uy = dx / dlen, dy / dlen
                for seg in range(18):
                    f0 = seg / 18.0
                    f1 = (seg + 1) / 18.0
                    x0, y0 = int(mx - ux * tail_len * f0), int(my - uy * tail_len * f0)
                    x1, y1 = int(mx - ux * tail_len * f1), int(my - uy * tail_len * f1)
                    alpha = max(8, int(230 * (1.0 - f0) ** 1.6))
                    w_px = max(2, int((16 if best_tier == "SSR" else 11) * (1.0 - f0)))
                    pygame.draw.line(fx, (*tcol[:3], alpha), (x0, y0), (x1, y1), w_px)
                    pygame.draw.line(fx, (255, 255, 255, min(255, alpha)), (x0, y0), (x1, y1), max(1, w_px // 3))
                # Trailing starlight sparks
                for sp in range(14):
                    sf = (sp + 1) / 15.0
                    spx = int(mx - ux * tail_len * sf + math.sin(t * 14.0 + sp * 2.1) * 18)
                    spy = int(my - uy * tail_len * sf + math.cos(t * 11.0 + sp * 1.7) * 14)
                    pygame.draw.circle(fx, (*tcol[:3], int(200 * (1.0 - sf))), (spx, spy), 3 if sp % 2 == 0 else 2)
                # Meteor head glow + 4-point star flare
                for gr, ga in ((88, 35), (52, 75), (28, 155)):
                    pygame.draw.circle(fx, (*tcol[:3], ga), (mx, my), gr)
                pygame.draw.circle(fx, (255, 255, 255, 255), (mx, my), 16)
                flare_r = 68 if best_tier == "SSR" else 42
                pygame.draw.line(fx, (255, 255, 255, 240), (mx - flare_r, my), (mx + flare_r, my), 3)
                pygame.draw.line(fx, (255, 255, 255, 240), (mx, my - flare_r), (mx, my + flare_r), 3)

            for gr, ga in ((210, 14), (135, 28), (76, 52)):
                rr = max(8, int(gr * (0.45 + ease * 0.85)))
                pygame.draw.circle(fx, (*tcol[:3], ga), (cx, cy), rr)

            rot = t * (3.2 + ease * 11.0)
            for sides, base_r, spd_mul, w_px in ((8, 185, 1.0, 2), (6, 128, -1.6, 3), (3, 76, 2.4, 2)):
                rad = max(24, int(base_r * (1.0 - ease * 0.42)))
                ang0 = rot * spd_mul
                pts = [(cx + int(math.cos(ang0 + i * math.tau / sides) * rad), cy + int(math.sin(ang0 + i * math.tau / sides) * rad)) for i in range(sides)]
                pygame.draw.polygon(fx, (*tcol[:3], 195), pts, w_px)

            self.surface.blit(fx, (0, 0))
            lbl_txt = "SYNTHESIZING COSMETIC..." if self.gacha_mode == "cosmetic" else ("STARLIGHT WISH CONVERGING..." if self.gacha_mode == "wish" else "FABRICATING CHASSIS...")
            lbl = self.f_h1.render(lbl_txt, True, tcol)
            self.surface.blit(lbl, lbl.get_rect(center=(cx, cy + 210)))
            self._button(pygame.Rect(self.width - 134, self.height - 62, 106, 34), "SKIP", "gacha_skip", None, config.UI_MUTED, mouse_pos)
            return

        # Phase 2: Expanding Rarity Shockwave + Flash (1.35s -> 1.70s)
        if t < 1.70:
            p2 = (t - 1.35) / 0.35
            fx = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            flash_a = int(225 * (1.0 - p2) * (1.0 - p2))
            fx.fill((*tcol[:3], max(0, min(255, flash_a))))
            ring_r = int(50 + p2 * 580)
            ring_a = int(240 * (1.0 - p2))
            pygame.draw.circle(fx, (255, 255, 255, max(0, ring_a)), (cx, cy), ring_r, max(2, int(14 * (1.0 - p2))))
            self.surface.blit(fx, (0, 0))
            self._button(pygame.Rect(self.width - 134, self.height - 62, 106, 34), "SKIP", "gacha_skip", None, config.UI_MUTED, mouse_pos)
            return

        # Phase 3: Smooth Staggered Ease-Out Card Reveal
        tier_cols = {"BASE": config.UI_CYAN, "R": config.UI_CYAN, "SR": config.UI_VIOLET, "SSR": config.UI_GOLD}
        if self.gacha_mode == "wish":
            hdr_txt = "5-STAR LEGENDARY WISH!" if best_tier == "SSR" else ("4-STAR RATE-UP WISH!" if best_tier == "SR" else "WISH COMPLETE")
            hdr = self.f_cut.render(hdr_txt, True, tcol)
            cnt = len(self.wish_results)
            self.surface.blit(hdr, hdr.get_rect(center=(cx, cy - (266 if cnt > 1 else 218))))
            if cnt == 1:
                cw, ch, cols_n, gap_x, gap_y = 330, 356, 1, 0, 0
            else:
                cw, ch, cols_n, gap_x, gap_y = 196, 224, 5, 14, 14
            rows_n = max(1, (cnt + cols_n - 1) // cols_n)
            tot_w = min(cnt, cols_n) * cw + max(0, min(cnt, cols_n) - 1) * gap_x
            tot_h = rows_n * ch + max(0, rows_n - 1) * gap_y
            sx = cx - tot_w // 2
            sy = cy - tot_h // 2 - (10 if cnt > 1 else 0)
            for idx, item in enumerate(self.wish_results):
                sid = item["ship_id"]
                ship = SHIPS[sid]
                tier = item["tier"]
                ccol = tier_cols.get(tier, config.UI_CYAN)
                raw_t = max(0.0, min(1.0, (t - 1.70 - idx * (0.07 if cnt > 1 else 0.12)) / 0.28))
                if raw_t <= 0.0:
                    continue
                ease_out = 1.0 - (1.0 - raw_t) ** 3
                y_off = int((1.0 - ease_out) * 44)
                col_i = idx % cols_n
                row_i = idx // cols_n
                card_x = sx + col_i * (cw + gap_x)
                card_y = sy + row_i * (ch + gap_y) + y_off
                pad = 12
                csurf = pygame.Surface((cw + pad * 2, ch + pad * 2), pygame.SRCALPHA)
                local_r = pygame.Rect(pad, pad, cw, ch)
                pygame.draw.rect(csurf, (*ccol[:3], 48 if tier == "SSR" else (32 if tier == "SR" else 20)), local_r.inflate(10, 10), border_radius=14)
                pygame.draw.rect(csurf, (14, 18, 34, 248), local_r, border_radius=12)
                pygame.draw.rect(csurf, ccol, local_r, 2, border_radius=12)

                rstars = item.get("rarity_stars", ship.get("rarity_stars", 3))
                badge_txt = f"{rstars}-STAR {tier}" + ("  UP" if item.get("won_featured") else "")
                bw_b = 112 if cnt == 1 else 96
                badge = pygame.Rect(local_r.centerx - bw_b // 2, local_r.y + 10, bw_b, 20)
                pygame.draw.rect(csurf, ccol, badge, border_radius=5)
                bt = self.f_small.render(badge_txt, True, (10, 14, 24))
                csurf.blit(bt, bt.get_rect(center=badge.center))

                prev_y = local_r.y + (128 if cnt == 1 else 86)
                prev_r = 56 if cnt == 1 else 38
                pygame.draw.circle(csurf, (*ccol[:3], 34), (local_r.centerx, prev_y), prev_r)
                pygame.draw.circle(csurf, (*ccol[:3], 100), (local_r.centerx, prev_y), prev_r, 1)
                sdata = save_data.get("owned_ships", {}).get(sid, {})
                icons.draw_ship_preview(csurf, local_r.centerx, prev_y, 1.95 if cnt == 1 else 1.15, sid, sdata.get("parts"), paint_id=sdata.get("paint", "default"), skin_id=sdata.get("skin", "standard"))

                nm_font = self.f_h2 if cnt == 1 else self.f_bold
                nm = nm_font.render(ship["short"], True, config.UI_TEXT)
                csurf.blit(nm, nm.get_rect(center=(local_r.centerx, local_r.y + (208 if cnt == 1 else 142))))

                # Ascension Star Row (1-6 stars climbing on every duplicate pull!)
                star_lv = max(1, min(6, int(item.get("stars", sdata.get("stars", 1)))))
                star_y = local_r.y + (236 if cnt == 1 else 164)
                star_step = 18 if cnt == 1 else 14
                star_x0 = local_r.centerx - int((5 * star_step) / 2)
                for si in range(6):
                    icons.draw_star5(csurf, star_x0 + si * star_step, star_y, 6 if cnt == 1 else 5, config.UI_GOLD if si < star_lv else (48, 58, 80), filled=(si < star_lv))

                if cnt == 1:
                    ps = self.f_small.render(f"P: {ship['passive_short']}", True, config.UI_CYAN)
                    csurf.blit(ps, ps.get_rect(center=(local_r.centerx, local_r.y + 266)))
                    us = self.f_small.render(f"Q: {ship['ult_short']}", True, config.UI_GOLD)
                    csurf.blit(us, us.get_rect(center=(local_r.centerx, local_r.y + 286)))

                if item.get("starglitter"):
                    tag_txt = item["starglitter"]
                    tag_col = config.UI_CYAN
                elif item.get("is_new"):
                    tag_txt = "NEW CHASSIS!"
                    tag_col = config.UI_MINT
                else:
                    tag_txt = f"STAR UP! {star_lv}-STAR (+12%)"
                    tag_col = config.UI_GOLD
                tg = (self.f_bold if cnt == 1 else self.f_small).render(tag_txt, True, tag_col)
                csurf.blit(tg, tg.get_rect(center=(local_r.centerx, local_r.bottom - (26 if cnt == 1 else 20))))
                csurf.set_alpha(int(255 * ease_out))
                self.surface.blit(csurf, (card_x - pad, card_y - pad))
            btn_y = cy + (246 if cnt > 1 else 208)
            self._button(pygame.Rect(cx - 110, btn_y, 220, 42), "CONTINUE", "gacha_close", None, tcol, mouse_pos)
            return
        if self.gacha_mode == "cosmetic":
            hdr = self.f_cut.render("COSMETIC SYNTHESIS COMPLETE", True, tcol)
            self.surface.blit(hdr, hdr.get_rect(center=(cx, cy - 212)))
            cnt = len(self.cosmetic_results)
            cw = 220 if cnt > 1 else 320
            ch = 306 if cnt > 1 else 334
            gap = 16
            tot_w = cnt * cw + (cnt - 1) * gap
            sx = cx - tot_w // 2
            active_sid = save_data.get("selected_ship", "vex_09")
            active_parts = save_data.get("owned_ships", {}).get(active_sid, {}).get("parts")
            for idx, item in enumerate(self.cosmetic_results):
                ccol = item.get("col", tier_cols.get(item.get("tier", "R"), config.UI_CYAN))
                raw_t = max(0.0, min(1.0, (t - 1.70 - idx * 0.14) / 0.32))
                if raw_t <= 0.0:
                    continue
                ease_out = 1.0 - (1.0 - raw_t) ** 3
                y_off = int((1.0 - ease_out) * 52)
                card_x = sx + idx * (cw + gap)
                card_y = cy - ch // 2 + y_off
                pad = 14
                csurf = pygame.Surface((cw + pad * 2, ch + pad * 2), pygame.SRCALPHA)
                local_r = pygame.Rect(pad, pad, cw, ch)
                pygame.draw.rect(csurf, (*ccol[:3], 38), local_r.inflate(10, 10), border_radius=16)
                pygame.draw.rect(csurf, (14, 18, 34, 248), local_r, border_radius=12)
                pygame.draw.rect(csurf, ccol, local_r, 2, border_radius=12)

                kind_lbl = "NEON PAINT" if item["kind"] == "paint" else ("CHASSIS SKIN" if item["kind"] == "skin" else "SALVAGE BONUS")
                badge = pygame.Rect(local_r.centerx - 58, local_r.y + 14, 116, 22)
                pygame.draw.rect(csurf, ccol, badge, border_radius=6)
                bt = self.f_small.render(kind_lbl, True, (10, 14, 24))
                csurf.blit(bt, bt.get_rect(center=badge.center))

                pygame.draw.circle(csurf, (*ccol[:3], 34), (local_r.centerx, local_r.y + 130), 60)
                pygame.draw.circle(csurf, (*ccol[:3], 95), (local_r.centerx, local_r.y + 130), 60, 1)
                prev_paint = item["id"] if item["kind"] == "paint" else save_data.get("owned_ships", {}).get(active_sid, {}).get("paint", "default")
                prev_skin = item["id"] if item["kind"] == "skin" else save_data.get("owned_ships", {}).get(active_sid, {}).get("skin", "standard")
                icons.draw_ship_preview(csurf, local_r.centerx, local_r.y + 130, 1.95 if cnt == 1 else 1.55, active_sid, active_parts, paint_id=prev_paint, skin_id=prev_skin)

                nm = self.f_h2.render(item["name"], True, config.UI_TEXT)
                csurf.blit(nm, nm.get_rect(center=(local_r.centerx, local_r.y + 220)))
                sub = "EQUIP IN ENGINEERING FOUNDRY" if item["is_new"] else "ALL COSMETICS OWNED — BONUS GRANTED"
                sb = self.f_small.render(sub, True, config.UI_MINT if item["is_new"] else config.UI_GOLD)
                csurf.blit(sb, sb.get_rect(center=(local_r.centerx, local_r.bottom - 28)))
                csurf.set_alpha(int(255 * ease_out))
                self.surface.blit(csurf, (card_x - pad, card_y - pad))
        else:
            hdr = self.f_cut.render(f"{best_tier} CHASSIS ACQUIRED!" if best_tier == "SSR" else "FABRICATION COMPLETE", True, tcol)
            self.surface.blit(hdr, hdr.get_rect(center=(cx, cy - 212)))
            cnt = len(self.gacha_results)
            cw = 202 if cnt > 1 else 300
            ch = 296 if cnt > 1 else 330
            gap = 16
            tot_w = cnt * cw + (cnt - 1) * gap
            sx = cx - tot_w // 2
            for idx, (sid, is_new, tier) in enumerate(self.gacha_results):
                ship = SHIPS[sid]
                ccol = tier_cols.get(tier, config.UI_CYAN)
                raw_t = max(0.0, min(1.0, (t - 1.70 - idx * 0.14) / 0.32))
                if raw_t <= 0.0:
                    continue
                ease_out = 1.0 - (1.0 - raw_t) ** 3
                y_off = int((1.0 - ease_out) * 52)
                card_x = sx + idx * (cw + gap)
                card_y = cy - ch // 2 + y_off
                pad = 14
                csurf = pygame.Surface((cw + pad * 2, ch + pad * 2), pygame.SRCALPHA)
                local_r = pygame.Rect(pad, pad, cw, ch)
                pygame.draw.rect(csurf, (*ccol[:3], 42 if tier == "SSR" else 24), local_r.inflate(10, 10), border_radius=16)
                pygame.draw.rect(csurf, (14, 18, 34, 248), local_r, border_radius=12)
                pygame.draw.rect(csurf, ccol, local_r, 2, border_radius=12)
                badge = pygame.Rect(local_r.centerx - 32, local_r.y + 14, 64, 22)
                pygame.draw.rect(csurf, ccol, badge, border_radius=6)
                bt = self.f_small.render(tier, True, (10, 14, 24))
                csurf.blit(bt, bt.get_rect(center=badge.center))
                pygame.draw.circle(csurf, (*ccol[:3], 34), (local_r.centerx, local_r.y + 124), 56)
                pygame.draw.circle(csurf, (*ccol[:3], 95), (local_r.centerx, local_r.y + 124), 56, 1)
                sdata = save_data.get("owned_ships", {}).get(sid, {})
                icons.draw_ship_preview(csurf, local_r.centerx, local_r.y + 124, 1.90 if cnt == 1 else 1.48, sid, sdata.get("parts"), paint_id=sdata.get("paint", "default"), skin_id=sdata.get("skin", "standard"))
                nm = self.f_h2.render(ship["short"], True, config.UI_TEXT)
                csurf.blit(nm, nm.get_rect(center=(local_r.centerx, local_r.y + 206)))
                stars = sdata.get("stars", 1)
                for si in range(6):
                    icons.draw_star5(csurf, local_r.centerx - 42 + si * 17, local_r.y + 234, 6, config.UI_GOLD if si < stars else (50, 60, 82), filled=(si < stars))
                tag_txt = "NEW CHASSIS!" if is_new else "STAR UP!"
                tg = self.f_bold.render(tag_txt, True, config.UI_MINT if is_new else config.UI_GOLD)
                csurf.blit(tg, tg.get_rect(center=(local_r.centerx, local_r.bottom - 26)))
                csurf.set_alpha(int(255 * ease_out))
                self.surface.blit(csurf, (card_x - pad, card_y - pad))

        self._button(pygame.Rect(cx - 110, cy + 194, 220, 42), "CONTINUE", "gacha_close", None, tcol, mouse_pos)

    def _draw_hangar(self, save_data: dict, mouse_pos: tuple[int, int]) -> None:
        rect = self._modal_frame("ROTATING WISH BANNER & 22-SHIP HANGAR", "hangar", config.UI_GOLD, save_data, mouse_pos)
        owned = save_data.get("owned_ships", {})
        sel = save_data.get("selected_ship", "vex_09")
        disp = [s for s in save_data.get("display_ships", []) if s in owned][:6]
        cores = save_data.get("starlight_cores", 0)
        shards = save_data.get("sovereign_shards", 0)
        bon = compute_meta_bonuses(save_data)

        # --- Top Panel: 12-Hour Rotating Featured 5-Star Wish Banner ---
        active_b_idx, rem_sec = get_active_banner_rotation()
        hh, rem_m = divmod(rem_sec, 3600)
        mm, ss = divmod(rem_m, 60)
        countdown_str = f"ROTATES IN {hh:02d}:{mm:02d}:{ss:02d}"
        b_idx = int(save_data.get("gacha_banner_idx", active_b_idx)) % len(GACHA_BANNERS)
        is_live_banner = (b_idx == active_b_idx)
        banner = GACHA_BANNERS[b_idx]
        bcol = banner["col"] if is_live_banner else config.UI_MUTED
        feat5 = SHIPS[banner["featured_5"]]
        pity_ssr = int(save_data.get("gacha_pity_ssr", 0))
        pity_sr = int(save_data.get("gacha_pity_sr", 0))
        guar = bool(save_data.get("gacha_guaranteed_5star", False))

        g_rect = pygame.Rect(rect.x + 22, rect.y + 62, rect.w - 44, 102)
        self._panel(g_rect, border_col=bcol, fill=(16, 18, 36, 242), radius=10)

        # 5 Banner Rotation Tabs (Active = LIVE, others = Preview Only / Locked)
        short_bnames = ["SOLAR", "ECLIPSE", "HARVEST", "ORRERY", "OMEGA"]
        for bi, bn in enumerate(GACHA_BANNERS):
            bx_t = g_rect.x + 12 + bi * 86
            br = pygame.Rect(bx_t, g_rect.y + 8, 80, 22)
            lbl_b = f"{short_bnames[bi]}*" if bi == active_b_idx else short_bnames[bi]
            col_b = bn["col"] if bi == active_b_idx else (config.UI_CYAN if bi == b_idx else config.UI_MUTED)
            self._button(br, lbl_b, "banner_select", bi, col_b, mouse_pos)

        # Live 12h Countdown Badge
        cd_col = config.UI_MINT if is_live_banner else config.UI_ORANGE
        cd_txt = f"LIVE  |  {countdown_str}" if is_live_banner else f"PREVIEW ONLY  |  {countdown_str}"
        cd_s = self.f_small.render(cd_txt, True, cd_col)
        self.surface.blit(cd_s, (g_rect.right - 14 - cd_s.get_width(), g_rect.y + 11))

        # Featured 5-Star Ship Preview Circle
        prev_cx, prev_cy = g_rect.x + 48, g_rect.y + 66
        pygame.draw.circle(self.surface, (*bcol[:3], 34), (prev_cx, prev_cy), 28)
        pygame.draw.circle(self.surface, bcol, (prev_cx, prev_cy), 28, 1)
        icons.draw_ship_preview(self.surface, prev_cx, prev_cy, 0.92, banner["featured_5"])

        self.surface.blit(self.f_bold.render(f"{banner['name']}   |   5-STAR UP: {feat5['name']}", True, bcol), (g_rect.x + 88, g_rect.y + 38))
        f4_names = ", ".join(SHIPS[s].get("short", SHIPS[s]["name"]) for s in banner["featured_4"])
        self.surface.blit(self.f_small.render(f"4-STAR RATE-UP: {f4_names}   |   DUPES = STAR UP (+12% STATS)", True, config.UI_VIOLET), (g_rect.x + 88, g_rect.y + 58))
        guar_txt = "NEXT 5-STAR GUARANTEED!" if guar else "50/50 FEATURED"
        pity_txt = f"5-STAR PITY: {pity_ssr}/{GACHA_PITY_SSR} (SOFT {GACHA_SOFT_PITY_SSR})   |   4-STAR PITY: {pity_sr}/{GACHA_PITY_SR}   |   {guar_txt}"
        self.surface.blit(self.f_small.render(pity_txt, True, config.UI_GOLD if guar else config.UI_CYAN), (g_rect.x + 88, g_rect.y + 78))

        # 1x Wish & 10x Wish Buttons (Locked when previewing inactive rotation!)
        if is_live_banner:
            self._button(pygame.Rect(g_rect.right - 284, g_rect.y + 36, 128, 42), "1x WISH (1)", "genshin_wish", 1, config.UI_CYAN, mouse_pos, disabled=(cores < 1))
            self._button(pygame.Rect(g_rect.right - 148, g_rect.y + 36, 136, 42), "10x WISH (10)", "genshin_wish", 10, bcol, mouse_pos, disabled=(cores < 10))
        else:
            self._button(pygame.Rect(g_rect.right - 284, g_rect.y + 36, 272, 42), "LOCKED — WAIT FOR ROTATION", "banner_select", active_b_idx, config.UI_ORANGE, mouse_pos)

        # Filter Tabs: ALL FLEET (owned/22) | 6-BAY DISPLAY (X/6) + Wingmate Info + 4 Pages
        tab_y = g_rect.bottom + 8
        self._button(pygame.Rect(rect.x + 22, tab_y, 174, 26), f"ALL FLEET ({len(owned)}/{len(SHIP_ORDER)})", "hangar_tab", "all", config.UI_GOLD if self.hangar_tab == "all" else config.UI_MUTED, mouse_pos)
        self._button(pygame.Rect(rect.x + 204, tab_y, 184, 26), f"6-BAY DISPLAY ({len(disp)}/6)", "hangar_tab", "display", config.UI_MINT if self.hangar_tab == "display" else config.UI_MUTED, mouse_pos)

        w_links = bon.get("wingmate_summary", [])
        wing_txt = "LINKS: " + (" | ".join(f"{n} {b}" for n, b in w_links[:2]) if w_links else "Pin ships to 6-Bay for passives")
        self.surface.blit(self.f_small.render(wing_txt, True, config.UI_MINT if w_links else config.UI_MUTED), (rect.x + 398, tab_y + 6))

        if self.hangar_tab == "display":
            ship_list = disp
        else:
            total_pages = max(1, (len(SHIP_ORDER) + 5) // 6)
            page_idx = max(0, min(total_pages - 1, self.hangar_page))
            for pi in range(total_pages):
                pr = pygame.Rect(rect.right - 22 - (total_pages - pi) * 46, tab_y, 42, 26)
                self._button(pr, f"P{pi + 1}", "hangar_page", pi, config.UI_CYAN if page_idx == pi else config.UI_MUTED, mouse_pos)
            ship_list = SHIP_ORDER[page_idx * 6 : page_idx * 6 + 6]

        gap = 10
        cw = (rect.w - 44 - gap * 2) // 3
        ch = 180
        tier_cols = {"R": config.UI_CYAN, "SR": config.UI_VIOLET, "SSR": config.UI_GOLD}

        for idx, sid in enumerate(ship_list):
            ship = SHIPS[sid]
            cx = rect.x + 22 + (idx % 3) * (cw + gap)
            cy = tab_y + 34 + (idx // 3) * (ch + gap)
            card = pygame.Rect(cx, cy, cw, ch)

            is_owned = sid in owned
            is_active = sid == sel
            is_pinned = sid in disp
            is_shard_excl = sid in SHARD_EXCLUSIVE_SHIPS
            tcol = (255, 92, 188) if is_shard_excl else tier_cols.get(ship["tier"], config.UI_CYAN)
            bcol_c = config.UI_MINT if is_active else (tcol if is_owned else (44, 54, 76))
            self._panel(card, border_col=bcol_c, fill=(14, 20, 34, 240) if is_owned else (11, 14, 24, 210), radius=10)

            rstars = ship.get("rarity_stars", ship.get("base_stars", 3))
            badge = pygame.Rect(card.x + 8, card.y + 7, 52, 18)
            pygame.draw.rect(self.surface, tcol if is_owned else (56, 64, 82), badge, border_radius=5)
            bt = self.f_small.render(f"{rstars}* {ship['tier']}", True, (10, 14, 24))
            self.surface.blit(bt, bt.get_rect(center=badge.center))
            self.surface.blit(self.f_bold.render(ship.get("short", ship["name"]), True, config.UI_TEXT if is_owned else config.UI_MUTED), (card.x + 66, card.y + 8))

            # Ship Class Role Pill
            rkey = SHIP_ROLE_MAP.get(sid, "ASSASSIN")
            rinfo = SHIP_ROLES.get(rkey, SHIP_ROLES["ASSASSIN"])
            rpill = pygame.Rect(card.x + 8, card.y + 90, 82, 16)
            pygame.draw.rect(self.surface, (*rinfo["col"], 34), rpill, border_radius=4)
            pygame.draw.rect(self.surface, rinfo["col"], rpill, 1, border_radius=4)
            rlbl = self.f_small.render(rinfo["tag"], True, rinfo["col"])
            self.surface.blit(rlbl, rlbl.get_rect(center=rpill.center))

            sdata = owned.get(sid, {})
            star_lv = max(1, min(6, int(sdata.get("stars", 1)))) if is_owned else 0
            if is_owned:
                for si in range(6):
                    icons.draw_star5(self.surface, card.right - 74 + si * 12, card.y + 16, 4, config.UI_GOLD if si < star_lv else (44, 54, 74), filled=(si < star_lv))

            parts = sdata.get("parts")
            icons.draw_ship_preview(
                self.surface, card.x + 48, card.y + 62, 0.94, sid, parts,
                locked=(not is_owned), paint_id=sdata.get("paint", "default"), skin_id=sdata.get("skin", "standard"),
            )

            smul = 1.0 + max(0, star_lv - 1) * 0.12 if is_owned else 1.0
            bx = card.x + 98
            bw = card.w - 110
            for bi, (lbl, val, mx, scol) in enumerate([
                ("HP", ship["hp"] * smul, 240.0, config.UI_MINT),
                ("SPD", ship["speed"] * (1.0 + max(0, star_lv - 1) * 0.03), 460.0, config.UI_CYAN),
                ("DMG", ship["damage"] * smul, 36.0, config.UI_GOLD),
            ]):
                by = card.y + 34 + bi * 19
                self.surface.blit(self.f_small.render(lbl, True, config.UI_MUTED), (bx, by))
                icons.draw_stat_bar(self.surface, bx + 32, by + 4, bw - 32, 6, val / mx, scol if is_owned else (60, 70, 90))

            self.surface.blit(self.f_small.render(f"P: {ship.get('passive_short', ship.get('passive_name', ''))}", True, config.UI_CYAN if is_owned else config.UI_MUTED), (card.x + 10, card.y + 110))
            self.surface.blit(self.f_small.render(f"Q: {ship.get('ult_short', ship.get('ult_name', ''))}", True, config.UI_GOLD if is_owned else config.UI_MUTED), (card.x + 10, card.y + 126))

            if is_owned:
                btn_w = card.w - 106
                btn = pygame.Rect(card.x + 8, card.bottom - 31, btn_w, 24)
                if is_active:
                    self._button(btn, "ACTIVE", "noop", None, config.UI_MINT, mouse_pos, disabled=True)
                else:
                    self._button(btn, "EQUIP", "select_ship", sid, config.UI_CYAN, mouse_pos)
                pin_btn = pygame.Rect(btn.right + 6, card.bottom - 31, 84, 24)
                pin_lbl = f"BAY #{disp.index(sid)+1}" if is_pinned else "+ BAY"
                self._button(pin_btn, pin_lbl, "toggle_display_ship", sid, config.UI_GOLD if is_pinned else config.UI_MUTED, mouse_pos, disabled=(not is_pinned and len(disp) >= 6))
            elif is_shard_excl:
                scost = int(SHARD_EXCLUSIVE_SHIPS[sid].get("shard_cost", 120))
                btn = pygame.Rect(card.x + 8, card.bottom - 31, card.w - 16, 24)
                self._button(btn, f"CRAFT ({scost} SHARDS)", "craft_shard_ship", sid, (255, 92, 188), mouse_pos, disabled=(shards < scost))
            else:
                btn = pygame.Rect(card.x + 8, card.bottom - 31, card.w - 16, 24)
                self._button(btn, "ACQUIRE VIA WISH BANNER", "noop", None, config.UI_MUTED, mouse_pos, disabled=True)

    def _draw_engineering(self, save_data: dict, mouse_pos: tuple[int, int]) -> None:
        rect = self._modal_frame("ENGINEERING FOUNDRY & CUSTOMIZER", "engineering", config.UI_CYAN, save_data, mouse_pos)
        sid = save_data.get("selected_ship", "vex_09")
        ship = SHIPS.get(sid, SHIPS["vex_09"])
        sdata = save_data.get("owned_ships", {}).get(sid, {})
        parts = sdata.get("parts", {})
        cur_paint = sdata.get("paint", "default")
        cur_skin = sdata.get("skin", "standard")
        unlocked_paints = set(save_data.get("unlocked_paints", ["default"]))
        unlocked_skins = set(save_data.get("unlocked_skins", ["standard"]))
        aeth = save_data.get("aetherium", 0)

        left = pygame.Rect(rect.x + 22, rect.y + 72, 336, rect.h - 94)
        self._panel(left, border_col=config.UI_GOLD, fill=(12, 18, 32, 240), radius=12)
        self.surface.blit(self.f_h2.render(ship["short"], True, config.UI_GOLD), (left.x + 16, left.y + 12))
        self.surface.blit(self.f_small.render(f"{SHIP_PAINTS.get(cur_paint, {}).get('name', 'FACTORY')}  |  {SHIP_SKINS.get(cur_skin, {}).get('name', 'STANDARD')}", True, config.UI_CYAN), (left.x + 16, left.y + 36))

        prev_cy = left.y + 162
        pygame.draw.circle(self.surface, (28, 42, 68), (left.centerx, prev_cy), 96, 1)
        pygame.draw.circle(self.surface, (42, 68, 102), (left.centerx, prev_cy), 68, 1)
        ra = self.refit_anim
        if ra is not None:
            prog = min(1.0, ra["t"] / ra["dur"])
            ease = prog * prog * (3.0 - 2.0 * prog)
            acol = ra["accent"]
            p_box = pygame.Rect(left.centerx - 102, prev_cy - 102, 204, 204)
            if ra["kind"] == "skin":
                # Holographic vertical laser sweep: old skin below scanline, new skin revealed above!
                scan_y = int(p_box.top + ease * p_box.h)
                old_clip = self.surface.get_clip()
                self.surface.set_clip(pygame.Rect(p_box.x, scan_y, p_box.w, max(0, p_box.bottom - scan_y)))
                icons.draw_ship_preview(self.surface, left.centerx, prev_cy, 2.75, sid, parts, paint_id=cur_paint, skin_id=ra["prev_skin"])
                self.surface.set_clip(pygame.Rect(p_box.x, p_box.top, p_box.w, max(0, scan_y - p_box.top)))
                icons.draw_ship_preview(self.surface, left.centerx, prev_cy, 2.75, sid, parts, paint_id=cur_paint, skin_id=cur_skin)
                self.surface.set_clip(old_clip)
                pygame.draw.line(self.surface, acol, (p_box.left + 8, scan_y), (p_box.right - 8, scan_y), 3)
                pygame.draw.line(self.surface, (255, 255, 255), (p_box.left + 16, scan_y), (p_box.right - 16, scan_y), 1)
                for k in range(5):
                    sx_p = p_box.left + 28 + k * 36 + int(math.sin(self.ui_time * 32.0 + k) * 6)
                    pygame.draw.circle(self.surface, acol, (sx_p, scan_y), 3)
            elif ra["kind"] == "paint":
                # Radial neon plasma-coating wave revealing new paint
                icons.draw_ship_preview(self.surface, left.centerx, prev_cy, 2.75, sid, parts, paint_id=cur_paint if prog > 0.28 else ra["prev_paint"], skin_id=cur_skin)
                wave_r = int(14 + ease * 102)
                pygame.draw.circle(self.surface, acol, (left.centerx, prev_cy), wave_r, 3)
                pygame.draw.circle(self.surface, (255, 255, 255), (left.centerx, prev_cy), max(4, wave_r - 12), 1)
                for k in range(10):
                    a = k * (math.tau / 10.0) + prog * 2.8
                    px_s = left.centerx + int(math.cos(a) * wave_r)
                    py_s = prev_cy + int(math.sin(a) * wave_r)
                    pygame.draw.circle(self.surface, acol, (px_s, py_s), 3)
            else:
                # Engineering Part Upgrade: dual robotic laser weld beams + hex shockwave!
                scale_pop = 2.75 + 0.22 * math.sin(prog * math.pi)
                icons.draw_ship_preview(self.surface, left.centerx, prev_cy, scale_pop, sid, parts, paint_id=cur_paint, skin_id=cur_skin)
                if prog < 0.72:
                    wx = left.centerx + int(math.sin(self.ui_time * 28.0) * 24)
                    wy = prev_cy + int(math.cos(self.ui_time * 24.0) * 18)
                    pygame.draw.line(self.surface, acol, (p_box.left + 14, p_box.top + 14), (wx, wy), 3)
                    pygame.draw.line(self.surface, config.UI_GOLD, (p_box.right - 14, p_box.top + 14), (wx, wy), 3)
                    pygame.draw.circle(self.surface, (255, 255, 255), (wx, wy), 7)
                shock_r = int(18 + ease * 96)
                pygame.draw.circle(self.surface, config.UI_GOLD, (left.centerx, prev_cy), shock_r, 2)
            # Animated Refit Status Pill across bottom of preview
            pill_s = self.f_small.render(ra["label"], True, (10, 14, 24))
            pill_r = pygame.Rect(left.centerx - pill_s.get_width() // 2 - 12, prev_cy + 78, pill_s.get_width() + 24, 22)
            pygame.draw.rect(self.surface, acol, pill_r, border_radius=11)
            self.surface.blit(pill_s, pill_s.get_rect(center=pill_r.center))
        else:
            icons.draw_ship_preview(self.surface, left.centerx, prev_cy, 2.75, sid, parts, paint_id=cur_paint, skin_id=cur_skin)

        # NEON PAINT PALETTE SWATCHES (8 Colors, 2x4 Grid)
        py0 = left.y + 276
        self.surface.blit(self.f_bold.render("NEON PAINT PALETTE", True, config.UI_GOLD), (left.x + 16, py0))
        sw_w = (left.w - 32 - 18) // 4
        for i, pid in enumerate(PAINT_ORDER):
            p = SHIP_PAINTS[pid]
            sx = left.x + 16 + (i % 4) * (sw_w + 6)
            sy = py0 + 22 + (i // 4) * 38
            sr = pygame.Rect(sx, sy, sw_w, 32)
            is_u = pid in unlocked_paints
            is_s = (pid == cur_paint)
            bg_col = (24, 34, 54) if is_s else ((16, 22, 36) if is_u else (12, 14, 22))
            pygame.draw.rect(self.surface, bg_col, sr, border_radius=6)
            pygame.draw.rect(self.surface, p["trim_ui"] if is_s else ((78, 96, 128) if is_u else (38, 44, 62)), sr, 2 if is_s else 1, border_radius=6)
            dot_col = p["trim_ui"] if is_u else (54, 60, 76)
            pygame.draw.circle(self.surface, dot_col, (sr.x + 14, sr.centery), 7)
            if is_u:
                pygame.draw.circle(self.surface, p["core_ui"], (sr.x + 14, sr.centery), 3)
                self.buttons.append((sr, "set_ship_paint", pid))
            short_n = p["name"].split()[0][:5]
            self.surface.blit(self.f_small.render(short_n if is_u else "LOCK", True, config.UI_TEXT if is_u else config.UI_MUTED), (sr.x + 25, sr.y + 9))

        # GEOMETRIC CHASSIS SKINS (4 Skins, 2x2 Grid)
        ky0 = py0 + 108
        self.surface.blit(self.f_bold.render("GEOMETRIC CHASSIS SKIN", True, config.UI_VIOLET), (left.x + 16, ky0))
        sk_w = (left.w - 32 - 8) // 2
        for i, skid in enumerate(SKIN_ORDER):
            sk = SHIP_SKINS[skid]
            kx = left.x + 16 + (i % 2) * (sk_w + 8)
            ky = ky0 + 22 + (i // 2) * 38
            kr = pygame.Rect(kx, ky, sk_w, 32)
            is_u = skid in unlocked_skins
            is_s = (skid == cur_skin)
            lbl = sk["name"] if is_u else f"{sk['name']} [LOCK]"
            self._button(kr, lbl, "set_ship_skin", skid, config.UI_MINT if is_s else (config.UI_VIOLET if is_u else config.UI_MUTED), mouse_pos, disabled=(not is_u))

        craft_r = pygame.Rect(left.x + 16, left.bottom - 36, left.w - 32, 26)
        self._button(craft_r, "CRAFT LOCKED COSMETIC (300 AETH)", "cosmetic_craft_aeth", None, config.UI_GOLD, mouse_pos, disabled=(aeth < 300))

        rx = left.right + 16
        rw = rect.right - 22 - rx
        row_h = 94
        max_lv = 10
        for idx, part in enumerate(SHIP_PARTS):
            pid = part["id"]
            lv = min(max_lv, max(1, int(parts.get(pid, 1))))
            cost = part_upgrade_cost(pid, lv)
            row = pygame.Rect(rx, rect.y + 72 + idx * (row_h + 10), rw, row_h)
            self._panel(row, border_col=config.UI_CYAN if lv < max_lv else config.UI_GOLD, fill=(14, 20, 34, 238), radius=10)

            icons.draw_part_icon(self.surface, pid, row.x + 36, row.centery, 20, config.UI_GOLD if lv >= max_lv else config.UI_CYAN)
            self.surface.blit(self.f_h2.render(part["name"], True, config.UI_TEXT), (row.x + 74, row.y + 12))
            lv_badge = self.f_small.render(f"LV {lv}/{max_lv}", True, config.UI_GOLD if lv >= max_lv else config.UI_CYAN)
            btn = pygame.Rect(row.right - 156, row.centery - 20, 140, 40)
            self.surface.blit(lv_badge, (btn.x - lv_badge.get_width() - 16, row.y + 16))
            self.surface.blit(self.f_small.render(part["stat"], True, config.UI_MINT), (row.x + 74, row.y + 38))

            # 10 upgrade pips filling cleanly right up to the Upgrade/MAXED button (zero negative space!)
            pip_x0 = row.x + 74
            pip_avail = max(120, (btn.x - 16) - pip_x0)
            pip_gap = 6
            pip_w = max(10, (pip_avail - pip_gap * (max_lv - 1)) // max_lv)
            for pi in range(max_lv):
                pr = pygame.Rect(pip_x0 + pi * (pip_w + pip_gap), row.y + 64, pip_w, 12)
                pygame.draw.rect(self.surface, config.UI_GOLD if pi < lv else (32, 42, 64), pr, border_radius=3)
                if pi < lv:
                    pygame.draw.rect(self.surface, (255, 236, 165), pr, 1, border_radius=3)

            if lv >= max_lv:
                self._button(btn, "MAXED", "noop", None, config.UI_GOLD, mouse_pos, disabled=True)
            else:
                self._button(btn, f"UPGRADE ({cost})", "upgrade_part", pid, config.UI_GOLD, mouse_pos, disabled=(aeth < cost))

    def _draw_skills(self, save_data: dict, mouse_pos: tuple[int, int]) -> None:
        """Vast 97-Node Radial Constellation Skill Matrix with HD Node Icons & Live Stats Sidebar!"""
        rect = self._modal_frame(f"CONSTELLATION MATRIX ({len(SKILL_TREE)} NODES)", "skills", config.UI_VIOLET, save_data, mouse_pos)
        unlocked = set(save_data.get("skill_nodes", ["root_core"]))
        aeth = save_data.get("aetherium", 0)
        bon = compute_meta_bonuses(save_data)

        # Split Layout: Left 68% Interactive Radial Constellation | Right 32% Live Pilot Stats & Node Inspector
        stats_w = 326
        canvas = pygame.Rect(rect.x + 22, rect.y + 68, rect.w - 44 - stats_w - 14, rect.h - 90)
        sidebar = pygame.Rect(canvas.right + 14, rect.y + 68, stats_w, rect.h - 90)
        self.skill_canvas_rect = canvas
        self._panel(canvas, border_col=(52, 68, 108), fill=(7, 10, 20, 248), radius=12)
        self._panel(sidebar, border_col=(58, 76, 118), fill=(11, 15, 28, 246), radius=12)

        branch_cols = {
            "core": config.UI_GOLD,
            "ballistics": config.UI_GOLD,
            "precision": config.UI_ORANGE,
            "tempo": config.UI_CYAN,
            "phase": (92, 185, 255),
            "aegis": config.UI_MINT,
            "arcane": config.UI_VIOLET,
            "merge": config.UI_CRIMSON,
        }

        scale = 195.0 * self.skill_zoom

        def node_xy(pos: tuple[float, float]) -> tuple[int, int]:
            return (
                int(canvas.centerx + self.skill_pan_x + pos[0] * scale),
                int(canvas.centery + self.skill_pan_y + pos[1] * scale),
            )

        # Clip to canvas so dragged constellation never bleeds outside!
        prev_clip = self.surface.get_clip()
        self.surface.set_clip(canvas.inflate(-4, -4))

        # 1. Subtle 6-wedge radial sector dividers + 7 concentric astrolabe rings
        ox, oy = node_xy((0.0, 0.0))
        for deg in range(0, 360, 60):
            a = math.radians(deg)
            ex = int(ox + math.cos(a) * 3.65 * scale)
            ey = int(oy + math.sin(a) * 3.65 * scale)
            pygame.draw.line(self.surface, (20, 28, 48), (ox, oy), (ex, ey), 1)
        for ring_r in (0.55, 1.05, 1.55, 2.05, 2.48, 2.95, 3.45):
            pygame.draw.circle(self.surface, (20, 28, 48), (ox, oy), int(ring_r * scale), 1)

        # 2. Draw glowing constellation edges
        for nid, node in SKILL_TREE.items():
            x1, y1 = node_xy(node["pos"])
            for req in node["req"]:
                if req not in SKILL_TREE:
                    continue
                x0, y0 = node_xy(SKILL_TREE[req]["pos"])
                both = (nid in unlocked) and (req in unlocked)
                one = (req in unlocked) and not both
                bcol = branch_cols.get(node["branch"], config.UI_CYAN)
                if both:
                    pygame.draw.line(self.surface, (*bcol[:3], 85), (x0, y0), (x1, y1), 6)
                    pygame.draw.line(self.surface, bcol, (x0, y0), (x1, y1), 2)
                elif one:
                    pygame.draw.line(self.surface, (bcol[0] // 2 + 24, bcol[1] // 2 + 24, bcol[2] // 2 + 24), (x0, y0), (x1, y1), 2)
                else:
                    pygame.draw.line(self.surface, (34, 44, 68), (x0, y0), (x1, y1), 1)

        # 2B. Constellation Unlock Energy Surge along prerequisite edges!
        sua = self.skill_unlock_anim
        if sua is not None and sua["nid"] in SKILL_TREE:
            unode = SKILL_TREE[sua["nid"]]
            ux, uy = node_xy(unode["pos"])
            prog = min(1.0, sua["t"] / sua["dur"])
            ucol = sua["col"]
            if prog < 0.55:
                ep = min(1.0, prog / 0.45)
                for req in unode["req"]:
                    if req in SKILL_TREE:
                        rx0, ry0 = node_xy(SKILL_TREE[req]["pos"])
                        px_e = int(rx0 + (ux - rx0) * ep)
                        py_e = int(ry0 + (uy - ry0) * ep)
                        pygame.draw.line(self.surface, (255, 255, 255), (rx0, ry0), (px_e, py_e), 4)
                        pygame.draw.circle(self.surface, ucol, (px_e, py_e), 8)
                        pygame.draw.circle(self.surface, (255, 255, 255), (px_e, py_e), 4)

        # 3. Draw all HD-icon nodes (clicking SELECTS node; confirm via sidebar button to prevent accidental buys!)
        self.hovered_skill_id = None
        for nid, node in SKILL_TREE.items():
            nx, ny = node_xy(node["pos"])
            if not canvas.inflate(36, 36).collidepoint(nx, ny):
                continue
            col = branch_cols.get(node["branch"], config.UI_CYAN)
            is_un = nid in unlocked
            can_buy = (not is_un) and all(r in unlocked for r in node["req"])
            base_r = 24 if node["branch"] == "core" else (20 if node["branch"] == "merge" else 15)
            rad = max(10, int(base_r * min(1.18, max(0.76, self.skill_zoom))))
            hit_r = pygame.Rect(nx - rad - 4, ny - rad - 4, (rad + 4) * 2, (rad + 4) * 2)
            hov = canvas.collidepoint(mouse_pos) and hit_r.collidepoint(mouse_pos)
            is_sel = (nid == self.selected_skill_id)
            if hov:
                self.hovered_skill_id = nid

            icons.draw_skill_node_icon(self.surface, node, nx, ny, rad, col, is_un, can_buy, hov or is_sel)
            if is_sel:
                pulse_r = rad + 6 + int(3 * math.sin(self.ui_time * 7.0))
                pygame.draw.circle(self.surface, (255, 255, 255), (nx, ny), pulse_r, 2)
                pygame.draw.circle(self.surface, col, (nx, ny), pulse_r + 3, 1)

            if canvas.collidepoint(nx, ny):
                self.buttons.append((hit_r, "select_skill", nid))

        # 3B. Constellation Unlock Radial Shockwave & Starburst VFX on newly unlocked node!
        if sua is not None and sua["nid"] in SKILL_TREE:
            ux, uy = node_xy(SKILL_TREE[sua["nid"]]["pos"])
            prog = min(1.0, sua["t"] / sua["dur"])
            ucol = sua["col"]
            if prog >= 0.25:
                bp = (prog - 0.25) / 0.75
                r1 = int(14 + bp * 76)
                r2 = int(8 + bp * 48)
                pygame.draw.circle(self.surface, ucol, (ux, uy), r1, 3)
                pygame.draw.circle(self.surface, (255, 255, 255), (ux, uy), r2, 2)
                for k in range(12):
                    a = k * (math.tau / 12.0) + bp * 1.4
                    sx1 = ux + int(math.cos(a) * (r2 * 0.7))
                    sy1 = uy + int(math.sin(a) * (r2 * 0.7))
                    sx2 = ux + int(math.cos(a) * (r1 + 8))
                    sy2 = uy + int(math.sin(a) * (r1 + 8))
                    pygame.draw.line(self.surface, config.UI_GOLD if k % 2 == 0 else ucol, (sx1, sy1), (sx2, sy2), 2)

        self.surface.set_clip(prev_clip)

        # Canvas overlay header: Unlocked Counter + Branch Legend + Recenter
        self.surface.blit(self.f_small.render(f"NODES: {len(unlocked)}/{len(SKILL_TREE)}  |  DRAG PAN  |  SCROLL ZOOM", True, config.UI_GOLD), (canvas.x + 14, canvas.y + 10))
        self._button(pygame.Rect(canvas.right - 98, canvas.y + 8, 88, 24), "RECENTER", "skill_recenter", None, config.UI_CYAN, mouse_pos)

        leg_x = canvas.x + 14
        for bname in ("ballistics", "precision", "tempo", "phase", "aegis", "arcane", "merge"):
            bcol = branch_cols[bname]
            pygame.draw.circle(self.surface, bcol, (leg_x + 5, canvas.bottom - 14), 4)
            bt = self.f_small.render(bname.upper()[:5], True, bcol)
            self.surface.blit(bt, (leg_x + 13, canvas.bottom - 21))
            leg_x += bt.get_width() + 20

        # =====================================================================
        # RIGHT SIDEBAR: LIVE PILOT ATTRIBUTES & SELECTED NODE INSPECTOR
        # =====================================================================
        sx, sy, sw = sidebar.x + 16, sidebar.y + 14, sidebar.w - 32
        self.surface.blit(self.f_h2.render("PILOT ATTRIBUTES", True, config.UI_GOLD), (sx, sy))
        pygame.draw.line(self.surface, (44, 58, 92), (sx, sy + 26), (sx + sw, sy + 26), 1)

        def _stat_section(title: str, tcol: tuple[int, int, int], rows: list[tuple[str, str, tuple[int, int, int]]], y0: int) -> int:
            self.surface.blit(self.f_small.render(title, True, tcol), (sx, y0))
            yy = y0 + 20
            for k_lbl, v_lbl, v_col in rows:
                self.surface.blit(self.f_small.render(k_lbl, True, config.UI_MUTED), (sx + 4, yy))
                vt = self.f_bold.render(v_lbl, True, v_col)
                self.surface.blit(vt, (sx + sw - vt.get_width() - 4, yy - 1))
                yy += 20
            pygame.draw.line(self.surface, (30, 40, 66), (sx, yy + 4), (sx + sw, yy + 4), 1)
            return yy + 12

        cur_y = sy + 34
        cur_y = _stat_section("COMBAT", config.UI_ORANGE, [
            ("Damage",        f"{bon['damage']:.1f}",                          config.UI_TEXT),
            ("Fire Rate",     f"{bon['fire_rate']:.2f}/s",                     config.UI_TEXT),
            ("Crit Chance",   f"{int(round(bon['crit'] * 100))}%",             config.UI_GOLD),
            ("Boss Damage",   f"{int(round(bon['boss_dmg_mul'] * 100))}%",     config.UI_ORANGE),
            ("Multishot",     f"+{bon['multishot']}  |  Pierce +{bon['pierce']}", config.UI_CYAN),
        ], cur_y)

        cur_y = _stat_section("DEFENSE & SUSTAIN", config.UI_MINT, [
            ("Max Hull HP",   f"{int(bon['max_hp'])}",                        config.UI_MINT),
            ("Armor",         f"{int(round(bon['armor'] * 100))}%",            config.UI_TEXT),
            ("Start Shield",  f"{bon['start_shield']}",                        config.UI_CYAN),
            ("Room Heal",     f"+{bon['room_heal']} HP  |  Leech {int(round(bon['life_steal'] * 100))}%", config.UI_MINT),
        ], cur_y)

        cur_y = _stat_section("MOBILITY & FORTUNE", config.UI_VIOLET, [
            ("Ship Speed",    f"{int(bon['speed'])}",                         config.UI_TEXT),
            ("Dash Cooldown", f"{1.40 * bon['dash_cd_mul']:.2f}s",             config.UI_CYAN),
            ("Luck (Draft)",  f"+{int(round(bon['luck'] * 100))}%",            config.UI_GOLD),
            ("Combo / Vent",  f"x{bon['combo_bonus']:.2f}  |  x{bon['vent_pwr']:.2f}", config.UI_ORANGE),
            ("Aether / EXP",  f"+{int(round((bon['gold_mul'] - 1.0) * 100))}% / +{int(round((bon['exp_mul'] - 1.0) * 100))}%", config.UI_VIOLET),
        ], cur_y)

        # Bottom Selected/Hovered Node Inspector + Explicit UNLOCK Confirm Button!
        insp_h = max(108, sidebar.bottom - 12 - cur_y)
        insp = pygame.Rect(sx, cur_y, sw, insp_h)
        active_nid = self.selected_skill_id if self.selected_skill_id in SKILL_TREE else self.hovered_skill_id
        if active_nid:
            nd = SKILL_TREE[active_nid]
            bcol = branch_cols.get(nd["branch"], config.UI_CYAN)
            is_un = active_nid in unlocked
            can_buy = (not is_un) and all(r in unlocked for r in nd["req"])
            self._panel(insp, border_col=bcol, fill=(16, 22, 38, 248), radius=8)
            icons.draw_skill_node_icon(self.surface, nd, insp.x + 28, insp.y + 30, 16, bcol, is_un, can_buy, False)
            self.surface.blit(self.f_bold.render(nd["name"], True, bcol), (insp.x + 54, insp.y + 10))
            self.surface.blit(self.f_small.render(nd["stat"], True, config.UI_TEXT), (insp.x + 54, insp.y + 30))
            btn_r = pygame.Rect(insp.x + 12, insp.bottom - 38, insp.w - 24, 30)
            if is_un:
                self._button(btn_r, "UNLOCKED", "noop", None, config.UI_MINT, mouse_pos, disabled=True)
            elif can_buy:
                self._button(btn_r, f"UNLOCK NODE  ({nd['cost']} AETH)", "buy_skill", active_nid, config.UI_GOLD, mouse_pos, disabled=(aeth < nd["cost"]))
            else:
                self._button(btn_r, f"REQUIRES PARENT  ({nd['cost']} AETH)", "noop", None, config.UI_MUTED, mouse_pos, disabled=True)
        else:
            self._panel(insp, border_col=(42, 54, 84), fill=(12, 16, 30, 220), radius=8)
            self.surface.blit(self.f_bold.render("SELECT A NODE", True, config.UI_CYAN), (insp.x + 14, insp.y + 18))
            self.surface.blit(self.f_small.render("Click any node to inspect, then", True, config.UI_MUTED), (insp.x + 14, insp.y + 42))
            self.surface.blit(self.f_small.render("press UNLOCK NODE to upgrade.", True, config.UI_MUTED), (insp.x + 14, insp.y + 60))

    def _draw_armory(self, save_data: dict, mouse_pos: tuple[int, int]) -> None:
        """24-Relic Vault with Custom Vector Icons, Rarity Borders & Slot Tabs!"""
        rect = self._modal_frame("RELIC VAULT (24 ITEMS)", "armory", config.UI_MINT, save_data, mouse_pos)
        owned = set(save_data.get("owned_relics", []))
        equipped = save_data.get("equipped_relics", {})
        aeth = save_data.get("aetherium", 0)

        # Top 3 Equipped Slot Badges with Custom Icons!
        sw = (rect.w - 44 - 28) // 3
        for si, slot in enumerate(("core", "tactical", "aux")):
            sr = pygame.Rect(rect.x + 22 + si * (sw + 14), rect.y + 70, sw, 56)
            rid = equipped.get(slot)
            rel_eq = RELICS.get(rid) if rid else None
            rcol = RARITY_COLS.get(rel_eq["rarity"], config.UI_MINT) if rel_eq else (48, 60, 86)
            self._panel(sr, border_col=rcol, fill=(14, 22, 34, 238), radius=10)
            if rel_eq:
                icons.draw_relic_icon(self.surface, rid, sr.x + 28, sr.centery, 17, rcol)
            self.surface.blit(self.f_small.render(f"{slot.upper()} SLOT", True, config.UI_MUTED), (sr.x + 56, sr.y + 9))
            self.surface.blit(self.f_bold.render(rel_eq["name"] if rel_eq else "EMPTY", True, rcol if rel_eq else config.UI_MUTED), (sr.x + 56, sr.y + 28))

        # Filter Tabs + Pagination
        tab_y = rect.y + 136
        for ti, tab in enumerate(("all", "core", "tactical", "aux")):
            tr = pygame.Rect(rect.x + 22 + ti * 102, tab_y, 94, 26)
            self._button(tr, tab.upper(), "relic_tab", tab, config.UI_MINT if self.relic_tab == tab else config.UI_MUTED, mouse_pos)

        rlist = [r for r in RELICS.values() if self.relic_tab == "all" or r["slot"] == self.relic_tab]
        per_page = 9
        max_page = max(0, (len(rlist) - 1) // per_page)
        self.relic_scroll = max(0, min(max_page, self.relic_scroll))
        page_items = rlist[self.relic_scroll * per_page : (self.relic_scroll + 1) * per_page]

        self._button(pygame.Rect(rect.right - 208, tab_y, 72, 26), "< PREV", "relic_page", self.relic_scroll - 1, config.UI_CYAN, mouse_pos, disabled=(self.relic_scroll <= 0))
        pg = self.f_small.render(f"{self.relic_scroll + 1}/{max_page + 1}", True, config.UI_TEXT)
        self.surface.blit(pg, pg.get_rect(center=(rect.right - 115, tab_y + 13)))
        self._button(pygame.Rect(rect.right - 94, tab_y, 72, 26), "NEXT >", "relic_page", self.relic_scroll + 1, config.UI_CYAN, mouse_pos, disabled=(self.relic_scroll >= max_page))

        # 3x3 Relic Cards with Custom Vector Icons!
        cw = sw
        ch = 132
        for idx, rel in enumerate(page_items):
            cx = rect.x + 22 + (idx % 3) * (cw + 14)
            cy = tab_y + 36 + (idx // 3) * (ch + 12)
            card = pygame.Rect(cx, cy, cw, ch)
            is_own = rel["id"] in owned
            is_eq = equipped.get(rel["slot"]) == rel["id"]
            rcol = RARITY_COLS.get(rel["rarity"], config.UI_CYAN)
            bcol = config.UI_MINT if is_eq else (rcol if is_own else (46, 58, 82))
            self._panel(card, border_col=bcol, fill=(14, 20, 34, 238), radius=10)

            icons.draw_relic_icon(self.surface, rel["id"], card.x + 34, card.y + 44, 22, rcol if (is_own or aeth >= rel["cost"]) else (82, 92, 114))
            self.surface.blit(self.f_small.render(f"{rel['rarity']}  {rel['slot'].upper()}", True, rcol), (card.x + 68, card.y + 12))
            self.surface.blit(self.f_bold.render(rel["name"], True, config.UI_GOLD if is_eq else config.UI_TEXT), (card.x + 68, card.y + 30))
            self.surface.blit(self.f_small.render(rel["stat"], True, config.UI_MINT if is_own else config.UI_MUTED), (card.x + 68, card.y + 52))

            btn = pygame.Rect(card.x + 14, card.bottom - 36, card.w - 28, 26)
            if is_eq:
                self._button(btn, "EQUIPPED", "noop", None, config.UI_MINT, mouse_pos, disabled=True)
            elif is_own:
                self._button(btn, "EQUIP", "equip_relic", rel["id"], config.UI_CYAN, mouse_pos)
            else:
                self._button(btn, f"FORGE ({rel['cost']})", "buy_relic", rel["id"], rcol, mouse_pos, disabled=(aeth < rel["cost"]))

    def _draw_codex(self, save_data: dict, mouse_pos: tuple[int, int]) -> None:
        rect = self._modal_frame("TECH CODEX & ARCHIVIST AI", "codex", config.UI_ORANGE, save_data, mouse_pos)
        ai = save_data.get("archivist_ai", {})
        weights = ai.get("weights", {})
        codex = save_data.get("codex", {})
        kills = codex.get("enemy_kills", {})
        seen = set(codex.get("enemies_seen", [])) | {k for k, v in kills.items() if v > 0}
        bosses_def = set(codex.get("bosses_defeated", []))
        bosses_seen = set(codex.get("bosses_seen", [])) | bosses_def

        # Top 5 Codex Tabs: HOSTILES | BOSSES | ARCHIVIST AI | RUN HISTORY | ACHIEVEMENTS
        achs_done = set(save_data.get("achievements", []))
        hist_cnt = len(save_data.get("run_history", []))
        tabs = [
            ("hostiles",     f"HOSTILES ({len(seen)}/{len(ENEMY_TYPES)})", config.UI_ORANGE),
            ("bosses",       f"BOSSES ({len(bosses_def)}/{len(BOSS_TYPES)})", config.UI_CRIMSON),
            ("ai",           "AI & EVOLUTIONS", config.UI_CYAN),
            ("history",      f"RUN HISTORY ({hist_cnt})", config.UI_MINT),
            ("achievements", f"ACHIEVEMENTS ({len(achs_done)}/{len(ACHIEVEMENTS)})", config.UI_GOLD),
        ]
        tw = (rect.w - 44 - 4 * 8) // 5
        for i, (tid, tlbl, tcol) in enumerate(tabs):
            tr = pygame.Rect(rect.x + 22 + i * (tw + 8), rect.y + 66, tw, 30)
            self._button(tr, tlbl, "codex_tab", tid, tcol if self.codex_tab == tid else config.UI_MUTED, mouse_pos)

        body_y = rect.y + 106
        body_h = rect.bottom - 20 - body_y

        if self.codex_tab == "hostiles":
            # Left: 2-column visual Bestiary grid of all 14 enemies with actual vector silhouettes!
            grid_w = 560
            left = pygame.Rect(rect.x + 22, body_y, grid_w, body_h)
            self._panel(left, border_col=config.UI_ORANGE, fill=(12, 16, 28, 240), radius=10)
            cw = (grid_w - 30) // 2
            ch = (body_h - 24 - 6 * 6) // 7
            for i, (ek, ed) in enumerate(ENEMY_TYPES.items()):
                col_i, row_i = i % 2, i // 2
                card = pygame.Rect(left.x + 12 + col_i * (cw + 6), left.y + 12 + row_i * (ch + 6), cw, ch)
                k_cnt = kills.get(ek, 0)
                status = "defeated" if k_cnt > 0 else ("seen" if ek in seen else "unseen")
                is_sel = self.codex_selected_enemy == ek
                bcol = config.UI_GOLD if is_sel else (config.UI_MINT if status == "defeated" else (config.UI_CYAN if status == "seen" else (48, 56, 76)))
                self._panel(card, border_col=bcol, fill=(22, 28, 46, 240) if is_sel else (15, 20, 34, 225), radius=8)
                icons.draw_enemy_asset(self.surface, ek, card.x + 26, card.centery, 16, status)
                nm = ed["name"] if status != "unseen" else "???  UNDISCOVERED"
                self.surface.blit(self.f_bold.render(nm, True, config.UI_TEXT if status != "unseen" else config.UI_MUTED), (card.x + 50, card.y + 6))
                st_txt = f"{ed.get('role', '')}  |  KILLS: {k_cnt}" if status == "defeated" else ("REGISTERED  (DEFEAT TO DECRYPT)" if status == "seen" else "ENCOUNTER TO REGISTER")
                st_col = config.UI_MINT if status == "defeated" else (config.UI_CYAN if status == "seen" else config.UI_MUTED)
                self.surface.blit(self.f_small.render(st_txt, True, st_col), (card.x + 50, card.y + 26))
                self.buttons.append((card, "codex_select_enemy", ek))

            # Right: Detailed Enemy Dossier showing large vector asset + powers (unlocked on defeat!)
            right = pygame.Rect(left.right + 14, body_y, rect.right - 22 - (left.right + 14), body_h)
            self._panel(right, border_col=config.UI_GOLD, fill=(14, 18, 32, 245), radius=10)
            ek = self.codex_selected_enemy if self.codex_selected_enemy in ENEMY_TYPES else "chaser"
            ed = ENEMY_TYPES[ek]
            k_cnt = kills.get(ek, 0)
            status = "defeated" if k_cnt > 0 else ("seen" if ek in seen else "unseen")

            # Asset Hologram Frame
            holo = pygame.Rect(right.x + 20, right.y + 18, right.w - 40, 148)
            self._panel(holo, border_col=config.UI_CYAN if status != "unseen" else config.UI_BORDER, fill=(8, 12, 22, 245), radius=10)
            icons.draw_enemy_asset(self.surface, ek, holo.centerx, holo.centery, 44, status)

            nm = ed["name"] if status != "unseen" else "UNKNOWN HOSTILE"
            self.surface.blit(self.f_h1.render(nm, True, config.UI_GOLD if status == "defeated" else config.UI_TEXT), (right.x + 22, holo.bottom + 14))
            if status == "unseen":
                self.surface.blit(self.f_body.render("STATUS: UNDISCOVERED", True, config.UI_MUTED), (right.x + 22, holo.bottom + 52))
                self.surface.blit(self.f_small.render("Encounter this hostile in any Sector to register its asset.", True, config.UI_MUTED), (right.x + 22, holo.bottom + 80))
            elif status == "seen":
                self.surface.blit(self.f_bold.render(f"ROLE: {ed.get('role', 'HOSTILE')}   |   STATUS: REGISTERED", True, config.UI_CYAN), (right.x + 22, holo.bottom + 50))
                self.surface.blit(self.f_body.render("INTEL CLASSIFIED — DEFEAT 1 UNIT TO UNLOCK POWERS", True, config.UI_ORANGE), (right.x + 22, holo.bottom + 84))
                self.surface.blit(self.f_small.render("HP / SPEED / TACTICS / ATTACKS:  [REDACTED]", True, config.UI_MUTED), (right.x + 22, holo.bottom + 114))
            else:
                self.surface.blit(self.f_bold.render(f"ROLE: {ed.get('role', '')}   |   DEFEATED: {k_cnt}", True, config.UI_MINT), (right.x + 22, holo.bottom + 48))
                stat_line = f"BASE HP: {ed['hp']}   |   SPEED: {int(ed['speed'])}   |   THREAT: {ed['cost']}" 
                self.surface.blit(self.f_small.render(stat_line, True, config.UI_CYAN), (right.x + 22, holo.bottom + 76))
                self.surface.blit(self.f_bold.render("TACTICAL AI BEHAVIOR", True, config.UI_ORANGE), (right.x + 22, holo.bottom + 110))
                self.surface.blit(self.f_body.render(ed.get("tactics", ""), True, config.UI_TEXT), (right.x + 22, holo.bottom + 132))
                self.surface.blit(self.f_bold.render("POWERS & ATTACKS", True, config.UI_CRIMSON), (right.x + 22, holo.bottom + 170))
                for pi, pw in enumerate(ed.get("powers", [])):
                    self.surface.blit(self.f_body.render(f"-  {pw}", True, config.UI_GOLD), (right.x + 24, holo.bottom + 194 + pi * 24))

        elif self.codex_tab == "bosses":
            left = pygame.Rect(rect.x + 22, body_y, 440, body_h)
            self._panel(left, border_col=config.UI_CRIMSON, fill=(14, 12, 24, 240), radius=10)
            ch = (body_h - 24 - 4 * 8) // 5
            for i, (bid, bd) in enumerate(BOSS_TYPES.items()):
                card = pygame.Rect(left.x + 12, left.y + 12 + i * (ch + 8), left.w - 24, ch)
                status = "defeated" if bid in bosses_def else ("seen" if bid in bosses_seen else "unseen")
                is_sel = self.codex_selected_boss == bid
                bcol = config.UI_GOLD if is_sel else (config.UI_MINT if status == "defeated" else (config.UI_CYAN if status == "seen" else (58, 52, 74)))
                self._panel(card, border_col=bcol, fill=(24, 18, 36, 240) if is_sel else (16, 14, 28, 225), radius=8)
                icons.draw_boss_asset(self.surface, bid, card.x + 36, card.centery, 24, status)
                nm = bd["name"] if status != "unseen" else "???  UNKNOWN GUARDIAN"
                self.surface.blit(self.f_h2.render(nm, True, config.UI_TEXT if status != "unseen" else config.UI_MUTED), (card.x + 72, card.y + 12))
                st_txt = "DEFEATED  —  INTEL DECRYPTED" if status == "defeated" else ("REGISTERED  —  DEFEAT TO DECRYPT" if status == "seen" else "ENCOUNTER IN BOSS CHAMBER")
                st_col = config.UI_MINT if status == "defeated" else (config.UI_CYAN if status == "seen" else config.UI_MUTED)
                self.surface.blit(self.f_small.render(st_txt, True, st_col), (card.x + 72, card.y + 40))
                self.buttons.append((card, "codex_select_boss", bid))

            right = pygame.Rect(left.right + 14, body_y, rect.right - 22 - (left.right + 14), body_h)
            self._panel(right, border_col=config.UI_CRIMSON, fill=(16, 12, 26, 245), radius=10)
            bid = self.codex_selected_boss if self.codex_selected_boss in BOSS_TYPES else "boss_helios"
            bd = BOSS_TYPES[bid]
            status = "defeated" if bid in bosses_def else ("seen" if bid in bosses_seen else "unseen")

            holo = pygame.Rect(right.x + 20, right.y + 18, right.w - 40, 168)
            self._panel(holo, border_col=config.UI_CRIMSON if status != "unseen" else config.UI_BORDER, fill=(10, 8, 20, 245), radius=10)
            icons.draw_boss_asset(self.surface, bid, holo.centerx, holo.centery, 58, status)

            nm = bd["name"] if status != "unseen" else "UNKNOWN GRAND BOSS"
            self.surface.blit(self.f_h1.render(nm, True, config.UI_GOLD if status == "defeated" else config.UI_TEXT), (right.x + 22, holo.bottom + 14))
            if status == "unseen":
                self.surface.blit(self.f_body.render("Encounter this Grand Boss to register its silhouette.", True, config.UI_MUTED), (right.x + 22, holo.bottom + 54))
            elif status == "seen":
                self.surface.blit(self.f_bold.render(bd.get("subtitle", ""), True, config.UI_CYAN), (right.x + 22, holo.bottom + 48))
                self.surface.blit(self.f_body.render("REGISTERED — DEFEAT THIS BOSS TO DECRYPT POWERS", True, config.UI_ORANGE), (right.x + 22, holo.bottom + 82))
            else:
                self.surface.blit(self.f_bold.render(f"{bd.get('subtitle', '')}   |   BASE HP: {bd['hp']}", True, config.UI_MINT), (right.x + 22, holo.bottom + 48))
                self.surface.blit(self.f_bold.render("3-PHASE BULLET-HELL POWERS", True, config.UI_CRIMSON), (right.x + 22, holo.bottom + 86))
                for pi, pw in enumerate(bd.get("powers", [])):
                    self.surface.blit(self.f_body.render(f"-  {pw}", True, config.UI_GOLD), (right.x + 24, holo.bottom + 114 + pi * 26))

        elif self.codex_tab == "ai":  # 'ai' tab: Archivist Learning Telemetry + Evolutions
            left = pygame.Rect(rect.x + 22, body_y, 440, body_h)
            self._panel(left, border_col=config.UI_CRIMSON, fill=(16, 14, 28, 240), radius=10)
            self.surface.blit(self.f_h2.render("ARCHIVIST LEARNING TELEMETRY", True, config.UI_CRIMSON), (left.x + 16, left.y + 14))
            self.surface.blit(self.f_small.render(ai.get("last_report", "BASELINE TELEMETRY"), True, config.UI_GOLD), (left.x + 16, left.y + 40))
            labels = [
                ("missile", "MISSILES -> CHAFF"),
                ("rapid_fire", "RAPID FIRE -> WARD"),
                ("pierce", "PIERCE -> BLINK"),
                ("lightning_aoe", "ARC / AOE -> GROUND"),
                ("kiting", "KITING -> SNARE"),
                ("dash_spam", "DASH -> SNARE"),
            ]
            for i, (k, lbl) in enumerate(labels):
                val = weights.get(k, 0.16)
                y = left.y + 82 + i * 50
                self.surface.blit(self.f_small.render(f"{lbl}  ({int(val * 100)}%)", True, config.UI_TEXT), (left.x + 16, y))
                icons.draw_stat_bar(self.surface, left.x + 16, y + 20, left.w - 32, 12, min(1.0, val * 2.5), config.UI_CRIMSON if val >= 0.21 else config.UI_CYAN)

            right = pygame.Rect(left.right + 16, body_y, rect.right - 22 - (left.right + 16), body_h)
            self._panel(right, border_col=config.UI_GOLD, fill=(14, 20, 34, 240), radius=10)
            evos = set(codex.get("evolutions_discovered", []))
            all_evos: list[tuple[str, dict, bool]] = [
                *[(eid, ev, False) for eid, ev in EVOLUTIONS.items()],
                *[(fid, fu, True) for fid, fu in DUAL_FUSIONS.items()],
            ]
            per_page = 10
            total_pages = max(1, (len(all_evos) + per_page - 1) // per_page)
            self.codex_evo_page = max(0, min(total_pages - 1, self.codex_evo_page))
            page_items = all_evos[self.codex_evo_page * per_page : (self.codex_evo_page + 1) * per_page]

            self.surface.blit(
                self.f_h2.render(f"EVOLUTIONS & FUSIONS  ({len(evos)}/{len(all_evos)})", True, config.UI_GOLD),
                (right.x + 16, right.y + 14),
            )
            # Page selector buttons (zero overflow — 10 entries per page in a clean 5x2 grid)
            for pi in range(total_pages):
                pr = pygame.Rect(right.right - 16 - (total_pages - pi) * 74 + 6, right.y + 10, 68, 24)
                self._button(pr, f"PG {pi + 1}/{total_pages}", "codex_evo_page", pi, config.UI_GOLD if pi == self.codex_evo_page else config.UI_MUTED, mouse_pos)

            col_w = (right.w - 32) // 2
            row_h = max(54, (right.h - 68) // 5)
            for i, (eid, ev, is_fus) in enumerate(page_items):
                ex = right.x + 16 + (i % 2) * col_w
                ey = right.y + 52 + (i // 2) * row_h
                is_d = eid in evos
                accent = (255, 196, 64) if (is_d and is_fus) else (config.UI_GOLD if is_d else config.UI_MUTED)
                icons.draw_upgrade_icon(self.surface, eid, ex + 20, ey + 20, 16, accent)
                title = ev["name"] if is_d else ("LOCKED DUAL FUSION" if is_fus else "LOCKED EVOLUTION")
                sub_lbl = ev["short"] if is_d else ("Pair Two Max Weapons" if is_fus else "Pair Max Weapon + Passive")
                self.surface.blit(self.f_bold.render(title, True, accent), (ex + 44, ey + 4))
                self.surface.blit(self.f_small.render(sub_lbl, True, config.UI_TEXT if is_d else config.UI_MUTED), (ex + 44, ey + 24))

        if self.codex_tab == "history":
            panel = pygame.Rect(rect.x + 22, body_y, rect.w - 44, body_h)
            self._panel(panel, border_col=config.UI_MINT, fill=(12, 16, 28, 244), radius=10)
            self.surface.blit(self.f_h2.render("RECENT MISSION LOG  (LAST 30 RUNS)", True, config.UI_MINT), (panel.x + 18, panel.y + 12))
            hist = save_data.get("run_history", [])
            if not hist:
                self.surface.blit(self.f_body.render("No missions logged yet. Complete or attempt a Sector run to record history!", True, config.UI_MUTED), (panel.x + 18, panel.y + 56))
            else:
                cols_x = [18, 152, 315, 440, 520, 595, 685, 780]
                headers = ["DATE", "PLANET", "SHIP", "RESULT", "ORBIT", "RUN TIME", "BOSS TIME", "SCORE"]
                for cx, hl in zip(cols_x, headers):
                    self.surface.blit(self.f_small.render(hl, True, config.UI_GOLD), (panel.x + cx, panel.y + 44))
                pygame.draw.line(self.surface, (42, 56, 86), (panel.x + 14, panel.y + 64), (panel.right - 14, panel.y + 64), 1)
                for i, entry in enumerate(hist[:11]):
                    ry = panel.y + 72 + i * 32
                    vic = entry.get("victory", False)
                    rcol = config.UI_MINT if vic else config.UI_CRIMSON
                    rt = float(entry.get("run_time", 0.0))
                    bt = float(entry.get("boss_time", 0.0))
                    rt_s = f"{int(rt) // 60:02d}:{int(rt) % 60:02d}"
                    bt_s = f"{int(bt) // 60:02d}:{bt % 60:04.1f}" if bt > 0 else "-"
                    vals = [
                        (str(entry.get("date", ""))[:16], config.UI_MUTED),
                        (str(entry.get("sector", ""))[:18], config.UI_TEXT),
                        (str(entry.get("ship", ""))[:14], config.UI_CYAN),
                        (f"{'WIN' if vic else 'LOSS'} [{entry.get('rank', 'C')}]", rcol),
                        (str(entry.get("orbit", "-")), config.UI_GOLD),
                        (rt_s, config.UI_TEXT),
                        (bt_s, config.UI_ORANGE if bt > 0 else config.UI_MUTED),
                        (f"{int(entry.get('score', 0)):,}", config.UI_GOLD),
                    ]
                    for cx, (vtxt, vcol) in zip(cols_x, vals):
                        self.surface.blit(self.f_small.render(vtxt, True, vcol), (panel.x + cx, ry))
        elif self.codex_tab == "achievements":
            panel = pygame.Rect(rect.x + 22, body_y, rect.w - 44, body_h)
            self._panel(panel, border_col=config.UI_GOLD, fill=(12, 16, 28, 244), radius=10)
            achs_done = set(save_data.get("achievements", []))
            cw = (panel.w - 36) // 2
            ch = (panel.h - 24 - 5 * 8) // 6
            for i, ach in enumerate(ACHIEVEMENTS[:12]):
                ci, ri = i % 2, i // 2
                card = pygame.Rect(panel.x + 14 + ci * (cw + 8), panel.y + 12 + ri * (ch + 8), cw, ch)
                done = ach["id"] in achs_done
                self._panel(card, border_col=config.UI_GOLD if done else (48, 58, 82), fill=(22, 26, 40, 242) if done else (14, 18, 30, 225), radius=8)
                icons.draw_star5(self.surface, card.x + 22, card.centery, 11, config.UI_GOLD if done else config.UI_MUTED, filled=done)
                self.surface.blit(self.f_bold.render(ach["name"], True, config.UI_GOLD if done else config.UI_TEXT), (card.x + 42, card.y + 8))
                self.surface.blit(self.f_small.render(ach["desc"], True, config.UI_TEXT if done else config.UI_MUTED), (card.x + 42, card.y + 28))
                rew = "UNLOCKED" if done else f"+{ach['aether']} AE  +{ach['cores']} CORE"
                rt = self.f_small.render(rew, True, config.UI_MINT if done else config.UI_CYAN)
                self.surface.blit(rt, (card.right - 12 - rt.get_width(), card.y + 10))

    def _draw_warp_gate(self, save_data: dict, mouse_pos: tuple[int, int]) -> None:
        rect = self._modal_frame("STAR-CHART WARP GATE  —  12 PLANETARY SECTORS", "warp_gate", config.UI_VIOLET, save_data, mouse_pos)
        unlocked = set(save_data.get("unlocked_sectors", [0]))
        cleared = set(save_data.get("cleared_sectors", []))

        # 2 Scenic Star-Chart Pages (6 planets per page along a winding dotted starlight trail)
        per_page = 6
        total_pages = max(1, (len(SECTORS) + per_page - 1) // per_page)
        self.warp_page = max(0, min(total_pages - 1, self.warp_page))
        page_secs = SECTORS[self.warp_page * per_page : (self.warp_page + 1) * per_page]

        # Ensure selected sector stays valid (default to highest unlocked on first open)
        if self.warp_selected_sector < 0 or self.warp_selected_sector >= len(SECTORS):
            self.warp_selected_sector = max(unlocked) if unlocked else 0

        tier_names = ["OUTER RIM  (I-VI)", "CORE SINGULARITY  (VII-XII)"]
        tab_w = 220
        for pi in range(total_pages):
            tr = pygame.Rect(rect.x + 22 + pi * (tab_w + 10), rect.y + 62, tab_w, 28)
            is_cur = pi == self.warp_page
            self._button(tr, tier_names[pi] if pi < len(tier_names) else f"CHART {pi + 1}", "warp_page", pi, config.UI_CYAN if is_cur else config.UI_MUTED, mouse_pos)

        # Ascension Heat (0..5) + Daily Seeded Orrery Controls on top bar
        heat_x = rect.right - 392
        self._button(pygame.Rect(heat_x, rect.y + 62, 28, 28), "-", "ascension_heat_delta", -1, config.UI_ORANGE, mouse_pos, disabled=(self.ascension_heat <= 0))
        heat_box = pygame.Rect(heat_x + 32, rect.y + 62, 134, 28)
        hcol = config.UI_CRIMSON if self.ascension_heat >= 4 else (config.UI_ORANGE if self.ascension_heat > 0 else config.UI_MUTED)
        self._panel(heat_box, border_col=hcol, fill=(14, 18, 32, 240), radius=6)
        ht = self.f_small.render(f"HEAT {self.ascension_heat} (+{self.ascension_heat * 20}%)", True, hcol)
        self.surface.blit(ht, ht.get_rect(center=heat_box.center))
        self._button(pygame.Rect(heat_x + 170, rect.y + 62, 28, 28), "+", "ascension_heat_delta", 1, config.UI_ORANGE, mouse_pos, disabled=(self.ascension_heat >= 5))
        self._button(pygame.Rect(rect.right - 182, rect.y + 62, 160, 28), "DAILY ORRERY", "launch_daily", None, config.UI_GOLD, mouse_pos)

        # Scenic Star-Chart Map Canvas
        map_r = pygame.Rect(rect.x + 22, rect.y + 98, rect.w - 44, rect.h - 228)
        self._panel(map_r, border_col=(54, 72, 118), fill=(8, 11, 24, 248), radius=14)

        # Properly alpha-blended cosmic nebula wash (never overwrites destination alpha!)
        neb = pygame.Surface((map_r.w, map_r.h), pygame.SRCALPHA)
        pygame.draw.ellipse(neb, (46, 26, 92, 42), (map_r.w // 5, 18, map_r.w * 3 // 5, map_r.h - 36))
        pygame.draw.ellipse(neb, (22, 64, 98, 28), (map_r.w // 8, map_r.h // 3, map_r.w // 2, map_r.h // 2))
        self.surface.blit(neb, map_r.topleft)

        # Subtle deterministic background starfield
        for si in range(44):
            sx = map_r.x + 18 + ((si * 97 + self.warp_page * 53) % max(1, map_r.w - 36))
            sy = map_r.y + 16 + ((si * 61 + self.warp_page * 37) % max(1, map_r.h - 32))
            br = 110 + (si % 4) * 35
            pygame.draw.circle(self.surface, (br, br + 12, min(255, br + 42)), (sx, sy), 1 if si % 3 else 2)

        # Winding S-curve node coordinates (bottom-left -> bottom-right -> curve up -> top-right -> top-left)
        norm_pts = [
            (0.13, 0.74), (0.48, 0.78), (0.85, 0.68),
            (0.79, 0.27), (0.46, 0.22), (0.14, 0.28),
        ]
        node_xy = [
            (map_r.x + int(map_r.w * nx), map_r.y + int(map_r.h * ny))
            for nx, ny in norm_pts[:len(page_secs)]
        ]

        # Draw curved dotted starlight path connecting planets (matching uploaded star-map references!)
        for i in range(len(node_xy) - 1):
            x0, y0 = node_xy[i]
            x1, y1 = node_xy[i + 1]
            seg_unlocked = page_secs[i + 1]["id"] in unlocked
            dot_col = config.UI_CYAN if seg_unlocked else (72, 84, 116)
            # Control point for gentle organic wave
            mx_c = (x0 + x1) * 0.5
            my_c = (y0 + y1) * 0.5 + (38 if i == 2 else (-26 if i % 2 == 0 else 26))
            if i == 2:
                mx_c = max(x0, x1) + 56
                my_c = (y0 + y1) * 0.5
            steps = 16
            for st in range(2, steps - 1):
                t = st / steps
                it = 1.0 - t
                px = int(it * it * x0 + 2 * it * t * mx_c + t * t * x1)
                py = int(it * it * y0 + 2 * it * t * my_c + t * t * y1)
                pygame.draw.circle(self.surface, dot_col, (px, py), 3 if seg_unlocked else 2)

        # Draw each HD Neon Planet node, numbered badge, cleared stars, and click hitbox
        planet_r = 34
        for i, sec in enumerate(page_secs):
            px, py = node_xy[i]
            is_un = sec["id"] in unlocked
            is_cl = sec["id"] in cleared
            is_sel = sec["id"] == self.warp_selected_sector
            col = sec["accent_ui"] if is_un else (80, 92, 116)
            hit_r = pygame.Rect(px - planet_r - 12, py - planet_r - 12, (planet_r + 12) * 2, (planet_r + 12) * 2)
            hov = hit_r.collidepoint(mouse_pos)

            icons.draw_planet_hd(self.surface, px, py, planet_r + (2 if hov else 0), sec.get("planet_style", "ringed"), col, is_un, is_cl, is_sel or hov)

            # Numbered circular level badge (top-left of planet ring)
            bx, by = px - planet_r - 2, py - planet_r + 4
            pygame.draw.circle(self.surface, (14, 20, 38), (bx, by), 13)
            pygame.draw.circle(self.surface, config.UI_GOLD if is_cl else col, (bx, by), 13, 2)
            nt = self.f_small.render(str(sec["id"] + 1), True, config.UI_GOLD if is_cl else (245, 248, 255))
            self.surface.blit(nt, nt.get_rect(center=(bx, by)))

            # 3-star progress row beneath planet + sector name
            for si in range(3):
                icons.draw_star5(self.surface, px - 14 + si * 14, py + planet_r + 12, 5, config.UI_GOLD if is_cl else (62, 72, 96), filled=is_cl)
            nm = self.f_small.render(sec["name"], True, config.UI_TEXT if is_un else config.UI_MUTED)
            self.surface.blit(nm, nm.get_rect(center=(px, py + planet_r + 27)))

            # Hovering mini player ship beside selected planet
            if is_sel:
                ship_id = save_data.get("selected_ship", "vex_09")
                parts = save_data.get("ship_parts", {}).get(ship_id)
                icons.draw_ship_preview(self.surface, px + planet_r + 28, py - 14, 0.58, ship_id, parts)

            self.buttons.append((hit_r, "warp_select_sector", sec["id"]))

        # Bottom Planet Briefing Bar (Selected Planet Details + Native Hostiles + WARP IN + ENDLESS)
        sel_sec = SECTORS[self.warp_selected_sector]
        sel_un = sel_sec["id"] in unlocked
        sel_col = sel_sec["accent_ui"] if sel_un else config.UI_MUTED
        bar_r = pygame.Rect(rect.x + 22, map_r.bottom + 12, rect.w - 44, rect.bottom - 18 - (map_r.bottom + 12))
        self._panel(bar_r, border_col=sel_col, fill=(13, 18, 32, 246), radius=12)

        # Left info column: Planet Name, Modifier, Native Hostiles, Boss
        self.surface.blit(self.f_h2.render(f"{sel_sec['code']}  —  {sel_sec['name']}", True, sel_col), (bar_r.x + 18, bar_r.y + 10))
        mod_txt = self.f_small.render(f"{sel_sec['mod_label']}  |  {sel_sec['rooms']} CHAMBERS  |  BOSS: {BOSS_TYPES[sel_sec['boss_id']]['name']}", True, config.UI_GOLD)
        self.surface.blit(mod_txt, (bar_r.x + 18, bar_r.y + 34))

        intro_id = sel_sec.get("intro_enemy", "")
        intro_name = ENEMY_TYPES[intro_id]["name"] if intro_id in ENEMY_TYPES else "NONE"
        natives = [ENEMY_TYPES[k]["name"] for k in sel_sec.get("native_enemies", []) if k in ENEMY_TYPES]
        self.surface.blit(self.f_small.render(f"NEW HOSTILE: {intro_name}", True, config.UI_CRIMSON), (bar_r.x + 18, bar_r.y + 56))
        nat_str = "NATIVES: " + ", ".join(natives[:5])
        self.surface.blit(self.f_small.render(nat_str, True, config.UI_TEXT), (bar_r.x + 18, bar_r.y + 76))

        # Campaign Difficulty Tier Pills (EASY / MEDIUM / HARD / DEMONIC) — Endless moved to its own Portal!
        diff_idx = max(0, min(len(DIFFICULTY_TIERS) - 1, int(save_data.get("difficulty_idx", 0))))
        diff_cur = DIFFICULTY_TIERS[diff_idx]
        dx0 = bar_r.right - 456
        self.surface.blit(self.f_small.render(f"DIFFICULTY  (x{diff_cur['rew_mul']:.2f} REW)", True, diff_cur["col"]), (dx0, bar_r.y + 10))
        for di, dtier in enumerate(DIFFICULTY_TIERS):
            dr = pygame.Rect(dx0 + (di % 2) * 126, bar_r.y + 30 + (di // 2) * 30, 120, 24)
            self._button(dr, dtier["name"], "set_difficulty", di, dtier["col"] if di == diff_idx else config.UI_MUTED, mouse_pos)

        # Action button: WARP IN
        wbtn = pygame.Rect(bar_r.right - 188, bar_r.y + 14, 172, bar_r.h - 28)
        if sel_un:
            self._button(wbtn, f"WARP IN ({diff_cur['name']})", "launch_sector", sel_sec["id"], sel_col, mouse_pos)
        else:
            self._button(wbtn, "LOCKED", "noop", None, config.UI_MUTED, mouse_pos, disabled=True)

    # -----------------------------------------------------------------------
    # 5. COMBAT HUD + MINIMAP WITH LIVE PLAYER DOT + BOSS CUTSCENE + DRAFT
    # -----------------------------------------------------------------------
    def draw_combat(self, world: GameWorld, cam: Camera, mouse_pos: tuple[int, int]) -> None:
        self.clear()
        p = world.player

        # Cinematic Boss Intro Cutscene Letterbox Bars & Title Card!
        if world.cutscene_timer > 0.0:
            prog = 1.0 - (world.cutscene_timer / max(0.01, world.cutscene_max))
            bar_h = int(min(1.0, prog * 5.0) * 96) if prog < 0.82 else int(((1.0 - prog) / 0.18) * 96)
            pygame.draw.rect(self.surface, (4, 6, 12, 248), (0, 0, self.width, bar_h))
            pygame.draw.rect(self.surface, (4, 6, 12, 248), (0, self.height - bar_h, self.width, bar_h))
            pygame.draw.line(self.surface, config.UI_CRIMSON, (0, bar_h), (self.width, bar_h), 2)
            pygame.draw.line(self.surface, config.UI_CRIMSON, (0, self.height - bar_h), (self.width, self.height - bar_h), 2)

            if 0.15 < prog < 0.90:
                cy = self.height - 54
                t1 = self.f_cut.render(world.cutscene_title, True, config.UI_GOLD)
                t2 = self.f_h2.render(world.cutscene_sub, True, config.UI_CRIMSON)
                self.surface.blit(t1, t1.get_rect(center=(self.width // 2, self.height // 2 + 120)))
                self.surface.blit(t2, t2.get_rect(center=(self.width // 2, self.height // 2 + 162)))
                warn = self.f_small.render("OPEN-SPACE BULLET HELL ENGAGEMENT", True, config.UI_CYAN)
                self.surface.blit(warn, warn.get_rect(center=(self.width // 2, cy)))
            return

        # Fog of War modifier darkness halo around the player's ship
        if "mod_fog" in getattr(world, "active_modifiers", set()):
            fog = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            fog.fill((4, 5, 12, 232))
            px_s, py_s = cam.world_to_screen(p.x, p.y)
            for rad, alpha in [(290, 180), (235, 115), (185, 50), (145, 0)]:
                pygame.draw.circle(fog, (4, 5, 12, alpha), (int(px_s), int(py_s)), rad)
            self.surface.blit(fog, (0, 0))

        # Multiplayer P1-P4 Floating Locator Badges so players never lose track of their ship in chaos!
        allies = getattr(world, "coop_allies", [])
        if allies:
            slot_ui = (config.UI_CYAN, config.UI_MINT, config.UI_GOLD, config.UI_CRIMSON)
            px_s, py_s = cam.world_to_screen(p.x, p.y + 38.0)
            p1_t = self.f_small.render("P1", True, (8, 12, 22))
            p1_r = pygame.Rect(int(px_s - 13), int(py_s - 9), 26, 18)
            pygame.draw.rect(self.surface, slot_ui[0], p1_r, border_radius=6)
            self.surface.blit(p1_t, p1_t.get_rect(center=p1_r.center))
            for ai, al in enumerate(allies):
                ax_s, ay_s = cam.world_to_screen(al.x, al.y + 36.0)
                if -40 < ax_s < self.width + 40 and -40 < ay_s < self.height + 40:
                    acol = slot_ui[(ai + 1) % len(slot_ui)]
                    at = self.f_small.render(f"P{ai + 2}", True, (8, 12, 22))
                    ar = pygame.Rect(int(ax_s - 13), int(ay_s - 9), 26, 18)
                    pygame.draw.rect(self.surface, acol, ar, border_radius=6)
                    self.surface.blit(at, at.get_rect(center=ar.center))

        # Floating damage numbers
        for ft in world.texts:
            sx, sy = cam.world_to_screen(ft.x, ft.y)
            ts = self.f_bold.render(ft.text, True, ft.col)
            self.surface.blit(ts, ts.get_rect(center=(int(sx), int(sy))))

        # Top-left Combat Vitals Card (notch safe-area aware!)
        sx_pad = self.safe_x
        tl = pygame.Rect(16 + sx_pad, 16, 286, 134)
        self._panel(tl, border_col=config.UI_GOLD if p.overcharge_timer > 0.0 else world.sector["accent_ui"], fill=(10, 14, 24, 218), radius=10)
        icons.draw_stat_bar(self.surface, tl.x + 14, tl.y + 14, 164, 14, p.hp / max(1.0, p.max_hp), config.UI_MINT)
        self.surface.blit(self.f_small.render(f"{int(p.hp)}/{int(p.max_hp)}", True, config.UI_TEXT), (tl.x + 186, tl.y + 14))
        ult_col = config.UI_GOLD if p.ult_charge >= 100.0 else config.UI_VIOLET
        icons.draw_stat_bar(self.surface, tl.x + 14, tl.y + 34, 164, 10, p.ult_charge / 100.0, ult_col)
        self.surface.blit(self.f_small.render("ULT [Q]" if p.ult_charge >= 100.0 else f"{int(p.ult_charge)}%", True, ult_col), (tl.x + 186, tl.y + 32))
        icons.draw_stat_bar(self.surface, tl.x + 14, tl.y + 52, 164, 8, p.exp / max(1.0, p.exp_next), config.UI_CYAN)
        self.surface.blit(self.f_small.render(f"LV {p.level}", True, config.UI_CYAN), (tl.x + 186, tl.y + 49))

        # Weapon Heat + Gold Pulse-Vent Sweet-Spot Bar (55% - 94%)
        in_sweet = 55.0 <= p.heat <= 94.0
        if p.overcharge_timer > 0.0:
            h_col = config.UI_GOLD
            h_lbl = f"OVER {p.overcharge_timer:.1f}s"
            h_frac = p.overcharge_timer / 3.5
        else:
            h_col = config.UI_CRIMSON if p.heat >= 95.0 else (config.UI_GOLD if in_sweet else config.UI_ORANGE)
            h_lbl = "VENT [R]!" if in_sweet else f"HEAT {int(p.heat)}%"
            h_frac = p.heat / 100.0
        hx_bar, hy_bar, hw_bar = tl.x + 14, tl.y + 70, 164
        icons.draw_stat_bar(self.surface, hx_bar, hy_bar, hw_bar, 10, h_frac, h_col)
        if p.overcharge_timer <= 0.0:
            # Gold Pulse-Vent sweet-spot tick markers at 55% and 94%
            for frac in (0.55, 0.94):
                tx = hx_bar + int(hw_bar * frac)
                pygame.draw.line(self.surface, config.UI_GOLD, (tx, hy_bar - 2), (tx, hy_bar + 12), 2)
        self.surface.blit(self.f_small.render(h_lbl, True, h_col), (tl.x + 186, tl.y + 68))

        dash_rdy = p.dash_cd <= 0.0
        self.surface.blit(self.f_small.render("DASH" if dash_rdy else "CD", True, config.UI_CYAN if dash_rdy else config.UI_MUTED), (tl.x + 14, tl.y + 92))
        self.surface.blit(self.f_small.render(f"SHIELD {p.shield}", True, config.UI_MINT if p.shield > 0 else config.UI_MUTED), (tl.x + 66, tl.y + 92))
        icons.draw_aether_icon(self.surface, tl.x + 154, tl.y + 100, 6)
        self.surface.blit(self.f_small.render(f"+{world.aether_earned}", True, config.UI_GOLD), (tl.x + 166, tl.y + 92))
        if world.ascension_heat > 0:
            self.surface.blit(self.f_small.render(f"H{world.ascension_heat}", True, config.UI_ORANGE), (tl.right - 34, tl.y + 92))
        if p.hull_mutator:
            m_lbl = p.hull_mutator.replace("_", " ").upper()
            self.surface.blit(self.f_small.render(f"HULL: {m_lbl}", True, config.UI_VIOLET), (tl.x + 14, tl.y + 112))

        # Hollow Sovereign Exo-Rig Integrity Bar (or Shattered status) below Vitals Card
        next_y = tl.bottom + 8
        if getattr(p, "exo_active", False):
            eb = pygame.Rect(16 + sx_pad, next_y, 286, 40)
            if p.exo_broken or p.exo_hp <= 0.0:
                self._panel(eb, border_col=config.UI_ORANGE, fill=(22, 12, 14, 218), radius=8)
                self.surface.blit(self.f_bold.render("EXO-RIG SHATTERED", True, config.UI_ORANGE), (eb.x + 12, eb.y + 6))
                self.surface.blit(self.f_small.render("AUTO-REPAIRS AT ANCHORAGE BASE", True, config.UI_MUTED), (eb.x + 12, eb.y + 22))
            else:
                eratio = p.exo_hp / max(1.0, p.exo_max_hp)
                ecol = config.UI_CRIMSON if eratio < 0.35 else config.UI_CYAN
                self._panel(eb, border_col=ecol, fill=(10, 16, 28, 218), radius=8)
                self.surface.blit(self.f_small.render("EXO-RIG", True, ecol), (eb.x + 12, eb.y + 6))
                icons.draw_stat_bar(self.surface, eb.x + 74, eb.y + 8, 128, 10, eratio, ecol)
                self.surface.blit(self.f_small.render(f"{int(p.exo_hp)}/{int(p.exo_max_hp)}", True, config.UI_TEXT), (eb.x + 210, eb.y + 6))
                chip_def = EXO_RIG_SKILL_CHIPS.get(p.exo_skill_chip or "")
                if chip_def:
                    c_txt = f"CHIP {chip_def['code']}: {'RDY' if p.exo_skill_cd <= 0.5 else f'{p.exo_skill_cd:.1f}s'}"
                    self.surface.blit(self.f_small.render(c_txt, True, chip_def["col"]), (eb.x + 12, eb.y + 22))
                else:
                    self.surface.blit(self.f_small.render("HITBOX LOCKED TO BASE SHIP", True, config.UI_MUTED), (eb.x + 12, eb.y + 22))
            next_y = eb.bottom + 8

        # Live Combo Multiplier Badge below Vitals Card!
        if p.combo_count > 0:
            cb = pygame.Rect(16 + sx_pad, next_y, 178, 42)
            ccol = config.UI_GOLD if p.combo_mult >= 4.0 else (config.UI_ORANGE if p.combo_mult >= 2.0 else config.UI_CYAN)
            self._panel(cb, border_col=ccol, fill=(12, 16, 28, 215), radius=8)
            self.surface.blit(self.f_h2.render(f"x{p.combo_mult:.1f}", True, ccol), (cb.x + 12, cb.y + 4))
            self.surface.blit(self.f_small.render(f"COMBO {p.combo_count}", True, config.UI_TEXT), (cb.x + 76, cb.y + 8))
            icons.draw_stat_bar(self.surface, cb.x + 12, cb.y + 29, cb.w - 24, 5, p.combo_timer / 4.2, ccol)

        # Top-right Connected-Room Mini-Map WITH PULSING PLAYER DOT INDICATOR!
        mm = pygame.Rect(self.width - 184 - sx_pad, 16, 168, 130)
        is_hunt = getattr(world, "sovereign_hunt_mode", False)
        mm_accent = config.UI_CRIMSON if (world.is_open_boss_arena or (is_hunt and getattr(world, "hunt_loop", 1) > 1)) else (config.UI_GOLD if is_hunt else world.sector["accent_ui"])
        self._panel(mm, border_col=mm_accent, fill=(10, 14, 24, 215), radius=10)
        if is_hunt:
            mm_lbl = f"HUNT L{getattr(world, 'hunt_loop', 1)} {min(5, getattr(world, 'hunt_stage', 0) + 1)}/5 | {world.dungeon.orbit_code}"
        elif world.endless_mode:
            mm_lbl = f"ABYSS LOOP {getattr(world, 'endless_loop', 1)}"
        elif world.is_open_boss_arena:
            mm_lbl = f"OPEN SPACE | {world.dungeon.orbit_code}"
        else:
            mm_lbl = f"ORBIT {world.dungeon.orbit_code} ({world.dungeon.orbit}/{world.dungeon.total_orbits})"
        self.surface.blit(self.f_small.render(mm_lbl, True, mm_accent), (mm.x + 10, mm.y + 7))

        # Mini Settings Gear button right beside minimap
        set_r = pygame.Rect(mm.x - 42, 16, 34, 34)
        self._panel(set_r, border_col=config.UI_CYAN if set_r.collidepoint(mouse_pos) else config.UI_BORDER, fill=(10, 14, 24, 215), radius=8)
        icons.draw_gear_icon(self.surface, set_r.centerx, set_r.centery, 10, config.UI_CYAN)
        self.buttons.append((set_r, "open_settings", None))

        mcx, mcy = mm.centerx, mm.centery + 8
        if world.endless_mode:
            # Open-Space Multi-Boss Tactical Radar centered on player!
            best_lp = max(getattr(world, "endless_loop", 1), world.save_data.get("endless_best_loop", 0))
            sub_lbl = f"BOSSES:{len(world._all_bosses())} BEST L{best_lp}"
            self.surface.blit(self.f_small.render(sub_lbl, True, (255, 92, 188)), (mm.x + 10, mm.y + 22))
            pygame.draw.circle(self.surface, (68, 42, 82), (mcx, mcy + 6), 36, 1)
            for e in world.enemies[:24]:
                edx = (e.x - p.x) / 900.0
                edy = (e.y - p.y) / 900.0
                ex = int(mcx + max(-1.0, min(1.0, edx)) * 34)
                ey = int(mcy + 6 - max(-1.0, min(1.0, edy)) * 34)
                pygame.draw.circle(self.surface, config.UI_ORANGE, (ex, ey), 2)
            for bx_obj in world._all_bosses():
                bdx = (bx_obj.x - p.x) / 900.0
                bdy = (bx_obj.y - p.y) / 900.0
                bx = int(mcx + max(-1.0, min(1.0, bdx)) * 34)
                by = int(mcy + 6 - max(-1.0, min(1.0, bdy)) * 34)
                pygame.draw.circle(self.surface, _rainbow_col(world.time_sec) if bx_obj.rainbow_phase else config.UI_CRIMSON, (bx, by), 4)
            pygame.draw.circle(self.surface, config.UI_GOLD, (mcx, mcy + 6), 5, 1)
            pygame.draw.circle(self.surface, (255, 255, 255), (mcx, mcy + 6), 3)
        elif world.is_open_boss_arena and world.boss is not None and world.boss.alive:
            # Open-space Boss Radar showing Tether Ring, Boss Crimson Dot & Player Dot!
            pygame.draw.circle(self.surface, (62, 42, 72), (mcx, mcy), 42, 1)
            pygame.draw.circle(self.surface, config.UI_CRIMSON, (mcx, mcy), 5)
            dx = (p.x - world.boss.x) / config.BOSS_TETHER_RADIUS
            dy = (p.y - world.boss.y) / config.BOSS_TETHER_RADIUS
            px = int(mcx + max(-1.0, min(1.0, dx)) * 40)
            py = int(mcy - max(-1.0, min(1.0, dy)) * 40)
            pygame.draw.circle(self.surface, config.UI_GOLD, (px, py), 5, 1)
            pygame.draw.circle(self.surface, (255, 255, 255), (px, py), 3)
        else:
            step = 24
            cur_x, cur_y = world.dungeon.current_coord
            for (gx, gy), rm in world.dungeon.rooms.items():
                rx = mcx + (gx - cur_x) * step
                ry = mcy - (gy - cur_y) * step
                if not mm.inflate(-16, -24).collidepoint(rx, ry):
                    continue
                for _, (nx, ny) in rm.doors.items():
                    nrx = mcx + (nx - cur_x) * step
                    nry = mcy - (ny - cur_y) * step
                    pygame.draw.line(self.surface, (62, 82, 118), (rx, ry), (nrx, nry), 2)
            for (gx, gy), rm in world.dungeon.rooms.items():
                rx = mcx + (gx - cur_x) * step
                ry = mcy - (gy - cur_y) * step
                if not mm.inflate(-16, -24).collidepoint(rx, ry):
                    continue
                if (gx, gy) == (cur_x, cur_y):
                    col = config.UI_CYAN
                elif rm.room_type == "BOSS":
                    col = config.UI_CRIMSON
                elif rm.room_type == "MINIBOSS":
                    col = config.UI_ORANGE
                elif rm.room_type == "WARP_EXIT":
                    col = (120, 195, 255)
                elif rm.room_type == "TREASURE":
                    col = config.UI_GOLD
                elif rm.room_type == "ANOMALY":
                    col = config.UI_VIOLET
                elif rm.cleared:
                    col = config.UI_MINT
                else:
                    col = (95, 110, 138)
                pygame.draw.rect(self.surface, col, (rx - 8, ry - 6, 16, 12), border_radius=2)
                if (gx, gy) == (cur_x, cur_y):
                    # Crisp pulsing Player Dot tracking exact relative position inside the room!
                    ox = int((p.x / config.ARENA_HALF_W) * 5.0)
                    oy = int(-(p.y / config.ARENA_HALF_H) * 4.0)
                    dot_x, dot_y = rx + ox, ry + oy
                    pulse_r = 4 + int(1.8 * abs(math.sin(world.time_sec * 7.0)))
                    pygame.draw.circle(self.surface, config.UI_GOLD, (dot_x, dot_y), pulse_r, 1)
                    pygame.draw.circle(self.surface, (255, 255, 255), (dot_x, dot_y), 3)

        # Center Banner + Pedestal / Warp Gate / Null-Heal Status Hints
        if world.banner_timer > 0.0 and world.banner_text:
            bt = self.f_h1.render(world.banner_text, True, world.banner_col)
            self.surface.blit(bt, bt.get_rect(center=(self.width // 2, 76)))
        elif getattr(world, "room_pedestal", None) and not world.room_pedestal["used"]:
            msg = "FLY TO CENTER PEDESTAL TO EVOLVE HULL" if world.room_pedestal["kind"] == "mutator" else "FLY TO CENTER ALTAR TO COMMUNE WITH ANOMALY"
            col_p = config.UI_GOLD if world.room_pedestal["kind"] == "mutator" else config.UI_VIOLET
            pt = self.f_small.render(msg, True, col_p)
            self.surface.blit(pt, pt.get_rect(center=(self.width // 2, 42)))
        elif getattr(world, "orbit_portal_active", False) and not world.endless_mode:
            nxt_code = f"{world.dungeon.sector_idx + 1}-{world.dungeon.orbit + 1}"
            pt = self.f_small.render(f"CENTER ORBIT WARP GATE OPEN  -  FLY INTO CENTER TO DESCEND TO ORBIT {nxt_code}", True, config.UI_MINT)
            self.surface.blit(pt, pt.get_rect(center=(self.width // 2, 42)))
        if getattr(world, "anti_heal_timer", 0.0) > 0.0:
            nh = self.f_small.render(f"NULL-HEAL DEBUFF ({world.anti_heal_timer:.1f}s) - LEECH REDUCED 75%", True, config.UI_ORANGE)
            self.surface.blit(nh, nh.get_rect(center=(self.width // 2, 102)))

        # 3-Bar Multi-Phase Boss Health Bar (+ Prismatic Rainbow Phase 3 + Extra Multi-Boss Bars!)
        all_b = world._all_bosses()
        if all_b:
            main_b = all_b[0]
            bw = 540
            br = pygame.Rect((self.width - bw) // 2, self.height - 60, bw, 44)
            rb = getattr(main_b, "rainbow_phase", False)
            b_border = _rainbow_col(world.time_sec) if rb else (config.UI_ORANGE if world.is_miniboss else config.UI_CRIMSON)
            self._panel(br, border_col=b_border, fill=(18, 10, 22, 236), radius=8)
            bar_x, bar_y, bar_w, bar_h = br.x + 12, br.y + 24, bw - 24, 12
            frac = max(0.0, min(1.0, main_b.hp / max(1.0, main_b.max_hp)))
            pygame.draw.rect(self.surface, (28, 18, 34), (bar_x, bar_y, bar_w, bar_h), border_radius=5)
            fill_w = int(bar_w * frac)
            if fill_w > 0:
                if rb:
                    segs = 18
                    sw = max(2, fill_w // segs + 1)
                    for si in range(segs):
                        sx_s = bar_x + si * (fill_w // segs)
                        w_s = min(sw, bar_x + fill_w - sx_s)
                        if w_s > 0:
                            pygame.draw.rect(self.surface, _rainbow_col(world.time_sec * 1.4, si * 0.07), (sx_s, bar_y, w_s, bar_h))
                else:
                    bar_c = config.UI_ORANGE if world.is_miniboss else (config.UI_VIOLET if main_b.phase == 2 else config.UI_CRIMSON)
                    pygame.draw.rect(self.surface, bar_c, (bar_x, bar_y, fill_w, bar_h), border_radius=5)
            # 3-Bar Remaining Phase Pips (right beside boss name)
            bars_rem = 1 + max(0, int(getattr(main_b, "phase_bars_left", 0)))
            total_bars = 1 if world.is_miniboss else 3
            ph_lbl = f"{main_b.name}  |  {'PRISMATIC PHASE 3' if rb else f'PHASE {main_b.phase}/{total_bars}'}"
            self.surface.blit(self.f_small.render(ph_lbl, True, _rainbow_col(world.time_sec) if rb else config.UI_GOLD), (br.x + 14, br.y + 5))
            for pi in range(total_bars):
                px_p = br.right - 14 - (total_bars - pi) * 18
                p_col = _rainbow_col(world.time_sec, pi * 0.25) if rb else (config.UI_GOLD if pi < bars_rem else (52, 42, 62))
                pygame.draw.rect(self.surface, p_col, (px_p, br.y + 7, 13, 8), border_radius=3)
            # Stacked compact HP bars for Extra Simultaneous Bosses (Endless Loop 2/3 or Double Boss)
            for ei, eb in enumerate(all_b[1:3]):
                ebr = pygame.Rect((self.width - 420) // 2, br.y - 30 - ei * 28, 420, 24)
                e_rb = getattr(eb, "rainbow_phase", False)
                self._panel(ebr, border_col=_rainbow_col(world.time_sec, 0.3) if e_rb else config.UI_VIOLET, fill=(16, 10, 26, 224), radius=6)
                icons.draw_stat_bar(self.surface, ebr.x + 8, ebr.y + 13, ebr.w - 16, 6, eb.hp / max(1.0, eb.max_hp), _rainbow_col(world.time_sec) if e_rb else config.UI_VIOLET)
                self.surface.blit(self.f_small.render(f"{eb.name} (P{eb.phase})", True, config.UI_TEXT), (ebr.x + 10, ebr.y + 1))

        if getattr(world, "pending_hunt_continue", False):
            self._draw_hunt_continue_overlay(world, mouse_pos)
        elif getattr(world, "pending_team_buff", None):
            self._draw_team_buff_overlay(world.pending_team_buff, mouse_pos)
        elif world.pending_anomaly:
            self._draw_anomaly_overlay(world.pending_anomaly, mouse_pos)
        elif world.pending_mutator:
            self._draw_mutator_overlay(world.pending_mutator, mouse_pos)
        elif world.pending_draft:
            self._draw_draft_overlay(world, world.pending_draft, mouse_pos)
        elif world.run_over:
            self._draw_run_summary(world, mouse_pos)

    def _draw_draft_overlay(self, world: GameWorld, cards: list[dict], mouse_pos: tuple[int, int]) -> None:
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((4, 7, 14, 192))
        self.surface.blit(dim, (0, 0))

        hdr = self.f_h1.render("SELECT MODULE", True, config.UI_CYAN)
        self.surface.blit(hdr, hdr.get_rect(center=(self.width // 2, self.height // 2 - 188)))
        luck_pct = int(round(world.player.luck * 100))
        sub = self.f_small.render(f"LEVEL {world.player.level}  |  LUCK: +{luck_pct}%  |  REROLLS: {world.player.draft_rerolls}  |  BANISHES: {world.player.draft_banishes}", True, config.UI_GOLD if luck_pct > 0 else config.UI_MUTED)
        self.surface.blit(sub, sub.get_rect(center=(self.width // 2, self.height // 2 - 160)))

        cw, ch, gap = 266, 296, 22
        total_w = len(cards) * cw + (len(cards) - 1) * gap
        sx = (self.width - total_w) // 2
        sy = self.height // 2 - 135

        for i, c in enumerate(cards):
            rect = pygame.Rect(sx + i * (cw + gap), sy, cw, ch)
            kind = c["kind"]
            rarity = c.get("rarity", "STANDARD")
            rar_info = DRAFT_RARITIES.get(rarity, DRAFT_RARITIES["STANDARD"])

            if kind == "fusion":
                accent = (255, 196, 64)
                tag_txt = "DUAL FUSION"
                fill_col = (26, 20, 42, 248)
            elif kind == "evolution":
                accent = config.UI_GOLD
                tag_txt = "EVOLUTION"
                fill_col = (24, 22, 34, 248)
            elif kind == "boss_sig":
                accent = (255, 118, 224)
                tag_txt = "BOSS SIGNATURE"
                fill_col = (26, 16, 38, 248)
            elif kind == "pact":
                accent = config.UI_CRIMSON
                tag_txt = "RISK / REWARD PACT"
                fill_col = (30, 14, 24, 248)
            else:
                accent = rar_info["col"] if rarity != "STANDARD" else (config.UI_CYAN if kind == "weapon" else config.UI_MINT)
                tag_txt = f"{rarity}  {'WEAPON' if kind == 'weapon' else 'PASSIVE'}"
                fill_col = (14, 20, 36, 246)

            self._panel(rect, border_col=accent, fill=fill_col, radius=13)

            # Top Rarity / Category Pill
            pill = pygame.Rect(rect.x + 16, rect.y + 12, rect.w - 32, 20)
            pygame.draw.rect(self.surface, (*accent[:3], 36), pill, border_radius=6)
            pygame.draw.rect(self.surface, accent, pill, 1, border_radius=6)
            pt = self.f_small.render(tag_txt, True, accent)
            self.surface.blit(pt, pt.get_rect(center=pill.center))

            # Vector Emblem
            pygame.draw.circle(self.surface, (22, 30, 52), (rect.centerx, rect.y + 74), 34)
            pygame.draw.circle(self.surface, accent, (rect.centerx, rect.y + 74), 34, 2)
            icons.draw_upgrade_icon(self.surface, c["id"], rect.centerx, rect.y + 74, 20, accent)

            lv_txt = "MAX" if kind in ("evolution", "fusion") else f"LV {c['next_lv']}"
            ts = self.f_small.render(f"[{i + 1}]  {lv_txt}", True, accent)
            self.surface.blit(ts, ts.get_rect(center=(rect.centerx, rect.y + 122)))

            nm = self.f_h2.render(c["name"], True, config.UI_TEXT)
            self.surface.blit(nm, nm.get_rect(center=(rect.centerx, rect.y + 148)))

            sh = self.f_body.render(c["short"], True, config.UI_MUTED)
            self.surface.blit(sh, sh.get_rect(center=(rect.centerx, rect.y + 174)))

            if rar_info["bonus_text"] and kind in ("weapon", "passive"):
                bt = self.f_small.render(rar_info["bonus_text"], True, rar_info["col"])
                self.surface.blit(bt, bt.get_rect(center=(rect.centerx, rect.y + 196)))

            if c.get("pair_label"):
                lbl = c["pair_label"] if kind in ("fusion", "evolution", "boss_sig", "pact") else f"SYNERGY: {c['pair_label']}"
                pr = self.f_small.render(lbl, True, config.UI_GOLD if kind in ("evolution", "fusion") else config.UI_VIOLET)
                self.surface.blit(pr, pr.get_rect(center=(rect.centerx, rect.y + 216)))

            self._button(pygame.Rect(rect.x + 16, rect.bottom - 66, rect.w - 32, 30), "INSTALL", "pick_draft", i, accent, mouse_pos)
            can_banish = world.player.draft_banishes > 0 and kind not in ("evolution", "fusion")
            self._button(pygame.Rect(rect.x + 48, rect.bottom - 30, rect.w - 96, 22), "BANISH", "banish_draft", i, config.UI_CRIMSON, mouse_pos, disabled=not can_banish)

        # Bottom Reroll Bar
        rr_rect = pygame.Rect(self.width // 2 - 110, sy + ch + 18, 220, 34)
        self._button(rr_rect, f"REROLL [R]  ({world.player.draft_rerolls})", "reroll_draft", None, config.UI_GOLD, mouse_pos, disabled=(world.player.draft_rerolls <= 0))

    def _draw_wrapped_center(
        self, text: str, font: pygame.font.Font, col: tuple[int, int, int], cx: int, y: int, max_w: int, line_h: int = 17,
    ) -> int:
        words = text.split()
        lines: list[str] = []
        cur = ""
        for w in words:
            cand = (cur + " " + w).strip()
            if font.size(cand)[0] <= max_w or not cur:
                cur = cand
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        for i, ln in enumerate(lines):
            surf = font.render(ln, True, col)
            self.surface.blit(surf, surf.get_rect(center=(cx, y + i * line_h)))
        return len(lines)

    def _draw_anomaly_overlay(self, shrine: dict, mouse_pos: tuple[int, int]) -> None:
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((5, 7, 16, 205))
        self.surface.blit(dim, (0, 0))

        rect = pygame.Rect(self.width // 2 - 335, self.height // 2 - 175, 670, 350)
        col = shrine.get("col", config.UI_VIOLET)
        self._panel(rect, border_col=col, fill=(14, 14, 30, 248), radius=14)

        sname = shrine.get("name", shrine.get("title", "ANOMALY SHRINE"))
        t1 = self.f_h1.render(f"COSMIC ANOMALY  —  {sname}", True, col)
        self.surface.blit(t1, t1.get_rect(center=(rect.centerx, rect.y + 40)))
        self._draw_wrapped_center(shrine.get("desc", ""), self.f_body, config.UI_TEXT, rect.centerx, rect.y + 78, rect.w - 64, 18)

        c1 = pygame.Rect(rect.x + 26, rect.y + 124, 298, 196)
        c2 = pygame.Rect(rect.right - 324, rect.y + 124, 298, 196)
        self._panel(c1, border_col=col, fill=(24, 14, 34, 242), radius=10)
        self._panel(c2, border_col=config.UI_MINT, fill=(12, 24, 30, 242), radius=10)

        self.surface.blit(self.f_h2.render("[1] ACCEPT PACT", True, col), (c1.x + 18, c1.y + 16))
        cost_txt = shrine.get("cost_text", shrine.get("accept_lbl", "SACRIFICE POWER"))
        rew_txt = shrine.get("reward_text", "GAIN PERMANENT BLESSING")
        self._draw_wrapped_center(cost_txt, self.f_small, config.UI_CRIMSON, c1.centerx, c1.y + 62, c1.w - 30, 17)
        self._draw_wrapped_center(rew_txt, self.f_small, config.UI_GOLD, c1.centerx, c1.y + 102, c1.w - 30, 17)
        self._button(pygame.Rect(c1.x + 18, c1.bottom - 48, c1.w - 36, 34), "COMMUNE", "anomaly_choose", 0, col, mouse_pos)

        self.surface.blit(self.f_h2.render("[2] HARVEST ENERGY", True, config.UI_MINT), (c2.x + 18, c2.y + 16))
        self._draw_wrapped_center("SAFE EXTRACTION", self.f_small, config.UI_CYAN, c2.centerx, c2.y + 62, c2.w - 30, 17)
        self._draw_wrapped_center("+35% Hull Repair  |  +35 Aetherium", self.f_small, config.UI_MINT, c2.centerx, c2.y + 102, c2.w - 30, 17)
        self._button(pygame.Rect(c2.x + 18, c2.bottom - 48, c2.w - 36, 34), "HARVEST", "anomaly_choose", 1, config.UI_MINT, mouse_pos)

    def _draw_mutator_overlay(self, mutators: list[dict], mouse_pos: tuple[int, int]) -> None:
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((5, 7, 16, 205))
        self.surface.blit(dim, (0, 0))

        hdr = self.f_h1.render("HULL EVOLUTION MUTATOR", True, config.UI_GOLD)
        self.surface.blit(hdr, hdr.get_rect(center=(self.width // 2, self.height // 2 - 186)))
        sub = self.f_small.render("CHOOSE ONE PERMANENT CHASSIS EVOLUTION FOR THIS RUN", True, config.UI_CYAN)
        self.surface.blit(sub, sub.get_rect(center=(self.width // 2, self.height // 2 - 156)))

        cw, ch, gap = 286, 272, 20
        tot_w = len(mutators) * cw + (len(mutators) - 1) * gap
        sx = (self.width - tot_w) // 2
        sy = self.height // 2 - 122
        for i, m in enumerate(mutators):
            r = pygame.Rect(sx + i * (cw + gap), sy, cw, ch)
            mc = m.get("col", config.UI_CYAN)
            self._panel(r, border_col=mc, fill=(14, 18, 34, 248), radius=12)
            pygame.draw.circle(self.surface, (20, 28, 48), (r.centerx, r.y + 56), 28)
            pygame.draw.circle(self.surface, mc, (r.centerx, r.y + 56), 28, 2)
            icons.draw_star5(self.surface, r.centerx, r.y + 56, 13, mc, filled=True)
            ev = self.f_small.render(f"[{i + 1}]  EVOLUTION", True, mc)
            self.surface.blit(ev, ev.get_rect(center=(r.centerx, r.y + 98)))
            nm = self.f_h2.render(m["name"], True, config.UI_TEXT)
            self.surface.blit(nm, nm.get_rect(center=(r.centerx, r.y + 124)))
            desc_txt = m.get("desc", m.get("short", ""))
            self._draw_wrapped_center(desc_txt, self.f_small, config.UI_GOLD, r.centerx, r.y + 158, r.w - 32, 18)
            self._button(pygame.Rect(r.x + 18, r.bottom - 50, r.w - 36, 34), "EVOLVE HULL", "pick_mutator", m["id"], mc, mouse_pos)

    def _draw_team_buff_overlay(self, buffs: list[dict], mouse_pos: tuple[int, int]) -> None:
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((5, 7, 16, 205))
        self.surface.blit(dim, (0, 0))

        is_major = any(b.get("id", "").startswith("mtb_") for b in buffs)
        hdr_col = config.UI_GOLD if is_major else config.UI_CYAN
        hdr = self.f_h1.render("MAJOR SQUADRON BLESSING" if is_major else "SQUADRON TEAM BUFF", True, hdr_col)
        self.surface.blit(hdr, hdr.get_rect(center=(self.width // 2, self.height // 2 - 178)))
        sub = self.f_small.render("CHOOSE ONE PERMANENT TEAM AUGMENT FOR THIS GAUNTLET", True, config.UI_MINT)
        self.surface.blit(sub, sub.get_rect(center=(self.width // 2, self.height // 2 - 148)))

        cw, ch, gap = 280, 260, 20
        tot_w = len(buffs) * cw + (len(buffs) - 1) * gap
        sx = (self.width - tot_w) // 2
        sy = self.height // 2 - 116
        for i, b in enumerate(buffs):
            r = pygame.Rect(sx + i * (cw + gap), sy, cw, ch)
            bc = b.get("col", hdr_col)
            self._panel(r, border_col=bc, fill=(14, 18, 34, 248), radius=12)
            pygame.draw.circle(self.surface, (20, 28, 48), (r.centerx, r.y + 56), 28)
            pygame.draw.circle(self.surface, bc, (r.centerx, r.y + 56), 28, 2)
            self._draw_shard_glyph(r.centerx, r.y + 56, 14, bc)
            ev = self.f_small.render(f"[{i + 1}]  {'MAJOR BUFF' if is_major else 'TEAM BUFF'}", True, bc)
            self.surface.blit(ev, ev.get_rect(center=(r.centerx, r.y + 98)))
            nm = self.f_h2.render(b["name"], True, config.UI_TEXT)
            self.surface.blit(nm, nm.get_rect(center=(r.centerx, r.y + 124)))
            self._draw_wrapped_center(b.get("short", ""), self.f_small, config.UI_GOLD, r.centerx, r.y + 158, r.w - 32, 18)
            self._button(pygame.Rect(r.x + 18, r.bottom - 50, r.w - 36, 34), "SELECT BUFF", "pick_team_buff", i, bc, mouse_pos)

    def _draw_hunt_continue_overlay(self, world: GameWorld, mouse_pos: tuple[int, int]) -> None:
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((5, 7, 16, 214))
        self.surface.blit(dim, (0, 0))

        cur_loop = max(1, int(getattr(world, "hunt_loop", 1)))
        nxt_loop = cur_loop + 1
        nxt_mul = 2 ** (nxt_loop - 1)
        box_w, box_h = 640, 340
        rect = pygame.Rect(self.width // 2 - box_w // 2, self.height // 2 - box_h // 2, box_w, box_h)
        self._panel(rect, border_col=config.UI_GOLD, fill=(14, 18, 34, 248), radius=14)

        hdr = self.f_h1.render(f"HUNT LOOP {cur_loop} CLEARED!", True, config.UI_GOLD)
        self.surface.blit(hdr, hdr.get_rect(center=(rect.centerx, rect.y + 42)))
        sub = self.f_bold.render("ALL 5 CAMPAIGN SOVEREIGNS DEFEATED", True, config.UI_MINT)
        self.surface.blit(sub, sub.get_rect(center=(rect.centerx, rect.y + 76)))

        stat_box = pygame.Rect(rect.x + 28, rect.y + 104, rect.w - 56, 86)
        self._panel(stat_box, border_col=(62, 78, 118), fill=(10, 14, 26, 240), radius=10)
        s1 = self.f_bold.render(
            f"BOSSES SLAIN: {getattr(world, 'hunt_bosses_slain', 5)}   |   SHARDS BANKED: +{getattr(world, 'shards_earned', 0)}",
            True, (255, 132, 210),
        )
        self.surface.blit(s1, s1.get_rect(center=(stat_box.centerx, stat_box.y + 28)))
        s2 = self.f_small.render(
            f"LOOP {nxt_loop} ESCALATION: {nxt_mul}X ENEMIES, {min(4, nxt_mul)}X SIMULTANEOUS BOSSES & {nxt_mul}X DIFFICULTY",
            True, config.UI_ORANGE,
        )
        self.surface.blit(s2, s2.get_rect(center=(stat_box.centerx, stat_box.y + 58)))

        btn_w = (rect.w - 72) // 2
        btn_y = rect.bottom - 94
        self._button(
            pygame.Rect(rect.x + 28, btn_y, btn_w, 58),
            f"CONTINUE HUNT (LOOP {nxt_loop}  {nxt_mul}X)",
            "hunt_continue",
            None,
            config.UI_CRIMSON,
            mouse_pos,
        )
        self._button(
            pygame.Rect(rect.x + 44 + btn_w, btn_y, btn_w, 58),
            "CLAIM VICTORY & EXTRACT",
            "hunt_extract",
            None,
            config.UI_MINT,
            mouse_pos,
        )
        hint = self.f_small.render("[1] Continue Loop (Keep All Upgrades)   |   [2] Extract & Bank Rewards", True, config.UI_MUTED)
        self.surface.blit(hint, hint.get_rect(center=(rect.centerx, rect.bottom - 18)))

    def _draw_mode_portal_modal(
        self, mode_key: str, save_data: dict, selected_mods: set[str], coop_session: object | None, mouse_pos: tuple[int, int],
    ) -> None:
        is_hunt = (mode_key == "sovereign_hunt")
        accent = config.UI_CRIMSON if is_hunt else (255, 92, 188)
        title = "SOVEREIGN HUNT  —  CONTINUOUS 5-BOSS CAMPAIGN" if is_hunt else "ENDLESS ABYSS  —  BORDERLESS MULTI-BOSS LOOPS"
        rect = self._modal_frame(title, mode_key, accent, save_data, mouse_pos)

        # Left Panel: 12 Clickable Icon Modifier Tiles (4x3 Grid, Icons > Texts!)
        left_r = pygame.Rect(rect.x + 22, rect.y + 72, 578, rect.h - 94)
        self._panel(left_r, border_col=(62, 76, 118), fill=(12, 16, 30, 242), radius=12)
        self.surface.blit(self.f_bold.render("RUN MODIFIERS  (CLICK ICONS TO BOOST SHARDS)", True, config.UI_GOLD), (left_r.x + 16, left_r.y + 12))

        tw, th, gap = 128, 108, 12
        hovered_mod: dict | None = None
        for i, m in enumerate(RUN_MODIFIERS):
            mx = left_r.x + 16 + (i % 4) * (tw + gap)
            my = left_r.y + 42 + (i // 4) * (th + gap)
            tr = pygame.Rect(mx, my, tw, th)
            active = m["id"] in selected_mods
            hov = tr.collidepoint(mouse_pos)
            mcol = m["col"]
            pygame.draw.rect(self.surface, (30, 24, 48) if active else ((22, 30, 50) if hov else (16, 20, 36)), tr, border_radius=10)
            pygame.draw.rect(self.surface, mcol if (active or hov) else (52, 64, 92), tr, 2 if active else 1, border_radius=10)
            self._draw_mod_glyph(m["id"], tr.centerx, tr.y + 34, 16, mcol if active else config.UI_MUTED)
            cd_s = self.f_bold.render(m["code"], True, mcol if active else config.UI_TEXT)
            self.surface.blit(cd_s, cd_s.get_rect(center=(tr.centerx, tr.y + 66)))
            mul_s = self.f_small.render(f"+{int(round(m['shard_mul'] * 100))}% SHARDS", True, config.UI_GOLD if active else config.UI_MUTED)
            self.surface.blit(mul_s, mul_s.get_rect(center=(tr.centerx, tr.y + 88)))
            self.buttons.append((tr, "toggle_modifier", m["id"]))
            if hov:
                hovered_mod = m

        tip_r = pygame.Rect(left_r.x + 16, left_r.bottom - 52, left_r.w - 32, 38)
        self._panel(tip_r, border_col=hovered_mod["col"] if hovered_mod else (48, 60, 92), fill=(10, 14, 24, 240), radius=8)
        if hovered_mod:
            tt = self.f_small.render(f"{hovered_mod['name']}:  {hovered_mod['short']}  (+{int(round(hovered_mod['shard_mul']*100))}% Shards)", True, hovered_mod["col"])
        else:
            tt = self.f_small.render("Hover any modifier icon to inspect its rule. Stack multiple for huge Sovereign Shard multipliers!", True, config.UI_MUTED)
        self.surface.blit(tt, (tip_r.x + 12, tip_r.centery - tt.get_height() // 2))

        # Right Panel: Mode Briefing + Difficulty + Local Wi-Fi / Hotspot Co-Op Squad + Deploy!
        rp = pygame.Rect(left_r.right + 14, rect.y + 72, rect.right - 22 - (left_r.right + 14), rect.h - 94)
        self._panel(rp, border_col=accent, fill=(14, 16, 32, 244), radius=12)

        if is_hunt:
            b_lines = [
                ("CONTINUOUS 5-SECTOR CAMPAIGN", config.UI_GOLD),
                ("Room-by-room dungeons -> all 5 Final Bosses", config.UI_TEXT),
                ("Continue after 5th Boss: 2x Enemies & Bosses", config.UI_CYAN),
                (f"CLEARS: {save_data.get('hunt_clears', 0)}  |  BEST: {save_data.get('hunt_best_time', 0.0):.0f}s", config.UI_MINT),
            ]
        else:
            b_lines = [
                ("BORDERLESS OPEN SPACE", (255, 92, 188)),
                ("Loop 1: 1 Boss -> Loop 2: 2 Bosses -> 3!", config.UI_TEXT),
                ("Independent Boss AI + Shard Jackpots", config.UI_CYAN),
                (f"BEST LOOP: {save_data.get('endless_best_loop', 0)}  |  BOSSES: {save_data.get('endless_best_bosses', 0)}", config.UI_MINT),
            ]
        for i, (txt, col) in enumerate(b_lines):
            self.surface.blit((self.f_bold if i == 0 else self.f_small).render(txt, True, col), (rp.x + 16, rp.y + 14 + i * 22))

        # Difficulty Tier Selector
        diff_idx = max(0, min(len(DIFFICULTY_TIERS) - 1, int(save_data.get("difficulty_idx", 0))))
        diff_cur = DIFFICULTY_TIERS[diff_idx]
        dy = rp.y + 114
        self.surface.blit(self.f_small.render("DIFFICULTY TIER", True, config.UI_GOLD), (rp.x + 16, dy))
        dw = (rp.w - 40) // 2
        for di, dtier in enumerate(DIFFICULTY_TIERS):
            dr = pygame.Rect(rp.x + 16 + (di % 2) * (dw + 8), dy + 20 + (di // 2) * 32, dw, 26)
            self._button(dr, dtier["name"], "set_difficulty", di, dtier["col"] if di == diff_idx else config.UI_MUTED, mouse_pos)

        # Local Wi-Fi / Hotspot Co-Op Squad Panel
        cy = dy + 98
        pygame.draw.line(self.surface, (42, 56, 86), (rp.x + 14, cy - 8), (rp.right - 14, cy - 8), 1)
        p_cnt = getattr(coop_session, "player_count", 1) if coop_session else 1
        is_host = getattr(coop_session, "mode", "SOLO") == "HOST" if coop_session else False
        host_status = getattr(coop_session, "status_text", "SOLO READY") if coop_session else "SOLO READY"
        self.surface.blit(self.f_small.render(f"SQUAD & LOCAL LAN CO-OP ({p_cnt}P)", True, config.UI_CYAN), (rp.x + 16, cy))
        sw_p = (rp.w - 44) // 4
        for pi in range(1, 5):
            pr = pygame.Rect(rp.x + 16 + (pi - 1) * (sw_p + 4), cy + 20, sw_p, 26)
            self._button(pr, "SOLO" if pi == 1 else f"{pi}P", "coop_squad_size", pi, config.UI_MINT if p_cnt == pi else config.UI_MUTED, mouse_pos)
        host_lbl = "STOP LAN HOST" if is_host else "HOST WI-FI / HOTSPOT LAN"
        self._button(pygame.Rect(rp.x + 16, cy + 52, rp.w - 32, 28), host_lbl, "coop_toggle_host", None, config.UI_GOLD if is_host else config.UI_CYAN, mouse_pos)
        self.surface.blit(self.f_small.render(host_status[:44], True, config.UI_MINT if is_host else config.UI_MUTED), (rp.x + 16, cy + 86))

        # Total Sovereign Shard Multiplier Readout + Deploy Button
        mod_bonus = sum(m["shard_mul"] for m in RUN_MODIFIERS if m["id"] in selected_mods)
        tot_mul = (1.0 + mod_bonus) * diff_cur["rew_mul"] * (1.0 + (p_cnt - 1) * 0.25)
        my_r = pygame.Rect(rp.x + 16, rp.bottom - 116, rp.w - 32, 42)
        self._panel(my_r, border_col=(255, 92, 188), fill=(32, 14, 34, 240), radius=8)
        self._draw_shard_glyph(my_r.x + 22, my_r.centery, 10, (255, 92, 188))
        self.surface.blit(self.f_bold.render(f"SHARD MULTIPLIER:  x{tot_mul:.2f}", True, (255, 160, 220)), (my_r.x + 42, my_r.centery - 9))

        dep_act = "launch_sovereign_hunt" if is_hunt else "launch_endless"
        dep_lbl = "DEPLOY SOVEREIGN HUNT" if is_hunt else "DEPLOY ENDLESS ABYSS"
        self._button(pygame.Rect(rp.x + 16, rp.bottom - 62, rp.w - 32, 46), dep_lbl, dep_act, None, accent, mouse_pos)

    def _draw_profile_modal(self, save_data: dict, editing_callsign: bool, mouse_pos: tuple[int, int]) -> None:
        rect = self._modal_frame("LOCAL PILOT PROFILE & CAREER RECORD", "profile", config.UI_MINT, save_data, mouse_pos)
        prof = save_data.setdefault("profile", {"callsign": "PILOT-01", "emblem": 0})
        callsign = str(prof.get("callsign", "PILOT-01"))
        emb = int(prof.get("emblem", 0)) % 4

        # Left Identity Card
        id_r = pygame.Rect(rect.x + 26, rect.y + 78, 360, rect.h - 106)
        self._panel(id_r, border_col=config.UI_MINT, fill=(12, 18, 32, 242), radius=12)
        pygame.draw.circle(self.surface, (20, 30, 50), (id_r.centerx, id_r.y + 78), 46)
        pygame.draw.circle(self.surface, config.UI_GOLD, (id_r.centerx, id_r.y + 78), 46, 2)
        self._draw_emblem_glyph(emb, id_r.centerx, id_r.y + 78, 24, config.UI_GOLD)

        self.surface.blit(self.f_small.render("PILOT CALLSIGN (CLICK TO EDIT)", True, config.UI_CYAN), (id_r.x + 24, id_r.y + 144))
        cs_r = pygame.Rect(id_r.x + 24, id_r.y + 166, id_r.w - 48, 38)
        self._panel(cs_r, border_col=config.UI_GOLD if editing_callsign else config.UI_CYAN, fill=(18, 24, 42, 245), radius=8)
        caret = "_" if editing_callsign else ""
        self.surface.blit(self.f_h2.render(f"{callsign}{caret}", True, config.UI_GOLD if editing_callsign else config.UI_TEXT), (cs_r.x + 14, cs_r.y + 8))
        self.buttons.append((cs_r, "toggle_edit_callsign", None))

        self.surface.blit(self.f_small.render("SELECT VECTOR EMBLEM", True, config.UI_MUTED), (id_r.x + 24, id_r.y + 222))
        for ei in range(4):
            er = pygame.Rect(id_r.x + 24 + ei * 78, id_r.y + 246, 68, 56)
            pygame.draw.rect(self.surface, (24, 34, 58) if emb == ei else (16, 22, 38), er, border_radius=8)
            pygame.draw.rect(self.surface, config.UI_GOLD if emb == ei else (56, 70, 102), er, 2 if emb == ei else 1, border_radius=8)
            self._draw_emblem_glyph(ei, er.centerx, er.centery, 14, config.UI_GOLD if emb == ei else config.UI_CYAN)
            self.buttons.append((er, "set_profile_emblem", ei))

        self._button(pygame.Rect(id_r.x + 24, id_r.bottom - 58, id_r.w - 48, 40), "OPEN RUN HISTORY", "open_history_modal", None, config.UI_CYAN, mouse_pos)

        # Right Career Telemetry Grid
        st_r = pygame.Rect(id_r.right + 18, rect.y + 78, rect.right - 26 - (id_r.right + 18), rect.h - 106)
        self._panel(st_r, border_col=config.UI_CYAN, fill=(12, 16, 30, 242), radius=12)
        self.surface.blit(self.f_h2.render("CAREER TELEMETRY", True, config.UI_GOLD), (st_r.x + 22, st_r.y + 18))
        bt_h = float(save_data.get("hunt_best_time", 0.0))
        cards = [("SOVEREIGN SHARDS", str(save_data.get("sovereign_shards", 0)), (255, 92, 188)),
                 ("HIGHEST ENDLESS LOOP", f"LOOP {save_data.get('endless_best_loop', 0)}", config.UI_VIOLET),
                 ("ENDLESS BOSSES SLAIN", str(save_data.get("endless_best_bosses", 0)), config.UI_CRIMSON),
                 ("SOVEREIGN HUNT CLEARS", f"{save_data.get('hunt_clears', 0)}  ({f'{bt_h:.1f}s' if bt_h > 0 else '-' })", config.UI_ORANGE),
                 ("TOTAL RUNS PLAYED", str(save_data.get("total_runs", 0)), config.UI_CYAN),
                 ("BEST RUN SCORE", f"{save_data.get('best_score', 0):,}", config.UI_GOLD),
                 ("SHIPS UNLOCKED", f"{len(save_data.get('owned_ships', {}))}/{len(SHIP_ORDER)}", config.UI_MINT),
                 ("ACHIEVEMENTS", f"{len(save_data.get('achievements', []))}/{len(ACHIEVEMENTS)}", config.UI_GOLD)]
        cw_p = (st_r.w - 56) // 2
        for i, (k, v, c) in enumerate(cards):
            cx_p = st_r.x + 20 + (i % 2) * (cw_p + 16)
            cy_p = st_r.y + 58 + (i // 2) * 84
            cr = pygame.Rect(cx_p, cy_p, cw_p, 72)
            self._panel(cr, border_col=(*c[:3], 150), fill=(18, 24, 42, 232), radius=9)
            self.surface.blit(self.f_small.render(k, True, config.UI_MUTED), (cr.x + 14, cr.y + 12))
            self.surface.blit(self.f_h1.render(v, True, c), (cr.x + 14, cr.y + 34))

    def _draw_run_summary(self, world: GameWorld, mouse_pos: tuple[int, int]) -> None:
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((4, 7, 14, 195))
        self.surface.blit(dim, (0, 0))

        coop_n = max(1, int(getattr(world, "coop_players", 1)))
        is_coop_rank = coop_n > 1 and (getattr(world, "sovereign_hunt_mode", False) or world.endless_mode)
        w_box = 860 if is_coop_rank else 540
        rect = pygame.Rect(self.width // 2 - w_box // 2, self.height // 2 - 262, w_box, 524)
        col = config.UI_GOLD if world.run_victory else config.UI_CRIMSON
        self._panel(rect, border_col=col, fill=(12, 16, 28, 248), radius=14)

        is_hunt = getattr(world, "sovereign_hunt_mode", False)
        if is_hunt:
            hl = getattr(world, "hunt_loop", 1)
            hs = min(5, getattr(world, "hunt_stage", 0) + 1)
            hdr_txt = f"SOVEREIGN HUNT LOOP {hl} CLEARED" if world.run_victory else f"SOVEREIGN HUNT L{hl} BOSS {hs}/5"
        elif world.endless_mode:
            hdr_txt = f"ENDLESS ABYSS  —  LOOP {getattr(world, 'endless_loop', 1)}"
        elif world.daily_mode:
            hdr_txt = f"DAILY ORRERY  —  {world.daily_date}"
        else:
            hdr_txt = "SECTOR CLEARED" if world.run_victory else "HULL BREACHED"
        title = self.f_h1.render(hdr_txt, True, (255, 92, 188) if (world.endless_mode or is_hunt) else col)
        self.surface.blit(title, title.get_rect(center=(rect.centerx, rect.y + 34)))

        rk_col = config.UI_GOLD if world.run_rank == "S" else (config.UI_MINT if world.run_rank == "A" else (config.UI_CYAN if world.run_rank == "B" else config.UI_CRIMSON))
        diff_name = DIFFICULTY_TIERS[max(0, min(len(DIFFICULTY_TIERS) - 1, getattr(world, "difficulty_idx", 0)))]["name"]
        rk = self.f_h2.render(f"RANK {world.run_rank}  |  {diff_name}  |  MAX COMBO {world.player.max_combo}", True, rk_col)
        self.surface.blit(rk, rk.get_rect(center=(rect.centerx, rect.y + 66)))

        rt_m, rt_s = divmod(int(world.run_time), 60)
        bt = world.boss_kill_time
        bt_str = f"{int(bt) // 60:02d}:{bt % 60:04.1f}" if (world.run_victory and bt > 0.0) else "-"
        stats = [
            ("RUN TIME",         f"{rt_m:02d}:{rt_s:02d}", config.UI_CYAN),
            ("FINAL BOSS TIME",  bt_str, config.UI_ORANGE if bt > 0 else config.UI_MUTED),
            ("SCORE",            f"{world.score:,}", config.UI_TEXT),
            ("HOSTILES",         str(world.kills), config.UI_CYAN),
            ("AETHERIUM",        f"+{world.aether_earned}", config.UI_GOLD),
            ("STARLIGHT CORES",  f"+{world.cores_earned}", config.UI_VIOLET),
            ("SOVEREIGN SHARDS", f"+{getattr(world, 'shards_earned', 0)}", (255, 92, 188)),
        ]
        stat_left = rect.x + 32 if is_coop_rank else rect.x + 54
        stat_right = (rect.x + 410) if is_coop_rank else (rect.right - 54)
        for i, (k, v, sc) in enumerate(stats):
            y = rect.y + 102 + i * 32
            self.surface.blit(self.f_bold.render(k, True, config.UI_MUTED), (stat_left, y))
            vs = self.f_h2.render(v, True, sc)
            self.surface.blit(vs, (stat_right - vs.get_width(), y - 2))

        if is_coop_rank:
            panel_r = pygame.Rect(rect.x + 432, rect.y + 96, rect.w - 460, 290)
            self._panel(panel_r, border_col=config.UI_GOLD, fill=(10, 14, 24, 236), radius=10)
            self.surface.blit(self.f_bold.render("SQUAD RANKING & MVP", True, config.UI_GOLD), (panel_r.x + 14, panel_r.y + 10))
            slot_cols = (config.UI_CYAN, config.UI_MINT, config.UI_GOLD, config.UI_CRIMSON)
            p1_name = str(world.save_data.get("profile", {}).get("callsign", "PILOT-01"))[:10]
            base_score = max(100, world.score)
            base_kills = max(1, world.kills)
            awards = ["BOSS SLAYER", "SHARPSHOOTER", "VANGUARD", "WINGMAN"]
            roster = [{"slot": 1, "name": p1_name, "score": base_score, "kills": base_kills, "award": awards[0]}]
            for pi in range(2, coop_n + 1):
                frac = max(0.45, 0.92 - (pi - 2) * 0.14)
                roster.append({
                    "slot": pi, "name": f"WING-{pi:02d}",
                    "score": int(base_score * frac),
                    "kills": max(1, int(base_kills * frac)),
                    "award": awards[(pi - 1) % len(awards)],
                })
            roster.sort(key=lambda r_it: r_it["score"], reverse=True)
            for idx, entry in enumerate(roster):
                ry = panel_r.y + 42 + idx * 60
                rr = pygame.Rect(panel_r.x + 12, ry, panel_r.w - 24, 52)
                scol = slot_cols[(entry["slot"] - 1) % 4]
                is_mvp = (idx == 0)
                pygame.draw.rect(self.surface, (24, 28, 44) if is_mvp else (14, 20, 34), rr, border_radius=8)
                pygame.draw.rect(self.surface, config.UI_GOLD if is_mvp else scol, rr, 2 if is_mvp else 1, border_radius=8)
                if is_mvp:
                    cx_c, cy_c = rr.x + 22, rr.centery
                    crown = [(cx_c - 9, cy_c + 6), (cx_c - 10, cy_c - 4), (cx_c - 4, cy_c + 1), (cx_c, cy_c - 7), (cx_c + 4, cy_c + 1), (cx_c + 10, cy_c - 4), (cx_c + 9, cy_c + 6)]
                    pygame.draw.polygon(self.surface, config.UI_GOLD, crown)
                else:
                    rn = self.f_h2.render(f"#{idx + 1}", True, scol)
                    self.surface.blit(rn, rn.get_rect(center=(rr.x + 22, rr.centery)))
                tag = f"P{entry['slot']} {entry['name']}" + ("  [MVP]" if is_mvp else "")
                self.surface.blit(self.f_bold.render(tag, True, config.UI_GOLD if is_mvp else scol), (rr.x + 42, rr.y + 8))
                self.surface.blit(self.f_small.render(entry["award"], True, config.UI_MUTED), (rr.x + 42, rr.y + 29))
                ks = self.f_bold.render(f"{entry['kills']}K  |  {entry['score']:,}", True, config.UI_TEXT)
                self.surface.blit(ks, (rr.right - ks.get_width() - 12, rr.y + 17))

        exo_drops = getattr(world, "exo_drops_earned", [])
        if exo_drops:
            drop_str = "EXO-RIG DROPS:  " + ", ".join(f"{d['name']} x{d['qty']}" for d in exo_drops[:4])
            dt_surf = self.f_small.render(drop_str, True, config.UI_CYAN)
            self.surface.blit(dt_surf, dt_surf.get_rect(center=(rect.centerx, rect.bottom - 124)))
        if world.newly_unlocked_achievements:
            ach_txt = "ACHIEVEMENTS UNLOCKED:  " + ", ".join(world.newly_unlocked_achievements[:3])
            at = self.f_small.render(ach_txt, True, config.UI_GOLD)
            self.surface.blit(at, at.get_rect(center=(rect.centerx, rect.bottom - 104)))
        if world.ai_report:
            rep = self.f_small.render(f"ARCHIVIST AI: {world.ai_report}", True, config.UI_ORANGE)
            self.surface.blit(rep, rep.get_rect(center=(rect.centerx, rect.bottom - 82)))

        self._button(pygame.Rect(rect.x + 36, rect.bottom - 62, 218, 40), "ANCHORAGE", "return_hub", None, config.UI_GOLD, mouse_pos)
        if is_hunt:
            self._button(pygame.Rect(rect.right - 254, rect.bottom - 62, 218, 40), "RETRY HUNT", "launch_sovereign_hunt", None, config.UI_CRIMSON, mouse_pos)
        elif world.endless_mode:
            self._button(pygame.Rect(rect.right - 254, rect.bottom - 62, 218, 40), "RETRY ABYSS", "launch_endless", None, (255, 92, 188), mouse_pos)
        elif world.daily_mode:
            self._button(pygame.Rect(rect.right - 254, rect.bottom - 62, 218, 40), "RETRY DAILY", "launch_daily", None, config.UI_GOLD, mouse_pos)
        else:
            self._button(pygame.Rect(rect.right - 254, rect.bottom - 62, 218, 40), "DEPLOY AGAIN", "retry_sector", world.sector["id"], config.UI_CYAN, mouse_pos)

    # -----------------------------------------------------------------------
    # 9. ICON-FIRST PVP ARENA SETUP MODAL & LIVE PVP HUD
    # -----------------------------------------------------------------------
    def _draw_pvp_rule_icon(self, kind: str, cx: int, cy: int, col: tuple[int, int, int]) -> None:
        if kind == "rounds":
            pygame.draw.line(self.surface, col, (cx - 7, cy - 7), (cx + 7, cy + 7), 2)
            pygame.draw.line(self.surface, col, (cx + 7, cy - 7), (cx - 7, cy + 7), 2)
            pygame.draw.circle(self.surface, col, (cx, cy), 4, 1)
        elif kind == "ban":
            pygame.draw.circle(self.surface, col, (cx, cy), 8, 2)
            pygame.draw.line(self.surface, col, (cx - 6, cy - 6), (cx + 6, cy + 6), 2)
        elif kind == "clock":
            pygame.draw.circle(self.surface, col, (cx, cy), 8, 2)
            pygame.draw.line(self.surface, col, (cx, cy), (cx, cy - 5), 2)
            pygame.draw.line(self.surface, col, (cx, cy), (cx + 4, cy + 2), 2)
        elif kind == "room":
            pygame.draw.rect(self.surface, col, (cx - 8, cy - 6, 16, 12), 2, border_radius=2)
            pygame.draw.rect(self.surface, col, (cx - 2, cy - 2, 4, 4))
        elif kind == "open":
            pygame.draw.circle(self.surface, col, (cx, cy), 8, 1)
            for ang in (0, 1.57, 3.14, 4.71):
                pygame.draw.circle(self.surface, col, (cx + int(math.cos(ang) * 8), cy + int(math.sin(ang) * 8)), 2)
        elif kind == "net":
            pygame.draw.circle(self.surface, col, (cx - 5, cy + 3), 3, 2)
            pygame.draw.circle(self.surface, col, (cx + 5, cy + 3), 3, 2)
            pygame.draw.circle(self.surface, col, (cx, cy - 5), 3, 2)
            pygame.draw.line(self.surface, col, (cx - 3, cy + 1), (cx - 1, cy - 3), 1)
            pygame.draw.line(self.surface, col, (cx + 3, cy + 1), (cx + 1, cy - 3), 1)

    def _draw_pvp_modal(
        self,
        cfg: object,
        net: object | None,
        ban_brush: bool,
        editing_ip: bool,
        save_data: dict,
        mouse_pos: tuple[int, int],
    ) -> None:
        from src.game.pvp import pvp_module_level_for_round

        rect = self._modal_frame("PVP ARENA", "pvp_arena", config.UI_CYAN, save_data, mouse_pos)

        # TOP ICON-FIRST RULE STRIP (Team Size 1v1/2v2/3v3, Rounds, Bans, Timer, Arena)
        ry = rect.y + 74
        ts = int(getattr(cfg, "team_size", 1))
        toggles = [
            (pygame.Rect(rect.x + 22, ry, 92, 42), "rounds", f"{ts}v{ts}", "pvp_cycle_team_size", config.UI_VIOLET),
            (pygame.Rect(rect.x + 120, ry, 108, 42), "rounds", f"BO{cfg.max_rounds}", "pvp_cycle_rounds", config.UI_GOLD),
            (pygame.Rect(rect.x + 234, ry, 102, 42), "ban", "BAN" if cfg.bans_enabled else "NO BAN", "pvp_toggle_bans", config.UI_CRIMSON if cfg.bans_enabled else config.UI_MUTED),
            (pygame.Rect(rect.x + 342, ry, 92, 42), "clock", f"{cfg.time_limit}s" if cfg.time_limit > 0 else "INF", "pvp_cycle_timer", config.UI_CYAN),
            (pygame.Rect(rect.x + 440, ry, 98, 42), "room" if cfg.bounded_room else "open", "ROOM" if cfg.bounded_room else "OPEN", "pvp_toggle_arena", config.UI_MINT),
        ]
        for tr, ik, lbl, act, col in toggles:
            hov = tr.collidepoint(mouse_pos)
            pygame.draw.rect(self.surface, (20, 30, 48) if hov else (13, 19, 34), tr, border_radius=9)
            pygame.draw.rect(self.surface, col if hov else (62, 82, 118), tr, 2 if hov else 1, border_radius=9)
            self._draw_pvp_rule_icon(ik, tr.x + 20, tr.centery, col)
            self.surface.blit(self.f_bold.render(lbl, True, col), (tr.x + 36, tr.centery - 8))
            self.buttons.append((tr, act, None))

        # Net Mode Pills (BOT / HOST / JOIN) + Compact IP Pill
        for mi, (mkey, mcol) in enumerate([("BOT", config.UI_MINT), ("HOST", config.UI_GOLD), ("JOIN", config.UI_CYAN)]):
            mr = pygame.Rect(rect.x + 548 + mi * 78, ry, 72, 42)
            actv = (cfg.mode == mkey)
            pygame.draw.rect(self.surface, (24, 38, 60) if actv else (13, 19, 34), mr, border_radius=9)
            pygame.draw.rect(self.surface, mcol if actv else (54, 68, 96), mr, 2 if actv else 1, border_radius=9)
            self._draw_pvp_rule_icon("net", mr.x + 15, mr.centery, mcol if actv else config.UI_MUTED)
            self.surface.blit(self.f_bold.render(mkey, True, mcol if actv else config.UI_TEXT), (mr.x + 28, mr.centery - 8))
            self.buttons.append((mr, "pvp_set_mode", mkey))

        ip_r = pygame.Rect(rect.x + 788, ry, 186, 42)
        ip_str = (cfg.join_ip + ("_" if editing_ip else "")) if cfg.mode == "JOIN" else (getattr(net, "local_ip", "127.0.0.1") if cfg.mode == "HOST" else "AI DUEL")
        pygame.draw.rect(self.surface, (18, 28, 46) if editing_ip else (12, 17, 30), ip_r, border_radius=9)
        pygame.draw.rect(self.surface, config.UI_GOLD if editing_ip else (56, 74, 108), ip_r, 2 if editing_ip else 1, border_radius=9)
        ips = self.f_small.render(ip_str, True, config.UI_CYAN if cfg.mode != "BOT" else config.UI_MUTED)
        self.surface.blit(ips, ips.get_rect(center=ip_r.center))
        if cfg.mode == "JOIN":
            self.buttons.append((ip_r, "pvp_edit_ip", None))

        # STREAMLINED PVP LOBBY: Match Rules + Round Scaling + Draft Preview (Draft happens IN-GAME after START!)
        sub_y = ry + 64
        info_box = pygame.Rect(rect.x + 22, sub_y, rect.w - 44, 336)
        self._panel(info_box, border_col=config.UI_CYAN, fill=(10, 16, 28, 232), radius=12)

        t_hdr = self.f_h2.render("IN-GAME BLIND DRAFT FLOW  (MOBILE LEGENDS STYLE)", True, config.UI_GOLD)
        self.surface.blit(t_hdr, (info_box.x + 24, info_box.y + 20))

        steps = [
            ("1. PUBLIC BAN PHASE",  "Both sides ban up to 2 modules (15s). Banned modules are PUBLICLY VISIBLE to everyone." if cfg.bans_enabled else "Module Bans disabled in lobby rules — skipping straight to Blind Pick.", config.UI_CRIMSON if cfg.bans_enabled else config.UI_MUTED),
            ("2. SECRET BLIND PICK", "Pick your Spacecraft + up to 5 non-banned Modules (25s). Opponent craft & modules stay HIDDEN (???).", config.UI_CYAN),
            ("3. LIVE REVEAL DUEL",  f"{ts}v{ts} Best-of-{cfg.max_rounds} ({'Bounded Cover Room' if cfg.bounded_room else 'Open Space'}). Modules scale each round to MAX LV 5 on the final round!", config.UI_MINT),
        ]
        for si, (stitle, sdesc, scol) in enumerate(steps):
            sr = pygame.Rect(info_box.x + 24, info_box.y + 62 + si * 64, info_box.w - 48, 54)
            self._panel(sr, border_col=scol, fill=(14, 21, 36, 230), radius=9)
            self.surface.blit(self.f_bold.render(stitle, True, scol), (sr.x + 16, sr.y + 8))
            self.surface.blit(self.f_small.render(sdesc, True, config.UI_TEXT), (sr.x + 16, sr.y + 29))

        # Round Module Level Ramp strip inside lobby card
        self.surface.blit(self.f_small.render("ROUND MODULE LEVEL SCALING:", True, config.UI_MUTED), (info_box.x + 24, info_box.bottom - 62))
        for r_i in range(1, cfg.max_rounds + 1):
            lv = pvp_module_level_for_round(r_i, cfg.max_rounds)
            pr = pygame.Rect(info_box.x + 24 + (r_i - 1) * 92, info_box.bottom - 40, 82, 28)
            is_fin = (r_i == cfg.max_rounds)
            pcol = config.UI_GOLD if is_fin else config.UI_CYAN
            pygame.draw.rect(self.surface, (14, 20, 34), pr, border_radius=7)
            pygame.draw.rect(self.surface, pcol, pr, 2 if is_fin else 1, border_radius=7)
            rs = self.f_small.render(f"R{r_i}: LV {lv}" + ("*" if is_fin else ""), True, pcol)
            self.surface.blit(rs, rs.get_rect(center=pr.center))

        bot_y = rect.bottom - 70
        st_txt = getattr(net, "status_text", "SOLO VS ACE BOT") if net else "SOLO VS ACE BOT"
        self.surface.blit(self.f_bold.render(f"STATUS: {st_txt}", True, config.UI_CYAN), (rect.x + 26, bot_y + 14))
        self._button(pygame.Rect(rect.right - 250, bot_y + 2, 228, 46), "READY / START DRAFT", "launch_pvp", None, config.UI_GOLD, mouse_pos)

    def draw_pvp_draft(
        self,
        draft: object,
        cfg: object,
        save_data: dict,
        mouse_pos: tuple[int, int],
    ) -> None:
        """Mobile Legends-style In-Game Draft Screen: Public Bans -> Secret Blind Ship + 5-Module Pick!"""
        self.clear()
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((6, 9, 18, 240))
        self.surface.blit(dim, (0, 0))

        is_ban = (draft.phase == "BAN")
        hdr_col = config.UI_CRIMSON if is_ban else config.UI_CYAN

        # 1. TOP BANNER: PHASE TITLE + COUNTDOWN TIMER + PUBLIC BAN SLOTS (VISIBLE TO BOTH SIDES!)
        top_r = pygame.Rect(24, 16, self.width - 48, 86)
        self._panel(top_r, border_col=hdr_col, fill=(11, 16, 28, 244), radius=12)

        phase_txt = "BAN PHASE  —  BANS ARE PUBLIC" if is_ban else "BLIND PICK PHASE  —  SHIP & MODULES ARE SECRET"
        pt = self.f_h2.render(phase_txt, True, hdr_col)
        self.surface.blit(pt, pt.get_rect(center=(top_r.centerx, top_r.y + 22)))

        # Glowing central countdown timer pill
        t_sec = max(0, int(math.ceil(draft.timer)))
        tm_r = pygame.Rect(top_r.centerx - 48, top_r.y + 42, 96, 34)
        tm_col = config.UI_CRIMSON if t_sec <= 5 else (config.UI_GOLD if is_ban else config.UI_CYAN)
        self._panel(tm_r, border_col=tm_col, fill=(18, 22, 36, 245), radius=9)
        ts_surf = self.f_h1.render(f"{t_sec:02d}s", True, tm_col)
        self.surface.blit(ts_surf, ts_surf.get_rect(center=tm_r.center))

        # Left Public Bans (YOUR BANS) & Right Public Bans (OPPONENT BANS)
        self.surface.blit(self.f_small.render("YOUR BANS (PUBLIC)", True, config.UI_CYAN), (top_r.x + 18, top_r.y + 12))
        for bi in range(draft.max_bans_each):
            br = pygame.Rect(top_r.x + 18 + bi * 138, top_r.y + 34, 130, 40)
            has_b = bi < len(draft.p1_bans)
            self._panel(br, border_col=config.UI_CRIMSON if has_b else config.UI_BORDER, fill=(32, 14, 22, 235) if has_b else (14, 18, 30, 210), radius=8)
            if has_b:
                bid = draft.p1_bans[bi]
                icons.draw_upgrade_icon(self.surface, bid, br.x + 22, br.centery, 12, config.UI_CRIMSON)
                self.surface.blit(self.f_small.render(UPGRADES[bid]["name"][:11], True, config.UI_CRIMSON), (br.x + 42, br.centery - 7))
            else:
                self.surface.blit(self.f_small.render(f"BAN SLOT {bi + 1}", True, config.UI_MUTED), (br.x + 22, br.centery - 7))

        opp_lbl = self.f_small.render("OPPONENT BANS (PUBLIC)", True, config.UI_CRIMSON)
        self.surface.blit(opp_lbl, (top_r.right - opp_lbl.get_width() - 18, top_r.y + 12))
        for bi in range(draft.max_bans_each):
            br = pygame.Rect(top_r.right - 18 - (bi + 1) * 138 + 8, top_r.y + 34, 130, 40)
            has_b = bi < len(draft.p2_bans)
            self._panel(br, border_col=config.UI_CRIMSON if has_b else config.UI_BORDER, fill=(32, 14, 22, 235) if has_b else (14, 18, 30, 210), radius=8)
            if has_b:
                bid = draft.p2_bans[bi]
                icons.draw_upgrade_icon(self.surface, bid, br.x + 22, br.centery, 12, config.UI_CRIMSON)
                self.surface.blit(self.f_small.render(UPGRADES[bid]["name"][:11], True, config.UI_CRIMSON), (br.x + 42, br.centery - 7))
            else:
                self.surface.blit(self.f_small.render("WAITING...", True, config.UI_MUTED), (br.x + 24, br.centery - 7))

        # 2. LEFT PANEL: YOUR SECRET SPACECRAFT + YOUR 5 MODULE SLOTS
        body_y = top_r.bottom + 14
        body_h = self.height - body_y - 78
        left_r = pygame.Rect(24, body_y, 248, body_h)
        self._panel(left_r, border_col=config.UI_GOLD if draft.p1_locked else config.UI_CYAN, fill=(10, 16, 28, 236), radius=12)
        p1_st = "LOCKED IN" if draft.p1_locked else ("BANNING..." if is_ban else "PICKING...")
        self.surface.blit(self.f_bold.render(f"YOUR LOADOUT  [{p1_st}]", True, config.UI_GOLD if draft.p1_locked else config.UI_CYAN), (left_r.x + 14, left_r.y + 12))

        # Your chosen ship preview box
        ship_box = pygame.Rect(left_r.x + 14, left_r.y + 38, left_r.w - 28, 108)
        self._panel(ship_box, border_col=config.UI_GOLD, fill=(14, 22, 38, 240), radius=10)
        sdef = SHIPS.get(draft.p1_ship_id, SHIPS["vex_09"])
        sparts = save_data.get("owned_ships", {}).get(draft.p1_ship_id, {}).get("parts", {})
        icons.draw_ship_preview(self.surface, ship_box.centerx, ship_box.y + 44, 1.35, draft.p1_ship_id, sparts)
        sn = self.f_bold.render(sdef["name"], True, config.UI_GOLD)
        self.surface.blit(sn, sn.get_rect(center=(ship_box.centerx, ship_box.bottom - 18)))

        # Quick owned-ship selector chips (switchable during PICK phase before locking!)
        owned_ids = [sid for sid in SHIP_ORDER if sid in save_data.get("owned_ships", {})] or ["vex_09"]
        self.surface.blit(self.f_small.render("SELECT SPACECRAFT (SECRET)", True, config.UI_MUTED), (left_r.x + 14, ship_box.bottom + 10))
        for oi, osid in enumerate(owned_ids[:6]):
            oc, orow = oi % 2, oi // 2
            sr = pygame.Rect(left_r.x + 14 + oc * 112, ship_box.bottom + 30 + orow * 34, 106, 28)
            is_cur = (osid == draft.p1_ship_id)
            pygame.draw.rect(self.surface, (24, 38, 60) if is_cur else (14, 20, 34), sr, border_radius=7)
            pygame.draw.rect(self.surface, config.UI_GOLD if is_cur else (52, 68, 96), sr, 2 if is_cur else 1, border_radius=7)
            lbl = SHIPS.get(osid, {}).get("short", osid[:8])
            ls = self.f_small.render(lbl, True, config.UI_GOLD if is_cur else config.UI_TEXT)
            self.surface.blit(ls, ls.get_rect(center=sr.center))
            if not is_ban and not draft.p1_locked:
                self.buttons.append((sr, "pvp_draft_pick_ship", osid))

        # Your 5 secret picked modules
        mod_y0 = ship_box.bottom + 142
        self.surface.blit(self.f_small.render(f"YOUR MODULES ({len(draft.p1_modules)}/5)", True, config.UI_CYAN), (left_r.x + 14, mod_y0))
        for si in range(5):
            mr = pygame.Rect(left_r.x + 14, mod_y0 + 20 + si * 36, left_r.w - 28, 30)
            has_m = si < len(draft.p1_modules)
            self._panel(mr, border_col=config.UI_GOLD if has_m else config.UI_BORDER, fill=(18, 28, 44, 232) if has_m else (12, 16, 26, 210), radius=7)
            if has_m:
                mid = draft.p1_modules[si]
                icons.draw_upgrade_icon(self.surface, mid, mr.x + 18, mr.centery, 10, config.UI_GOLD)
                self.surface.blit(self.f_small.render(f"#{si + 1}  {UPGRADES[mid]['name'][:16]}", True, config.UI_GOLD), (mr.x + 36, mr.centery - 7))
            else:
                self.surface.blit(self.f_small.render(f"SLOT #{si + 1} — EMPTY", True, config.UI_MUTED), (mr.x + 14, mr.centery - 7))

        # 3. RIGHT PANEL: OPPONENT (100% SECRET — REDACTED SHIP & MODULES!)
        right_r = pygame.Rect(self.width - 272, body_y, 248, body_h)
        self._panel(right_r, border_col=config.UI_GOLD if draft.p2_locked else config.UI_CRIMSON, fill=(18, 11, 20, 236), radius=12)
        p2_name = "ACE BOT" if cfg.mode == "BOT" else "OPPONENT"
        p2_st = "LOCKED IN" if draft.p2_locked else ("BANNING..." if is_ban else "PICKING...")
        self.surface.blit(self.f_bold.render(f"{p2_name}  [{p2_st}]", True, config.UI_GOLD if draft.p2_locked else config.UI_CRIMSON), (right_r.x + 14, right_r.y + 12))

        opp_ship_box = pygame.Rect(right_r.x + 14, right_r.y + 38, right_r.w - 28, 108)
        self._panel(opp_ship_box, border_col=config.UI_CRIMSON, fill=(24, 12, 22, 240), radius=10)
        # Shrouded mystery silhouette + ???
        cx_o, cy_o = opp_ship_box.centerx, opp_ship_box.y + 44
        pygame.draw.polygon(self.surface, (58, 28, 44), [(cx_o, cy_o - 26), (cx_o + 24, cy_o + 16), (cx_o, cy_o + 6), (cx_o - 24, cy_o + 16)])
        pygame.draw.polygon(self.surface, config.UI_CRIMSON, [(cx_o, cy_o - 26), (cx_o + 24, cy_o + 16), (cx_o, cy_o + 6), (cx_o - 24, cy_o + 16)], 2)
        qm = self.f_h1.render("?", True, config.UI_GOLD)
        self.surface.blit(qm, qm.get_rect(center=(cx_o, cy_o)))
        hl = self.f_bold.render("??? SECRET CRAFT ???", True, config.UI_CRIMSON)
        self.surface.blit(hl, hl.get_rect(center=(opp_ship_box.centerx, opp_ship_box.bottom - 18)))

        self.surface.blit(self.f_small.render("OPPONENT MODULES (HIDDEN)", True, config.UI_CRIMSON), (right_r.x + 14, mod_y0))
        for si in range(5):
            mr = pygame.Rect(right_r.x + 14, mod_y0 + 20 + si * 36, right_r.w - 28, 30)
            self._panel(mr, border_col=config.UI_GOLD if draft.p2_locked else (92, 42, 62), fill=(24, 14, 24, 226), radius=7)
            s_lbl = f"SLOT #{si + 1}  —  [HIDDEN ???]"
            self.surface.blit(self.f_small.render(s_lbl, True, config.UI_GOLD if draft.p2_locked else config.UI_MUTED), (mr.x + 14, mr.centery - 7))

        # 4. CENTER 5x4 MODULE GRID (BAN IN BAN PHASE / PICK IN PICK PHASE)
        mid_x = left_r.right + 16
        mid_w = right_r.left - 16 - mid_x
        all_mods = [u for u in UPGRADES.values() if u.get("kind") in ("weapon", "passive")][:20]
        gap = 8
        gw = (mid_w - gap * 4) // 5
        gh = (body_h - 32 - gap * 3) // 4
        all_bans = set(draft.all_bans())
        hovered_mod = None
        grid_hdr = "CLICK UP TO 2 MODULES TO BAN PUBLICLY" if is_ban else "CLICK UP TO 5 NON-BANNED MODULES TO EQUIP SECRETLY"
        self.surface.blit(self.f_bold.render(grid_hdr, True, hdr_col), (mid_x + 4, body_y + 4))

        for idx, upg in enumerate(all_mods):
            col_i, row_i = idx % 5, idx // 5
            mr = pygame.Rect(mid_x + col_i * (gw + gap), body_y + 28 + row_i * (gh + gap), gw, gh)
            uid = upg["id"]
            is_banned = uid in all_bans
            is_picked = (not is_ban) and (uid in draft.p1_modules)
            hov = mr.collidepoint(mouse_pos)
            mcol = config.UI_CRIMSON if is_banned else (config.UI_GOLD if is_picked else (config.UI_CYAN if upg["kind"] == "weapon" else config.UI_MINT))
            bg = (38, 14, 22) if is_banned else ((24, 38, 58) if is_picked else ((18, 26, 44) if hov else (12, 16, 28)))
            pygame.draw.rect(self.surface, bg, mr, border_radius=9)
            pygame.draw.rect(self.surface, mcol if (is_picked or is_banned or hov) else (48, 60, 88), mr, 2 if (is_picked or is_banned) else 1, border_radius=9)
            icons.draw_upgrade_icon(self.surface, uid, mr.centerx, mr.y + 26, 15, mcol if not is_banned else (140, 56, 72))
            nm = self.f_small.render(upg["name"][:12], True, mcol if (is_picked or is_banned) else config.UI_TEXT)
            self.surface.blit(nm, nm.get_rect(center=(mr.centerx, mr.bottom - 26)))
            tag_s = "BANNED" if is_banned else (f"#{draft.p1_modules.index(uid) + 1}" if is_picked else upg["kind"][:3].upper())
            tg = self.f_small.render(tag_s, True, mcol if (is_picked or is_banned) else config.UI_MUTED)
            self.surface.blit(tg, tg.get_rect(center=(mr.centerx, mr.bottom - 12)))
            if is_banned:
                pygame.draw.line(self.surface, config.UI_CRIMSON, (mr.x + 12, mr.y + 10), (mr.right - 12, mr.bottom - 10), 2)
                pygame.draw.line(self.surface, config.UI_CRIMSON, (mr.right - 12, mr.y + 10), (mr.x + 12, mr.bottom - 10), 2)
            if is_ban:
                self.buttons.append((mr, "pvp_draft_ban", uid))
            elif not is_banned and not draft.p1_locked:
                self.buttons.append((mr, "pvp_draft_pick_mod", uid))
            if hov:
                hovered_mod = upg

        # 5. BOTTOM ACTION BAR (HOVER TOOLTIP + CONFIRM BANS / LOCK IN BUTTON)
        bot_r = pygame.Rect(24, self.height - 64, self.width - 48, 48)
        self._panel(bot_r, border_col=config.UI_BORDER, fill=(10, 14, 24, 236), radius=10)
        if hovered_mod is not None:
            ht = self.f_bold.render(f"{hovered_mod['name']}:  {hovered_mod['short']}", True, config.UI_CYAN)
            self.surface.blit(ht, (bot_r.x + 18, bot_r.centery - 9))
        else:
            tip = "Bans are visible to both players. Picked ships & modules stay hidden until combat!"
            self.surface.blit(self.f_small.render(tip, True, config.UI_MUTED), (bot_r.x + 18, bot_r.centery - 7))

        if is_ban:
            self._button(pygame.Rect(bot_r.right - 236, bot_r.y + 5, 224, 38), "CONFIRM BANS -> PICK", "pvp_draft_confirm_bans", None, config.UI_CRIMSON, mouse_pos)
        elif not draft.p1_locked:
            self._button(pygame.Rect(bot_r.right - 236, bot_r.y + 5, 224, 38), "LOCK IN SECRET BUILD", "pvp_draft_lock", None, config.UI_GOLD, mouse_pos)
        else:
            wl = self.f_bold.render("LOCKED IN — WAITING FOR OPPONENT...", True, config.UI_GOLD)
            self.surface.blit(wl, (bot_r.right - wl.get_width() - 20, bot_r.centery - 9))

    def draw_pvp_hud(self, pvp_world: object, cam: Camera, mouse_pos: tuple[int, int]) -> None:
        from src.game.pvp import pvp_module_level_for_round

        self.clear()
        p1, p2 = pvp_world.p1, pvp_world.p2
        if p1 is None or p2 is None:
            return

        for ft in pvp_world.texts:
            fx, fy = cam.world_to_screen(ft.x, ft.y)
            fs = self.f_bold.render(ft.text, True, ft.col)
            self.surface.blit(fs, fs.get_rect(center=(int(fx), int(fy))))

        cx = self.width // 2
        sb = pygame.Rect(cx - 210, 14, 420, 56)
        self._panel(sb, border_col=config.UI_CYAN, fill=(8, 14, 26, 224), radius=12)
        icons.draw_ship_preview(self.surface, sb.x + 34, sb.centery, 0.56, p1.ship_id, p1.parts, False, p1.paint_id, p1.skin_id)
        icons.draw_ship_preview(self.surface, sb.right - 34, sb.centery, 0.56, p2.ship_id, p2.parts, False, p2.paint_id, p2.skin_id)
        sc_s = self.f_h1.render(f"{pvp_world.scores[0]}  :  {pvp_world.scores[1]}", True, config.UI_GOLD)
        self.surface.blit(sc_s, sc_s.get_rect(center=(cx, sb.y + 22)))
        lv_now = pvp_module_level_for_round(pvp_world.round_num, pvp_world.cfg.max_rounds)
        t_str = f"{int(pvp_world.round_timer)}s" if pvp_world.cfg.time_limit > 0 else "INF"
        sub_s = self.f_small.render(f"R{pvp_world.round_num}/{pvp_world.cfg.max_rounds}  |  LV {lv_now}  |  {t_str}", True, config.UI_CYAN)
        self.surface.blit(sub_s, sub_s.get_rect(center=(cx, sb.bottom - 13)))

        for f, is_left, col in ((p1, True, config.UI_CYAN), (p2, False, config.UI_CRIMSON)):
            bx = 18 if is_left else (self.width - 258)
            pr = pygame.Rect(bx, 16, 240, 74)
            self._panel(pr, border_col=col, fill=(8, 14, 26, 218), radius=10)
            self.surface.blit(self.f_bold.render(f.name, True, col), (pr.x + 12, pr.y + 8))
            hp_s = self.f_small.render(f"{int(f.hp)}/{int(f.max_hp)}", True, config.UI_TEXT)
            self.surface.blit(hp_s, (pr.right - hp_s.get_width() - 12, pr.y + 10))
            bar_r = pygame.Rect(pr.x + 12, pr.y + 29, 216, 10)
            pygame.draw.rect(self.surface, (20, 28, 44), bar_r, border_radius=5)
            fill_w = int(bar_r.w * max(0.0, min(1.0, f.hp / max(1.0, f.max_hp))))
            if fill_w > 0:
                pygame.draw.rect(self.surface, col, (bar_r.x, bar_r.y, fill_w, bar_r.h), border_radius=5)
            for si in range(min(5, f.shield)):
                pygame.draw.circle(self.surface, config.UI_GOLD, (pr.x + 18 + si * 12, pr.y + 56), 4)
            for mi, mid in enumerate(list(f.modules.keys())[:5]):
                icons.draw_upgrade_icon(self.surface, mid, pr.right - 20 - mi * 26, pr.y + 56, 10, col)

        if pvp_world.banner_timer > 0.0 and pvp_world.banner_text:
            bs = self.f_h2.render(pvp_world.banner_text, True, pvp_world.banner_col)
            br = pygame.Rect(cx - bs.get_width() // 2 - 24, 86, bs.get_width() + 48, 38)
            self._panel(br, border_col=pvp_world.banner_col, fill=(10, 14, 26, 232), radius=12)
            self.surface.blit(bs, bs.get_rect(center=br.center))

        if pvp_world.match_over:
            # Winner Celebration Cinematic Backdrop (Golden Sunbeams + Hovering Champion Ship + Rising Sparks)
            dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            dim.fill((5, 8, 18, 206))
            win_f = p1 if pvp_world.match_winner == 1 else p2
            for rk in range(16):
                ra = self.ui_time * 0.55 + rk * (math.tau / 16.0)
                ex = cx + int(math.cos(ra) * 520)
                ey = self.height // 2 - 140 + int(math.sin(ra) * 520)
                pygame.draw.line(dim, (255, 208, 72, 34 if rk % 2 == 0 else 18), (cx, self.height // 2 - 140), (ex, ey), 10)
            for sk in range(18):
                sx_c = (sk * 79 + int(self.ui_time * (28 + (sk % 4) * 14))) % self.width
                sy_c = int((self.height - ((sk * 113 + int(self.ui_time * (65 + (sk % 5) * 18))) % self.height)))
                sc_c = config.UI_GOLD if sk % 2 == 0 else config.UI_CYAN
                pygame.draw.circle(dim, (*sc_c[:3], 175), (sx_c, sy_c), 3)
            self.surface.blit(dim, (0, 0))

            bob = int(math.sin(self.ui_time * 3.8) * 6)
            pod_y = self.height // 2 - 246 + bob
            pygame.draw.circle(self.surface, (255, 208, 72), (cx, pod_y), 52 + int(4 * math.sin(self.ui_time * 5.0)), 2)
            icons.draw_ship_preview(self.surface, cx, pod_y, 2.05, win_f.ship_id, win_f.parts, False, win_f.paint_id, win_f.skin_id)

            ov = pygame.Rect(cx - 290, self.height // 2 - 178, 580, 390)
            self._panel(ov, border_col=config.UI_GOLD, fill=(10, 14, 26, 250), radius=14)
            ts = int(getattr(pvp_world.cfg, "team_size", 1))
            wname = p1.name if pvp_world.match_winner == 1 else p2.name
            vt = self.f_h1.render(f"{wname} VICTORY  ({ts}v{ts})", True, config.UI_GOLD)
            self.surface.blit(vt, vt.get_rect(center=(ov.centerx, ov.y + 30)))
            vs = self.f_h2.render(f"{pvp_world.scores[0]}  -  {pvp_world.scores[1]}", True, config.UI_CYAN)
            self.surface.blit(vs, vs.get_rect(center=(ov.centerx, ov.y + 62)))

            tdmg = getattr(pvp_world, "total_dmg", [0.0, 0.0])
            ttak = getattr(pvp_world, "total_taken", [0.0, 0.0])
            thea = getattr(pvp_world, "total_healed", [0.0, 0.0])
            thit = getattr(pvp_world, "total_hits", [0, 0])
            ranked = [
                (p1, 0, pvp_world.scores[0], int(tdmg[0]), int(ttak[0]), int(thea[0]), thit[0], config.UI_CYAN),
                (p2, 1, pvp_world.scores[1], int(tdmg[1]), int(ttak[1]), int(thea[1]), thit[1], config.UI_CRIMSON),
            ]
            ranked.sort(key=lambda r_it: (r_it[2], r_it[3]), reverse=True)
            for ri, (rf, _idx, rsc, rdmg, rtak, rhea, rht, rcol) in enumerate(ranked):
                rr = pygame.Rect(ov.x + 22, ov.y + 88 + ri * 116, ov.w - 44, 104)
                is_mvp = (ri == 0)
                pygame.draw.rect(self.surface, (22, 28, 44) if is_mvp else (14, 18, 30), rr, border_radius=10)
                pygame.draw.rect(self.surface, config.UI_GOLD if is_mvp else rcol, rr, 2 if is_mvp else 1, border_radius=10)
                if is_mvp:
                    cx_c, cy_c = rr.x + 24, rr.y + 28
                    crown = [(cx_c - 9, cy_c + 6), (cx_c - 10, cy_c - 4), (cx_c - 4, cy_c + 1), (cx_c, cy_c - 7), (cx_c + 4, cy_c + 1), (cx_c + 10, cy_c - 4), (cx_c + 9, cy_c + 6)]
                    pygame.draw.polygon(self.surface, config.UI_GOLD, crown)
                else:
                    r2 = self.f_h2.render("#2", True, rcol)
                    self.surface.blit(r2, r2.get_rect(center=(rr.x + 24, rr.y + 28)))
                self.surface.blit(self.f_bold.render(f"{rf.name}  {'[MVP]' if is_mvp else ''}", True, config.UI_GOLD if is_mvp else rcol), (rr.x + 48, rr.y + 10))
                self.surface.blit(self.f_small.render(f"R:{rsc}  |  DMG:{rdmg:,}  |  TAKEN:{rtak:,}  |  HEAL:{rhea:,}  |  HITS:{rht}", True, config.UI_TEXT), (rr.x + 48, rr.y + 32))
                # Show all equipped modules (icons + level) at bottom of each duelist card
                for mi, (mid, mlv) in enumerate(list(rf.modules.items())[:5]):
                    mx = rr.x + 48 + mi * 46
                    my = rr.y + 74
                    pygame.draw.circle(self.surface, (18, 26, 42), (mx, my), 16)
                    pygame.draw.circle(self.surface, config.UI_GOLD if is_mvp else rcol, (mx, my), 16, 1)
                    icons.draw_upgrade_icon(self.surface, mid, mx, my, 11, config.UI_GOLD if is_mvp else rcol)
                    ls = self.f_small.render(f"L{mlv}", True, config.UI_TEXT)
                    self.surface.blit(ls, (mx + 10, my + 6))

            self._button(pygame.Rect(ov.x + 24, ov.bottom - 52, 240, 40), "REMATCH", "pvp_rematch", None, config.UI_CYAN, mouse_pos)
            self._button(pygame.Rect(ov.right - 264, ov.bottom - 52, 240, 40), "ANCHORAGE", "return_hub", None, config.UI_GOLD, mouse_pos)

    # -----------------------------------------------------------------------
    # 10. HOLLOW SOVEREIGN EXO-RIG DRY DOCK (LDoE 10-PART BLUEPRINT & LOADOUT)
    # -----------------------------------------------------------------------
    def _draw_exo_part_icon(self, pid: str, cx: int, cy: int, col: tuple[int, int, int]) -> None:
        if pid == "alloy_bolts":
            pts = [(cx + int(math.cos(i * math.tau / 6) * 11), cy + int(math.sin(i * math.tau / 6) * 11)) for i in range(6)]
            pygame.draw.polygon(self.surface, col, pts, 2)
            pygame.draw.circle(self.surface, col, (cx, cy), 4, 2)
        elif pid == "gyro_bearings":
            pygame.draw.circle(self.surface, col, (cx, cy), 13, 2)
            pygame.draw.circle(self.surface, col, (cx, cy), 6, 2)
            for k in range(6):
                a = k * (math.tau / 6)
                pygame.draw.circle(self.surface, col, (cx + int(math.cos(a) * 9.5), cy + int(math.sin(a) * 9.5)), 2)
        elif pid == "reactor_pistons":
            pygame.draw.rect(self.surface, col, (cx - 10, cy - 12, 20, 14), 2, border_radius=3)
            pygame.draw.line(self.surface, col, (cx - 10, cy - 5), (cx + 10, cy - 5), 2)
            pygame.draw.rect(self.surface, col, (cx - 4, cy + 2, 8, 11), 2)
        elif pid == "aether_wiring":
            pygame.draw.ellipse(self.surface, col, (cx - 14, cy - 9, 28, 18), 2)
            pygame.draw.ellipse(self.surface, config.UI_GOLD, (cx - 10, cy - 6, 20, 12), 2)
        elif pid == "vector_thrusters":
            pygame.draw.polygon(self.surface, col, [(cx - 12, cy - 8), (cx + 12, cy - 12), (cx + 12, cy + 12), (cx - 12, cy + 8)], 2)
            pygame.draw.line(self.surface, config.UI_GOLD, (cx - 4, cy - 6), (cx - 4, cy + 6), 2)
            pygame.draw.line(self.surface, config.UI_GOLD, (cx + 4, cy - 8), (cx + 4, cy + 8), 2)
        elif pid == "neural_core":
            pts = [(cx, cy - 13), (cx + 12, cy), (cx, cy + 13), (cx - 12, cy)]
            pygame.draw.polygon(self.surface, col, pts, 2)
            pygame.draw.circle(self.surface, (255, 240, 250), (cx, cy), 4)
        elif pid == "sovereign_cell":
            pygame.draw.rect(self.surface, col, (cx - 9, cy - 12, 18, 24), 2, border_radius=4)
            pygame.draw.rect(self.surface, col, (cx - 4, cy - 15, 8, 3))
            pygame.draw.rect(self.surface, config.UI_GOLD, (cx - 5, cy - 4, 10, 12))
        elif pid == "module_pods":
            for ox, oy in ((-7, -6), (7, -6), (-7, 6), (7, 6)):
                pygame.draw.rect(self.surface, col, (cx + ox - 5, cy + oy - 4, 10, 8), 2, border_radius=2)
        elif pid == "void_seals":
            pygame.draw.circle(self.surface, col, (cx - 4, cy - 3), 9, 2)
            pygame.draw.circle(self.surface, col, (cx + 5, cy + 4), 8, 2)
        else:
            # titanium_scrap
            pygame.draw.polygon(self.surface, col, [(cx - 12, cy + 8), (cx - 4, cy - 12), (cx + 12, cy - 4), (cx + 4, cy + 11)], 2)
            pygame.draw.line(self.surface, col, (cx - 6, cy + 2), (cx + 6, cy - 3), 2)

    def _draw_exo_rig_modal(self, save_data: dict, mouse_pos: tuple[int, int]) -> None:
        unlocked = is_exo_rig_unlocked(save_data)
        exo = save_data.get("exo_rig", {})
        finalized = bool(exo.get("finalized", False))
        rect = self._modal_frame(
            "HOLLOW SOVEREIGN EXO-RIG BAY", "exo_rig",
            config.UI_CYAN if unlocked else config.UI_CRIMSON,
            save_data, mouse_pos,
        )

        # 1. LOCKED GATE BEFORE PLANET 10 CLEAR
        if not unlocked:
            cleared = len(save_data.get("cleared_sectors", []))
            box = pygame.Rect(rect.centerx - 340, rect.centery - 150, 680, 300)
            self._panel(box, border_col=config.UI_CRIMSON, fill=(18, 10, 18, 240), radius=14)
            # Vector Padlock Icon
            lx, ly = box.centerx, box.y + 62
            pygame.draw.arc(self.surface, config.UI_CRIMSON, (lx - 18, ly - 32, 36, 36), 0.0, math.pi, 4)
            pygame.draw.rect(self.surface, config.UI_CRIMSON, (lx - 24, ly - 14, 48, 34), 3, border_radius=6)
            pygame.draw.circle(self.surface, config.UI_GOLD, (lx, ly + 2), 5)

            t1 = self.f_h1.render("DRY DOCK LOCKED — CLEAR PLANET 10", True, config.UI_CRIMSON)
            t2 = self.f_h2.render("SECTOR X: OBSIDIAN MAW REQUIRED", True, config.UI_GOLD)
            t3 = self.f_bold.render(f"CAMPAIGN PROGRESS: {cleared} / 10 SECTORS CLEARED", True, config.UI_TEXT)
            t4 = self.f_small.render("BOSSES WILL NOT DROP EXO-RIG PARTS UNTIL PLANET 10 IS CLEARED.", True, config.UI_MUTED)
            t5 = self.f_small.render("ONCE BUILT: ATTACH TO ANY SHIP, SAME HITBOX, AUTO-REPAIRS AT BASE.", True, config.UI_CYAN)
            self.surface.blit(t1, t1.get_rect(center=(box.centerx, box.y + 116)))
            self.surface.blit(t2, t2.get_rect(center=(box.centerx, box.y + 150)))
            self.surface.blit(t3, t3.get_rect(center=(box.centerx, box.y + 190)))
            self.surface.blit(t4, t4.get_rect(center=(box.centerx, box.y + 228)))
            self.surface.blit(t5, t5.get_rect(center=(box.centerx, box.y + 254)))
            return

        # 2. LDoE CHOPPER-STYLE 10-PART BLUEPRINT ASSEMBLY VIEW
        if not finalized:
            inst = exo.get("installed", {})
            inv = exo.get("inventory", {})
            complete = is_exo_rig_blueprint_complete(save_data)
            slots_done = sum(1 for p in EXO_RIG_BLUEPRINT if int(inst.get(p["id"], 0)) >= p["need"])
            any_installable = any(int(inv.get(p["id"], 0)) > 0 and int(inst.get(p["id"], 0)) < p["need"] for p in EXO_RIG_BLUEPRINT)

            sub = self.f_small.render(
                f"COLLECT BOSS DROPS AFTER PLANET 10  |  CLICK PART TILES TO INSTALL  |  {slots_done}/10 SLOTS COMPLETE",
                True, config.UI_CYAN,
            )
            self.surface.blit(sub, sub.get_rect(center=(rect.centerx, rect.y + 66)))

            # Central Holographic Blueprint Sheet (mirrors LDoE Chopper center blueprint!)
            bp_w, bp_h = 286, 250
            bp = pygame.Rect(rect.centerx - bp_w // 2, rect.y + 168, bp_w, bp_h)
            pygame.draw.rect(self.surface, (16, 36, 66), bp, border_radius=8)
            for gx in range(bp.x + 18, bp.right, 22):
                pygame.draw.line(self.surface, (28, 62, 108), (gx, bp.y + 4), (gx, bp.bottom - 4), 1)
            for gy in range(bp.y + 18, bp.bottom, 22):
                pygame.draw.line(self.surface, (28, 62, 108), (bp.x + 4, gy), (bp.right - 4, gy), 1)
            pygame.draw.rect(self.surface, config.UI_GOLD if complete else config.UI_CYAN, bp, 2, border_radius=8)

            # Hollow Exo-Rig Blueprint Wireframe Schematic inside central card
            cx, cy = bp.centerx, bp.centery - 8
            hex_pts = [(cx + int(math.cos(i * math.tau / 6) * 66), cy + int(math.sin(i * math.tau / 6) * 66)) for i in range(6)]
            pygame.draw.polygon(self.surface, (170, 232, 255), hex_pts, 2)
            pygame.draw.circle(self.surface, (110, 195, 245), (cx, cy), 42, 1)
            # Wing pylon wireframes
            pygame.draw.polygon(self.surface, (220, 244, 255), [(cx - 34, cy - 36), (cx - 88, cy - 18), (cx - 76, cy + 36), (cx - 34, cy + 20)], 2)
            pygame.draw.polygon(self.surface, (220, 244, 255), [(cx + 34, cy - 36), (cx + 88, cy - 18), (cx + 76, cy + 36), (cx + 34, cy + 20)], 2)
            # Inner docked base ship silhouette (showing identical hitbox!)
            pygame.draw.polygon(self.surface, config.UI_GOLD, [(cx, cy - 22), (cx + 16, cy + 14), (cx, cy + 6), (cx - 16, cy + 14)], 2)
            b_lbl = self.f_small.render("HOLLOW SOVEREIGN MK-I  (SAME HITBOX)", True, (210, 238, 255))
            self.surface.blit(b_lbl, b_lbl.get_rect(center=(bp.centerx, bp.bottom - 18)))

            # 10 Surrounding Part Slots (exact 2 top / 3 left / 3 right / 2 bottom layout!)
            tw, th = 128, 76
            gap = 10
            slot_pos = {
                "top_l":   (bp.centerx - tw - gap // 2, bp.y - th - gap),
                "top_r":   (bp.centerx + gap // 2,      bp.y - th - gap),
                "left_0":  (bp.x - tw - gap,            bp.y),
                "left_1":  (bp.x - tw - gap,            bp.y + th + gap),
                "left_2":  (bp.x - tw - gap,            bp.y + (th + gap) * 2),
                "right_0": (bp.right + gap,             bp.y),
                "right_1": (bp.right + gap,             bp.y + th + gap),
                "right_2": (bp.right + gap,             bp.y + (th + gap) * 2),
                "bot_l":   (bp.centerx - tw - gap // 2, bp.bottom + gap),
                "bot_r":   (bp.centerx + gap // 2,      bp.bottom + gap),
            }
            for pdef in EXO_RIG_BLUEPRINT:
                pid = pdef["id"]
                sx, sy = slot_pos[pdef["slot"]]
                tile = pygame.Rect(sx, sy, tw, th)
                have_inst = int(inst.get(pid, 0))
                have_bag = int(inv.get(pid, 0))
                need = pdef["need"]
                is_full = have_inst >= need
                can_add = (not is_full) and have_bag > 0
                hov = tile.collidepoint(mouse_pos)
                bcol = config.UI_MINT if is_full else (config.UI_GOLD if can_add else (pdef["col"] if hov else config.UI_BORDER))
                fill = (16, 32, 28, 232) if is_full else ((26, 26, 18, 236) if can_add else (14, 19, 30, 230))
                self._panel(tile, border_col=bcol, fill=fill, radius=8)
                self._draw_exo_part_icon(pid, tile.x + 28, tile.y + 30, config.UI_MINT if is_full else pdef["col"])
                ns = self.f_small.render(pdef["short"], True, config.UI_TEXT)
                self.surface.blit(ns, (tile.x + 54, tile.y + 10))
                cs = self.f_bold.render(f"{have_inst}/{need}", True, config.UI_MINT if is_full else (config.UI_GOLD if can_add else config.UI_MUTED))
                self.surface.blit(cs, (tile.x + 54, tile.y + 28))
                if can_add:
                    bs = self.f_small.render(f"+{have_bag} BAG", True, config.UI_GOLD)
                    self.surface.blit(bs, (tile.x + 10, tile.bottom - 19))
                    self.buttons.append((tile, "exo_install_part", pid))
                elif is_full:
                    bs = self.f_small.render("INSTALLED", True, config.UI_MINT)
                    self.surface.blit(bs, (tile.x + 10, tile.bottom - 19))
                else:
                    bs = self.f_small.render(pdef["tier"], True, pdef["col"])
                    self.surface.blit(bs, (tile.x + 10, tile.bottom - 19))

            # Bottom Action Row: INSTALL ALL + Glowing Gold FINALIZE Button!
            btn_y = rect.bottom - 56
            if any_installable:
                self._button(pygame.Rect(rect.centerx - 250, btn_y, 210, 42), "INSTALL ALL", "exo_install_all", None, config.UI_CYAN, mouse_pos)
                fin_r = pygame.Rect(rect.centerx - 20, btn_y, 260, 42)
            else:
                fin_r = pygame.Rect(rect.centerx - 130, btn_y, 260, 42)
            if complete:
                self._button(fin_r, "FINALIZE EXO-RIG", "exo_finalize", None, config.UI_GOLD, mouse_pos)
            else:
                self._panel(fin_r, border_col=config.UI_BORDER, fill=(22, 22, 26, 210), radius=8)
                fl = self.f_bold.render("FINALIZE (INCOMPLETE)", True, config.UI_MUTED)
                self.surface.blit(fl, fl.get_rect(center=fin_r.center))
            return

        # 3. FINALIZED MODULAR LOADOUT & SOVEREIGN BOSS SKILL CHIPS
        stats = compute_exo_rig_stats(save_data)
        equipped = stats["equipped"]

        # Top Status Bar: AUTO-REPAIRED 100% + EQUIP / UNEQUIP Toggle
        top_bar = pygame.Rect(rect.x + 28, rect.y + 62, rect.w - 56, 54)
        self._panel(top_bar, border_col=config.UI_MINT if equipped else config.UI_CYAN, fill=(12, 20, 32, 232), radius=10)
        self.surface.blit(self.f_h2.render("HOLLOW SOVEREIGN MK-I  —  AUTO-REPAIRED 100%", True, config.UI_MINT), (top_bar.x + 16, top_bar.y + 8))
        stat_str = (
            f"RIG HP: {int(stats['max_hp'])}  |  +{stats['dmg_bonus']:.1f} DMG  |  +{stats['fr_bonus']:.2f} ROF  |  "
            f"+{int(stats['spd_bonus'])} SPD  |  WT {stats['weight']} / EN {stats['en_load']}  |  HITBOX: IDENTICAL"
        )
        self.surface.blit(self.f_small.render(stat_str, True, config.UI_TEXT), (top_bar.x + 16, top_bar.y + 32))
        self._button(
            pygame.Rect(top_bar.right - 210, top_bar.y + 8, 196, 38),
            "UNEQUIP RIG" if equipped else "EQUIP EXO-RIG",
            "exo_toggle_equip", None,
            config.UI_ORANGE if equipped else config.UI_GOLD,
            mouse_pos,
        )

        # 3 Modular Columns: FRAME CORE | WING ORDNANCE | THRUSTER PACK
        cols_cfg = [
            ("FRAME CORE",    EXO_RIG_FRAMES,    stats["frame_id"],    "exo_set_frame"),
            ("WING ORDNANCE", EXO_RIG_WINGS,     stats["wing_id"],     "exo_set_wing"),
            ("THRUSTER PACK", EXO_RIG_THRUSTERS, stats["thruster_id"], "exo_set_thruster"),
        ]
        col_w = (rect.w - 80) // 3
        for ci, (ctitle, catalog, cur_id, act_name) in enumerate(cols_cfg):
            cx0 = rect.x + 28 + ci * (col_w + 12)
            cy0 = top_bar.bottom + 14
            self.surface.blit(self.f_bold.render(ctitle, True, config.UI_CYAN), (cx0 + 4, cy0))
            for ri, (mid, mdef) in enumerate(catalog.items()):
                card = pygame.Rect(cx0, cy0 + 24 + ri * 66, col_w, 58)
                is_sel = (mid == cur_id)
                self._panel(card, border_col=config.UI_GOLD if is_sel else mdef["col"], fill=(22, 30, 44, 236) if is_sel else (12, 17, 28, 224), radius=8)
                self.surface.blit(self.f_bold.render(mdef["name"] + ("  [ACTIVE]" if is_sel else ""), True, config.UI_GOLD if is_sel else mdef["col"]), (card.x + 12, card.y + 8))
                self.surface.blit(self.f_small.render(mdef["short"], True, config.UI_TEXT), (card.x + 12, card.y + 30))
                self.buttons.append((card, act_name, mid))

        # Bottom Sovereign Boss Skill Chip Rack (5 Boss Chips)
        chip_y = top_bar.bottom + 248
        owned_chips = set(exo.get("owned_chips", []))
        cur_chip = stats["skill_chip"]
        self.surface.blit(self.f_bold.render("SOVEREIGN BOSS SKILL CHIPS  (DROPPED BY FINAL BOSSES — ACTIVE WHILE RIG INTACT)", True, config.UI_GOLD), (rect.x + 32, chip_y))
        cw = (rect.w - 88) // 5
        for ci, (cid, cdef) in enumerate(EXO_RIG_SKILL_CHIPS.items()):
            cr = pygame.Rect(rect.x + 28 + ci * (cw + 8), chip_y + 24, cw, 92)
            is_own = cid in owned_chips
            is_eq = (cid == cur_chip)
            bcol = config.UI_GOLD if is_eq else (cdef["col"] if is_own else config.UI_BORDER)
            fill = (24, 28, 42, 240) if is_eq else ((14, 20, 32, 230) if is_own else (12, 14, 20, 200))
            self._panel(cr, border_col=bcol, fill=fill, radius=8)
            self.surface.blit(self.f_bold.render(cdef["code"], True, cdef["col"] if is_own else config.UI_MUTED), (cr.x + 10, cr.y + 8))
            self.surface.blit(self.f_small.render(cdef["name"][:17], True, config.UI_TEXT if is_own else config.UI_MUTED), (cr.x + 10, cr.y + 28))
            st_lbl = "EQUIPPED" if is_eq else ("CLICK TO EQUIP" if is_own else "BOSS DROP")
            self.surface.blit(self.f_small.render(st_lbl, True, config.UI_GOLD if is_eq else (config.UI_MINT if is_own else config.UI_MUTED)), (cr.x + 10, cr.bottom - 22))
            if is_own:
                self.buttons.append((cr, "exo_set_chip", cid))
