"""Procedural stereo audio & dynamic multi-track BGM synthesizer (numpy + pygame.mixer).

Tracks:
- 'hub':    96 BPM warm atmospheric orbital lounge synthwave
- 'combat': 126 BPM driving cyber-synth combat pulse
- 'boss':   152 BPM grand Terraria/Calamity-inspired bullet-hell boss theme
"""
from __future__ import annotations

import math
import random
import re
from pathlib import Path

import numpy as np
import pygame

SAMPLE_RATE = 44100


def _to_sound(stereo: np.ndarray) -> pygame.mixer.Sound:
    clipped = np.clip(stereo, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    return pygame.sndarray.make_sound(pcm)


def _stereo(mono: np.ndarray, pan: float = 0.0) -> np.ndarray:
    left = mono * math.cos((pan + 1.0) * math.pi * 0.25)
    right = mono * math.sin((pan + 1.0) * math.pi * 0.25)
    return np.column_stack((left, right)).astype(np.float32)


class SoundEngine:
    def __init__(
        self,
        sfx_volume: float = 0.78,
        music_volume: float = 0.55,
        master_volume: float = 0.85,
    ) -> None:
        self.enabled = False
        self.master_volume = master_volume
        self.sfx_volume = sfx_volume
        self.music_volume = music_volume
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.shard_notes: list[pygame.mixer.Sound] = []
        self.bgm_tracks: dict[str, pygame.mixer.Sound] = {}
        self.bgm_playlists: dict[str, list[Path]] = {}
        self.bgm_shuffle_bags: dict[str, list[Path]] = {}
        self.bgm_last_file: dict[str, Path] = {}
        self.current_bgm: str = ""
        self.current_bgm_file: Path | None = None
        self.music_channel: pygame.mixer.Channel | None = None
        self._using_stream: bool = False
        # Non-blocking smooth BGM transition state machine (combat -> boss -> hub -> pvp)
        self._bgm_fade_state: str = "idle"  # 'idle' | 'fading_out' | 'fading_in'
        self._bgm_fade_t: float = 0.0
        self._bgm_fade_dur: float = 0.45
        self._bgm_fade_level: float = 1.0
        self._pending_bgm: str | None = None

        try:
            from src.config import IS_ANDROID
            if not pygame.mixer.get_init():
                pygame.mixer.init(
                    frequency=SAMPLE_RATE,
                    size=-16,
                    channels=2,
                    buffer=1024 if IS_ANDROID else 512,
                )
            pygame.mixer.set_num_channels(28)
            self.enabled = True
            self._synthesize_all()
        except Exception:
            self.enabled = False

    def _synthesize_all(self) -> None:
        # 1. Weapons & combat
        self.sounds["shoot"] = self._make_laser(740.0, 210.0, 0.085, 0.25)
        self.sounds["shoot_hyper"] = self._make_laser(1120.0, 320.0, 0.080, 0.27)
        self.sounds["missile"] = self._make_noise_sweep(0.22, 650.0, 180.0, 0.23)
        self.sounds["lightning"] = self._make_zap(0.14, 0.26)
        self.sounds["laser_fire"] = self._make_laser(560.0, 115.0, 0.30, 0.36)
        self.sounds["laser_charge"] = self._make_whoosh(0.45, 240.0, 1180.0, 0.28)

        # 2. Impacts & kills
        self.sounds["hit"] = self._make_laser(320.0, 140.0, 0.055, 0.20)
        self.sounds["kill"] = self._make_explosion(0.26, 130.0, 0.32)
        self.sounds["kill_heavy"] = self._make_explosion(0.65, 72.0, 0.50)
        self.sounds["player_hit"] = self._make_explosion(0.45, 68.0, 0.52)

        # 3. Dash, Graze, Ult, Boss Cutscene & Phase Transitions
        self.sounds["dash"] = self._make_whoosh(0.18, 220.0, 920.0, 0.32)
        self.sounds["graze"] = self._make_chime(1174.66, 0.22, 0.30)
        self.sounds["nova"] = self._make_nova(0.95, 0.54)
        self.sounds["level_up"] = self._make_chord([293.66, 440.0, 587.33, 880.0], 0.55, 0.35)
        self.sounds["boss_warn"] = self._make_boss_siren(1.15, 0.45)
        self.sounds["boss_phase"] = self._make_nova(1.10, 0.58)
        self.sounds["cutscene_boom"] = self._make_explosion(0.85, 58.0, 0.52)

        # 4. UI, Refit, Skill Tree & Gacha
        self.sounds["ui_hover"] = self._make_chime(740.0, 0.04, 0.08)
        self.sounds["ui_click"] = self._make_chime(880.0, 0.09, 0.22)
        self.sounds["refit_scan"] = self._make_whoosh(0.68, 320.0, 1680.0, 0.30)
        self.sounds["paint_apply"] = self._make_noise_sweep(0.45, 920.0, 420.0, 0.24)
        self.sounds["part_weld"] = self._make_zap(0.32, 0.28)
        self.sounds["skill_select"] = self._make_chime(987.77, 0.08, 0.16)
        self.sounds["skill_unlock"] = self._make_chord([440.0, 554.37, 659.25, 880.0, 1108.73], 0.72, 0.38)
        self.sounds["warp_drop"] = self._make_whoosh(1.05, 160.0, 1540.0, 0.42)
        self.sounds["gacha_spin"] = self._make_whoosh(0.95, 260.0, 1420.0, 0.34)
        self.sounds["gacha_ssr"] = self._make_chord([523.25, 659.25, 783.99, 1046.50, 1318.51], 0.95, 0.46)

        # 5. Ascending D-minor pentatonic chimes for EXP combos
        pentatonic = [587.33, 698.46, 783.99, 880.00, 1046.50, 1174.66, 1396.91, 1567.98]
        self.shard_notes = [self._make_chime(f, 0.14, 0.20) for f in pentatonic]

        # 6. Auto-discover custom Foley SFX (assets/sfx/) and numbered BGM playlists (assets/bgm/) first
        self._load_custom_audio()

        # 7. Synthesize procedural fallback BGM only for moods that have no custom OGG/MP3/WAV tracks
        # (saves startup time and ~40 MB peak RAM on Android 4 GB devices)
        if not self.bgm_playlists.get("hub"):
            self.bgm_tracks["hub"] = self._make_hub_bgm()
        if not self.bgm_playlists.get("combat"):
            self.bgm_tracks["combat"] = self._make_combat_bgm()
        if not self.bgm_playlists.get("boss"):
            self.bgm_tracks["boss"] = self._make_boss_bgm()

    def _load_custom_audio(self) -> None:
        import sys
        from src.config import resource_path

        roots: list[Path] = []
        if getattr(sys, "frozen", False):
            # Prefer external assets/ right beside StarlockAbyss.exe so custom BGM/SFX load instantly
            roots.append(Path(sys.executable).resolve().parent / "assets")
        roots.append(resource_path("assets"))

        seen_bgm: set[Path] = set()
        for root in roots:
            sfx_dir = root / "sfx"
            bgm_dir = root / "bgm"
            if not getattr(sys, "frozen", False):
                try:
                    sfx_dir.mkdir(parents=True, exist_ok=True)
                    bgm_dir.mkdir(parents=True, exist_ok=True)
                except Exception:
                    pass
            for ext in ("*.wav", "*.ogg", "*.mp3"):
                if sfx_dir.is_dir():
                    for fp in sorted(sfx_dir.glob(ext)):
                        try:
                            key = fp.stem.lower()
                            if key not in self.sounds:
                                self.sounds[key] = pygame.mixer.Sound(str(fp))
                        except Exception:
                            pass
                if bgm_dir.is_dir():
                    for fp in sorted(bgm_dir.glob(ext)):
                        r_fp = fp.resolve()
                        if r_fp in seen_bgm:
                            continue
                        seen_bgm.add(r_fp)
                        stem = fp.stem.lower()
                        # Group numbered tracks (e.g. combat_1..3 -> 'combat'; hub_1..3 -> 'hub')
                        group = re.sub(r"[_\-\s]*\d+$", "", stem) or stem
                        self.bgm_playlists.setdefault(group, []).append(fp)
        # Also keep procedural 'pvp' fallback pointing to boss/combat if pvp.wav is absent
        if "pvp" not in self.bgm_tracks and "boss" in self.bgm_tracks:
            self.bgm_tracks["pvp"] = self.bgm_tracks["boss"]

    # -----------------------------------------------------------------------
    # SFX SYNTHESIS
    # -----------------------------------------------------------------------
    def _make_laser(self, f0: float, f1: float, dur: float, gain: float) -> pygame.mixer.Sound:
        t = np.linspace(0.0, dur, int(SAMPLE_RATE * dur), endpoint=False, dtype=np.float32)
        freq = f0 * ((f1 / f0) ** (t / dur))
        phase = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
        wave = np.sin(phase) * 0.65 + np.sign(np.sin(phase * 0.5)) * 0.18
        env = np.exp(-t * (28.0 / max(dur, 0.05)) * 0.12) * (1.0 - np.exp(-t * 400.0))
        return _to_sound(_stereo(wave * env * gain))

    def _make_noise_sweep(self, dur: float, f0: float, f1: float, gain: float) -> pygame.mixer.Sound:
        n = int(SAMPLE_RATE * dur)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        noise = np.random.uniform(-1.0, 1.0, n).astype(np.float32)
        freq = np.linspace(f0, f1, n, dtype=np.float32)
        tone = np.sin(2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE)
        env = np.exp(-t * 10.0) * (1.0 - np.exp(-t * 120.0))
        return _to_sound(_stereo((noise * 0.45 + tone * 0.55) * env * gain))

    def _make_zap(self, dur: float, gain: float) -> pygame.mixer.Sound:
        n = int(SAMPLE_RATE * dur)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        noise = np.random.uniform(-1.0, 1.0, n).astype(np.float32)
        mod = np.sin(2.0 * math.pi * 1900.0 * t + 6.0 * np.sin(2.0 * math.pi * 120.0 * t))
        env = np.exp(-t * 22.0)
        return _to_sound(_stereo((noise * 0.4 + mod * 0.6) * env * gain))

    def _make_explosion(self, dur: float, base_f: float, gain: float) -> pygame.mixer.Sound:
        n = int(SAMPLE_RATE * dur)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        noise = np.random.uniform(-1.0, 1.0, n).astype(np.float32)
        kernel = np.exp(-np.linspace(0.0, 4.0, 18)).astype(np.float32)
        kernel /= kernel.sum()
        rumble = np.convolve(noise, kernel, mode="same")
        sub_f = base_f * np.exp(-t * 3.8)
        sub = np.sin(2.0 * math.pi * np.cumsum(sub_f) / SAMPLE_RATE)
        env = np.exp(-t * (4.2 / max(dur, 0.1)))
        sig = (rumble * 0.55 + sub * 0.65) * env * gain
        return _to_sound(_stereo(sig))

    def _make_whoosh(self, dur: float, f0: float, f1: float, gain: float) -> pygame.mixer.Sound:
        n = int(SAMPLE_RATE * dur)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        freq = np.linspace(f0, f1, n, dtype=np.float32)
        phase = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
        tone = np.sin(phase) * 0.5 + np.sin(phase * 1.5) * 0.25
        noise = np.random.uniform(-1.0, 1.0, n).astype(np.float32) * 0.25
        env = np.sin(math.pi * (t / dur)) ** 1.4
        return _to_sound(_stereo((tone + noise) * env * gain))

    def _make_chime(self, freq: float, dur: float, gain: float) -> pygame.mixer.Sound:
        t = np.linspace(0.0, dur, int(SAMPLE_RATE * dur), endpoint=False, dtype=np.float32)
        wave = np.sin(2.0 * math.pi * freq * t) * 0.72 + np.sin(2.0 * math.pi * freq * 2.0 * t) * 0.28
        env = np.exp(-t * (6.5 / max(dur, 0.05))) * (1.0 - np.exp(-t * 350.0))
        return _to_sound(_stereo(wave * env * gain))

    def _make_chord(self, freqs: list[float], dur: float, gain: float) -> pygame.mixer.Sound:
        t = np.linspace(0.0, dur, int(SAMPLE_RATE * dur), endpoint=False, dtype=np.float32)
        sig = np.zeros_like(t)
        for idx, f in enumerate(freqs):
            delay = idx * 0.04
            dt = np.maximum(0.0, t - delay)
            mask = (t >= delay).astype(np.float32)
            sig += (np.sin(2.0 * math.pi * f * dt) * 0.7 + np.sin(4.0 * math.pi * f * dt) * 0.3) * np.exp(-dt * 3.8) * mask
        sig /= max(1, len(freqs)) * 0.60
        return _to_sound(_stereo(sig * gain))

    def _make_nova(self, dur: float, gain: float) -> pygame.mixer.Sound:
        n = int(SAMPLE_RATE * dur)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        sub_f = 150.0 * np.exp(-t * 2.2) + 32.0
        sub = np.sin(2.0 * math.pi * np.cumsum(sub_f) / SAMPLE_RATE)
        shimmer = np.sin(2.0 * math.pi * (587.33 + 220.0 * np.sin(t * 14.0)) * t) * 0.25
        noise = np.random.uniform(-1.0, 1.0, n).astype(np.float32) * 0.22 * np.exp(-t * 4.5)
        env = np.exp(-t * 2.4) * (1.0 - np.exp(-t * 90.0))
        return _to_sound(_stereo((sub * 0.75 + shimmer + noise) * env * gain))

    def _make_boss_siren(self, dur: float, gain: float) -> pygame.mixer.Sound:
        t = np.linspace(0.0, dur, int(SAMPLE_RATE * dur), endpoint=False, dtype=np.float32)
        f = 105.0 + 62.0 * np.sin(2.0 * math.pi * 2.8 * t)
        phase = 2.0 * math.pi * np.cumsum(f) / SAMPLE_RATE
        sig = np.tanh(np.sin(phase) * 2.6) * 0.65 + np.sin(phase * 0.5) * 0.35
        env = np.sin(math.pi * (t / dur)) ** 0.55
        return _to_sound(_stereo(sig * env * gain))

    # -----------------------------------------------------------------------
    # DYNAMIC MULTI-TRACK BGM SYNTHESIS
    # -----------------------------------------------------------------------
    def _make_hub_bgm(self) -> pygame.mixer.Sound:
        """Warm 96-BPM orbital anchorage ambient synthwave loop (10.0s exact)."""
        bpm = 96.0
        step_dur = (60.0 / bpm) * 0.25
        steps = 64
        dur = steps * step_dur
        n = int(SAMPLE_RATE * dur)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        left = np.zeros(n, dtype=np.float32)
        right = np.zeros(n, dtype=np.float32)

        chords = [
            (146.83, 220.00, 293.66, 349.23),  # Dm7
            (116.54, 174.61, 233.08, 293.66),  # BbMaj7
            (130.81, 196.00, 261.63, 329.63),  # C
            (110.00, 164.81, 220.00, 261.63),  # Am
        ]
        bar_len = n // 4
        for bi, ch in enumerate(chords):
            i0 = bi * bar_len
            i1 = n if bi == 3 else (bi + 1) * bar_len
            bt = t[i0:i1] - t[i0]
            env = np.sin(math.pi * np.clip(bt / max(0.01, (i1 - i0) / SAMPLE_RATE), 0.0, 1.0)) ** 0.35
            for nf in ch:
                left[i0:i1] += np.sin(2.0 * math.pi * nf * bt) * 0.055 * env
                right[i0:i1] += np.sin(2.0 * math.pi * (nf * 1.003) * bt) * 0.055 * env

        # Gentle crystalline bell arpeggio
        arp = [587.33, 440.00, 523.25, 659.25, 587.33, 349.23, 440.00, 523.25]
        step_samples = int(SAMPLE_RATE * step_dur)
        for s in range(0, steps, 4):
            i0 = s * step_samples
            i1 = min(n, i0 + step_samples * 3)
            lt = np.linspace(0.0, (i1 - i0) / SAMPLE_RATE, i1 - i0, endpoint=False, dtype=np.float32)
            af = arp[(s // 4) % len(arp)]
            note = (np.sin(2.0 * math.pi * af * lt) * 0.75 + np.sin(4.0 * math.pi * af * lt) * 0.25) * np.exp(-lt * 4.5) * 0.09
            pan = -0.4 if (s // 4) % 2 == 0 else 0.4
            left[i0:i1] += note * (1.0 - pan * 0.4)
            right[i0:i1] += note * (1.0 + pan * 0.4)

        return _to_sound(np.column_stack((left, right)).astype(np.float32))

    def _make_combat_bgm(self) -> pygame.mixer.Sound:
        """Driving 126-BPM D-minor synthwave combat pulse."""
        bpm = 126.0
        step_dur = (60.0 / bpm) * 0.25
        steps = 64
        dur = steps * step_dur
        n = int(SAMPLE_RATE * dur)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)

        bass_roots = [73.42, 73.42, 58.27, 58.27, 65.41, 65.41, 55.00, 65.41]
        arp_notes = [293.66, 349.23, 440.00, 523.25, 587.33, 523.25, 440.00, 349.23]
        left = np.zeros(n, dtype=np.float32)
        right = np.zeros(n, dtype=np.float32)
        step_samples = int(SAMPLE_RATE * step_dur)

        for s in range(steps):
            i0 = s * step_samples
            i1 = min(n, i0 + step_samples)
            lt = np.linspace(0.0, (i1 - i0) / SAMPLE_RATE, i1 - i0, endpoint=False, dtype=np.float32)
            bar_idx = (s // 8) % len(bass_roots)
            bf = bass_roots[bar_idx]

            b_env = np.exp(-lt * 13.0) * (1.0 - np.exp(-lt * 250.0))
            bass = (np.sin(2.0 * math.pi * bf * lt) * 0.68 + np.sin(4.0 * math.pi * bf * lt) * 0.32) * b_env * 0.23
            left[i0:i1] += bass
            right[i0:i1] += bass

            if s % 4 == 0:
                kf = 120.0 * np.exp(-lt * 26.0) + 42.0
                kick = np.sin(2.0 * math.pi * np.cumsum(kf) / SAMPLE_RATE) * np.exp(-lt * 16.0) * 0.28
                left[i0:i1] += kick
                right[i0:i1] += kick
            if s % 8 == 4:
                snare = np.random.uniform(-1.0, 1.0, i1 - i0).astype(np.float32) * np.exp(-lt * 24.0) * 0.14
                left[i0:i1] += snare
                right[i0:i1] += snare
            if s % 2 == 0:
                af = arp_notes[(s // 2) % len(arp_notes)]
                if bar_idx in (2, 3):
                    af *= 0.94387
                a_env = np.exp(-lt * 9.5) * (1.0 - np.exp(-lt * 180.0))
                arp = (np.sin(2.0 * math.pi * af * lt) * 0.7 + np.sin(4.0 * math.pi * af * lt) * 0.25) * a_env * 0.11
                pan = -0.35 if (s // 2) % 2 == 0 else 0.35
                left[i0:i1] += arp * (1.0 - pan * 0.4)
                right[i0:i1] += arp * (1.0 + pan * 0.4)

        pad_l = np.sin(2.0 * math.pi * 146.83 * t) * 0.05 + np.sin(2.0 * math.pi * 220.00 * t) * 0.04
        pad_r = np.sin(2.0 * math.pi * 147.20 * t) * 0.05 + np.sin(2.0 * math.pi * 219.60 * t) * 0.04
        left += pad_l
        right += pad_r
        return _to_sound(np.column_stack((left, right)).astype(np.float32))

    def _make_boss_bgm(self) -> pygame.mixer.Sound:
        """GRAND 152-BPM Terraria/Calamity-inspired Bullet-Hell Boss Battle Theme (128 steps)."""
        bpm = 152.0
        step_dur = (60.0 / bpm) * 0.25  # 16th note
        steps = 128  # 8 full bars (~12.6 seconds seamless epic loop)
        dur = steps * step_dur
        n = int(SAMPLE_RATE * dur)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)

        left = np.zeros(n, dtype=np.float32)
        right = np.zeros(n, dtype=np.float32)
        step_samples = int(SAMPLE_RATE * step_dur)

        # Dramatic E-harmonic-minor boss progression: Em -> C -> Am -> B7 -> Em -> G -> C -> B7
        bass_bars = [82.41, 65.41, 55.00, 61.74, 82.41, 98.00, 65.41, 61.74]
        # Soaring heroic/gothic synth lead melody (32 eighth-note motifs across 8 bars)
        lead_seq = [
            659.25, 0, 783.99, 659.25, 987.77, 0, 880.00, 783.99,
            783.99, 0, 659.25, 523.25, 659.25, 783.99, 880.00, 0,
            880.00, 0, 987.77, 880.00, 783.99, 659.25, 587.33, 659.25,
            622.25, 0, 739.99, 987.77, 1244.51, 0, 987.77, 739.99,
            1318.51, 0, 1174.66, 987.77, 1174.66, 0, 987.77, 783.99,
            987.77, 0, 1174.66, 1318.51, 1479.98, 0, 1318.51, 987.77,
            1046.50, 0, 987.77, 880.00, 783.99, 880.00, 987.77, 1046.50,
            1244.51, 1174.66, 987.77, 739.99, 987.77, 1244.51, 1479.98, 0,
        ]
        arp_em = [329.63, 392.00, 493.88, 659.25, 493.88, 392.00]

        for s in range(steps):
            i0 = s * step_samples
            i1 = min(n, i0 + step_samples)
            lt = np.linspace(0.0, (i1 - i0) / SAMPLE_RATE, i1 - i0, endpoint=False, dtype=np.float32)
            bar = (s // 16) % len(bass_bars)
            bf = bass_bars[bar]

            # 1. Aggressive double-time octave bass (saturated saw)
            oct_mul = 2.0 if (s % 2 == 1) else 1.0
            ph = 2.0 * math.pi * (bf * oct_mul) * lt
            b_wave = np.tanh((np.sin(ph) + 0.5 * np.sin(2.0 * ph) + 0.3 * np.sin(3.0 * ph)) * 1.8)
            b_env = np.exp(-lt * 15.0) * (1.0 - np.exp(-lt * 320.0))
            bass = b_wave * b_env * 0.24
            left[i0:i1] += bass
            right[i0:i1] += bass

            # 2. Relentless boss percussion: double kick + punchy snare + crisp 16th hi-hats
            if s % 4 == 0 or s % 16 in (10, 14):
                kf = 145.0 * np.exp(-lt * 32.0) + 44.0
                kick = np.sin(2.0 * math.pi * np.cumsum(kf) / SAMPLE_RATE) * np.exp(-lt * 18.0) * 0.30
                left[i0:i1] += kick
                right[i0:i1] += kick
            if s % 8 == 4:
                sn = (np.random.uniform(-1.0, 1.0, i1 - i0).astype(np.float32) * 0.7 + np.sin(2.0 * math.pi * 195.0 * lt) * 0.3) * np.exp(-lt * 20.0) * 0.22
                left[i0:i1] += sn
                right[i0:i1] += sn
            if s % 2 == 1:
                hh = np.random.uniform(-1.0, 1.0, i1 - i0).astype(np.float32) * np.exp(-lt * 55.0) * 0.08
                left[i0:i1] += hh * 0.85
                right[i0:i1] += hh * 1.15

            # 3. Hyper-fast bullet-hell arpeggio
            af = arp_em[s % len(arp_em)] * (1.0 if bar != 3 and bar != 7 else 0.94387)
            a_env = np.exp(-lt * 14.0) * (1.0 - np.exp(-lt * 280.0))
            arp = np.tanh(np.sin(2.0 * math.pi * af * lt) * 1.5) * a_env * 0.085
            pan = -0.5 if s % 2 == 0 else 0.5
            left[i0:i1] += arp * (1.0 - pan * 0.45)
            right[i0:i1] += arp * (1.0 + pan * 0.45)

            # 4. Soaring Gothic/Cyber Synth Lead (8th notes)
            if s % 2 == 0:
                lf = lead_seq[(s // 2) % len(lead_seq)]
                if lf > 0:
                    i2 = min(n, i0 + step_samples * 2)
                    lt2 = np.linspace(0.0, (i2 - i0) / SAMPLE_RATE, i2 - i0, endpoint=False, dtype=np.float32)
                    vib = 1.0 + 0.008 * np.sin(2.0 * math.pi * 6.5 * lt2)
                    lph = 2.0 * math.pi * np.cumsum(lf * vib) / SAMPLE_RATE
                    lead = np.tanh((np.sin(lph) * 0.7 + np.sin(2.0 * lph) * 0.45 + np.sin(3.0 * lph) * 0.2) * 1.6)
                    l_env = np.exp(-lt2 * 3.2) * (1.0 - np.exp(-lt2 * 180.0))
                    left[i0:i2] += lead * l_env * 0.14
                    right[i0:i2] += lead * l_env * 0.14

        # Orchestral choir/string power pad underneath
        pad = (np.sin(2.0 * math.pi * 164.81 * t) * 0.055 + np.sin(2.0 * math.pi * 246.94 * t) * 0.045)
        left += pad
        right += pad * 0.98
        return _to_sound(np.column_stack((left, right)).astype(np.float32))

    # -----------------------------------------------------------------------
    # PLAYBACK CONTROLS
    # -----------------------------------------------------------------------
    def start_music(self, track: str = "combat") -> None:
        self.set_bgm(track)

    def _pick_next_bgm_file(self, track: str) -> Path | None:
        files = self.bgm_playlists.get(track)
        if not files:
            return None
        if len(files) == 1:
            return files[0]
        bag = self.bgm_shuffle_bags.get(track)
        if not bag:
            bag = list(files)
            random.shuffle(bag)
            last = self.bgm_last_file.get(track)
            if last is not None and len(bag) > 1 and bag[0] == last:
                bag.append(bag.pop(0))
            self.bgm_shuffle_bags[track] = bag
        chosen = bag.pop(0)
        self.bgm_last_file[track] = chosen
        return chosen

    def _start_track_now(self, track: str, fade_in_sec: float = 0.60) -> None:
        self.current_bgm = track
        fp = self._pick_next_bgm_file(track)
        if fp is not None:
            if self.music_channel is not None:
                self.music_channel.stop()
                self.music_channel = None
            try:
                pygame.mixer.music.load(str(fp))
                # Loop single-track playlists (boss, pvp); play once for multi-track shuffle playlists (hub_1..3, combat_1..3)
                loops = -1 if len(self.bgm_playlists.get(track, [])) <= 1 else 0
                pygame.mixer.music.set_volume(0.0)
                pygame.mixer.music.play(loops=loops)
                self._using_stream = True
                self.current_bgm_file = fp
                self._bgm_fade_state = "fading_in"
                self._bgm_fade_t = 0.0
                self._bgm_fade_dur = max(0.15, fade_in_sec)
                self._bgm_fade_level = 0.0
                return
            except Exception:
                self._using_stream = False
                self.current_bgm_file = None
        # Procedural fallback when no custom file exists for this category
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass
        self._using_stream = False
        self.current_bgm_file = None
        snd = self.bgm_tracks.get(track) or self.bgm_tracks.get("combat")
        if snd is not None:
            if self.music_channel is not None:
                self.music_channel.stop()
            self.music_channel = snd.play(loops=-1)
            self._bgm_fade_state = "fading_in"
            self._bgm_fade_t = 0.0
            self._bgm_fade_dur = max(0.15, fade_in_sec)
            self._bgm_fade_level = 0.0
            self._apply_music_vol()

    def set_bgm(self, track: str, transition_sec: float = 0.45) -> None:
        if not self.enabled:
            return
        if track not in self.bgm_playlists and track not in self.bgm_tracks:
            return
        # Already playing or transitioning into this track
        if self._pending_bgm == track:
            return
        is_playing = (pygame.mixer.music.get_busy() if self._using_stream else (self.music_channel is not None and self.music_channel.get_busy()))
        if self.current_bgm == track and self._pending_bgm is None and is_playing:
            return
        if not is_playing or not self.current_bgm:
            self._pending_bgm = None
            self._start_track_now(track, fade_in_sec=0.55)
            return
        # Smooth non-blocking fade-out of current track -> fade-in of target track
        self._pending_bgm = track
        self._bgm_fade_state = "fading_out"
        self._bgm_fade_t = 0.0
        self._bgm_fade_dur = max(0.15, transition_sec)

    def update(self, dt: float) -> None:
        """Advance smooth BGM fade transitions and auto-shuffle next numbered track when current track ends.""" 
        if not self.enabled:
            return
        dt = max(0.0, min(0.10, float(dt)))
        if self._bgm_fade_state == "fading_out":
            self._bgm_fade_t += dt
            frac = min(1.0, self._bgm_fade_t / max(0.05, self._bgm_fade_dur))
            self._bgm_fade_level = max(0.0, 1.0 - frac)
            self._apply_music_vol()
            if frac >= 1.0:
                nxt = self._pending_bgm
                self._pending_bgm = None
                if nxt:
                    self._start_track_now(nxt, fade_in_sec=0.60)
                else:
                    self._bgm_fade_state = "idle"
        elif self._bgm_fade_state == "fading_in":
            self._bgm_fade_t += dt
            frac = min(1.0, self._bgm_fade_t / max(0.05, self._bgm_fade_dur))
            self._bgm_fade_level = frac
            self._apply_music_vol()
            if frac >= 1.0:
                self._bgm_fade_state = "idle"
                self._bgm_fade_level = 1.0
                self._apply_music_vol()
        else:
            # Auto-shuffle to the next numbered track smoothly when the current track finishes
            if self._using_stream and self.current_bgm and len(self.bgm_playlists.get(self.current_bgm, [])) > 1:
                if not pygame.mixer.music.get_busy():
                    self._start_track_now(self.current_bgm, fade_in_sec=0.65)

    def _apply_music_vol(self) -> None:
        vol = max(0.0, min(1.0, self.music_volume * self.master_volume * self._bgm_fade_level))
        if self._using_stream:
            try:
                pygame.mixer.music.set_volume(vol)
            except Exception:
                pass
        elif self.music_channel is not None:
            self.music_channel.set_volume(vol)

    def set_volumes(self, sfx_vol: float, music_vol: float, master_vol: float | None = None) -> None:
        self.sfx_volume = max(0.0, min(1.0, sfx_vol))
        self.music_volume = max(0.0, min(1.0, music_vol))
        if master_vol is not None:
            self.master_volume = max(0.0, min(1.0, master_vol))
        self._apply_music_vol()

    def play(self, name: str, volume: float = 1.0) -> None:
        eff = self.sfx_volume * self.master_volume
        if not self.enabled or eff <= 0.001:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            ch = snd.play()
            if ch is not None:
                ch.set_volume(min(1.0, volume * eff))

    def play_shard(self, combo: int) -> None:
        eff = self.sfx_volume * self.master_volume
        if not self.enabled or not self.shard_notes or eff <= 0.001:
            return
        idx = min(len(self.shard_notes) - 1, max(0, combo // 2))
        ch = self.shard_notes[idx].play()
        if ch is not None:
            ch.set_volume(0.80 * eff)
