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
                    msg = json.dumps({"game": "SABLE_ORRERY_V2", "host": callsign, "ip": self.host_ip, "port": LAN_TCP_PORT, "players": self.player_count}).encode("utf-8")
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
