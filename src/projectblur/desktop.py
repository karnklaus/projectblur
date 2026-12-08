"""Desktop entry point: run the FastAPI server invisibly and open a native window.

This is the "no command to type, no browser tab, no localhost to see" launcher.
A user double-clicks the packaged executable; this module picks a free local
port, starts the existing FastAPI app on it in a background thread, and opens
a native window (WebView2 on Windows, WebKit on macOS/Linux) pointed at that
port. Closing the window ends the process; nothing survives it.

Nothing about the anonymization pipeline changes: this file only changes how
the browser prototype is launched, not what it does. Camera/screen capture
still happens inside the window's own browser engine, never in Python.
"""

from __future__ import annotations

import logging
import os
import socket
import sys
import threading
from pathlib import Path

APP_TITLE = "ProjectBlur"
WINDOW_WIDTH = 1440
WINDOW_HEIGHT = 900

logger = logging.getLogger("projectblur.desktop")


def _is_frozen() -> bool:
    """Return True when running from a PyInstaller-built executable."""
    return bool(getattr(sys, "frozen", False))


def _resource_root() -> Path:
    """Return the directory bundled data (models) is read from.

    PyInstaller's onefile mode extracts data files to a temporary directory at
    ``sys._MEIPASS``; running from source uses the repository root instead, so
    the same relative ``models/...`` layout works in both cases.
    """
    if _is_frozen():
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parents[2]


def _user_data_dir() -> Path:
    """Return a per-user, always-writable directory for the whitelist store.

    An installed executable typically lives under a read-only location (for
    example Program Files on Windows), so state the app writes at runtime
    belongs next to the user's other application data instead.
    """
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home())
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "ProjectBlur"


def _configure_environment() -> None:
    """Point the server at bundled models and a writable whitelist path.

    Every variable is set with ``setdefault`` so a user or developer who
    already exported one of these keeps full control; this only fills in
    defaults a packaged app cannot otherwise know.
    """
    resources = _resource_root()

    scrfd_model = resources / "models" / "insightface" / "det_2.5g.onnx"
    if scrfd_model.is_file():
        os.environ.setdefault("PROJECTBLUR_SCRFD_MODEL", str(scrfd_model))

    yunet_model = resources / "models" / "opencv" / "yunet" / "face_detection_yunet_2026may.onnx"
    if yunet_model.is_file():
        os.environ.setdefault("PROJECTBLUR_YUNET_MODEL", str(yunet_model))

    sface_model = resources / "models" / "opencv" / "sface" / "face_recognition_sface_2021dec.onnx"
    if sface_model.is_file():
        os.environ.setdefault("PROJECTBLUR_SFACE_MODEL", str(sface_model))

    frontend_dist = resources / "frontend" / "dist"
    if (frontend_dist / "index.html").is_file():
        os.environ.setdefault("PROJECTBLUR_FRONTEND_DIST", str(frontend_dist))

    data_dir = _user_data_dir()
    os.environ.setdefault(
        "PROJECTBLUR_WHITELIST_PATH", str(data_dir / "whitelist.json")
    )


def _free_port() -> int:
    """Return a currently unused TCP port on the loopback interface."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _run_server(port: int, ready: threading.Event) -> None:
    """Run uvicorn in this thread and signal readiness once it starts serving."""
    import uvicorn

    from projectblur.web.app import app

    class _ReadyServer(uvicorn.Server):
        def install_signal_handlers(self) -> None:
            # This runs on a background thread; only the main thread may
            # install signal handlers, and pywebview owns shutdown here.
            pass

        async def startup(self, sockets=None) -> None:  # noqa: ANN001
            await super().startup(sockets)
            ready.set()

    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
    )
    _ReadyServer(config).run()


def main() -> None:
    """Launch the server on a background thread and open the app window."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    _configure_environment()

    port = _free_port()
    ready = threading.Event()
    server_thread = threading.Thread(
        target=_run_server, args=(port, ready), daemon=True
    )
    server_thread.start()

    if not ready.wait(timeout=15):
        raise RuntimeError("The local server did not start in time.")
    logger.info("ProjectBlur ready on 127.0.0.1:%s (internal only, not for browser use)", port)

    import webview

    # pywebview blocks downloads by default; the app saves user-requested files
    # (anonymized video, live-view snapshots) through ordinary browser downloads.
    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.create_window(
        APP_TITLE,
        f"http://127.0.0.1:{port}",
        width=WINDOW_WIDTH,
        height=WINDOW_HEIGHT,
        min_size=(960, 600),
    )
    # confirm_close is deliberately off: there is no unsaved state to protect,
    # and camera/screen tracks are released by the page's own unload handler.
    webview.start()


if __name__ == "__main__":
    main()
