"""Tests for the virtual-camera publishing pipeline.

No test opens a real virtual camera: the sink is a recording fake, so these run
without a virtual-camera driver, a webcam, or a model.
"""

from __future__ import annotations

import sys
import threading
import time
import types
import unittest
from unittest.mock import Mock, patch

import cv2

import numpy as np

from projectblur.pipeline import (
    AnonymizationSettings,
    PublishStatistics,
    fit_to_output,
    publish_anonymized_stream,
)
from projectblur.pipeline.virtual_camera import (
    LatestFrameCapture,
    PyVirtualCamSink,
    bgr_to_nv12,
)


class FitToOutputTests(unittest.TestCase):
    def test_returns_same_object_when_already_exact_size(self) -> None:
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        self.assertIs(fit_to_output(frame, 1280, 720), frame)

    def test_letterboxes_without_stretching(self) -> None:
        frame = np.full((480, 640, 3), 200, dtype=np.uint8)
        fitted = fit_to_output(frame, 1280, 720)
        self.assertEqual(fitted.shape, (720, 1280, 3))
        # 4:3 content in a 16:9 frame leaves black pillars, not stretched pixels.
        self.assertTrue(bool((fitted[:, :10] == 0).all()))
        self.assertTrue(bool((fitted[:, -10:] == 0).all()))
        self.assertEqual(int(fitted[360, 640, 0]), 200)

    def test_downscales_same_aspect_without_bars(self) -> None:
        frame = np.full((1080, 1920, 3), 111, dtype=np.uint8)
        fitted = fit_to_output(frame, 1280, 720)
        self.assertEqual(fitted.shape, (720, 1280, 3))
        self.assertTrue(bool((fitted == 111).all()))

    def test_rejects_non_bgr_frame(self) -> None:
        with self.assertRaises(ValueError):
            fit_to_output(np.zeros((720, 1280, 4), dtype=np.uint8), 1280, 720)


class _ListSource:
    """A frame source that yields prepared frames then blank frames."""

    def __init__(self, frames: list[np.ndarray]) -> None:
        self._frames = frames
        self._index = 0
        self.closed = False
        self.description = "test-source 1280x720"

    def read(self) -> np.ndarray | None:
        if self._index < len(self._frames):
            frame = self._frames[self._index]
            self._index += 1
            return frame
        return np.zeros((720, 1280, 3), dtype=np.uint8)

    def close(self) -> None:
        self.closed = True


class _StalledSource(_ListSource):
    """A source that produces one frame and then never produces another."""

    def read(self) -> np.ndarray | None:
        if self._index < len(self._frames):
            frame = self._frames[self._index]
            self._index += 1
            return frame
        return None


class _RecordingSink:
    """A virtual-camera sink that keeps every frame it was sent."""

    device = "test-virtual-camera"

    def __init__(self) -> None:
        self.frames: list[np.ndarray] = []
        self.closed = False

    def send(self, frame: np.ndarray) -> None:
        assert frame.ndim == 3 and frame.shape[2] == 3
        self.frames.append(frame.copy())

    def close(self) -> None:
        self.closed = True


def _run_until(
    stats: PublishStatistics,
    predicate,
    stop: threading.Event,
) -> threading.Thread:
    """Set ``stop`` once ``predicate`` holds, or after a two-second timeout."""

    def watch() -> None:
        waited = 0.0
        while waited < 2.0 and not predicate():
            stop.wait(0.01)
            waited += 0.01
        stop.set()

    thread = threading.Thread(target=watch)
    thread.start()
    return thread


