"""Live frame ingestion adapters with lazy backend imports."""

from __future__ import annotations

from typing import Any

from .frame_source import FrameSource

__all__ = [
    "CameraSource",
    "FrameSource",
    "ScreenSource",
]


def __getattr__(name: str) -> Any:
    """Load only the selected ingestion backend and its dependencies."""
    if name == "CameraSource":
        from .camera_source import CameraSource

        return CameraSource
    if name == "ScreenSource":
        from .screen_source import ScreenSource

        return ScreenSource
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
