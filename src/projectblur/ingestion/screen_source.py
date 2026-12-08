"""Windows screen-capture adapter for ProjectBlur ingestion.

Two capture backends are supported:

* ``dxcam`` (MIT, https://github.com/ra1nty/DXcam) uses the DXGI Desktop
  Duplication API and is dramatically faster than GDI ``BitBlt`` on modern
  Windows. A measured full 1080p grab cost about 0.5 ms through dxcam versus
  about 73 ms through ``mss`` on the development machine, so dxcam removes screen
  capture as the throughput ceiling for the virtual-camera publisher.
* ``mss`` (MIT, https://github.com/BoboTiG/python-mss) remains the fallback: it
  captures the "all monitors" region dxcam cannot combine, and it works on any
  machine where dxcam is unavailable.

``backend="auto"`` (the default) prefers dxcam and falls back to mss. dxcam
returns ``None`` from a grab when the screen has not changed since the previous
grab; that ``None`` is surfaced unchanged, so the publisher repeats its last
output instead of reprocessing an identical frame.
"""

from __future__ import annotations

import importlib.util
import logging
import time
from typing import Any

import cv2
import numpy as np
from numpy.typing import NDArray

logger = logging.getLogger(__name__)

SCREEN_BACKENDS = ("auto", "dxcam", "mss")

# How long the dxcam backend waits for its first frame. dxcam only returns a
# frame when the screen has changed, so a brief prime avoids an initial None on
# a momentarily static screen.
_DXCAM_PRIME_SECONDS = 1.0


def _dxcam_available() -> bool:
    return importlib.util.find_spec("dxcam") is not None


