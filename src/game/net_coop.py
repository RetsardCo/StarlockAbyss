"""Lightweight Local Wi-Fi / Hotspot LAN Co-Op Lobby & Discovery (UDP + TCP port 7777).

Zero external server required: Host broadcasts LAN beacon over UDP 7778 and accepts
up to 3 local teammates over TCP 7777 on the same Wi-Fi or mobile hotspot.
"""
from __future__ import annotations

import json
import socket
import threading
import time

LAN_TCP_PORT = 7777
LAN_UDP_PORT = 7778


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
    """Lightweight UDP peer-to-peer LAN / WAN / Mobile Hotspot link for 1v1 PVP duels."""

    def __init__(self) -> None:
        self.role: str = "BOT"  # "BOT" | "HOST" | "CLIENT"
        self.local_ip: str = get_local_ip()
        self.peer_addr: tuple[str, int] | None = None
        self.peer_connected: bool = False
        self.status_text: str = "SOLO VS ACE BOT"
        self._sock: socket.socket | None = None
        self._stop = threading.Event()
        self._latest_peer: dict | None = None
        self._lock = threading.Lock()

    def start_host(self) -> str:
        self.stop()
        self.role = "HOST"
        self.local_ip = get_local_ip()
        self._stop.clear()
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("0.0.0.0", PVP_UDP_PORT))
            s.settimeout(0.25)
            self._sock = s
            self.status_text = f"HOSTING PVP {self.local_ip}:{PVP_UDP_PORT}"
            threading.Thread(target=self._recv_loop, daemon=True).start()
        except Exception as exc:
            self.status_text = f"HOST ERROR: {exc.__class__.__name__}"
        return self.status_text

    def start_client(self, host_ip: str) -> str:
        self.stop()
        self.role = "CLIENT"
        self._stop.clear()
        ip = host_ip.strip() or "127.0.0.1"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.25)
            self._sock = s
            self.peer_addr = (ip, PVP_UDP_PORT)
            s.sendto(json.dumps({"hello": "STARLOCK_PVP"}).encode("utf-8"), self.peer_addr)
            self.status_text = f"LINKED TO {ip}:{PVP_UDP_PORT}"
            self.peer_connected = True
            threading.Thread(target=self._recv_loop, daemon=True).start()
        except Exception as exc:
            self.status_text = f"JOIN ERROR: {exc.__class__.__name__}"
        return self.status_text

    def _recv_loop(self) -> None:
        while not self._stop.is_set() and self._sock is not None:
            try:
                raw, addr = self._sock.recvfrom(1024)
                pkt = json.loads(raw.decode("utf-8"))
                self.peer_addr = addr
                if not self.peer_connected:
                    self.peer_connected = True
                    self.status_text = f"DUELIST CONNECTED ({addr[0]})"
                if "x" in pkt:
                    with self._lock:
                        self._latest_peer = pkt
            except socket.timeout:
                continue
            except Exception:
                continue

    def send_state(self, payload: dict) -> None:
        if self._sock is None or self.peer_addr is None:
            return
        try:
            self._sock.sendto(json.dumps(payload).encode("utf-8"), self.peer_addr)
        except Exception:
            pass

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
        self.role = "BOT"
        self.peer_addr = None
        self.peer_connected = False
        self.status_text = "SOLO VS ACE BOT"