class PublishStreamTests(unittest.TestCase):
    def test_rejects_a_non_positive_output_size(self) -> None:
        with self.assertRaises(ValueError):
            publish_anonymized_stream(
                _ListSource([]),
                Mock(),
                _RecordingSink(),
                output_width=0,
                output_height=720,
            )

    def test_publishes_bgr_frames_and_closes_source(self) -> None:
        frame = np.full((720, 1280, 3), 90, dtype=np.uint8)
        source = _ListSource([frame])
        detector = Mock()
        detector.detect.return_value = []
        sink = _RecordingSink()
        stop = threading.Event()
        stats = PublishStatistics()

        watcher = _run_until(stats, lambda: stats.published_frames >= 1, stop)
        publish_anonymized_stream(
            source,
            detector,
            sink,
            output_width=1280,
            output_height=720,
            target_fps=30,
            stop_event=stop,
            statistics=stats,
        )
        watcher.join()

        self.assertGreaterEqual(stats.published_frames, 1)
        self.assertTrue(source.closed)
        self.assertEqual(sink.frames[0].shape, (720, 1280, 3))

    def test_repeats_the_last_frame_while_the_source_stalls(self) -> None:
        frame = np.full((720, 1280, 3), 90, dtype=np.uint8)
        source = _StalledSource([frame])
        detector = Mock()
        detector.detect.return_value = []
        sink = _RecordingSink()
        stop = threading.Event()
        stats = PublishStatistics()

        watcher = _run_until(stats, lambda: stats.repeated_frames >= 2, stop)
        publish_anonymized_stream(
            source,
            detector,
            sink,
            output_width=1280,
            output_height=720,
            target_fps=60,
            stop_event=stop,
            statistics=stats,
        )
        watcher.join()

        # A stalled source keeps the published frame rate steady instead of
        # letting a consumer application see a dead camera.
        self.assertGreaterEqual(stats.repeated_frames, 2)
        self.assertEqual(stats.published_frames, 1)
        self.assertGreater(stats.failed_reads, 0)

    def test_publishes_black_instead_of_an_unprocessed_frame_on_failure(self) -> None:
        frame = np.full((720, 1280, 3), 200, dtype=np.uint8)
        source = _ListSource([frame])
        detector = Mock()
        detector.detect.side_effect = RuntimeError("detector crashed")
        sink = _RecordingSink()
        stop = threading.Event()

        with self.assertRaisesRegex(RuntimeError, "detector crashed"):
            publish_anonymized_stream(
                source,
                detector,
                sink,
                output_width=1280,
                output_height=720,
                target_fps=30,
                stop_event=stop,
            )

        # The source frame is bright; only a black frame may reach the sink.
        self.assertEqual(len(sink.frames), 1)
        self.assertTrue(bool((sink.frames[0] == 0).all()))
        self.assertTrue(source.closed)

    def test_rejects_a_non_positive_detection_interval(self) -> None:
        with self.assertRaises(ValueError):
            publish_anonymized_stream(
                _ListSource([]),
                Mock(),
                _RecordingSink(),
                output_width=1280,
                output_height=720,
                detection_interval=0,
            )

    def test_detection_interval_detects_then_reuses_targets(self) -> None:
        frame = np.full((720, 1280, 3), 90, dtype=np.uint8)
        source = _ListSource([frame])
        detector = Mock()
        detector.detect.return_value = []
        sink = _RecordingSink()
        stop = threading.Event()
        stats = PublishStatistics()

        with patch(
            "projectblur.pipeline.virtual_camera.anonymize_high_resolution_frame"
        ) as anonymize:
            anonymize.return_value = Mock(
                frame=np.zeros((720, 1280, 3), dtype=np.uint8),
                detections=[],
                anonymized_detections=[],
            )
            watcher = _run_until(stats, lambda: stats.published_frames >= 4, stop)
            publish_anonymized_stream(
                source,
                detector,
                sink,
                output_width=1280,
                output_height=720,
                target_fps=120,
                detection_interval=2,
                stop_event=stop,
                statistics=stats,
            )
            watcher.join()

        reuse_values = [call.kwargs["reuse_targets"] for call in anonymize.call_args_list]
        # Interval 2 alternates a real detection (reuse_targets is None) with a
        # reuse of the previous frame's targets (reuse_targets is a list).
        self.assertIn(None, reuse_values)
        self.assertTrue(any(value is not None for value in reuse_values))

    def test_auto_padding_expands_on_reuse_frames(self) -> None:
        # Frame-skip reuse frames get larger padding (proportional to staleness)
        # so a moving face stays covered; detection frames keep the base padding.
        frame = np.full((720, 1280, 3), 90, dtype=np.uint8)
        source = _ListSource([frame])
        detector = Mock()
        detector.detect.return_value = []
        sink = _RecordingSink()
        stop = threading.Event()
        stats = PublishStatistics()

        with patch(
            "projectblur.pipeline.virtual_camera.anonymize_high_resolution_frame"
        ) as anonymize:
            anonymize.return_value = Mock(
                frame=np.zeros((720, 1280, 3), dtype=np.uint8),
                detections=[],
                anonymized_detections=[],
            )
            watcher = _run_until(stats, lambda: anonymize.call_count >= 4, stop)
            publish_anonymized_stream(
                source,
                detector,
                sink,
                output_width=1280,
                output_height=720,
                target_fps=120,
                detection_interval=2,
                stop_event=stop,
                statistics=stats,
                settings=AnonymizationSettings(padding_ratio=0.15),
            )
            watcher.join()

        calls = anonymize.call_args_list
        detect_pads = [c.kwargs["padding_ratio"] for c in calls if c.kwargs["reuse_targets"] is None]
        reuse_pads = [c.kwargs["padding_ratio"] for c in calls if c.kwargs["reuse_targets"] is not None]
        self.assertTrue(detect_pads and all(abs(p - 0.15) < 1e-9 for p in detect_pads))
        self.assertTrue(reuse_pads and all(p > 0.15 for p in reuse_pads))

    def test_processing_runs_off_the_sender_thread(self) -> None:
        # #4: detection/blur run on a processing thread, decoupled from the
        # steady-cadence sender, so the published frame rate never stalls on
        # per-frame detection cost.
        frame = np.full((720, 1280, 3), 90, dtype=np.uint8)
        source = _ListSource([frame])
        seen: dict[str, str] = {}
        detector = Mock()

        def record(_image):
            seen["thread"] = threading.current_thread().name
            return []

        detector.detect.side_effect = record
        sink = _RecordingSink()
        stop = threading.Event()
        stats = PublishStatistics()

        watcher = _run_until(
            stats, lambda: "thread" in seen and stats.published_frames >= 1, stop
        )
        publish_anonymized_stream(
            source,
            detector,
            sink,
            output_width=1280,
            output_height=720,
            target_fps=60,
            stop_event=stop,
            statistics=stats,
        )
        watcher.join()

        self.assertIn("thread", seen)
        self.assertNotEqual(seen["thread"], "MainThread")
        self.assertIn("projectblur-processor", seen["thread"])

    def test_passes_the_whitelist_through_to_anonymization(self) -> None:
        frame = np.full((720, 1280, 3), 90, dtype=np.uint8)
        source = _ListSource([frame])
        detector = Mock()
        detector.detect.return_value = []
        sink = _RecordingSink()
        stop = threading.Event()
        stats = PublishStatistics()
        policy = object()

        with patch(
            "projectblur.pipeline.virtual_camera.anonymize_high_resolution_frame"
        ) as anonymize:
            anonymize.return_value = Mock(
                frame=np.zeros((720, 1280, 3), dtype=np.uint8),
                detections=[],
                anonymized_detections=[],
            )
            watcher = _run_until(stats, lambda: stats.published_frames >= 1, stop)
            publish_anonymized_stream(
                source,
                detector,
                sink,
                output_width=1280,
                output_height=720,
                target_fps=30,
                stop_event=stop,
                statistics=stats,
                whitelist=policy,
                settings=AnonymizationSettings(detection_max_edge=480),
            )
            watcher.join()

        self.assertIs(anonymize.call_args.kwargs["whitelist"], policy)
        self.assertEqual(anonymize.call_args.kwargs["detection_max_edge"], 480)