class ScreenSource:
    """Read BGR frames from a monitor or a rectangular screen region.

    The capture handle is created on the thread that first calls :meth:`read`
    because neither ``mss`` handles nor dxcam devices are shareable between
    threads.
    """

    def __init__(
        self,
        monitor_index: int = 1,
        *,
        region: dict[str, int] | None = None,
        backend: str = "auto",
    ) -> None:
        if isinstance(monitor_index, bool) or not isinstance(monitor_index, int):
            raise TypeError("monitor_index must be an integer")
        if monitor_index < 0:
            raise ValueError("monitor_index must not be negative")
        if backend not in SCREEN_BACKENDS:
            raise ValueError(f"backend must be one of {', '.join(SCREEN_BACKENDS)}")
        if region is not None:
            missing = {"left", "top", "width", "height"} - set(region)
            if missing:
                raise ValueError(
                    "region requires left, top, width, and height keys; "
                    f"missing {sorted(missing)}"
                )
            if region["width"] <= 0 or region["height"] <= 0:
                raise ValueError("region width and height must be greater than zero")

        self._monitor_index = monitor_index
        self._region = dict(region) if region is not None else None
        self._backend = backend
        self._resolved_backend: str | None = None
        self._capture: Any | None = None
        self._monitor: dict[str, int] | None = None
        self._dxcam_region: tuple[int, int, int, int] | None = None
        self._pending: NDArray[Any] | None = None
        self._size: tuple[int, int] | None = None
        self._closed = False

    @property
    def description(self) -> str:
        """Return a short, privacy-safe label for logs and metrics."""
        backend = self._resolved_backend or self._backend
        if self._size is not None:
            return f"screen:{self._monitor_index} {self._size[0]}x{self._size[1]} ({backend})"
        return f"screen:{self._monitor_index} ({backend})"

    def read(self) -> NDArray[Any] | None:
        """Return the current screen contents as a BGR frame, or ``None``.

        ``None`` means no new frame is available yet (dxcam only produces one
        when the screen changes); it is not an error.
        """
        if self._closed:
            raise RuntimeError("screen source is closed")
        if self._capture is None:
            self._open()
        if self._resolved_backend == "dxcam":
            return self._read_dxcam()
        return self._read_mss()

    def close(self) -> None:
        """Release the screen-capture handle."""
        self._closed = True
        if self._capture is None:
            return
        if self._resolved_backend == "dxcam":
            try:
                self._capture.release()
            except Exception:  # pragma: no cover - backend teardown best effort
                logger.debug("dxcam release failed", exc_info=True)
        else:
            self._capture.close()
        self._capture = None

    # -- backend selection ------------------------------------------------

    def _open(self) -> None:
        if self._backend == "mss":
            self._open_mss()
            return
        if self._backend == "dxcam":
            self._open_dxcam()
            return
        # auto: prefer dxcam, but it cannot combine all monitors (index 0).
        if self._monitor_index != 0 and _dxcam_available():
            try:
                self._open_dxcam()
                return
            except Exception as error:  # noqa: BLE001 - fall back to mss
                logger.warning("dxcam capture unavailable (%s); using mss", error)
        self._open_mss()

    # -- dxcam backend ----------------------------------------------------

    def _open_dxcam(self) -> None:
        import dxcam

        output_idx = self._monitor_index - 1 if self._monitor_index >= 1 else 0
        if self._region is not None:
            region = self._region
            self._dxcam_region = (
                region["left"],
                region["top"],
                region["left"] + region["width"],
                region["top"] + region["height"],
            )
        camera = dxcam.create(output_idx=output_idx, output_color="BGR")
        if camera is None:
            raise RuntimeError(f"dxcam exposes no output {output_idx}")
        self._capture = camera
        self._resolved_backend = "dxcam"

        # Prime the first frame so an initial read never returns None just
        # because the screen happened to be static at start-up.
        frame: NDArray[Any] | None = None
        deadline = time.perf_counter() + _DXCAM_PRIME_SECONDS
        while frame is None and time.perf_counter() < deadline:
            frame = self._grab_dxcam()
            if frame is None:
                time.sleep(0.005)
        self._pending = frame
        if frame is not None:
            self._size = (frame.shape[1], frame.shape[0])
        logger.info(
            "screen capture opened via dxcam: output=%d %s",
            output_idx,
            self._size,
        )

    def _grab_dxcam(self) -> NDArray[Any] | None:
        if self._dxcam_region is not None:
            return self._capture.grab(region=self._dxcam_region)
        return self._capture.grab()

    def _read_dxcam(self) -> NDArray[Any] | None:
        if self._pending is not None:
            frame = self._pending
            self._pending = None
            return frame
        return self._grab_dxcam()

    # -- mss backend ------------------------------------------------------

    def _open_mss(self) -> None:
        try:
            import mss
        except ImportError as error:  # pragma: no cover - dependency guard
            raise RuntimeError(
                "Screen capture requires the 'mss' package. Install the "
                "project's dependencies with: pip install -r requirements.txt"
            ) from error

        factory = getattr(mss, "MSS", None) or mss.mss
        capture = factory()
        monitors = capture.monitors
        if self._monitor_index >= len(monitors):
            available = len(monitors) - 1
            capture.close()
            raise ValueError(
                f"monitor {self._monitor_index} does not exist; this system "
                f"exposes monitors 0 (all) through {available}"
            )
        self._capture = capture
        self._resolved_backend = "mss"
        self._monitor = self._region or dict(monitors[self._monitor_index])
        self._size = (self._monitor["width"], self._monitor["height"])
        logger.info(
            "screen capture opened via mss: monitor=%d %dx%d",
            self._monitor_index,
            self._monitor["width"],
            self._monitor["height"],
        )

    def _read_mss(self) -> NDArray[Any] | None:
        assert self._capture is not None and self._monitor is not None
        raw = self._capture.grab(self._monitor)
        pixels = np.asarray(raw, dtype=np.uint8)
        if pixels.size == 0 or pixels.ndim != 3 or pixels.shape[2] != 4:
            return None
        # cvtColor drops the alpha channel into a fresh contiguous buffer, so
        # the caller is safe once mss reuses its internal buffer. It measured
        # about five times faster than a NumPy channel slice at 1080p because
        # OpenCV runs the copy across multiple threads.
        return cv2.cvtColor(pixels, cv2.COLOR_BGRA2BGR)

    def __enter__(self) -> ScreenSource:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()
