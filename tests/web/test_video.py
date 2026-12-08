"""Unit tests for uploaded-video anonymization without a real detector.

The detector is mocked, but OpenCV's real video reader and writer run so the
encode/decode round trip and temporary-file handling are actually exercised. A
small synthetic clip is built in memory for each test.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np
from fastapi import HTTPException

from projectblur.web.app import blur_uploaded_video
from projectblur.web.video import (
    VIDEO_OUTPUT_FORMATS,
    anonymize_video_bytes,
)


def _make_clip(frames: int = 4, width: int = 64, height: int = 48) -> bytes:
    """Encode a tiny synthetic MP4 clip and return its bytes."""
    handle, path = tempfile.mkstemp(suffix=".mp4")
    os.close(handle)
    try:
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(path, fourcc, 10.0, (width, height))
        if not writer.isOpened():
            raise unittest.SkipTest("OpenCV cannot encode mp4v on this machine")
        for index in range(frames):
            frame = np.full((height, width, 3), index * 10 % 255, dtype=np.uint8)
            writer.write(frame)
        writer.release()
        with open(path, "rb") as file:
            return file.read()
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _detector(faces: int = 1) -> Mock:
    detector = Mock()
    detector.detect.return_value = [
        {
            "confidence": 0.99,
            "bbox": {"x1": 8, "y1": 8, "x2": 28, "y2": 28},
            "landmarks": {},
        }
        for _ in range(faces)
    ]
    return detector


class AnonymizeVideoBytesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clip = _make_clip(frames=4)

    def test_processes_every_frame_and_returns_playable_output(self) -> None:
        result = anonymize_video_bytes(self.clip, _detector(1), output_format="mp4")

        self.assertEqual(result.output_format, "mp4")
        self.assertEqual(result.media_type, "video/mp4")
        self.assertEqual(result.frames, 4)
        self.assertEqual(result.faces_detected, 4)
        self.assertGreater(len(result.content), 0)

        # The returned bytes decode back into the same frame count.
        handle, path = tempfile.mkstemp(suffix=".mp4")
        os.close(handle)
        try:
            with open(path, "wb") as file:
                file.write(result.content)
            capture = cv2.VideoCapture(path)
            self.assertTrue(capture.isOpened())
            decoded = 0
            while True:
                read, _ = capture.read()
                if not read:
                    break
                decoded += 1
            capture.release()
        finally:
            os.unlink(path)
        self.assertEqual(decoded, 4)

    def test_reports_progress_for_each_frame(self) -> None:
        seen: list[tuple[int, int]] = []
        anonymize_video_bytes(
            self.clip, _detector(0), progress=lambda done, total: seen.append((done, total))
        )
        self.assertEqual([done for done, _ in seen], [1, 2, 3, 4])

    def test_every_declared_output_format_encodes(self) -> None:
        for name in VIDEO_OUTPUT_FORMATS:
            with self.subTest(output_format=name):
                result = anonymize_video_bytes(
                    self.clip, _detector(0), output_format=name
                )
                self.assertEqual(result.output_format, name)
                self.assertGreater(len(result.content), 0)

    def test_rejects_unknown_output_format(self) -> None:
        with self.assertRaises(ValueError):
            anonymize_video_bytes(self.clip, _detector(0), output_format="gif")

    def test_rejects_unknown_input_format(self) -> None:
        with self.assertRaises(ValueError):
            anonymize_video_bytes(self.clip, _detector(0), input_format="gif")

    def test_rejects_empty_upload(self) -> None:
        with self.assertRaises(ValueError):
            anonymize_video_bytes(b"", _detector(0))

    def test_rejects_a_file_that_is_not_a_video(self) -> None:
        with self.assertRaises(ValueError):
            anonymize_video_bytes(b"not a video at all", _detector(0))

    def test_whitelist_keeps_authorized_faces_visible(self) -> None:
        from projectblur.web.processing import WhitelistPolicy

        embedder = Mock()
        embedder.model_version = "sface-2021dec"
        embedder.embed.return_value = np.ones(4, dtype=np.float32)
        store = Mock()
        store.identities.return_value = [Mock()]
        store.match.return_value = ("Alice", 0.99)
        policy = WhitelistPolicy(embedder=embedder, store=store)

        result = anonymize_video_bytes(
            self.clip, _detector(1), whitelist=policy
        )
        # The single detected face matched an enrolled identity every frame, so
        # nothing was anonymized.
        self.assertEqual(result.faces_detected, 0)

    def test_does_not_leak_temporary_files(self) -> None:
        before = set(os.listdir(tempfile.gettempdir()))
        anonymize_video_bytes(self.clip, _detector(0))
        after = set(os.listdir(tempfile.gettempdir()))
        self.assertEqual(after - before, set())


class BlurVideoRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clip = _make_clip(frames=3)

    @patch("projectblur.web.app.get_detector")
    def test_route_returns_video_with_headers(self, get_detector: Mock) -> None:
        get_detector.return_value = _detector(1)

        response = blur_uploaded_video(self.clip, "mp4", "mp4")

        self.assertEqual(response.media_type, "video/mp4")
        self.assertEqual(response.headers["x-frames-processed"], "3")
        self.assertEqual(response.headers["x-faces-detected"], "3")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertIn("attachment", response.headers["content-disposition"])
        self.assertIn(".mp4", response.headers["content-disposition"])
        self.assertGreater(len(response.body), 0)

    @patch("projectblur.web.app.get_detector", return_value=Mock())
    def test_route_rejects_invalid_video(self, _get_detector: Mock) -> None:
        with self.assertRaises(HTTPException) as caught:
            blur_uploaded_video(b"not a video", "mp4", "mp4")
        self.assertEqual(caught.exception.status_code, 400)

    @patch("projectblur.web.app.get_detector", return_value=Mock())
    def test_route_rejects_unknown_output_format(self, _get_detector: Mock) -> None:
        with self.assertRaises(HTTPException) as caught:
            blur_uploaded_video(self.clip, "mp4", "gif")
        self.assertEqual(caught.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