class LatestFrameCaptureTests(unittest.TestCase):
    def test_keeps_only_the_newest_frame_and_closes_on_stop(self) -> None:
        frames = [np.full((4, 4, 3), value, np.uint8) for value in (1, 2, 3)]
        source = _ListSource(frames)
        capture = LatestFrameCapture(source)
        capture.start()
        try:
            deadline = 2.0
            waited = 0.0
            latest = None
            while waited < deadline:
                latest = capture.latest()
                if latest is not None and latest[1] >= len(frames):
                    break
                threading.Event().wait(0.01)
                waited += 0.01
            self.assertIsNotNone(latest)
        finally:
            capture.stop()
        self.assertTrue(source.closed)


    def test_wait_newer_returns_new_frames_and_times_out(self) -> None:
        source = _StalledSource([np.full((4, 4, 3), 7, np.uint8)])
        capture = LatestFrameCapture(source)
        capture.start()
        try:
            newest = capture.wait_newer(0, timeout=2.0)
            self.assertIsNotNone(newest)
            self.assertEqual(newest[1], 1)
            # The stalled source never produces a second frame.
            self.assertIsNone(capture.wait_newer(1, timeout=0.05))
        finally:
            capture.stop()

    def test_wait_newer_raises_when_capture_fails(self) -> None:
        source = Mock()
        source.read.side_effect = OSError("device lost")
        capture = LatestFrameCapture(source)
        capture.start()
        try:
            with self.assertRaises(RuntimeError):
                capture.wait_newer(0, timeout=2.0)
        finally:
            capture.stop()


