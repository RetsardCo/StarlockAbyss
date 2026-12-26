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
COOP_GAME_UDP_PORT = 7780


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


class CoopPeerTrack:
    """Per-teammate adaptive snapshot interpolation buffer + jitter/loss tracker for 2P-4P Co-Op."""

    def __init__(self, slot: int, name: str = "ALLY", ship_id: str = "vex_09", addr: tuple[str, int] | None = None) -> None:
        self.slot = slot
        self.name = name
        self.ship_id = ship_id
        self.addr = addr
        self.last_recv_seq: int = 0
        self.expected_pkts: int = 0
        self.received_pkts: int = 0
        self.last_recv_mono: float = 0.0
        self.snap_buf: collections.deque[tuple[float, float, int, dict]] = collections.deque(maxlen=32)
        self.latest_raw: dict | None = None
        self.fire_pending: bool = False
        self.jitter_ms: float = 0.0
        self.loss_pct: float = 0.0

    def push_snapshot(self, pkt: dict, now: float) -> bool:
        seq = int(pkt.get("seq", 0))
        if seq > 0 and seq <= self.last_recv_seq:
            return False  # Discard stale / out-of-order UDP packet
        if seq > 0 and self.last_recv_seq > 0:
            self.expected_pkts += (seq - self.last_recv_seq)
            self.received_pkts += 1
            self.loss_pct = max(0.0, min(100.0, (1.0 - self.received_pkts / self.expected_pkts) * 100.0))
        elif seq > 0:
            self.expected_pkts = 1
            self.received_pkts = 1
        if seq > 0:
            self.last_recv_seq = seq
        if self.last_recv_mono > 0.0:
            delta_ms = abs((now - self.last_recv_mono) * 1000.0 - 33.3)
            self.jitter_ms = self.jitter_ms * 0.85 + delta_ms * 0.15
        self.last_recv_mono = now
        if pkt.get("ship"):
            self.ship_id = str(pkt["ship"])
        if pkt.get("name"):
            self.name = str(pkt["name"])
        if pkt.get("fire"):
            self.fire_pending = True
        self.latest_raw = pkt
        self.snap_buf.append((now, float(pkt.get("t", now)), seq, pkt))
        return True

    def adaptive_delay(self) -> float:
        return max(0.065, min(0.140, 0.065 + (self.jitter_ms / 1000.0) * 1.8))

    def sample(self, now: float, max_extrap: float = 0.14) -> dict | None:
        if not self.snap_buf:
            return None
        snaps = list(self.snap_buf)
        fire_flag = self.fire_pending
        self.fire_pending = False
        render_t = now - self.adaptive_delay()

        if render_t <= snaps[0][0]:
            p = dict(snaps[0][3])
            p["fire"] = bool(fire_flag or p.get("fire", False))
            p["ship_id"] = self.ship_id
            p["name"] = self.name
            p["mode"] = "hold"
            return p

        for i in range(len(snaps) - 1):
            t0, _, _, p0 = snaps[i]
            t1, _, _, p1 = snaps[i + 1]
            if t0 <= render_t <= t1:
                a = max(0.0, min(1.0, (render_t - t0) / max(1e-5, t1 - t0)))
                x0, y0 = float(p0.get("x", 0.0)), float(p0.get("y", 0.0))
                x1, y1 = float(p1.get("x", x0)), float(p1.get("y", y0))
                vx0, vy0 = float(p0.get("vx", 0.0)), float(p0.get("vy", 0.0))
                vx1, vy1 = float(p1.get("vx", vx0)), float(p1.get("vy", vy0))
                a0, a1 = float(p0.get("ang", 0.0)), float(p1.get("ang", 0.0))
                hp0, hp1 = float(p0.get("hp", 200.0)), float(p1.get("hp", 200.0))
                return {
                    "x": x0 + (x1 - x0) * a,
                    "y": y0 + (y1 - y0) * a,
                    "vx": vx0 + (vx1 - vx0) * a,
                    "vy": vy0 + (vy1 - vy0) * a,
                    "ang": _lerp_angle(a0, a1, a),
                    "hp": hp0 + (hp1 - hp0) * a,
                    "max_hp": float(p1.get("mhp", p0.get("mhp", 200.0))),
                    "fire": bool(fire_flag or p1.get("fire", False)),
                    "ship_id": self.ship_id,
                    "name": self.name,
                    "mode": "interp",
                }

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
            "max_hp": float(p_last.get("mhp", 200.0)),
            "fire": bool(fire_flag or p_last.get("fire", False)),
            "ship_id": self.ship_id,
            "name": self.name,
            "mode": "extrap",
        }


