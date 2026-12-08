"""Shared contract for ProjectBlur live frame ingestion adapters."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from numpy.typing import NDArray


@runtime_checkable
class FrameSource(Protocol):
    """Produce successive BGR frames from a camera, screen, or stream.

    Implementations adapt an external capture library into ProjectBlur's own
    frame shape. They must not perform detection or anonymization.
    """

    @property
    def description(self) -> str:
        """Return a short, privacy-safe label for logs and metrics."""

    def read(self) -> NDArray[Any] | None:
        """Return the next BGR frame, or ``None`` when none is available.

        ``None`` means a frame could not be produced this call. It is a
        recoverable, degraded-input state and must not be confused with a
        source that has failed permanently, which raises instead.
        """

    def close(self) -> None:
        """Release the underlying capture resources. Must be idempotent."""
