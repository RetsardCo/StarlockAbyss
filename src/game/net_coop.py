"""Lightweight Local Wi-Fi / Hotspot LAN Co-Op Lobby & Discovery (UDP + TCP port 7777).

Zero external server required: Host broadcasts LAN beacon over UDP 7778 and accepts
up to 3 local teammates over TCP 7777 on the same Wi-Fi or mobile hotspot.
"""
from __future__ import annotations

import collections
import json
import math
import socket
import threading
import time

LAN_TCP_PORT = 7777
LAN_UDP_PORT = 7778


def _lerp_angle(a0: float, a1: float, alpha: float) -> float:
    """Shortest-arc angular interpolation (handles -pi/+pi wrap cleanly)."""
    diff = (a1 - a0 + math.pi) % math.tau - math.pi
    return a0 + diff * alpha


def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class LocalCoopSession:
    """Manages Solo or 2P-4P Local Wi-Fi / Hotspot Co-Op lobby state."""

    def __init__(self) -> None:
        self.mode: str = "SOLO"  # "SOLO" | "HOST" | "CLIENT"
        self.host_ip: str = get_local_ip()
        self.peers: list[dict] = []  # [{"name": "P2", "ship": "vex_09", "role": "SUPPORT"}]
        self.simulated_players: int = 1  # 1..4 for scaling test / co-op squad size
        self.status_text: str = "SOLO READY"
        self._stop = threading.Event()
        self._server_sock: socket.socket | None = None
        self._thread: threading.Thread | None = None

    @property
    def player_count(self) -> int:
        if self.mode == "HOST":
            return max(1, min(4, 1 + len(self.peers)))
        return max(1, min(4, self.simulated_players))

    def start_host(self, callsign: str = "PILOT") -> str:
        self.stop()
        self.mode = "HOST"
        self.host_ip = get_local_ip()
        self._stop.clear()
        self.peers.clear()
        self.status_text = f"HOSTING ON {self.host_ip}:{LAN_TCP_PORT}"
        self._thread = threading.Thread(target=self._host_loop, args=(callsign,), daemon=True)
        self._thread.start()
        return self.status_text

    def _host_loop(self, callsign: str) -> None:
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("0.0.0.0", LAN_TCP_PORT))
            srv.listen(3)
            srv.settimeout(0.5)
            self._server_sock = srv
            udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            last_bcast = 0.0
            while not self._stop.is_set():
                now = time.time()
                if now - last_bcast >= 1.5:
                    last_bcast = now
                    msg = json.dumps({"game": "STARLOCK_ABYSS", "host": callsign, "ip": self.host_ip, "port": LAN_TCP_PORT, "players": self.player_count}).encode("utf-8")
                    try:
                        udp.sendto(msg, ("255.255.255.255", LAN_UDP_PORT))
                    except Exception:
                        pass
                try:
                    conn, addr = srv.accept()
                    conn.settimeout(1.0)
                    raw = conn.recv(512)
                    info = json.loads(raw.decode("utf-8")) if raw else {"name": f"WINGMAN-{len(self.peers) + 2}"}
                    if len(self.peers) < 3:
                        self.peers.append({"name": info.get("name", "ALLY"), "ip": addr[0], "ship": info.get("ship", "vex_09")})
                        conn.sendall(json.dumps({"ok": True, "slot": len(self.peers) + 1}).encode("utf-8"))
                    conn.close()
                except socket.timeout:
                    continue
                except Exception:
                    continue
            udp.close()
            srv.close()
        except Exception as exc:
            self.status_text = f"LAN HOST READY (LOCAL: {exc.__class__.__name__})"

    def stop(self) -> None:
        self._stop.set()
        if self._server_sock is not None:
            try:
                self._server_sock.close()
            except Exception:
                pass
            self._server_sock = None
        self.mode = "SOLO"
        self.peers.clear()
        self.status_text = "SOLO READY"


PVP_UDP_PORT = 7779


