"""Start and stop one virtual-camera publishing run from a long-lived process.

The desktop application needs to turn the virtual camera on and off from its
interface rather than from a terminal, so the publishing loop runs on a
background thread and this module owns that thread's lifecycle. Exactly one run
may be active at a time: a virtual-camera device accepts a single producer, and
a second capture of the same screen or webcam would compete with the first.

Nothing here performs detection or anonymization; it only sequences the
adapters the publisher already uses.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import logging
from threading import Event, Lock, Thread
from typing import Any

from projectblur.anonymization import (
    ANONYMIZATION_METHODS,
    DEFAULT_FILL_COLOR,
    DEFAULT_PIXEL_BLOCKS,
    GAUSSIAN_METHOD,
    MAX_PIXEL_BLOCKS,
    MIN_PIXEL_BLOCKS,
)
from projectblur.pipeline.virtual_camera import (
    DEFAULT_OUTPUT_HEIGHT,
    DEFAULT_OUTPUT_WIDTH,
    DEFAULT_TARGET_FPS,
    AnonymizationSettings,
    FaceDetector,
    FrameSource,
    PublishStatistics,
    PyVirtualCamSink,
    VirtualCameraSink,
    publish_anonymized_stream,
)
from projectblur.whitelist import WhitelistPolicy

logger = logging.getLogger(__name__)

SCREEN_SOURCE = "screen"
CAMERA_SOURCE = "camera"
STREAM_SOURCES = (SCREEN_SOURCE, CAMERA_SOURCE)

MAX_OUTPUT_EDGE = 3840
MAX_TARGET_FPS = 60


@dataclass(frozen=True)
class StreamConfig:
    """One requested virtual-camera run.

    ``whitelist_enabled`` mirrors the live browser view's opt-in toggle: it is
    off by default, so every detected face is anonymized unless an operator
    deliberately asks for enrolled faces to stay visible.
    """

    source: str = SCREEN_SOURCE
    monitor: int = 1
    device: int = 0
    width: int = DEFAULT_OUTPUT_WIDTH
    height: int = DEFAULT_OUTPUT_HEIGHT
    fps: int = DEFAULT_TARGET_FPS
    method: str = GAUSSIAN_METHOD
    blur_strength: int = 45
    pixel_blocks: int = DEFAULT_PIXEL_BLOCKS
    fill_color: tuple[int, int, int] = DEFAULT_FILL_COLOR
    padding_ratio: float = 0.15
    detection_max_edge: int = 640
    detection_interval: int = 1
    whitelist_enabled: bool = False
    # 0 disables the track-aware whitelist decision cache (embed every face every
    # detection frame); N>0 re-embeds each tracked face at most every N detection
    # frames. Only meaningful with whitelist_enabled.
    whitelist_reverify_interval: int = 0

    def validate(self) -> StreamConfig:
        """Return this configuration after rejecting unusable values."""
        if self.source not in STREAM_SOURCES:
            raise ValueError(f"source must be one of {', '.join(STREAM_SOURCES)}")
        if self.monitor < 0:
            raise ValueError("monitor must not be negative")
        if self.device < 0:
            raise ValueError("device must not be negative")
        for value, name in ((self.width, "width"), (self.height, "height")):
            if not 0 < value <= MAX_OUTPUT_EDGE:
                raise ValueError(f"{name} must be between 1 and {MAX_OUTPUT_EDGE}")
        if not 0 < self.fps <= MAX_TARGET_FPS:
            raise ValueError(f"fps must be between 1 and {MAX_TARGET_FPS}")
        if self.method not in ANONYMIZATION_METHODS:
            raise ValueError(f"method must be one of {', '.join(ANONYMIZATION_METHODS)}")
        if not MIN_PIXEL_BLOCKS <= self.pixel_blocks <= MAX_PIXEL_BLOCKS:
            raise ValueError(
                f"pixel_blocks must be between {MIN_PIXEL_BLOCKS} and {MAX_PIXEL_BLOCKS}"
            )
        if not 0 <= self.padding_ratio <= 0.5:
            raise ValueError("padding_ratio must be between 0 and 0.5")
        if self.detection_max_edge <= 0:
            raise ValueError("detection_max_edge must be greater than zero")
        if self.detection_interval <= 0:
            raise ValueError("detection_interval must be greater than zero")
        if self.whitelist_reverify_interval < 0:
            raise ValueError("whitelist_reverify_interval must not be negative")
        return self

    def settings(self) -> AnonymizationSettings:
        """Return the anonymization options this run applies to every frame."""
        return AnonymizationSettings(
            method=self.method,
            blur_strength=self.blur_strength,
            pixel_blocks=self.pixel_blocks,
            fill_color=self.fill_color,
            padding_ratio=self.padding_ratio,
            detection_max_edge=self.detection_max_edge,
            whitelist_reverify_interval=self.whitelist_reverify_interval,
        )


@dataclass(frozen=True)
class StreamStatus:
    """Privacy-safe description of the current or last virtual-camera run.

    It carries device names, settings, and counters only. No frame, face, or
    enrolled identity ever appears here, because this is returned to a client.
    """

    running: bool
    device: str = ""
    source: str = ""
    width: int = 0
    height: int = 0
    fps: int = 0
    whitelist_enabled: bool = False
    error: str = ""
    statistics: dict[str, float | int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        """Return the JSON-serializable status sent to an API client."""
        return {
            "running": self.running,
            "device": self.device,
            "source": self.source,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "whitelist_enabled": self.whitelist_enabled,
            "error": self.error,
            "statistics": dict(self.statistics),
        }


class VirtualCameraSession:
    """Own the thread that publishes anonymized frames to a virtual camera.

    The detector, frame source, whitelist, and sink are all injected as
    factories so this class stays independent of how the application resolves
    models, devices, and configuration. Each run builds its own detector: the
    web request path uses a separate cached instance, and sharing one detector
    across threads has not been validated.
    """

    def __init__(
        self,
        *,
        detector_factory: Callable[[], FaceDetector],
        source_factory: Callable[[StreamConfig], FrameSource],
        whitelist_factory: Callable[[], WhitelistPolicy] | None = None,
        sink_factory: Callable[[StreamConfig], VirtualCameraSink] | None = None,
    ) -> None:
        self._detector_factory = detector_factory
        self._source_factory = source_factory
        self._whitelist_factory = whitelist_factory
        self._sink_factory = sink_factory or _default_sink_factory
        self._lock = Lock()
        self._thread: Thread | None = None
        self._stop = Event()
        self._config: StreamConfig | None = None
        self._statistics = PublishStatistics()
        self._device = ""
        self._source_description = ""
        self._error = ""

    def start(self, config: StreamConfig) -> StreamStatus:
        """Begin publishing, raising if a run is already active or setup fails.

        Setup happens on the calling thread so a missing virtual-camera driver,
        an unavailable webcam, or an unusable model is reported to the caller
        instead of disappearing into a background thread.
        """
        config = config.validate()
        with self._lock:
            if self._is_running():
                raise RuntimeError(
                    "A virtual-camera run is already active. Stop it before "
                    "starting another."
                )

            whitelist: WhitelistPolicy | None = None
            if config.whitelist_enabled:
                if self._whitelist_factory is None:
                    raise RuntimeError(
                        "This application was not configured with a whitelist, "
                        "so enrolled faces cannot be kept visible."
                    )
                whitelist = self._whitelist_factory()

            sink = self._sink_factory(config)
            try:
                detector = self._detector_factory()
                source = self._source_factory(config)
            except BaseException:
                sink.close()
                raise

            self._config = config
            self._statistics = PublishStatistics()
            self._device = sink.device
            self._source_description = source.description
            self._error = ""
            self._stop = Event()
            self._thread = Thread(
                target=self._run,
                args=(source, detector, sink, config, whitelist),
                name="projectblur-virtual-camera",
                daemon=True,
            )
            self._thread.start()
            return self._status_locked()

    def stop(self) -> StreamStatus:
        """Stop the active run and wait briefly for the thread to finish."""
        with self._lock:
            thread = self._thread
            self._stop.set()
        if thread is not None and thread.is_alive():
            thread.join(timeout=5.0)
        with self._lock:
            return self._status_locked()

    def status(self) -> StreamStatus:
        """Return the current or last run's privacy-safe status."""
        with self._lock:
            return self._status_locked()

    def _run(
        self,
        source: FrameSource,
        detector: FaceDetector,
        sink: VirtualCameraSink,
        config: StreamConfig,
        whitelist: WhitelistPolicy | None,
    ) -> None:
        try:
            publish_anonymized_stream(
                source,
                detector,
                sink,
                output_width=config.width,
                output_height=config.height,
                target_fps=config.fps,
                detection_interval=config.detection_interval,
                stop_event=self._stop,
                whitelist=whitelist,
                settings=config.settings(),
                statistics=self._statistics,
            )
        except BaseException as error:  # noqa: BLE001 - reported through status
            # The publisher already sent black rather than an unprocessed
            # frame; this records why the run ended so the interface can say so.
            logger.exception("the virtual-camera run stopped with an error")
            with self._lock:
                self._error = f"{type(error).__name__}: {error}"
        finally:
            # The capture thread inside the publisher owns the source and
            # closes it: a screen handle is bound to the thread that opened it,
            # so closing it from here can fail and would then skip the sink.
            sink.close()

    def _is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _status_locked(self) -> StreamStatus:
        config = self._config
        if config is None:
            return StreamStatus(running=False, error=self._error)
        return StreamStatus(
            running=self._is_running(),
            device=self._device,
            source=self._source_description,
            width=config.width,
            height=config.height,
            fps=config.fps,
            whitelist_enabled=config.whitelist_enabled,
            error=self._error,
            statistics=self._statistics.summary(),
        )


def _default_sink_factory(config: StreamConfig) -> VirtualCameraSink:
    return PyVirtualCamSink(
        width=config.width,
        height=config.height,
        fps=config.fps,
    )


def create_frame_source(config: StreamConfig) -> Any:
    """Create the ingestion adapter named by ``config``.

    The backend module is imported lazily so a screen-only run never loads the
    camera adapter and vice versa.
    """
    if config.source == CAMERA_SOURCE:
        from projectblur.ingestion import CameraSource

        return CameraSource(config.device, fps=config.fps)
    from projectblur.ingestion import ScreenSource

    return ScreenSource(config.monitor)
