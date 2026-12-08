"""Tests for reduced-resolution detection on full-resolution frames."""

from __future__ import annotations

import unittest
from unittest.mock import Mock

import numpy as np

from projectblur.pipeline import anonymize_high_resolution_frame
from projectblur.whitelist import WhitelistPolicy
from projectblur.whitelist.schema import Identity


class HighResolutionFrameTests(unittest.TestCase):
    def test_maps_reduced_detections_to_full_resolution(self) -> None:
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        checker = np.indices((300, 600)).sum(axis=0) % 2
        frame[300:600, 600:1200] = np.repeat(
            (checker * 255).astype(np.uint8)[:, :, None],
            3,
            axis=2,
        )
        detector = Mock()
        detector.detect.return_value = [
            {
                "confidence": 0.9,
                "bbox": {"x1": 200, "y1": 100, "x2": 400, "y2": 200},
                "landmarks": {"nose": [300.0, 150.0]},
            }
        ]

        result = anonymize_high_resolution_frame(
            frame,
            detector,
            detection_max_edge=640,
            blur_strength=9,
            padding_ratio=0,
        )

        self.assertEqual((result.detection_width, result.detection_height), (640, 360))
        self.assertEqual(
            result.detections[0]["bbox"],
            {"x1": 600, "y1": 300, "x2": 1200, "y2": 600},
        )
        self.assertEqual(result.detections[0]["landmarks"]["nose"], [900.0, 450.0])
        self.assertEqual(detector.detect.call_args.args[0].shape, (360, 640, 3))
        np.testing.assert_array_equal(result.frame[:250], frame[:250])
        self.assertFalse(np.array_equal(result.frame[300:600, 600:1200], frame[300:600, 600:1200]))

    def test_does_not_upscale_small_frames(self) -> None:
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        detector = Mock()
        detector.detect.return_value = []

        result = anonymize_high_resolution_frame(frame, detector, detection_max_edge=640)

        self.assertEqual((result.detection_width, result.detection_height), (320, 240))
        self.assertIs(detector.detect.call_args.args[0], frame)
        np.testing.assert_array_equal(result.frame, frame)

    def test_reuse_targets_skips_the_detector_and_still_blurs(self) -> None:
        frame, _ = _face_frame()
        detector = Mock()
        reuse = [
            {
                "confidence": 0.9,
                "bbox": {"x1": 120, "y1": 80, "x2": 200, "y2": 160},
                "landmarks": {"nose": [160.0, 120.0]},
            }
        ]

        result = anonymize_high_resolution_frame(
            frame,
            detector,
            blur_strength=9,
            padding_ratio=0,
            reuse_targets=reuse,
        )

        detector.detect.assert_not_called()
        self.assertEqual(result.anonymized_detections, reuse)
        self.assertEqual(result.detections, reuse)
        self.assertFalse(np.array_equal(result.frame[80:160, 120:200], frame[80:160, 120:200]))

    def test_reuse_empty_targets_leaves_frame_unchanged(self) -> None:
        frame = np.full((240, 320, 3), 200, dtype=np.uint8)
        detector = Mock()

        result = anonymize_high_resolution_frame(frame, detector, reuse_targets=[])

        detector.detect.assert_not_called()
        self.assertEqual(result.anonymized_detections, [])
        np.testing.assert_array_equal(result.frame, frame)

    def test_rejects_invalid_detection_size(self) -> None:
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            anonymize_high_resolution_frame(
                np.zeros((2, 2, 3), dtype=np.uint8),
                Mock(),
                detection_max_edge=0,
            )


class _FakeEmbedder:
    """Return a fixed embedding without loading a model."""

    model_version = "fake-embedder-v1"

    def embed(self, image: np.ndarray, detection: dict) -> np.ndarray:
        return np.asarray([1.0, 0.0], dtype=np.float32)


class _FakeStore:
    """A whitelist store whose match outcome is fixed per test."""

    def __init__(self, match_result: object) -> None:
        self.match_result = match_result

    def identities(self) -> list[Identity]:
        return [Identity("Ada", 1, "2026-08-30")]

    def match(self, embedding: np.ndarray, model_version: str, threshold: float):
        if isinstance(self.match_result, Exception):
            raise self.match_result
        return self.match_result


def _face_frame() -> tuple[np.ndarray, Mock]:
    """Return a textured frame plus a detector reporting one face in it."""
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    checker = np.indices((80, 80)).sum(axis=0) % 2
    frame[80:160, 120:200] = np.repeat(
        (checker * 255).astype(np.uint8)[:, :, None], 3, axis=2
    )
    detector = Mock()
    detector.detect.return_value = [
        {
            "confidence": 0.9,
            "bbox": {"x1": 120, "y1": 80, "x2": 200, "y2": 160},
            "landmarks": {
                "right_eye": [140.0, 100.0],
                "left_eye": [180.0, 100.0],
                "nose": [160.0, 120.0],
                "mouth_right": [145.0, 140.0],
                "mouth_left": [175.0, 140.0],
            },
        }
    ]
    return frame, detector


class WhitelistTests(unittest.TestCase):
    def test_leaves_an_enrolled_face_visible(self) -> None:
        frame, detector = _face_frame()

        result = anonymize_high_resolution_frame(
            frame,
            detector,
            blur_strength=9,
            padding_ratio=0,
            whitelist=WhitelistPolicy(
                embedder=_FakeEmbedder(),
                store=_FakeStore(("Ada", 0.81)),
            ),
        )

        self.assertEqual(len(result.detections), 1)
        self.assertEqual(result.anonymized_detections, [])
        np.testing.assert_array_equal(result.frame, frame)

    def test_anonymizes_an_unmatched_face(self) -> None:
        frame, detector = _face_frame()

        result = anonymize_high_resolution_frame(
            frame,
            detector,
            blur_strength=9,
            padding_ratio=0,
            whitelist=WhitelistPolicy(
                embedder=_FakeEmbedder(),
                store=_FakeStore(None),
            ),
        )

        self.assertEqual(len(result.anonymized_detections), 1)
        self.assertFalse(np.array_equal(result.frame, frame))

    def test_anonymizes_when_the_whitelist_stage_fails(self) -> None:
        frame, detector = _face_frame()

        result = anonymize_high_resolution_frame(
            frame,
            detector,
            blur_strength=9,
            padding_ratio=0,
            whitelist=WhitelistPolicy(
                embedder=_FakeEmbedder(),
                store=_FakeStore(RuntimeError("store offline")),
            ),
        )

        # Fail-closed: an unusable whitelist must never leave a face visible.
        self.assertEqual(len(result.anonymized_detections), 1)
        self.assertFalse(np.array_equal(result.frame, frame))

    def test_anonymizes_every_face_without_a_whitelist(self) -> None:
        frame, detector = _face_frame()

        result = anonymize_high_resolution_frame(
            frame, detector, blur_strength=9, padding_ratio=0
        )

        self.assertEqual(result.anonymized_detections, result.detections)
        self.assertFalse(np.array_equal(result.frame, frame))


if __name__ == "__main__":
    unittest.main()