class SendPacingTests(unittest.TestCase):
    def test_sends_close_to_the_target_rate(self) -> None:
        # Regression guard: pacing with Event.wait rounded a 33 ms period up to
        # 46.5 ms on Windows, so a 30 FPS target published only ~21.5 FPS.
        detector = Mock()
        detector.detect.return_value = []
        sink = _RecordingSink()
        stop = threading.Event()
        timer = threading.Timer(1.5, stop.set)
        timer.start()
        publish_anonymized_stream(
            _ListSource([]),
            detector,
            sink,
            output_width=64,
            output_height=36,
            target_fps=30,
            stop_event=stop,
        )
        timer.join()
        # 1.5 s at 30 FPS is ~45 sends; require at least 25 FPS.
        self.assertGreaterEqual(len(sink.frames), 38)


def _fake_pyvirtualcam(reject_nv12: bool = False) -> types.ModuleType:
    """Return a stand-in pyvirtualcam module that records what is sent."""
    module = types.ModuleType("pyvirtualcam")
    module.PixelFormat = types.SimpleNamespace(BGR="BGR", NV12="NV12")

    class Camera:
        def __init__(self, *, width, height, fps, fmt, backend, device) -> None:
            if reject_nv12 and fmt == "NV12":
                raise ValueError("unsupported format")
            self.fmt = fmt
            self.device = "fake-camera"
            self.backend = "fake"
            self.sent: list[np.ndarray] = []
            module.last_camera = self

        def send(self, frame: np.ndarray) -> None:
            self.sent.append(frame)

        def close(self) -> None:
            pass

    module.Camera = Camera
    return module


class PyVirtualCamSinkTests(unittest.TestCase):
    def test_even_size_sends_nv12_and_converts_each_frame_once(self) -> None:
        fake = _fake_pyvirtualcam()
        frame = np.full((36, 64, 3), (10, 120, 200), np.uint8)
        with patch.dict(sys.modules, {"pyvirtualcam": fake}):
            sink = PyVirtualCamSink(width=64, height=36, fps=30)
            with patch(
                "projectblur.pipeline.virtual_camera.bgr_to_nv12",
                wraps=bgr_to_nv12,
            ) as convert:
                sink.send(frame)
                sink.send(frame)  # a repeat of the same object reuses the conversion
                sink.send(frame.copy())  # a new frame object is converted again
            sink.close()
        camera = fake.last_camera
        self.assertEqual(camera.fmt, "NV12")
        self.assertEqual(convert.call_count, 2)
        self.assertEqual(camera.sent[0].shape, (54, 64))
        self.assertIs(camera.sent[0], camera.sent[1])

    def test_odd_size_or_rejected_nv12_falls_back_to_bgr(self) -> None:
        for width, height, reject in ((65, 36, False), (64, 36, True)):
            fake = _fake_pyvirtualcam(reject_nv12=reject)
            frame = np.zeros((height, width, 3), np.uint8)
            with patch.dict(sys.modules, {"pyvirtualcam": fake}):
                sink = PyVirtualCamSink(width=width, height=height, fps=30)
                sink.send(frame)
                sink.close()
            self.assertEqual(fake.last_camera.fmt, "BGR")
            self.assertIs(fake.last_camera.sent[0], frame)


class BgrToNv12Tests(unittest.TestCase):
    def test_matches_opencv_planes_with_interleaved_chroma(self) -> None:
        # 38 rows: height % 4 == 2, where a chroma plane is not row-aligned.
        rng = np.random.default_rng(1)
        frame = rng.integers(0, 256, (38, 64, 3), dtype=np.uint8)
        planes = cv2.cvtColor(frame, cv2.COLOR_BGR2YUV_I420).reshape(-1)
        luma, quarter = 38 * 64, 38 * 64 // 4

        nv12 = bgr_to_nv12(frame)

        self.assertEqual(nv12.shape, (57, 64))
        np.testing.assert_array_equal(nv12[:38].reshape(-1), planes[:luma])
        chroma = nv12[38:]
        np.testing.assert_array_equal(chroma[:, 0::2].reshape(-1), planes[luma : luma + quarter])
        np.testing.assert_array_equal(chroma[:, 1::2].reshape(-1), planes[luma + quarter :])

    def test_rejects_odd_dimensions(self) -> None:
        with self.assertRaises(ValueError):
            bgr_to_nv12(np.zeros((35, 64, 3), np.uint8))


if __name__ == "__main__":
    unittest.main()