class LocalCoopSession:
    """2P-4P Local Wi-Fi / Mobile Hotspot Co-Op with Jitter-Resilient UDP Interpolation & Lossless Events."""

    def __init__(self) -> None:
        self.mode: str = "SOLO"  # "SOLO" | "HOST" | "CLIENT"
        self.local_slot: int = 1
        self.host_ip: str = get_local_ip()
        self.peers: list[dict] = []  # [{"slot": 2, "name": "P2", "ip": "...", "ship": "vex_09"}]
        self.simulated_players: int = 1  # 1..4 for scaling test / co-op squad size
        self.status_text: str = "SOLO READY"
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._server_sock: socket.socket | None = None
        self._udp_sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._udp_thread: threading.Thread | None = None
        self._game_udp_port: int = COOP_GAME_UDP_PORT

        # Multi-peer snapshot interpolation & lossless reliable events
        self._peer_tracks: dict[int, CoopPeerTrack] = {}
        self._peer_addrs: dict[int, tuple[str, int]] = {}
        self._send_seq: int = 0
        self._next_rel_id: int = 1
        self._pending_reliable: dict[tuple[int, int], dict] = {}  # (dst_slot, mid) -> entry
        self._seen_rel_ids: set[tuple[int, int]] = set()          # (src_slot, mid)
        self._incoming_events: list[dict] = []
        self._rel_retransmit_interval: float = 0.12
        self.rtt_ms: float = 0.0
        self._test_send_hook = None  # Optional fn(raw_bytes, addr, dst_slot) for tests

    @property
    def player_count(self) -> int:
        if self.mode == "HOST":
            return max(1, min(4, 1 + len(self.peers)))
        if self.mode == "CLIENT":
            return max(2, min(4, 1 + len(self._peer_tracks)))
        return max(1, min(4, self.simulated_players))

    def start_host(self, callsign: str = "PILOT", tcp_port: int = LAN_TCP_PORT, game_udp_port: int = COOP_GAME_UDP_PORT) -> str:
        self.stop()
        self.mode = "HOST"
        self.local_slot = 1
        self.host_ip = get_local_ip()
        self._game_udp_port = game_udp_port
        self._stop.clear()
        self.peers.clear()
        self.status_text = f"HOSTING ON {self.host_ip}:{tcp_port}"
        try:
            u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            u.bind(("0.0.0.0", game_udp_port))
            u.settimeout(0.25)
            self._udp_sock = u
            self._udp_thread = threading.Thread(target=self._udp_recv_loop, daemon=True)
            self._udp_thread.start()
        except Exception:
            pass
        self._thread = threading.Thread(target=self._host_loop, args=(callsign, tcp_port), daemon=True)
        self._thread.start()
        return self.status_text

    def start_client(self, host_ip: str, callsign: str = "WINGMAN", ship_id: str = "vex_09", tcp_port: int = LAN_TCP_PORT, game_udp_port: int = COOP_GAME_UDP_PORT) -> str:
        self.stop()
        self.mode = "CLIENT"
        self._stop.clear()
        ip = host_ip.strip() or "127.0.0.1"
        self.host_ip = ip
        self._game_udp_port = game_udp_port
        slot = 2
        try:
            c = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            c.settimeout(1.5)
            c.connect((ip, tcp_port))
            c.sendall(json.dumps({"name": callsign, "ship": ship_id}).encode("utf-8"))
            raw = c.recv(512)
            if raw:
                resp = json.loads(raw.decode("utf-8"))
                slot = int(resp.get("slot", 2))
            c.close()
        except Exception:
            pass
        self.local_slot = max(2, min(4, slot))
        try:
            u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            u.settimeout(0.25)
            self._udp_sock = u
            host_addr = (ip, game_udp_port)
            with self._lock:
                self._peer_addrs[1] = host_addr
                self._peer_tracks[1] = CoopPeerTrack(1, "HOST", "vex_09", host_addr)
            self.send_reliable_event("coop_hello", {"name": callsign, "ship": ship_id})
            self._udp_thread = threading.Thread(target=self._udp_recv_loop, daemon=True)
            self._udp_thread.start()
            self.status_text = f"LINKED TO {ip} (P{self.local_slot})"
        except Exception as exc:
            self.status_text = f"CO-OP JOIN ERR: {exc.__class__.__name__}"
        return self.status_text

    def _raw_send_udp(self, payload: dict, addr: tuple[str, int], dst_slot: int = 0) -> None:
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if self._test_send_hook is not None:
            self._test_send_hook(raw, addr, dst_slot)
            return
        if self._udp_sock is None:
            return
        try:
            self._udp_sock.sendto(raw, addr)
        except Exception:
            pass

    def _handle_udp_packet(self, pkt: dict, addr: tuple[str, int], now_mono: float | None = None) -> None:
        now = time.perf_counter() if now_mono is None else now_mono
        src = int(pkt.get("src", 0))
        if src <= 0 or src == self.local_slot:
            return

        with self._lock:
            self._peer_addrs[src] = addr
            if src not in self._peer_tracks:
                self._peer_tracks[src] = CoopPeerTrack(src, str(pkt.get("name", f"P{src}")), str(pkt.get("ship", "vex_09")), addr)
            else:
                self._peer_tracks[src].addr = addr

        # 1. ACK for our outbound reliable event
        if "ack" in pkt:
            ack_id = int(pkt["ack"])
            with self._lock:
                entry = self._pending_reliable.pop((src, ack_id), None)
                if entry is not None:
                    sample_rtt = max(0.0, (now - entry["sent_first"]) * 1000.0)
                    self.rtt_ms = sample_rtt if self.rtt_ms <= 0.0 else (self.rtt_ms * 0.8 + sample_rtt * 0.2)
            return

        # 2. Lossless reliable event from peer -> ACK immediately + deduplicate
        if pkt.get("rel") and "mid" in pkt:
            mid = int(pkt["mid"])
            self._raw_send_udp({"src": self.local_slot, "ack": mid}, addr, dst_slot=src)
            with self._lock:
                if (src, mid) in self._seen_rel_ids:
                    return
                self._seen_rel_ids.add((src, mid))
                if len(self._seen_rel_ids) > 512:
                    self._seen_rel_ids = set(list(self._seen_rel_ids)[-256:])
                self._incoming_events.append(pkt)
            # Host relays critical Co-Op events to all other clients so everyone stays lossless!
            if self.mode == "HOST" and pkt.get("kind") != "coop_hello":
                self.send_reliable_event(str(pkt.get("kind", "event")), {k: v for k, v in pkt.items() if k not in ("src", "rel", "mid", "kind")}, exclude_slot=src)
            return

        # 3. State snapshot -> push into per-peer adaptive interpolation buffer
        if "x" in pkt:
            with self._lock:
                tr = self._peer_tracks[src]
                accepted = tr.push_snapshot(pkt, now)
                relay_targets = [(s, a) for s, a in self._peer_addrs.items() if s != src] if (self.mode == "HOST" and accepted) else []
            # Host relays client state snapshots to other clients for full 4P visibility
            for dst_s, dst_a in relay_targets:
                self._raw_send_udp(pkt, dst_a, dst_slot=dst_s)

    def _udp_recv_loop(self) -> None:
        while not self._stop.is_set() and self._udp_sock is not None:
            try:
                raw, addr = self._udp_sock.recvfrom(2048)
                pkt = json.loads(raw.decode("utf-8"))
                self._handle_udp_packet(pkt, addr)
            except socket.timeout:
                continue
            except Exception:
                continue

    def send_player_state(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        angle: float,
        hp: float,
        max_hp: float,
        firing: bool,
        ship_id: str = "vex_09",
    ) -> None:
        if self.mode == "SOLO":
            return
        with self._lock:
            self._send_seq += 1
            seq = self._send_seq
            targets = list(self._peer_addrs.items())
        if not targets:
            return
        pkt = {
            "src": self.local_slot,
            "seq": seq,
            "t": round(time.perf_counter(), 4),
            "x": round(x, 1),
            "y": round(y, 1),
            "vx": round(vx, 1),
            "vy": round(vy, 1),
            "ang": round(angle, 3),
            "hp": round(hp, 1),
            "mhp": round(max_hp, 1),
            "fire": bool(firing),
            "ship": ship_id,
        }
        for dst_slot, addr in targets:
            self._raw_send_udp(pkt, addr, dst_slot=dst_slot)

    def send_reliable_event(self, kind: str, payload: dict, exclude_slot: int | None = None) -> int:
        """Broadcast a lossless reliable Co-Op event (team_buff, revive_ping, boss_phase) to peers."""
        now = time.perf_counter()
        to_send: list[tuple[int, tuple[str, int], dict]] = []
        with self._lock:
            for dst_slot, addr in self._peer_addrs.items():
                if exclude_slot is not None and dst_slot == exclude_slot:
                    continue
                mid = self._next_rel_id
                self._next_rel_id += 1
                pkt = {"src": self.local_slot, "rel": True, "mid": mid, "kind": kind, **payload}
                self._pending_reliable[(dst_slot, mid)] = {
                    "pkt": pkt,
                    "addr": addr,
                    "sent_first": now,
                    "last_sent": now,
                    "retries": 0,
                }
                to_send.append((dst_slot, addr, pkt))
        for dst_slot, addr, pkt in to_send:
            self._raw_send_udp(pkt, addr, dst_slot=dst_slot)
        return len(to_send)

    def tick_reliable(self, now_mono: float | None = None) -> int:
        now = time.perf_counter() if now_mono is None else now_mono
        to_resend: list[tuple[int, tuple[str, int], dict]] = []
        with self._lock:
            expired: list[tuple[int, int]] = []
            for key, entry in self._pending_reliable.items():
                if entry["retries"] >= 40:
                    expired.append(key)
                elif now - entry["last_sent"] >= self._rel_retransmit_interval:
                    entry["last_sent"] = now
                    entry["retries"] += 1
                    to_resend.append((key[0], entry["addr"], entry["pkt"]))
            for key in expired:
                self._pending_reliable.pop(key, None)
        for dst_slot, addr, pkt in to_resend:
            self._raw_send_udp(pkt, addr, dst_slot=dst_slot)
        return len(to_resend)

    def poll_reliable_events(self) -> list[dict]:
        with self._lock:
            out = list(self._incoming_events)
            self._incoming_events.clear()
            return out

    def sample_interpolated_peers(self, now_mono: float | None = None, max_extrap: float = 0.14) -> dict[int, dict]:
        now = time.perf_counter() if now_mono is None else now_mono
        out: dict[int, dict] = {}
        with self._lock:
            tracks = list(self._peer_tracks.items())
        for slot, tr in tracks:
            smp = tr.sample(now, max_extrap=max_extrap)
            if smp is not None:
                out[slot] = smp
        return out

    def net_stats(self) -> dict:
        with self._lock:
            tracks = list(self._peer_tracks.values())
            max_jit = max((t.jitter_ms for t in tracks), default=0.0)
            avg_loss = (sum(t.loss_pct for t in tracks) / len(tracks)) if tracks else 0.0
            max_buf = max((t.adaptive_delay() * 1000.0 for t in tracks), default=65.0)
            return {
                "peers": len(tracks),
                "rtt_ms": round(self.rtt_ms, 1),
                "jitter_ms": round(max_jit, 1),
                "loss_pct": round(avg_loss, 1),
                "pending_rel": len(self._pending_reliable),
                "interp_delay_ms": round(max_buf, 1),
            }

    def _host_loop(self, callsign: str, tcp_port: int = LAN_TCP_PORT) -> None:
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("0.0.0.0", tcp_port))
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
                    msg = json.dumps({"game": "STARLOCK_ABYSS", "host": callsign, "ip": self.host_ip, "port": tcp_port, "udp_port": self._game_udp_port, "players": self.player_count}).encode("utf-8")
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
                        slot = len(self.peers) + 2
                        self.peers.append({"slot": slot, "name": info.get("name", f"P{slot}"), "ip": addr[0], "ship": info.get("ship", "vex_09")})
                        conn.sendall(json.dumps({"ok": True, "slot": slot, "udp_port": self._game_udp_port}).encode("utf-8"))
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
        for sock in (self._server_sock, self._udp_sock):
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
        self._server_sock = None
        self._udp_sock = None
        with self._lock:
            self._peer_tracks.clear()
            self._peer_addrs.clear()
            self._pending_reliable.clear()
            self._seen_rel_ids.clear()
            self._incoming_events.clear()
            self._send_seq = 0
            self.rtt_ms = 0.0
        self.mode = "SOLO"
        self.local_slot = 1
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
