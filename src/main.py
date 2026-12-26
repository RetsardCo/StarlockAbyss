"""STARLOCK ABYSS — Main Application Loop (pygame-ce + ModernGL 3.3 Core)."""
from __future__ import annotations

import ctypes
import sys
from pathlib import Path

import pygame

from src import config
from src.engine.audio import SoundEngine
from src.engine.camera import Camera
from src.engine.gl_context import GLPipeline
from src.engine.renderer import Renderer2D
from src.game.data import DIFFICULTY_TIERS, EXO_RIG_BLUEPRINT, EXO_RIG_BLUEPRINT_MAP, EXO_RIG_FRAMES, EXO_RIG_SKILL_CHIPS, EXO_RIG_THRUSTERS, EXO_RIG_WINGS, GACHA_BANNERS, RELICS, SHARD_EXCLUSIVE_SHIPS, SHIP_PAINTS, SHIP_SKINS, SHIPS, SKILL_TREE, get_active_banner_rotation, is_exo_rig_blueprint_complete, is_exo_rig_unlocked, part_upgrade_cost, roll_cosmetic_fabricator, roll_gacha_ship, roll_genshin_wish, unlock_ship_direct
from src.game.hub import AnchorageHub
from src.game.hud import HUD
from src.game.net_coop import LocalCoopSession, PvpNetSession
from src.game.pvp import PvpArenaWorld, PvpConfig, PvpDraftState
from src.game.world import GameWorld


def _apply_pre_window_icon() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("StarlockAbyss.Game.1")
        except Exception:
            pass
    icon_path = Path(__file__).resolve().parent.parent / "assets" / "starlock_abyss_icon.png"
    if icon_path.exists():
        try:
            icon_surf = pygame.transform.smoothscale(pygame.image.load(str(icon_path)), (64, 64))
            pygame.display.set_icon(icon_surf)
        except Exception:
            pass


def _apply_win32_ico() -> None:
    if sys.platform != "win32":
        return
    ico_path = Path(__file__).resolve().parent.parent / "assets" / "starlock_abyss.ico"
    if not ico_path.exists():
        return
    try:
        hwnd = pygame.display.get_wm_info().get("window")
        if not hwnd:
            return
        user32 = ctypes.windll.user32
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x0010
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1
        h_small = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        h_big = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 256, 256, LR_LOADFROMFILE)
        if not h_big:
            h_big = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
        if h_small:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, h_small)
        if h_big:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, h_big)
    except Exception:
        pass


def _create_gl_window(width: int, height: int, fullscreen: bool = False) -> pygame.Surface:
    _apply_pre_window_icon()
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)
    flags = pygame.OPENGL | pygame.DOUBLEBUF | (pygame.FULLSCREEN if fullscreen else pygame.RESIZABLE)
    surf = pygame.display.set_mode((width, height), flags)
    pygame.display.set_caption(f"{config.TITLE} — {config.SUBTITLE}")
    _apply_win32_ico()
    return surf


