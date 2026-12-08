"""OpenCV VideoCapture adapter for ProjectBlur camera ingestion."""

from __future__ import annotations

import logging
from typing import Any

import cv2
from numpy.typing import NDArray

logger = logging.getLogger(__name__)

DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30

# On Windows, Media Foundation negotiates a far better format than DirectShow
# for the same device: a measured 1280x720 read cost 32 ms through MSMF and
# 97 ms through DSHOW on the development machine.
_WINDOWS_BACKEND = getattr(cv2, "CAP_MSMF", None)


class CameraSource:
    """Read BGR frames from a physical camera through OpenCV."""

    def __init__(
        self,
        device_index: int = 0,
        *,
        width: int = DEFAULT_WIDTH,
        height: int = DEFAULT_HEIGHT,
        fps: int = DEFAULT_FPS,
        backend: int | None = None,
    ) -> None:
        if isinstance(device_index, bool) or not isinstance(device_index, int):
            raise TypeError("device_index must be an integer")
        if device_index < 0:
            raise ValueError("device_index must not be negative")
        _validate_dimension(width, "width")
        _validate_dimension(height, "height")
        if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
            raise ValueError("fps must be a positive integer")

        self._device_index = device_index
        self._requested_width = width
        self._requested_height = height
        resolved_backend = _WINDOWS_BACKEND if backend is None else backend
        self._capture = (
            cv2.VideoCapture(device_index)
            if resolved_backend is None
            else cv2.VideoCapture(device_index, resolved_backend)
        )
        if not self._capture.isOpened():
            self._capture.release()
            raise RuntimeError(
                f"Unable to open camera device {device_index}. Check that the "
                "device exists, is not in use by another application, and that "
                "camera access is permitted."
            )
        self._capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self._capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self._capture.set(cv2.CAP_PROP_FPS, fps)
        self._actual_width = int(self._capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        self._actual_height = int(self._capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if (self._actual_width, self._actual_height) != (width, height):
            logger.warning(
                "camera %d supplied %dx%d instead of the requested %dx%d",
                device_index,
                self._actual_width,
                self._actual_height,
                width,
                height,
            )

    @property
    def description(self) -> str:
        """Return a short, privacy-safe label for logs and metrics."""
        return (
            f"camera:{self._device_index} "
            f"{self._actual_width}x{self._actual_height}"
        )

    def read(self) -> NDArray[Any] | None:
        """Return the next BGR camera frame, or ``None`` when a read fails."""
        succeeded, frame = self._capture.read()
        if not succeeded or frame is None or frame.size == 0:
            return None
        return frame

    def close(self) -> None:
        """Release the camera device."""
        self._capture.release()

    def __enter__(self) -> CameraSource:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()


def _validate_dimension(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")