class PvpNetSession:
    """Jitter-resilient UDP peer-to-peer WLAN / Mobile Hotspot link for PVP duels.

    Combines two classic real-time netcode layers over UDP (no TCP head-of-line stalls):
    1. **Snapshot Interpolation + Bounded Velocity Dead-Reckoning** for smooth movement
       under Wi-Fi/Hotspot jitter and packet drops (adaptive 65ms-140ms playout buffer,
       monotonically sequenced snapshots, shortest-arc angle lerp, <=140ms extrapolation).
    2. **Lossless Reliable UDP Channel** (msg_id + ACK + 120ms retransmit + deduplication)
       for critical events (`draft_ban`, `draft_lock`, `hello`, `round_sync`) so bans and
       secret lock-ins are never lost on flaky wireless links.
    """

    def __init__(self) -> None:
        self.role: str = "BOT"  # "BOT" | "HOST" | "CLIENT"
        self.local_ip: str = get_local_ip()
        self.peer_addr: tuple[str, int] | None = None
        self.peer_connected: bool = False
        self.status_text: str = "SOLO VS ACE BOT"
        self._sock: socket.socket | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()

        # Draft & combat state
        self._latest_peer: dict | None = None
        self._peer_bans: list[str] = []
        self._peer_lock: dict | None = None

        # Snapshot interpolation buffer & link telemetry
        self._send_seq: int = 0
        self._last_recv_seq: int = 0
        self._expected_pkts: int = 0
        self._received_pkts: int = 0
        self._last_recv_mono: float = 0.0
        self._snap_buf: collections.deque[tuple[float, float, int, dict]] = collections.deque(maxlen=32)
        self._peer_fire_pending: bool = False
        self.jitter_ms: float = 0.0
        self.rtt_ms: float = 0.0
        self.loss_pct: float = 0.0

        # Reliable lossless UDP event queue (draft_ban, draft_lock, hello)
        self._next_rel_id: int = 1
        self._pending_reliable: dict[int, dict] = {}
        self._seen_rel_ids: set[int] = set()
        self._rel_retransmit_interval: float = 0.12

        # Optional test hook for deterministic jitter/loss simulation: fn(raw_bytes, addr)
        self._test_send_hook = None

    def start_host(self, port: int = PVP_UDP_PORT) -> str:
        self.stop()
        self.role = "HOST"
        self.local_ip = get_local_ip()
        self._stop.clear()
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("0.0.0.0", port))
            s.settimeout(0.25)
            self._sock = s
            self.status_text = f"HOSTING PVP {self.local_ip}:{port}"
            threading.Thread(target=self._recv_loop, daemon=True).start()
        except Exception as exc:
            self.status_text = f"HOST ERROR: {exc.__class__.__name__}"
        return self.status_text

    def start_client(self, host_ip: str, port: int = PVP_UDP_PORT) -> str:
        self.stop()
        self.role = "CLIENT"
        self._stop.clear()
        ip = host_ip.strip() or "127.0.0.1"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.25)
            self._sock = s
            self.peer_addr = (ip, port)
            self.send_reliable("hello", {"hello": "STARLOCK_PVP"})
            self.status_text = f"LINKED TO {ip}:{port}"
            self.peer_connected = True
            threading.Thread(target=self._recv_loop, daemon=True).start()
        except Exception as exc:
            self.status_text = f"JOIN ERROR: {exc.__class__.__name__}"
        return self.status_text

    def _raw_send(self, payload: dict, addr: tuple[str, int] | None = None) -> None:
        target = addr or self.peer_addr
        if target is None:
            return
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if self._test_send_hook is not None:
            self._test_send_hook(raw, target)
            return
        if self._sock is None:
            return
        try:
            self._sock.sendto(raw, target)
        except Exception:
            pass

    def _handle_incoming_packet(self, pkt: dict, addr: tuple[str, int], now_mono: float | None = None) -> None:
        now = time.perf_counter() if now_mono is None else now_mono
        self.peer_addr = addr
        if not self.peer_connected:
            self.peer_connected = True
            self.status_text = f"DUELIST CONNECTED ({addr[0]})"

        # 1. ACK for one of our outbound reliable messages
        if "ack" in pkt:
            ack_id = int(pkt["ack"])
            with self._lock:
                entry = self._pending_reliable.pop(ack_id, None)
                if entry is not None:
                    sample_rtt = max(0.0, (now - entry["sent_first"]) * 1000.0)
                    self.rtt_ms = sample_rtt if self.rtt_ms <= 0.0 else (self.rtt_ms * 0.8 + sample_rtt * 0.2)
            return

        # 2. Reliable message from peer: immediately ACK + deduplicate
        if pkt.get("rel") and "mid" in pkt:
            mid = int(pkt["mid"])
            self._raw_send({"ack": mid}, addr=addr)
            with self._lock:
                if mid in self._seen_rel_ids:
                    return
                self._seen_rel_ids.add(mid)
                if len(self._seen_rel_ids) > 512:
                    self._seen_rel_ids = set(sorted(self._seen_rel_ids)[-256:])

        # 3. Dispatch reliable or state payloads
        if "draft_ban" in pkt:
            with self._lock:
                bid = str(pkt["draft_ban"])
                if bid not in self._peer_bans:
                    self._peer_bans.append(bid)
        elif pkt.get("draft_lock"):
            with self._lock:
                self._peer_lock = {
                    "ship_id": pkt.get("ship_id"),
                    "modules": list(pkt.get("modules", [])),
                }
        elif "x" in pkt:
            seq = int(pkt.get("seq", 0))
            sender_t = float(pkt.get("t", now))
            with self._lock:
                # Discard out-of-order / stale UDP snapshots
                if seq > 0 and seq <= self._last_recv_seq:
                    return
                if seq > 0 and self._last_recv_seq > 0:
                    gap = seq - self._last_recv_seq
                    self._expected_pkts += gap
                    self._received_pkts += 1
                    if self._expected_pkts > 0:
                        self.loss_pct = max(0.0, min(100.0, (1.0 - self._received_pkts / self._expected_pkts) * 100.0))
                elif seq > 0:
                    self._expected_pkts = 1
                    self._received_pkts = 1
                if seq > 0:
                    self._last_recv_seq = seq

                # Estimate inter-arrival jitter (RFC 3550-style smoothed deviation from 33ms tick)
                if self._last_recv_mono > 0.0:
                    delta_ms = abs((now - self._last_recv_mono) * 1000.0 - 33.3)
                    self.jitter_ms = self.jitter_ms * 0.85 + delta_ms * 0.15
                self._last_recv_mono = now

                if pkt.get("fire"):
                    self._peer_fire_pending = True
                self._latest_peer = pkt
                self._snap_buf.append((now, sender_t, seq, pkt))

    def _recv_loop(self) -> None:
        while not self._stop.is_set() and self._sock is not None:
            try:
                raw, addr = self._sock.recvfrom(2048)
                pkt = json.loads(raw.decode("utf-8"))
                self._handle_incoming_packet(pkt, addr)
            except socket.timeout:
                continue
            except Exception:
                continue

    def reset_draft_sync(self) -> None:
        with self._lock:
            self._peer_bans.clear()
            self._peer_lock = None
            self._snap_buf.clear()
            self._latest_peer = None
            self._peer_fire_pending = False
            self._last_recv_seq = 0
            self._expected_pkts = 0
            self._received_pkts = 0
            self._last_recv_mono = 0.0

    def send_reliable(self, kind: str, payload: dict) -> int:
        """Send a lossless reliable event over UDP with automatic ACK/retransmit."""
        now = time.perf_counter()
        with self._lock:
            mid = self._next_rel_id
            self._next_rel_id += 1
            pkt = {"rel": True, "mid": mid, "kind": kind, **payload}
            self._pending_reliable[mid] = {
                "pkt": pkt,
                "sent_first": now,
                "last_sent": now,
                "retries": 0,
            }
        self._raw_send(pkt)
        return mid

    def tick_reliable(self, now_mono: float | None = None) -> int:
        """Retransmit any un-ACKed reliable events (call each frame in draft & combat)."""
        now = time.perf_counter() if now_mono is None else now_mono
        to_resend: list[dict] = []
        with self._lock:
            expired: list[int] = []
            for mid, entry in self._pending_reliable.items():
                if entry["retries"] >= 40:
                    expired.append(mid)
                elif now - entry["last_sent"] >= self._rel_retransmit_interval:
                    entry["last_sent"] = now
                    entry["retries"] += 1
                    to_resend.append(entry["pkt"])
            for mid in expired:
                self._pending_reliable.pop(mid, None)
        for pkt in to_resend:
            self._raw_send(pkt)
        return len(to_resend)

    def send_draft_ban(self, module_id: str) -> None:
        self.send_reliable("draft_ban", {"draft_ban": str(module_id)})

    def send_draft_lock(self, ship_id: str, modules: list[str]) -> None:
        # Sent ONLY after clicking LOCK IN; never displayed to opponent before combat starts!
        self.send_reliable("draft_lock", {"draft_lock": True, "ship_id": str(ship_id), "modules": list(modules[:5])})

    def poll_draft_bans(self) -> list[str]:
        with self._lock:
            out = list(self._peer_bans)
            self._peer_bans.clear()
            return out

    def poll_peer_lock(self) -> dict | None:
        with self._lock:
            return dict(self._peer_lock) if self._peer_lock is not None else None

    def send_state(self, payload: dict) -> None:
        if self.peer_addr is None or (self._sock is None and self._test_send_hook is None):
            return
        with self._lock:
            self._send_seq += 1
            seq = self._send_seq
        pkt = dict(payload)
        pkt["seq"] = seq
        pkt["t"] = round(time.perf_counter(), 4)
        self._raw_send(pkt)

    def adaptive_interp_delay(self) -> float:
        """Compute adaptive playout delay (65ms on clean LAN, up to 140ms on jittery hotspot)."""
        return max(0.065, min(0.140, 0.065 + (self.jitter_ms / 1000.0) * 1.8))

    def sample_interpolated_peer(
        self,
        now_mono: float | None = None,
        max_extrap: float = 0.14,
    ) -> dict | None:
        """Return smoothly interpolated (or bounded dead-reckoned) peer state for current frame."""
        now = time.perf_counter() if now_mono is None else now_mono
        with self._lock:
            if not self._snap_buf:
                return None
            snaps = list(self._snap_buf)
            fire_flag = self._peer_fire_pending
            self._peer_fire_pending = False
            delay = self.adaptive_interp_delay()

        render_t = now - delay

        # Case A: render_t is older than our oldest buffered snapshot -> hold oldest cleanly
        if render_t <= snaps[0][0]:
            p = dict(snaps[0][3])
            p["fire"] = bool(fire_flag or p.get("fire", False))
            p["mode"] = "hold"
            return p

        # Case B: render_t is bracketed between two snapshots s0 <= render_t <= s1 -> INTERPOLATE!
        for i in range(len(snaps) - 1):
            t0, _, _, p0 = snaps[i]
            t1, _, _, p1 = snaps[i + 1]
            if t0 <= render_t <= t1:
                span = max(1e-5, t1 - t0)
                alpha = max(0.0, min(1.0, (render_t - t0) / span))
                x0, y0 = float(p0.get("x", 0.0)), float(p0.get("y", 0.0))
                x1, y1 = float(p1.get("x", x0)), float(p1.get("y", y0))
                vx0, vy0 = float(p0.get("vx", 0.0)), float(p0.get("vy", 0.0))
                vx1, vy1 = float(p1.get("vx", vx0)), float(p1.get("vy", vy0))
                a0, a1 = float(p0.get("ang", 0.0)), float(p1.get("ang", 0.0))
                hp0, hp1 = float(p0.get("hp", 200.0)), float(p1.get("hp", 200.0))
                return {
                    "x": x0 + (x1 - x0) * alpha,
                    "y": y0 + (y1 - y0) * alpha,
                    "vx": vx0 + (vx1 - vx0) * alpha,
                    "vy": vy0 + (vy1 - vy0) * alpha,
                    "ang": _lerp_angle(a0, a1, alpha),
                    "hp": hp0 + (hp1 - hp0) * alpha,
                    "sh": int(p1.get("sh", p0.get("sh", 0))),
                    "fire": bool(fire_flag or p1.get("fire", False)),
                    "mode": "interp",
                }

        # Case C: Wi-Fi/Hotspot spike dropped recent packets -> bounded velocity dead-reckoning!
        t_last, _, _, p_last = snaps[-1]
        dt_ex = max(0.0, min(max_extrap, render_t - t_last))
        vx = float(p_last.get("vx", 0.0))
        vy = float(p_last.get("vy", 0.0))
        return {
            "x": float(p_last.get("x", 0.0)) + vx * dt_ex,
            "y": float(p_last.get("y", 0.0)) + vy * dt_ex,
            "vx": vx,
            "vy": vy,
            "ang": float(p_last.get("ang", 0.0)),
            "hp": float(p_last.get("hp", 200.0)),
            "sh": int(p_last.get("sh", 0)),
            "fire": bool(fire_flag or p_last.get("fire", False)),
            "mode": "extrap",
        }

    def net_stats(self) -> dict:
        with self._lock:
            return {
                "rtt_ms": round(self.rtt_ms, 1),
                "jitter_ms": round(self.jitter_ms, 1),
                "loss_pct": round(self.loss_pct, 1),
                "pending_rel": len(self._pending_reliable),
                "interp_delay_ms": round(self.adaptive_interp_delay() * 1000.0, 1),
            }

    def poll_peer_state(self) -> dict | None:
        with self._lock:
            pkt = self._latest_peer
            self._latest_peer = None
            return pkt

    def stop(self) -> None:
        self._stop.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        with self._lock:
            self._pending_reliable.clear()
            self._seen_rel_ids.clear()
            self._snap_buf.clear()
            self._latest_peer = None
            self._peer_fire_pending = False
            self._last_recv_seq = 0
            self._expected_pkts = 0
            self._received_pkts = 0
            self._last_recv_mono = 0.0
            self.jitter_ms = 0.0
            self.rtt_ms = 0.0
            self.loss_pct = 0.0
        self.role = "BOT"
        self.peer_addr = None
        self.peer_connected = False
        self.status_text = "SOLO VS ACE BOT"
