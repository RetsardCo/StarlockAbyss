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
    log_dir = Path(os.environ.get("ANDROID_PRIVATE", str(ROOT)))
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        (log_dir / "starlock_crash.log").write_text(tb, encoding="utf-8")
    except Exception:
        pass


if __name__ == "__main__":
    try:
        from src.main import main

        main()
    except Exception as exc:
        _log_fatal(exc)
        raise
