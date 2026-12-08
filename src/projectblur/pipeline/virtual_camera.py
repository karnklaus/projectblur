"""Publish anonymized live frames into a system virtual camera.

A streaming or conferencing application (OBS Studio, Zoom, Teams, Meet) can
then select that camera as an ordinary webcam and receive only anonymized
pixels; ProjectBlur never talks to a streaming platform itself.

The virtual-camera device is provided by the third-party ``pyvirtualcam``
package (GPL-2.0, https://github.com/letmaik/pyvirtualcam), which writes into
a virtual-camera driver already installed on the machine. On Windows that
driver is the one shipped with OBS Studio; on Linux it is ``v4l2loopback``; on
macOS it is the OBS backend. ProjectBlur installs no driver of its own.

Every frame published here has already been anonymized. If detection or
anonymization fails, this module publishes black rather than the source frame,
so a failure can never leak an unprocessed image to a live stream.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
import logging
from threading import Condition, Event, Lock, Thread
from time import perf_counter, sleep
from typing import Any, Protocol

import cv2
import numpy as np
from numpy.typing import NDArray

from projectblur.anonymization import (
    DEFAULT_FILL_COLOR,
    DEFAULT_PIXEL_BLOCKS,
    GAUSSIAN_METHOD,
)
from projectblur.detection.schema import Detection
from projectblur.pipeline.high_resolution import anonymize_high_resolution_frame
from projectblur.pipeline.whitelist_gate import TrackedWhitelistGate
from projectblur.whitelist import WhitelistPolicy

logger = logging.getLogger(__name__)

DEFAULT_OUTPUT_WIDTH = 1280
DEFAULT_OUTPUT_HEIGHT = 720
DEFAULT_TARGET_FPS = 30
# Upper bound for auto-expanded padding on reuse (frame-skip) frames. Matches the
# anonymizer's accepted padding range so a boosted value is never rejected.
_MAX_PADDING_RATIO = 0.5
# Timed waits. On Windows a lock/Event timeout is rounded up to the ~15.6 ms
# system timer tick (measured: Event.wait(2 ms) took 15.4 ms, and a 33 ms send
# period became 46.5 ms, capping 30 FPS output at 21.5 FPS). time.sleep uses a
# high-resolution timer on Python >= 3.11 (measured: 2 ms -> 2.5 ms), so pacing
# uses sleep and frame hand-off uses Condition notification instead of polling.
_EMPTY_READ_RETRY_SECONDS = 0.002
_FRAME_WAIT_TIMEOUT_SECONDS = 0.1


class FaceDetector(Protocol):
    """Detector contract required by the virtual-camera publisher."""

    def detect(self, image: NDArray[Any]) -> list[Detection]:
        """Return detections in the supplied image coordinate space."""


class FrameSource(Protocol):
    """Ingestion contract required by the virtual-camera publisher."""

    @property
    def description(self) -> str:
        """Return a short, privacy-safe label for logs and metrics."""

    def read(self) -> NDArray[Any] | None:
        """Return the next BGR frame, or ``None`` when none is available."""

    def close(self) -> None:
        """Release the underlying capture resources."""


class VirtualCameraSink(Protocol):
    """Output contract required by the publisher.

    Implementations accept exact-size BGR frames. The publisher fits every
    frame to the sink's size before sending, so a sink never has to rescale.
    """

    @property
    def device(self) -> str:
        """Return the device name a consumer application will list."""

    def send(self, frame: NDArray[Any]) -> None:
        """Publish one anonymized BGR frame."""

    def close(self) -> None:
        """Release the virtual-camera device. Must be idempotent."""


#: How many recent per-frame timings are retained for the latency summary. A
#: desktop run can last for hours, so timings are windowed rather than kept for
#: every frame; the reported mean and P95 therefore describe recent frames, not
#: the whole run. The counters below are cumulative.
TIMING_WINDOW = 3000


@dataclass
class PublishStatistics:
    """Counters describing one virtual-camera publishing run.

    The counters are cumulative for the run. ``processing_ms`` keeps only the
    most recent :data:`TIMING_WINDOW` frames so a long-running stream does not
    grow without bound.
    """

    published_frames: int = 0
    repeated_frames: int = 0
    dropped_source_frames: int = 0
    failed_reads: int = 0
    faces_detected: int = 0
    faces_anonymized: int = 0
    processing_ms: deque[float] = field(
        default_factory=lambda: deque(maxlen=TIMING_WINDOW)
    )

    def summary(self) -> dict[str, float | int]:
        """Return a compact, privacy-safe summary of the run.

        The timing window is copied before it is sorted so this stays correct
        when a reader calls it while the publishing thread is still appending.
        """
        timings = sorted(list(self.processing_ms))
        return {
            "published_frames": self.published_frames,
            "repeated_frames": self.repeated_frames,
            "dropped_source_frames": self.dropped_source_frames,
            "failed_reads": self.failed_reads,
            "faces_detected": self.faces_detected,
            "faces_anonymized": self.faces_anonymized,
            "mean_processing_ms": (
                round(sum(timings) / len(timings), 3) if timings else 0.0
            ),
            "p95_processing_ms": (
                round(timings[max(0, int(0.95 * len(timings)) - 1)], 3)
                if timings
                else 0.0
            ),
        }


@dataclass(frozen=True)
class AnonymizationSettings:
    """Anonymization options applied to every published frame."""

    method: str = GAUSSIAN_METHOD
    blur_strength: int = 45
    pixel_blocks: int = DEFAULT_PIXEL_BLOCKS
    fill_color: Sequence[int] = DEFAULT_FILL_COLOR
    padding_ratio: float = 0.15
    detection_max_edge: int = 640
    # Phase 6: re-embed each tracked face at most every N detection frames when a
    # whitelist is active, reusing the decision in between. 0 disables the cache
    # (embed every face every detection frame — the original behaviour).
    whitelist_reverify_interval: int = 0


class PyVirtualCamSink(AbstractContextManager["PyVirtualCamSink"]):
    """Adapt ``pyvirtualcam`` into ProjectBlur's virtual-camera sink contract.

    The device is opened eagerly so a missing driver is reported before any
    capture device is touched. Callers always pass BGR. When the output size is
    even, the device is opened in NV12 (the OBS virtual camera's native format)
    and each new frame is converted once with OpenCV; the publisher re-sends an
    unchanged frame object while waiting for the next one, and that repeat reuses
    the cached conversion. Measured at 720p: pyvirtualcam's own BGR send took
    4.6 ms per call, conversion 2.6 ms once per new frame, NV12 send 0.3 ms, and
    colours read back from the device matched the BGR path within 5 levels.
    A sent frame object must therefore not be modified in place afterwards.
    """

    def __init__(
        self,
        *,
        width: int = DEFAULT_OUTPUT_WIDTH,
        height: int = DEFAULT_OUTPUT_HEIGHT,
        fps: int = DEFAULT_TARGET_FPS,
        backend: str | None = None,
        device: str | None = None,
    ) -> None:
        _validate_output_size(width, height)
        if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
            raise ValueError("fps must be a positive integer")

        try:
            import pyvirtualcam
        except ImportError as error:  # pragma: no cover - dependency guard
            raise RuntimeError(
                "The virtual camera requires the 'pyvirtualcam' package. "
                "Install the project's dependencies with: "
                "pip install -r requirements.txt"
            ) from error

        self._width = width
        self._height = height
        self._last_frame: NDArray[Any] | None = None
        self._last_converted: NDArray[Any] | None = None
        # NV12 needs even dimensions (2x2 chroma subsampling).
        self._nv12 = width % 2 == 0 and height % 2 == 0
        try:
            try:
                self._camera = pyvirtualcam.Camera(
                    width=width,
                    height=height,
                    fps=fps,
                    fmt=(
                        pyvirtualcam.PixelFormat.NV12
                        if self._nv12
                        else pyvirtualcam.PixelFormat.BGR
                    ),
                    backend=backend,
                    device=device,
                )
            except ValueError:
                if not self._nv12:
                    raise
                # This backend does not accept NV12; let pyvirtualcam convert.
                self._nv12 = False
                self._camera = pyvirtualcam.Camera(
                    width=width,
                    height=height,
                    fps=fps,
                    fmt=pyvirtualcam.PixelFormat.BGR,
                    backend=backend,
                    device=device,
                )
        except RuntimeError as error:
            raise RuntimeError(
                "Unable to open a virtual camera device. A virtual-camera "
                "driver must be installed and free: on Windows install OBS "
                "Studio 26 or newer (its virtual camera is registered by the "
                "installer), on Linux load v4l2loopback. Close any other "
                "application that is currently sending to the same device, "
                f"then try again. Underlying error: {error}"
            ) from error
        self._closed = False
        logger.info(
            "virtual camera opened: device=%s backend=%s %dx%d @ %d FPS (%s)",
            self._camera.device,
            self._camera.backend,
            width,
            height,
            fps,
            "NV12" if self._nv12 else "BGR",
        )

    @property
    def device(self) -> str:
        """Return the device name a consumer application will list."""
        return str(self._camera.device)

    @property
    def backend(self) -> str:
        """Return the virtual-camera backend in use."""
        return str(self._camera.backend)

    @property
    def size(self) -> tuple[int, int]:
        """Return the exact ``(width, height)`` the device accepts."""
        return self._width, self._height

    def send(self, frame: NDArray[Any]) -> None:
        """Publish one anonymized BGR frame at the device's exact size."""
        if self._closed:
            raise RuntimeError("virtual camera is closed")
        if frame.shape[:2] != (self._height, self._width):
            raise ValueError(
                f"frame must be {self._width}x{self._height} to match the "
                "virtual camera"
            )
        if not self._nv12:
            self._camera.send(frame)
            return
        if frame is not self._last_frame:
            self._last_converted = bgr_to_nv12(frame)
            self._last_frame = frame
        self._camera.send(self._last_converted)

    def close(self) -> None:
        """Release the virtual-camera device."""
        if self._closed:
            return
        self._closed = True
        self._last_frame = self._last_converted = None
        self._camera.close()

    def __exit__(self, *_args: object) -> None:
        self.close()


class LatestFrameCapture:
    """Read a source on its own thread and keep only the newest frame.

    Capture and inference cost overlap instead of adding up. Superseded frames
    are dropped rather than queued, so a slow detector never builds a backlog
    that would publish stale video.

    The capture thread closes the source when it stops. Screen capture binds
    its graphics device context to the thread that opened it, so releasing it
    from another thread fails.
    """

    def __init__(self, source: FrameSource) -> None:
        self._source = source
        self._lock = Lock()
        self._new_frame = Condition(self._lock)
        self._frame: NDArray[Any] | None = None
        self._sequence = 0
        self._failures = 0
        self._error: BaseException | None = None
        self._stop = Event()
        self._thread = Thread(
            target=self._run,
            name="projectblur-capture",
            daemon=True,
        )

    def start(self) -> None:
        """Begin reading the source in the background."""
        self._thread.start()

    def latest(self) -> tuple[NDArray[Any], int] | None:
        """Return the newest frame and its sequence, or ``None`` before the first."""
        if self._error is not None:
            raise RuntimeError("frame capture failed") from self._error
        with self._lock:
            if self._frame is None:
                return None
            return self._frame, self._sequence

    def wait_newer(
        self, after_sequence: int, timeout: float
    ) -> tuple[NDArray[Any], int] | None:
        """Wait up to ``timeout`` for a frame newer than ``after_sequence``.

        Returns the newest frame and its sequence, or ``None`` on timeout. The
        capture thread notifies waiters as soon as a frame arrives, so the
        caller wakes immediately instead of on the next coarse timer tick.
        """
        with self._new_frame:
            self._new_frame.wait_for(
                lambda: self._error is not None or self._sequence > after_sequence,
                timeout,
            )
            if self._error is not None:
                raise RuntimeError("frame capture failed") from self._error
            if self._frame is None or self._sequence <= after_sequence:
                return None
            return self._frame, self._sequence

    @property
    def failed_reads(self) -> int:
        """Return how many source reads returned no frame."""
        return self._failures

    def stop(self) -> None:
        """Stop the capture thread and wait briefly for it to finish."""
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _run(self) -> None:
        try:
            while not self._stop.is_set():
                frame = self._source.read()
                if frame is None:
                    self._failures += 1
                    sleep(_EMPTY_READ_RETRY_SECONDS)
                    continue
                with self._new_frame:
                    self._frame = frame
                    self._sequence += 1
                    self._new_frame.notify_all()
        except BaseException as error:  # noqa: BLE001 - surfaced to the loop
            with self._new_frame:
                self._error = error
                self._new_frame.notify_all()
        finally:
            try:
                self._source.close()
            except Exception:
                logger.exception("failed to close the frame source")


def bgr_to_nv12(frame: NDArray[Any]) -> NDArray[Any]:
    """Convert an even-sized BGR frame into one NV12 buffer of shape (H*3/2, W).

    NV12 is a full-resolution Y plane followed by one half-resolution plane of
    interleaved U,V samples. OpenCV produces planar I420 (BT.601), which is
    re-packed here; OpenCV releases the GIL for the colour conversion itself.
    """
    _validate_bgr_frame(frame)
    height, width = frame.shape[:2]
    if width % 2 or height % 2:
        raise ValueError("NV12 needs even frame dimensions")
    # Index planes by flat offset: when height % 4 == 2 a chroma plane does not
    # end on a row boundary of OpenCV's (H*3/2, W) I420 array.
    planes = cv2.cvtColor(frame, cv2.COLOR_BGR2YUV_I420).reshape(-1)
    luma = height * width
    chroma_size = luma // 4
    nv12 = np.empty((height * 3 // 2, width), dtype=np.uint8)
    nv12[:height] = planes[:luma].reshape(height, width)
    chroma = nv12[height:]
    chroma[:, 0::2] = planes[luma : luma + chroma_size].reshape(height // 2, width // 2)
    chroma[:, 1::2] = planes[luma + chroma_size :].reshape(height // 2, width // 2)
    return nv12


def fit_to_output(
    frame: NDArray[Any],
    width: int,
    height: int,
) -> NDArray[Any]:
    """Scale ``frame`` into an exact ``width`` x ``height`` BGR image.

    The aspect ratio is preserved and any remaining area is filled with black,
    so a 4:3 camera does not arrive at the virtual camera horizontally
    stretched. The result is always exactly the requested size because the
    virtual-camera device negotiates one fixed frame size.
    """
    _validate_bgr_frame(frame)
    if width <= 0 or height <= 0:
        raise ValueError("output dimensions must be greater than zero")

    source_height, source_width = frame.shape[:2]
    if (source_width, source_height) == (width, height):
        return frame

    scale = min(width / source_width, height / source_height)
    scaled_width = max(1, min(width, round(source_width * scale)))
    scaled_height = max(1, min(height, round(source_height * scale)))
    interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    scaled = cv2.resize(
        frame,
        (scaled_width, scaled_height),
        interpolation=interpolation,
    )
    if (scaled_width, scaled_height) == (width, height):
        return scaled

    canvas = np.zeros((height, width, 3), dtype=np.uint8)
    left = (width - scaled_width) // 2
    top = (height - scaled_height) // 2
    canvas[top : top + scaled_height, left : left + scaled_width] = scaled
    return canvas


def publish_anonymized_stream(
    source: FrameSource,
    detector: FaceDetector,
    sink: VirtualCameraSink,
    *,
    output_width: int = DEFAULT_OUTPUT_WIDTH,
    output_height: int = DEFAULT_OUTPUT_HEIGHT,
    settings: AnonymizationSettings | None = None,
    whitelist: WhitelistPolicy | None = None,
    target_fps: int = DEFAULT_TARGET_FPS,
    detection_interval: int = 1,
    stop_event: Event | None = None,
    statistics: PublishStatistics | None = None,
) -> PublishStatistics:
    """Anonymize frames from ``source`` and publish them to ``sink``.

    Runs until ``stop_event`` is set or the source fails. The source is read on
    a background thread so capture cost overlaps inference cost. When the
    source has produced no new frame for a tick, the most recent anonymized
    frame is sent again, keeping the published frame rate steady rather than
    letting the consumer see a stalled camera.

    ``whitelist`` keeps enrolled faces visible; without it every detected face
    is anonymized. If a frame cannot be detected or anonymized, a black frame
    is published and the error is raised: the source frame is never published
    unprocessed.

    ``detection_interval`` runs the detector on one of every N processed source
    frames and reuses the previous frame's anonymization targets in between,
    trading detection freshness for throughput. ``1`` (the default) detects on
    every frame. Values above ``1`` reuse stale boxes; the padding on those reuse
    frames is auto-expanded in proportion to their age (capped) so a moving face
    stays covered, but keep N small for privacy.
    """
    _validate_output_size(output_width, output_height)
    if isinstance(target_fps, bool) or not isinstance(target_fps, int):
        raise TypeError("target_fps must be an integer")
    if target_fps <= 0:
        raise ValueError("target_fps must be greater than zero")
    if isinstance(detection_interval, bool) or not isinstance(detection_interval, int):
        raise TypeError("detection_interval must be an integer")
    if detection_interval <= 0:
        raise ValueError("detection_interval must be greater than zero")

    options = settings or AnonymizationSettings()
    # Track-aware whitelist cache is opt-in; without it the detector embeds every
    # face on every detection frame exactly as before.
    whitelist_gate = (
        TrackedWhitelistGate(
            whitelist, reverify_interval=options.whitelist_reverify_interval
        )
        if whitelist is not None and options.whitelist_reverify_interval > 0
        else None
    )
    stats = statistics if statistics is not None else PublishStatistics()
    stop = stop_event or Event()
    period = 1.0 / target_fps
    black = np.zeros((output_height, output_width, 3), dtype=np.uint8)

    capture = LatestFrameCapture(source)
    capture.start()
    logger.info(
        "publishing %s to %s at %dx%d (method=%s, whitelist=%s)",
        source.description,
        sink.device,
        output_width,
        output_height,
        options.method,
        "on" if whitelist is not None else "off",
    )

    # Producer/consumer split. A processing thread runs fit + detect + blur as
    # fast as it can and keeps only the newest finished frame; this thread sends
    # at a steady ``target_fps`` cadence, repeating the last frame when the
    # processor has not produced a new one. Decoupling the send cadence from
    # per-frame processing cost gives the consumer (OBS, Zoom) a steady stream
    # instead of one that stutters with detection time. Only this thread touches
    # the sink, so fail-closed stays single-threaded: on a processing failure the
    # processor records the error and this thread sends black once and re-raises.
    handoff = Lock()
    latest_output: NDArray[Any] | None = None
    latest_seq = 0
    proc_error: BaseException | None = None
    send_black = False

    def _process() -> None:
        nonlocal latest_output, latest_seq, proc_error, send_black
        last_sequence = 0
        processed_frames = 0
        frames_since_detect = 0
        cached_targets: list[Detection] | None = None
        try:
            while not stop.is_set():
                newest = capture.wait_newer(last_sequence, _FRAME_WAIT_TIMEOUT_SECONDS)
                if newest is None:
                    continue
                frame, sequence = newest
                started = perf_counter()
                dropped = max(0, sequence - last_sequence - 1)
                last_sequence = sequence
                run_detection = (
                    cached_targets is None
                    or processed_frames % detection_interval == 0
                )
                # Auto-padding: on a reuse (skip) frame the boxes are stale, so a
                # face that moved since the last detection can drift out from
                # under its blur. Expand the padding in proportion to how many
                # frames old the boxes are, capped, so a fast face stays covered.
                # Fresh detection frames use the unchanged padding.
                if run_detection:
                    frames_since_detect = 0
                    effective_padding = options.padding_ratio
                else:
                    frames_since_detect += 1
                    effective_padding = min(
                        _MAX_PADDING_RATIO,
                        options.padding_ratio * (1.0 + frames_since_detect),
                    )
                try:
                    fitted = fit_to_output(frame, output_width, output_height)
                    result = anonymize_high_resolution_frame(
                        fitted,
                        detector,
                        detection_max_edge=options.detection_max_edge,
                        method=options.method,
                        blur_strength=options.blur_strength,
                        pixel_blocks=options.pixel_blocks,
                        fill_color=options.fill_color,
                        padding_ratio=effective_padding,
                        whitelist=whitelist,
                        whitelist_gate=whitelist_gate,
                        reuse_targets=None if run_detection else cached_targets,
                    )
                except BaseException as error:  # noqa: BLE001 - surfaced to sender
                    # The sender publishes black rather than an unprocessed face,
                    # then re-raises this error.
                    with handoff:
                        proc_error = error
                        send_black = True
                    return
                processed_frames += 1
                if run_detection:
                    cached_targets = result.anonymized_detections
                    stats.faces_detected += len(result.detections)
                stats.dropped_source_frames += dropped
                stats.faces_anonymized += len(result.anonymized_detections)
                stats.processing_ms.append((perf_counter() - started) * 1000)
                with handoff:
                    latest_output = result.frame
                    latest_seq += 1
        except BaseException as error:  # noqa: BLE001 - e.g. capture read failed
            with handoff:
                proc_error = error

    processor = Thread(target=_process, name="projectblur-processor", daemon=True)
    processor.start()

    sent_seq = 0
    next_tick = perf_counter()
    try:
        while not stop.is_set():
            with handoff:
                error = proc_error
                black_now = send_black
                output = latest_output
                sequence = latest_seq
            if error is not None:
                # Fail-closed: a processing failure sends black (never the source
                # frame) once, then propagates. A capture failure has no frame to
                # blacken and simply propagates.
                if black_now:
                    sink.send(black)
                raise error
            if output is not None:
                sink.send(output)
                if sequence != sent_seq:
                    sent_seq = sequence
                    stats.published_frames += 1
                else:
                    stats.repeated_frames += 1
            # Deadline pacing: sleep to the next absolute tick, so sleep overshoot
            # and send cost do not accumulate into a lower frame rate. A sink that
            # stalls for more than a period resynchronises instead of bursting.
            next_tick += period
            delay = next_tick - perf_counter()
            if delay > 0:
                sleep(delay)
            elif delay < -period:
                next_tick = perf_counter()
    finally:
        stop.set()
        processor.join(timeout=2.0)
        capture.stop()
        stats.failed_reads = capture.failed_reads

    return stats


def _validate_output_size(width: int, height: int) -> None:
    for value, name in ((width, "width"), (height, "height")):
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"output {name} must be an integer")
        if value <= 0:
            raise ValueError(f"output {name} must be greater than zero")


def _validate_bgr_frame(frame: NDArray[Any]) -> None:
    if not isinstance(frame, np.ndarray):
        raise TypeError("frame must be a NumPy array")
    if frame.dtype != np.uint8:
        raise ValueError("frame must use uint8 pixels")
    if frame.size == 0 or frame.ndim != 3 or frame.shape[2] != 3:
        raise ValueError("frame must be a non-empty HxWx3 BGR array")