class StarlockAbyssApp:
    def __init__(self) -> None:
        pygame.init()
        self.save_data = config.load_save_data()
        self.width = config.DEFAULT_WIDTH
        self.height = config.DEFAULT_HEIGHT
        self.fullscreen = False
        _create_gl_window(self.width, self.height, self.fullscreen)

        self.gl = GLPipeline(self.width, self.height)
        s = self.save_data.get("settings", {})
        self.gl.bloom_strength = float(s.get("bloom_strength", 0.85 if s.get("bloom", True) else 0.0))
        self.renderer = Renderer2D(self.gl)
        self.cam = Camera(self.width, self.height)
        self.cam.shake_enabled = s.get("screen_shake", True)
        self.sound = SoundEngine(
            sfx_volume=s.get("sfx_volume", 0.78),
            music_volume=s.get("music_volume", 0.55),
            master_volume=s.get("master_volume", 0.85),
        )
        self.sound.set_bgm("combat")

        self.hud = HUD(self.width, self.height)
        self.hub = AnchorageHub(self.save_data)
        self.world = GameWorld(self.save_data, self.sound, self.cam, self.renderer)
        self.pvp_world = PvpArenaWorld(self.save_data, self.sound, self.cam, self.renderer)
        self.pvp_cfg = PvpConfig()
        self.pvp_draft = PvpDraftState()
        self.pvp_net = PvpNetSession()
        self.pvp_ban_brush: bool = False
        self.editing_pvp_ip: bool = False

        self.state = "TITLE"  # TITLE | HUB | MODAL | COMBAT | PVP_DRAFT | PVP
        self.active_modal: str | None = None
        self.settings_open: bool = False
        self.resume_prompt_open: bool = bool(self.save_data.get("active_run"))
        self.active_slider: str | None = None
        self.drag_moved: bool = False
        self.coop = LocalCoopSession()
        self.selected_modifiers: set[str] = set()
        self.editing_callsign: bool = False
        self.save_data["gacha_banner_idx"] = get_active_banner_rotation()[0]
        self.running = True
        self.clock = pygame.time.Clock()
        self.time_sec = 0.0

    def _apply_settings(self) -> None:
        s = self.save_data.setdefault("settings", {})
        self.gl.bloom_strength = float(s.get("bloom_strength", 0.85 if s.get("bloom", True) else 0.0))
        self.cam.shake_enabled = s.get("screen_shake", True)
        self.sound.set_volumes(
            s.get("sfx_volume", 0.78),
            s.get("music_volume", 0.55),
            s.get("master_volume", 0.85),
        )
        config.write_save_data(self.save_data)

    def _launch_pvp_match_from_draft(self) -> None:
        self.state = "PVP"
        self.active_modal = None
        self.settings_open = False
        self.editing_pvp_ip = False
        self.pvp_world.start_match(self.pvp_cfg, self.pvp_net if self.pvp_cfg.mode != "BOT" else None)
        self.sound.set_bgm("pvp")
        sub = f"{self.pvp_cfg.team_size}V{self.pvp_cfg.team_size}  |  BO{self.pvp_cfg.max_rounds}  |  {'LAN DUEL' if self.pvp_cfg.mode != 'BOT' else 'VS ACE BOT'}"
        self.hud.start_warp_drop_cinematic("PVP ARENA  //  ROUND 1", sub, config.UI_CYAN, self.save_data, squad_count=2, is_pvp=True)
        self.sound.play("warp_drop", 0.95)

    def _handle_action(self, action: str, payload: object) -> None:
        self.sound.play("ui_click", 0.85)
        if action == "quit":
            self.running = False
        elif action == "open_settings":
            if self.state == "COMBAT" and not self.world.run_over:
                self.world.save_active_run_checkpoint()
            self.settings_open = True
        elif action == "close_settings":
            self.settings_open = False
        elif action == "extract_endless":
            if self.state == "COMBAT" and self.world.endless_mode and not self.world.run_over:
                self.world.extract_endless()
                self.settings_open = False
                self.sound.play("level_up", 0.95)
        elif action == "resume_adventure":
            saved = self.save_data.get("active_run")
            if isinstance(saved, dict) and self.world.resume_from_checkpoint(saved, coop_session=self.coop):
                self.state = "COMBAT"
                self.resume_prompt_open = False
                self.active_modal = None
                self.settings_open = False
                mode = saved.get("mode", "campaign")
                lbl = "ENDLESS ABYSS" if mode == "endless" else ("SOVEREIGN HUNT" if mode == "hunt" else "CAMPAIGN")
                col = config.UI_CRIMSON if mode == "endless" else (config.UI_GOLD if mode == "hunt" else config.UI_CYAN)
                self.hud.start_warp_drop_cinematic(f"{lbl}  //  RESUMED", "CHECKPOINT RESTORED", col, self.save_data, squad_count=self.world.coop_players)
                self.sound.play("warp_drop", 0.92)
            else:
                self.resume_prompt_open = False
        elif action == "discard_adventure":
            self.world.clear_active_run_checkpoint()
            self.resume_prompt_open = False
        elif action == "toggle_bloom":
            s = self.save_data.setdefault("settings", {})
            cur = float(s.get("bloom_strength", 0.85))
            s["bloom_strength"] = 0.0 if cur > 0.05 else 0.85
            self._apply_settings()
        elif action == "toggle_shake":
            s = self.save_data.setdefault("settings", {})
            s["screen_shake"] = not s.get("screen_shake", True)
            self._apply_settings()
        elif action == "toggle_autofire":
            s = self.save_data.setdefault("settings", {})
            s["auto_fire"] = not s.get("auto_fire", False)
            self._apply_settings()
        elif action == "toggle_fullscreen":
            self._toggle_fullscreen()
        elif action == "enter_hub" or action == "return_hub":
            if self.state == "COMBAT" and not self.world.run_over:
                self.world.save_active_run_checkpoint()
            self.state = "HUB"
            self.active_modal = None
            self.settings_open = False
            self.hud.gacha_anim_active = False
            self.hub.sync_player_from_save()
            self.hub.reset_position()
            self.cam.x, self.cam.y = 0.0, 0.0
            self.renderer.particles.clear()
            self.sound.set_bgm("hub")
        elif action in ("open_title_coop", "open_title_profile"):
            self.state = "HUB"
            self.active_modal = "coop" if action == "open_title_coop" else "profile"
            self.settings_open = False
            self.hud.gacha_anim_active = False
            self.hub.sync_player_from_save()
            self.hub.reset_position()
            self.cam.x, self.cam.y = 0.0, 0.0
            self.renderer.particles.clear()
            self.sound.set_bgm("hub")
        elif action == "to_title":
            if self.state == "COMBAT" and not self.world.run_over:
                self.world.save_active_run_checkpoint()
            self.state = "TITLE"
            self.active_modal = None
            self.settings_open = False
            self.hud.gacha_anim_active = False
            self.world.start_attract_mode()
            self.sound.set_bgm("combat")
        elif action == "set_difficulty":
            self.save_data["difficulty_idx"] = max(0, min(len(DIFFICULTY_TIERS) - 1, int(payload)))
            config.write_save_data(self.save_data)
        elif action == "quick_launch":
            self.state = "COMBAT"
            self.active_modal = None
            self.settings_open = False
            self.world.start_run(0, ascension_heat=self.hud.ascension_heat, difficulty_idx=int(self.save_data.get("difficulty_idx", 0)))
            self.hud.start_warp_drop_cinematic("CAMPAIGN  //  SECTOR 1", "ORBITAL FLOOR DROP", config.UI_VIOLET, self.save_data, squad_count=1)
            self.sound.play("warp_drop", 0.92)
        elif action == "launch_sector" or action == "retry_sector":
            sec = int(payload)
            self.state = "COMBAT"
            self.active_modal = None
            self.settings_open = False
            self.world.start_run(sec, ascension_heat=self.hud.ascension_heat, difficulty_idx=int(self.save_data.get("difficulty_idx", 0)))
            self.hud.start_warp_drop_cinematic(f"CAMPAIGN  //  SECTOR {sec + 1}", "WARP GATE ENTRY", config.UI_VIOLET, self.save_data, squad_count=1)
            self.sound.play("warp_drop", 0.92)
        elif action == "launch_daily":
            self.state = "COMBAT"
            self.active_modal = None
            self.settings_open = False
            self.world.start_daily(ascension_heat=max(1, self.hud.ascension_heat))
            self.hud.start_warp_drop_cinematic("DAILY ANOMALY", "TEMPORAL FLOOR DROP", config.UI_CYAN, self.save_data, squad_count=1)
            self.sound.play("warp_drop", 0.92)
        elif action == "launch_sovereign_hunt":
            self.state = "COMBAT"
            self.active_modal = None
            self.settings_open = False
            self.world.start_sovereign_hunt(
                modifiers=set(self.selected_modifiers),
                coop_players=self.coop.player_count,
                difficulty_idx=int(self.save_data.get("difficulty_idx", 0)),
                coop_session=self.coop,
            )
            sq = self.coop.player_count
            sub = f"{sq}-PILOT CO-OP SQUAD DROP" if sq > 1 else "SOVEREIGN BOUNTY DROP"
            self.hud.start_warp_drop_cinematic("SOVEREIGN HUNT", sub, config.UI_GOLD, self.save_data, squad_count=sq)
            self.sound.play("warp_drop", 0.95)
        elif action == "launch_endless":
            self.state = "COMBAT"
            self.active_modal = None
            self.settings_open = False
            self.world.start_endless(
                ascension_heat=self.hud.ascension_heat,
                modifiers=set(self.selected_modifiers),
                coop_players=self.coop.player_count,
                difficulty_idx=int(self.save_data.get("difficulty_idx", 0)),
                coop_session=self.coop,
            )
            sq = self.coop.player_count
            sub = f"{sq}-PILOT SQUAD  |  INFINITE LOOP 1" if sq > 1 else "INFINITE ABYSS  //  LOOP 1"
            self.hud.start_warp_drop_cinematic("ENDLESS ABYSS", sub, config.UI_CRIMSON, self.save_data, squad_count=sq)
            self.sound.play("warp_drop", 0.95)
        elif action == "toggle_modifier":
            mid = str(payload)
            if mid in self.selected_modifiers:
                self.selected_modifiers.remove(mid)
            else:
                self.selected_modifiers.add(mid)
        elif action == "coop_squad_size":
            self.coop.simulated_players = max(1, min(4, int(payload)))
        elif action == "coop_toggle_host":
            if self.coop.mode == "HOST":
                self.coop.stop()
            else:
                cs = str(self.save_data.get("profile", {}).get("callsign", "PILOT-01"))
                self.coop.start_host(cs)
        elif action == "toggle_edit_callsign":
            self.editing_callsign = not self.editing_callsign
            if not self.editing_callsign:
                config.write_save_data(self.save_data)
        elif action == "set_profile_emblem":
            self.save_data.setdefault("profile", {"callsign": "PILOT-01", "emblem": 0})["emblem"] = int(payload) % 4
            config.write_save_data(self.save_data)
        elif action == "open_history_modal":
            self.editing_callsign = False
            self.active_modal = "codex"
            self.hud.codex_tab = "history"
        elif action == "ascension_heat_delta":
            self.hud.ascension_heat = max(0, min(5, self.hud.ascension_heat + int(payload)))
        elif action == "warp_page":
            self.hud.warp_page = int(payload)
        elif action == "warp_select_sector":
            self.hud.warp_selected_sector = int(payload)
        elif action == "codex_tab":
            self.hud.codex_tab = str(payload)
        elif action == "codex_evo_page":
            self.hud.codex_evo_page = int(payload)
        elif action == "codex_select_enemy":
            self.hud.codex_selected_enemy = str(payload)
        elif action == "codex_select_boss":
            self.hud.codex_selected_boss = str(payload)
        elif action == "close_modal":
            self.state = "HUB"
            self.active_modal = None
            self.editing_callsign = False
            self.editing_pvp_ip = False
            self.hud.gacha_anim_active = False
            self.hud.skill_dragging = False
            self.hub.sync_player_from_save()
        elif action == "pvp_cycle_rounds":
            cycle = [3, 5, 7]
            idx = (cycle.index(self.pvp_cfg.max_rounds) + 1) % len(cycle) if self.pvp_cfg.max_rounds in cycle else 0
            self.pvp_cfg.max_rounds = cycle[idx]
        elif action == "pvp_cycle_team_size":
            self.pvp_cfg.team_size = (int(getattr(self.pvp_cfg, "team_size", 1)) % 3) + 1
        elif action == "pvp_toggle_bans":
            self.pvp_cfg.bans_enabled = not self.pvp_cfg.bans_enabled
            if not self.pvp_cfg.bans_enabled:
                self.pvp_ban_brush = False
        elif action == "pvp_cycle_timer":
            cycle = [0, 60, 90, 120]
            idx = (cycle.index(self.pvp_cfg.time_limit) + 1) % len(cycle) if self.pvp_cfg.time_limit in cycle else 0
            self.pvp_cfg.time_limit = cycle[idx]
        elif action == "pvp_toggle_arena":
            self.pvp_cfg.bounded_room = not self.pvp_cfg.bounded_room
        elif action == "pvp_set_mode":
            mode = str(payload)
            self.pvp_cfg.mode = mode
            self.editing_pvp_ip = False
            if mode == "HOST":
                self.pvp_net.start_host()
            elif mode == "CLIENT":
                self.pvp_net.start_client(self.pvp_cfg.join_ip)
            else:
                self.pvp_net.stop()
        elif action == "pvp_edit_ip":
            self.editing_pvp_ip = not self.editing_pvp_ip
            if not self.editing_pvp_ip and self.pvp_cfg.mode == "CLIENT":
                self.pvp_net.start_client(self.pvp_cfg.join_ip)
        elif action == "pvp_toggle_brush":
            if self.pvp_cfg.bans_enabled:
                self.pvp_ban_brush = not self.pvp_ban_brush
        elif action == "pvp_click_mod":
            mid = str(payload)
            if self.pvp_ban_brush and self.pvp_cfg.bans_enabled:
                if mid in self.pvp_cfg.banned_modules:
                    self.pvp_cfg.banned_modules.remove(mid)
                else:
                    self.pvp_cfg.banned_modules.append(mid)
                    if mid in self.pvp_cfg.p1_modules:
                        self.pvp_cfg.p1_modules.remove(mid)
            else:
                if self.pvp_cfg.bans_enabled and mid in self.pvp_cfg.banned_modules:
                    pass
                elif mid in self.pvp_cfg.p1_modules:
                    self.pvp_cfg.p1_modules.remove(mid)
                elif len(self.pvp_cfg.p1_modules) < 5:
                    self.pvp_cfg.p1_modules.append(mid)
        elif action == "launch_pvp" or action == "pvp_rematch":
            self.state = "PVP_DRAFT"
            self.active_modal = None
            self.settings_open = False
            self.editing_pvp_ip = False
            self.pvp_draft.start(self.pvp_cfg, self.save_data, self.pvp_net if self.pvp_cfg.mode != "BOT" else None)
            self.sound.set_bgm("pvp")
        elif action == "pvp_draft_ban":
            if self.pvp_draft.toggle_p1_ban(str(payload), self.pvp_cfg, self.pvp_net if self.pvp_cfg.mode != "BOT" else None):
                self.sound.play("ui_click", 0.9)
        elif action == "pvp_draft_confirm_bans":
            self.pvp_draft.advance_to_pick(self.pvp_cfg)
            self.sound.play("level_up", 0.75)
        elif action == "pvp_draft_pick_ship":
            sid = str(payload)
            if not self.pvp_draft.p1_locked and sid in self.save_data.get("owned_ships", {}):
                self.pvp_draft.p1_ship_id = sid
        elif action == "pvp_draft_pick_mod":
            self.pvp_draft.toggle_p1_module(str(payload), self.pvp_cfg)
        elif action == "pvp_draft_lock":
            self.pvp_draft.lock_p1(self.pvp_cfg, self.pvp_net if self.pvp_cfg.mode != "BOT" else None)
            if self.pvp_draft.phase == "READY":
                self._launch_pvp_match_from_draft()
        elif action == "banner_select":
            self.save_data["gacha_banner_idx"] = int(payload) % len(GACHA_BANNERS)
            self.sound.play("ui_click", 0.7)
            config.write_save_data(self.save_data)
        elif action == "genshin_wish":
            count = int(payload)
            active_b_idx, _ = get_active_banner_rotation()
            b_idx = int(self.save_data.get("gacha_banner_idx", active_b_idx)) % len(GACHA_BANNERS)
            if b_idx == active_b_idx and self.save_data.get("starlight_cores", 0) >= count:
                self.save_data["starlight_cores"] -= count
                w_results = [roll_genshin_wish(self.save_data, b_idx) for _ in range(count)]
                best = max(w_results, key=lambda x: x["rarity_stars"])
                tag = "NEW!" if best["is_new"] else f"C{best['constellation']}"
                self.hud.last_gacha_result = f"{SHIPS[best['ship_id']].get('short', SHIPS[best['ship_id']]['name'])} ({best['rarity_stars']}* {tag})"
                self.hud.start_wish_anim(w_results)
                self.sound.play("gacha_spin", 0.9)
                if any(r["tier"] == "SSR" for r in w_results):
                    self.sound.play("gacha_ssr", 0.98)
                self.hub.sync_player_from_save()
                config.write_save_data(self.save_data)
        elif action == "craft_shard_ship":
            sid = str(payload)
            sdef = SHARD_EXCLUSIVE_SHIPS.get(sid)
            owned = self.save_data.setdefault("owned_ships", {})
            if sdef and sid not in owned:
                scost = int(sdef.get("shard_cost", 40))
                if self.save_data.get("sovereign_shards", 0) >= scost:
                    self.save_data["sovereign_shards"] -= scost
                    owned[sid] = {
                        "stars": 1,
                        "parts": {"hull": 1, "thrusters": 1, "weapons": 1, "core": 1},
                        "paint": "default",
                        "skin": "standard",
                    }
                    self.save_data["selected_ship"] = sid
                    self.hub.sync_player_from_save()
                    self.sound.play("gacha_ssr", 0.95)
                    config.write_save_data(self.save_data)
        elif action == "cosmetic_craft_aeth":
            cost = 300
            if self.save_data.get("aetherium", 0) >= cost:
                self.save_data["aetherium"] -= cost
                c_res = roll_cosmetic_fabricator(self.save_data)
                self.hud.start_cosmetic_anim([c_res])
                self.sound.play("gacha_spin", 0.85)
                config.write_save_data(self.save_data)
        elif action == "gacha_pull":
            count = int(payload)
            if self.save_data.get("starlight_cores", 0) >= count:
                self.save_data["starlight_cores"] -= count
                b_idx = int(self.save_data.get("gacha_banner_idx", 0))
                w_results = [roll_genshin_wish(self.save_data, b_idx) for _ in range(count)]
                self.hud.start_wish_anim(w_results)
                self.sound.play("gacha_spin", 0.9)
                if any(r["tier"] == "SSR" for r in w_results):
                    self.sound.play("gacha_ssr", 0.98)
                self.hub.sync_player_from_save()
                config.write_save_data(self.save_data)
        elif action == "gacha_skip":
            self.hud.gacha_anim_time = 3.8
        elif action == "gacha_close":
            self.hud.gacha_anim_active = False
        elif action == "unlock_ship":
            sid = str(payload)
            ok, _msg = unlock_ship_direct(self.save_data, sid)
            if ok:
                self.save_data["selected_ship"] = sid
                self.hub.sync_player_from_save()
                self.sound.play("level_up", 0.9)
                config.write_save_data(self.save_data)
        elif action == "toggle_display_ship":
            sid = str(payload)
            owned = self.save_data.get("owned_ships", {})
            if sid in owned:
                disp = self.save_data.setdefault("display_ships", ["vex_09"])
                if sid in disp:
                    if len(disp) > 1:
                        disp.remove(sid)
                elif len(disp) < 6:
                    disp.append(sid)
                self.hub.sync_player_from_save()
                self.sound.play("ui_click", 0.7)
                config.write_save_data(self.save_data)
        elif action == "hangar_tab":
            self.hud.hangar_tab = str(payload)
            self.hud.hangar_page = 0
        elif action == "hangar_page":
            self.hud.hangar_page = int(payload)
        elif action == "set_ship_paint":
            pid = str(payload)
            sid = self.save_data.get("selected_ship", "vex_09")
            if pid in self.save_data.get("unlocked_paints", ["default"]) and pid in SHIP_PAINTS:
                prev_p = self.save_data["owned_ships"][sid].get("paint", "default")
                self.save_data["owned_ships"][sid]["paint"] = pid
                self.hub.sync_player_from_save()
                pdef = SHIP_PAINTS[pid]
                self.hud.start_refit_anim("paint", pdef["trim_ui"], f"COATING: {pdef['name']}", prev_paint=prev_p)
                self.sound.play("paint_apply", 0.90)
                config.write_save_data(self.save_data)
        elif action == "set_ship_skin":
            sk_id = str(payload)
            sid = self.save_data.get("selected_ship", "vex_09")
            if sk_id in self.save_data.get("unlocked_skins", ["standard"]) and sk_id in SHIP_SKINS:
                prev_s = self.save_data["owned_ships"][sid].get("skin", "standard")
                self.save_data["owned_ships"][sid]["skin"] = sk_id
                self.hub.sync_player_from_save()
                skdef = SHIP_SKINS[sk_id]
                self.hud.start_refit_anim("skin", config.UI_CYAN, f"CHASSIS: {skdef['name']}", prev_skin=prev_s)
                self.sound.play("refit_scan", 0.92)
                config.write_save_data(self.save_data)
        elif action == "select_ship":
            sid = str(payload)
            if sid in self.save_data.get("owned_ships", {}):
                self.save_data["selected_ship"] = sid
                self.hub.sync_player_from_save()
                config.write_save_data(self.save_data)
        elif action == "upgrade_part":
            pid = str(payload)
            sid = self.save_data.get("selected_ship", "vex_09")
            parts = self.save_data["owned_ships"][sid]["parts"]
            lv = parts.get(pid, 1)
            cost = part_upgrade_cost(pid, lv)
            if lv < 10 and self.save_data.get("aetherium", 0) >= cost:
                self.save_data["aetherium"] -= cost
                parts[pid] = lv + 1
                self.hub.sync_player_from_save()
                self.hud.start_refit_anim("part", config.UI_GOLD, f"{pid.upper()} LV {lv + 1}/10!")
                self.sound.play("part_weld", 0.92)
                self.sound.play("level_up", 0.65)
                config.write_save_data(self.save_data)
        elif action == "select_skill":
            nid = str(payload)
            if nid in SKILL_TREE:
                self.hud.selected_skill_id = nid
                self.sound.play("skill_select", 0.85)
        elif action == "buy_skill":
            nid = str(payload)
            node = SKILL_TREE.get(nid)
            unlocked = self.save_data.setdefault("skill_nodes", ["root_core"])
            if node and nid not in unlocked and all(r in unlocked for r in node["req"]):
                if self.save_data.get("aetherium", 0) >= node["cost"]:
                    self.save_data["aetherium"] -= node["cost"]
                    unlocked.append(nid)
                    self.hub.sync_player_from_save()
                    bcols = {"core": config.UI_GOLD, "ballistics": config.UI_GOLD, "precision": config.UI_ORANGE, "tempo": config.UI_CYAN, "phase": (92, 185, 255), "aegis": config.UI_MINT, "arcane": config.UI_VIOLET, "merge": config.UI_CRIMSON}
                    self.hud.start_skill_unlock_anim(nid, bcols.get(node["branch"], config.UI_GOLD))
                    self.sound.play("skill_unlock", 0.95)
                    config.write_save_data(self.save_data)
        elif action == "skill_recenter":
            self.hud.skill_pan_x = 0.0
            self.hud.skill_pan_y = 0.0
            self.hud.skill_zoom = 0.72
        elif action == "relic_tab":
            self.hud.relic_tab = str(payload)
            self.hud.relic_scroll = 0
        elif action == "relic_page":
            self.hud.relic_scroll = max(0, int(payload))
        elif action == "buy_relic":
            rid = str(payload)
            rel = RELICS.get(rid)
            if rel and self.save_data.get("aetherium", 0) >= rel["cost"]:
                self.save_data["aetherium"] -= rel["cost"]
                self.save_data.setdefault("owned_relics", []).append(rid)
                self.save_data.setdefault("equipped_relics", {})[rel["slot"]] = rid
                self.hub.sync_player_from_save()
                self.sound.play("level_up", 0.85)
                config.write_save_data(self.save_data)
        elif action == "equip_relic":
            rid = str(payload)
            rel = RELICS.get(rid)
            if rel and rid in self.save_data.get("owned_relics", []):
                self.save_data.setdefault("equipped_relics", {})[rel["slot"]] = rid
                self.hub.sync_player_from_save()
                config.write_save_data(self.save_data)
        elif action == "exo_install_part":
            pid = str(payload)
            if is_exo_rig_unlocked(self.save_data) and pid in EXO_RIG_BLUEPRINT_MAP:
                exo = self.save_data.setdefault("exo_rig", {})
                inv = exo.setdefault("inventory", {})
                inst = exo.setdefault("installed", {})
                need = EXO_RIG_BLUEPRINT_MAP[pid]["need"]
                take = min(int(inv.get(pid, 0)), max(0, need - int(inst.get(pid, 0))))
                if take > 0:
                    inv[pid] = int(inv.get(pid, 0)) - take
                    inst[pid] = int(inst.get(pid, 0)) + take
                    self.sound.play("part_weld", 0.90)
                    config.write_save_data(self.save_data)
        elif action == "exo_install_all":
            if is_exo_rig_unlocked(self.save_data):
                exo = self.save_data.setdefault("exo_rig", {})
                inv = exo.setdefault("inventory", {})
                inst = exo.setdefault("installed", {})
                changed = False
                for pdef in EXO_RIG_BLUEPRINT:
                    pid = pdef["id"]
                    take = min(int(inv.get(pid, 0)), max(0, pdef["need"] - int(inst.get(pid, 0))))
                    if take > 0:
                        inv[pid] = int(inv.get(pid, 0)) - take
                        inst[pid] = int(inst.get(pid, 0)) + take
                        changed = True
                if changed:
                    self.sound.play("part_weld", 0.95)
                    config.write_save_data(self.save_data)
        elif action == "exo_finalize":
            if is_exo_rig_unlocked(self.save_data) and is_exo_rig_blueprint_complete(self.save_data):
                exo = self.save_data.setdefault("exo_rig", {})
                exo["finalized"] = True
                exo["equipped"] = True
                self.sound.play("level_up", 1.0)
                config.write_save_data(self.save_data)
        elif action == "exo_toggle_equip":
            exo = self.save_data.setdefault("exo_rig", {})
            if exo.get("finalized"):
                exo["equipped"] = not bool(exo.get("equipped", False))
                self.sound.play("refit_scan", 0.85)
                config.write_save_data(self.save_data)
        elif action == "exo_set_frame":
            fid = str(payload)
            if fid in EXO_RIG_FRAMES:
                self.save_data.setdefault("exo_rig", {})["frame_id"] = fid
                self.sound.play("refit_scan", 0.85)
                config.write_save_data(self.save_data)
        elif action == "exo_set_wing":
            wid = str(payload)
            if wid in EXO_RIG_WINGS:
                self.save_data.setdefault("exo_rig", {})["wing_id"] = wid
                self.sound.play("refit_scan", 0.85)
                config.write_save_data(self.save_data)
        elif action == "exo_set_thruster":
            tid = str(payload)
            if tid in EXO_RIG_THRUSTERS:
                self.save_data.setdefault("exo_rig", {})["thruster_id"] = tid
                self.sound.play("refit_scan", 0.85)
                config.write_save_data(self.save_data)
        elif action == "exo_set_chip":
            cid = str(payload)
            exo = self.save_data.setdefault("exo_rig", {})
            if cid in EXO_RIG_SKILL_CHIPS and cid in exo.get("owned_chips", []):
                exo["equipped_chip"] = cid
                self.sound.play("skill_unlock", 0.85)
                config.write_save_data(self.save_data)
        elif action == "pick_draft":
            self.world.apply_draft_choice(int(payload))
        elif action == "reroll_draft":
            self.world.reroll_draft()
        elif action == "banish_draft":
            self.world.banish_draft_card(int(payload))
        elif action == "anomaly_choose":
            self.world.resolve_anomaly(int(payload))
        elif action == "pick_mutator":
            self.world.apply_hull_mutator(str(payload))
        elif action == "pick_team_buff":
            self.world.apply_team_buff(int(payload))

    def _toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            info = pygame.display.Info()
            self.width, self.height = info.current_w, info.current_h
        else:
            self.width, self.height = config.DEFAULT_WIDTH, config.DEFAULT_HEIGHT
        _create_gl_window(self.width, self.height, self.fullscreen)
        self.gl.resize(self.width, self.height)
        self.cam.resize(self.width, self.height)
        self.hud.resize(self.width, self.height)

    def step_frame(self, dt: float) -> None:
        self.time_sec += dt
        self.hud.step_animations(dt)
        mouse_pos = pygame.mouse.get_pos()
        mouse_world = self.cam.screen_to_world(mouse_pos[0], mouse_pos[1])
        keys = pygame.key.get_pressed()

        # STRICT +Y UP WASD MOVEMENT (W = +Y UP, S = -Y DOWN, A = -X LEFT, D = +X RIGHT)
        move_x = (1.0 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0.0) - (1.0 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0.0)
        move_y = (1.0 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0.0) - (1.0 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0.0)

        dash_pressed = False
        ult_pressed = False

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.VIDEORESIZE:
                self.width, self.height = max(640, event.w), max(480, event.h)
                self.gl.resize(self.width, self.height)
                self.cam.resize(self.width, self.height)
                self.hud.resize(self.width, self.height)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F11:
                    self._toggle_fullscreen()
                elif event.key == pygame.K_ESCAPE:
                    if self.hud.gacha_anim_active:
                        self.hud.gacha_anim_active = False
                    elif self.settings_open:
                        self.settings_open = False
                    elif self.state == "MODAL":
                        self._handle_action("close_modal", None)
                    elif self.state in ("COMBAT", "HUB", "PVP"):
                        # ESC opens Settings / Pause menu instead of kicking out of combat!
                        self.settings_open = True
                        self.sound.play("ui_click", 0.85)
                elif not self.settings_open and self.state == "MODAL" and self.active_modal == "pvp_arena" and self.editing_pvp_ip:
                    cur = str(self.pvp_cfg.join_ip)
                    if event.key == pygame.K_RETURN:
                        self.editing_pvp_ip = False
                        if self.pvp_cfg.mode == "CLIENT":
                            self.pvp_net.start_client(self.pvp_cfg.join_ip)
                    elif event.key == pygame.K_BACKSPACE:
                        self.pvp_cfg.join_ip = cur[:-1]
                    elif event.unicode and (event.unicode.isdigit() or event.unicode == ".") and len(cur) < 15:
                        self.pvp_cfg.join_ip = cur + event.unicode
                elif not self.settings_open and self.state == "MODAL" and self.active_modal == "profile" and self.editing_callsign:
                    prof = self.save_data.setdefault("profile", {"callsign": "PILOT-01", "emblem": 0})
                    cur = str(prof.get("callsign", "PILOT-01"))
                    if event.key == pygame.K_RETURN:
                        self.editing_callsign = False
                        if not cur.strip():
                            prof["callsign"] = "PILOT-01"
                        config.write_save_data(self.save_data)
                    elif event.key == pygame.K_BACKSPACE:
                        prof["callsign"] = cur[:-1]
                    elif event.unicode and (event.unicode.isalnum() or event.unicode in "-_ ") and len(cur) < 14:
                        prof["callsign"] = (cur + event.unicode.upper())
                elif not self.settings_open and self.state == "HUB" and event.key in (pygame.K_e, pygame.K_RETURN, pygame.K_SPACE):
                    if self.hub.nearby_station is not None:
                        self.active_modal = self.hub.nearby_station["id"]
                        self.state = "MODAL"
                        self.sound.play("ui_click", 0.85)
                elif not self.settings_open and self.state == "COMBAT":
                    if getattr(self.world, "pending_team_buff", None):
                        if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                            self.world.apply_team_buff(event.key - pygame.K_1)
                    elif self.world.pending_anomaly:
                        if event.key == pygame.K_1:
                            self.world.resolve_anomaly(0)
                        elif event.key == pygame.K_2:
                            self.world.resolve_anomaly(1)
                    elif self.world.pending_mutator:
                        if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                            mi = event.key - pygame.K_1
                            if mi < len(self.world.pending_mutator):
                                self.world.apply_hull_mutator(self.world.pending_mutator[mi]["id"])
                    elif self.world.pending_draft:
                        if event.key == pygame.K_1:
                            self.world.apply_draft_choice(0)
                        elif event.key == pygame.K_2:
                            self.world.apply_draft_choice(1)
                        elif event.key == pygame.K_3:
                            self.world.apply_draft_choice(2)
                        elif event.key == pygame.K_r:
                            self.world.reroll_draft()
                    else:
                        if event.key in (pygame.K_SPACE, pygame.K_LSHIFT):
                            dash_pressed = True
                        elif event.key == pygame.K_q:
                            ult_pressed = True
                        elif event.key == pygame.K_r:
                            self.world.trigger_pulse_vent()
                elif not self.settings_open and self.state == "PVP":
                    if event.key in (pygame.K_SPACE, pygame.K_LSHIFT):
                        dash_pressed = True
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    # Check Settings sliders first
                    if self.settings_open:
                        sh = self.hud.slider_hit_test(mouse_pos[0], mouse_pos[1])
                        if sh is not None:
                            self.active_slider = sh[0]
                            self.save_data.setdefault("settings", {})[sh[0]] = round(sh[1], 2)
                            self._apply_settings()
                            continue
                    # Check Skill Tree drag start
                    if not self.settings_open and self.state == "MODAL" and self.active_modal == "skills" and self.hud.skill_canvas_rect.collidepoint(mouse_pos):
                        self.hud.skill_dragging = True
                        self.drag_moved = False
                    hit = self.hud.hit_test(mouse_pos[0], mouse_pos[1])
                    if hit is not None:
                        self.hud.spawn_ui_ripple(mouse_pos[0], mouse_pos[1], config.UI_GOLD if hit[0] in ("buy_skill", "upgrade_part", "launch_pvp", "launch_endless", "launch_sovereign_hunt") else config.UI_CYAN)
                        self._handle_action(hit[0], hit[1])
                elif event.button == 3 and not self.settings_open and self.state == "COMBAT":
                    ult_pressed = True
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    self.active_slider = None
                    self.hud.skill_dragging = False
            elif event.type == pygame.MOUSEMOTION:
                if self.active_slider is not None and self.settings_open:
                    sh = self.hud.slider_hit_test(mouse_pos[0], mouse_pos[1])
                    if sh is not None and sh[0] == self.active_slider:
                        self.save_data.setdefault("settings", {})[sh[0]] = round(sh[1], 2)
                        self._apply_settings()
                elif self.hud.skill_dragging and self.state == "MODAL" and self.active_modal == "skills":
                    self.hud.skill_pan_x = max(-1050.0, min(1050.0, self.hud.skill_pan_x + event.rel[0]))
                    self.hud.skill_pan_y = max(-1050.0, min(1050.0, self.hud.skill_pan_y + event.rel[1]))
                    self.drag_moved = True
            elif event.type == pygame.MOUSEWHEEL:
                if not self.settings_open and self.state == "MODAL":
                    if self.active_modal == "skills":
                        self.hud.skill_zoom = max(0.34, min(1.45, self.hud.skill_zoom + event.y * 0.08))
                    elif self.active_modal == "armory":
                        self.hud.relic_scroll = max(0, self.hud.relic_scroll - event.y)

        # Update simulation & camera (paused when Settings overlay is open!)
        self.sound.update(dt)
        sim_dt = 0.0 if self.settings_open else self.cam.step_time(dt)
        if self.state == "TITLE":
            self.world.update(sim_dt, 0.0, 0.0, (0.0, 0.0), False, False, False)
            self.cam.follow(self.world.player.x, self.world.player.y, self.world.player.x, self.world.player.y, dt, lookahead=0.0)
            arena_half = (config.ARENA_HALF_W, config.ARENA_HALF_H)
            wells = self.world.get_gravity_wells()
        elif self.state == "HUB":
            if not self.settings_open:
                hub_firing = pygame.mouse.get_pressed()[0]
                self.hub.update(sim_dt, move_x, move_y, mouse_world, self.renderer, firing=hub_firing)
            self.cam.follow(
                self.hub.player.x, self.hub.player.y,
                self.hub.player.x, self.hub.player.y, dt,
                lookahead=0.0,
                half_w_bound=config.HUB_HALF_W,
                half_h_bound=config.HUB_HALF_H,
            )
            arena_half = (config.HUB_HALF_W, config.HUB_HALF_H)
            wells = self.hub.get_gravity_wells()
        elif self.state == "MODAL":
            self.hub.time_sec += dt
            arena_half = (config.HUB_HALF_W, config.HUB_HALF_H)
            wells = self.hub.get_gravity_wells()
        elif self.state == "PVP_DRAFT":
            self.hub.time_sec += dt
            if not self.settings_open:
                self.pvp_draft.update(sim_dt, self.pvp_cfg, self.pvp_net if self.pvp_cfg.mode != "BOT" else None)
                if self.pvp_draft.phase == "READY":
                    self._launch_pvp_match_from_draft()
            arena_half = (config.HUB_HALF_W, config.HUB_HALF_H)
            wells = self.hub.get_gravity_wells()
        elif self.state == "PVP":
            if not self.settings_open:
                pvp_firing = pygame.mouse.get_pressed()[0] or self.save_data.get("settings", {}).get("auto_fire", False)
                self.pvp_world.update(sim_dt, move_x, move_y, mouse_world, pvp_firing, dash_pressed)
            arena_half = (self.pvp_world.ROOM_HALF_W, self.pvp_world.ROOM_HALF_H) if self.pvp_cfg.bounded_room else (99999.0, 99999.0)
            wells = []
        else:  # COMBAT
            if not self.settings_open:
                firing = pygame.mouse.get_pressed()[0] or self.save_data.get("settings", {}).get("auto_fire", False)
                self.world.update(sim_dt, move_x, move_y, mouse_world, firing, dash_pressed, ult_pressed)

            if self.world.is_open_boss_arena:
                # Grand Open-Space Free-Roam Camera (pan smoothly to Boss during cutscene!)
                if self.world.cutscene_timer > 0.0 and self.world.boss is not None:
                    self.cam.follow(self.world.boss.x, self.world.boss.y, self.world.boss.x, self.world.boss.y, dt, lookahead=0.0, half_w_bound=None, half_h_bound=None)
                else:
                    self.cam.follow(self.world.player.x, self.world.player.y, mouse_world[0], mouse_world[1], dt, lookahead=0.04, half_w_bound=None, half_h_bound=None)
                arena_half = (99999.0, 99999.0)
            else:
                self.cam.follow(
                    self.world.player.x, self.world.player.y,
                    mouse_world[0], mouse_world[1], dt,
                    lookahead=0.035,
                    half_w_bound=config.ARENA_HALF_W,
                    half_h_bound=config.ARENA_HALF_H,
                )
                arena_half = (config.ARENA_HALF_W, config.ARENA_HALF_H)
            wells = self.world.get_gravity_wells()

        if not self.settings_open:
            self.renderer.particles.update(sim_dt)

        # Sync OS cursor visibility: hide ONLY during active combat (always show on drafts, anomalies, mutators, pause, summary)
        show_reticle = (
            self.state == "COMBAT"
            and not self.settings_open
            and not self.world.run_over
            and self.world.pending_draft is None
            and self.world.pending_anomaly is None
            and self.world.pending_mutator is None
            and getattr(self.world, "pending_team_buff", None) is None
            and self.world.cutscene_timer <= 0.0
        )
        pygame.mouse.set_visible(not show_reticle)

        # Render OpenGL HDR Scene + Bloom + Shockwaves + Vector HUD
        self.gl.begin_scene(self.cam, self.time_sec, 0.0, wells, arena_half=arena_half)
        self.renderer.clear_frame()

        if self.state in ("TITLE", "COMBAT"):
            self.world.render(show_reticle=show_reticle)
        elif self.state == "PVP":
            self.pvp_world.render(self.renderer)
        else:
            self.hub.render(self.renderer)

        self.renderer.flush()

        # Draw crisp HUD surface
        if self.state == "TITLE":
            self.hud.draw_title(self.save_data, mouse_pos, self.time_sec)
        elif self.state == "HUB":
            self.hud.draw_hub(self.hub, self.cam, self.save_data, mouse_pos)
        elif self.state == "MODAL" and self.active_modal:
            self.hud.draw_modal(
                self.active_modal, self.save_data, mouse_pos,
                selected_mods=self.selected_modifiers,
                coop_session=self.coop,
                editing_callsign=self.editing_callsign,
                pvp_cfg=self.pvp_cfg,
                pvp_net=self.pvp_net,
                pvp_ban_brush=self.pvp_ban_brush,
                editing_pvp_ip=self.editing_pvp_ip,
            )
        elif self.state == "PVP_DRAFT":
            self.hud.draw_pvp_draft(self.pvp_draft, self.pvp_cfg, self.save_data, mouse_pos)
        elif self.state == "PVP":
            self.hud.draw_pvp_hud(self.pvp_world, self.cam, mouse_pos)
        else:
            self.hud.draw_combat(self.world, self.cam, mouse_pos)

        if self.settings_open:
            self.hud.draw_settings(self.save_data, in_combat=(self.state in ("COMBAT", "PVP")), fullscreen=self.fullscreen, mouse_pos=mouse_pos, world=self.world if self.state == "COMBAT" else None)
        elif self.resume_prompt_open and self.state in ("TITLE", "HUB") and self.save_data.get("active_run"):
            self.hud.draw_resume_prompt(self.save_data, mouse_pos)

        self.hud.draw_warp_drop_cinematic()
        if self.hud.check_hover_changed(mouse_pos[0], mouse_pos[1]):
            self.sound.play("ui_hover", 0.45)
        self.hud.draw_ui_ripples()

        self.gl.finish_and_present(self.cam, self.hud.surface)
        pygame.display.flip()

    def run(self) -> None:
        try:
            while self.running:
                dt = min(0.05, self.clock.tick(config.TARGET_FPS) / 1000.0)
                self.step_frame(dt)
        finally:
            if self.state == "COMBAT" and not self.world.run_over:
                self.world.save_active_run_checkpoint()
            self.coop.stop()
            self.pvp_net.stop()
            config.write_save_data(self.save_data)
            self.gl.release()
            pygame.quit()


def main() -> None:
    StarlockAbyssApp().run()


if __name__ == "__main__":
    main()
