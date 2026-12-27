"""Root entry point for Buildozer / python-for-android (Android 10+ API 29-34) & Desktop."""
from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

# Ensure repository root is always on sys.path (required on Android p4a)
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _log_fatal(exc: BaseException) -> None:
    tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    print(tb, file=sys.stderr, flush=True)
    candidates = [Path(os.environ.get("ANDROID_PRIVATE", str(ROOT)))]
    if "ANDROID_ARGUMENT" in os.environ or "ANDROID_PRIVATE" in os.environ:
        candidates.append(Path("/sdcard/Download"))
    for log_dir in candidates:
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            (log_dir / "starlock_crash.log").write_text(tb, encoding="utf-8")
        except Exception:
            pass
    if "ANDROID_ARGUMENT" in os.environ or "ANDROID_PRIVATE" in os.environ:
        try:
            import time
            import pygame

            if not pygame.get_init():
                pygame.init()
            surf = pygame.display.get_surface() or pygame.display.set_mode((0, 0))
            font = pygame.font.Font(None, 24)
            lines = ["STARLOCK ABYSS CRASH LOG (tap/wait 15s):"] + tb.splitlines()[-24:]
            t0 = time.monotonic()
            while time.monotonic() - t0 < 15.0:
                for ev in pygame.event.get():
                    if ev.type == pygame.QUIT:
                        return
                surf.fill((18, 8, 12))
                y = 20
                for ln in lines:
                    surf.blit(font.render(ln[:110], True, (255, 190, 190)), (18, y))
                    y += 26
                pygame.display.flip()
                time.sleep(0.1)
        except Exception:
            pass


if __name__ == "__main__":
    try:
        from src.main import main

        main()
    except Exception as exc:
        _log_fatal(exc)
        raise
