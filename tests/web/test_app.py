"""Unit tests for the FastAPI prototype route without real inference."""

from __future__ import annotations

import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np
from fastapi import HTTPException

from projectblur.detection import (
    OpenVinoRetinaFaceDetector,
    SCRFDDetector,
    YuNetDetector,
)
from projectblur.web.app import (
    blur_uploaded_image,
    detect_browser_frame,
    enroll_whitelist_face,
    get_detector,
    health,
    index,
    list_whitelist,
    remove_whitelist_face,
    update_whitelist_person,
)
from projectblur.whitelist import JsonWhitelistStore


class WebAppTests(unittest.TestCase):
    def setUp(self) -> None:
        checker = np.indices((40, 40)).sum(axis=0) % 2
        image = np.repeat((checker * 255).astype(np.uint8)[:, :, None], 3, axis=2)
        encoded, buffer = cv2.imencode(".png", image)
        self.assertTrue(encoded)
        self.content = buffer.tobytes()

    @patch("projectblur.web.app.get_detector")
    def test_blur_route_returns_jpeg_and_face_count(self, get_detector: Mock) -> None:
        detector = Mock()
        detector.detect.return_value = [
            {
                "confidence": 0.99,
                "bbox": {"x1": 10, "y1": 10, "x2": 30, "y2": 30},
                "landmarks": {},
            }
        ]
        get_detector.return_value = detector

        response = blur_uploaded_image(self.content, 9, 0)

        self.assertEqual(response.media_type, "image/jpeg")
        self.assertEqual(response.headers["x-faces-detected"], "1")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertIn("detect;dur=", response.headers["server-timing"])
        self.assertGreaterEqual(float(response.headers["x-detection-milliseconds"]), 0)
        self.assertGreaterEqual(float(response.headers["x-server-milliseconds"]), 0)
        self.assertGreater(len(response.body), 0)

    @patch("projectblur.web.app.get_detector", return_value=Mock())
    def test_blur_route_rejects_invalid_image(self, _get_detector: Mock) -> None:
        with self.assertRaises(HTTPException) as context:
            blur_uploaded_image(b"not an image", 45, 0.15)
        self.assertEqual(context.exception.status_code, 400)

    @patch("projectblur.web.app.get_detector")
    def test_detect_route_returns_coordinates_without_image(self, get_detector: Mock) -> None:
        detector = Mock()
        detector.detect.return_value = [
            {
                "confidence": 0.99,
                "bbox": {"x1": 10, "y1": 10, "x2": 30, "y2": 30},
                "landmarks": {},
            }
        ]
        get_detector.return_value = detector

        response = detect_browser_frame(self.content)

        self.assertEqual(response.media_type, "application/json")
        self.assertEqual(response.headers["x-faces-detected"], "1")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertIn(b'"width":40', response.body)
        self.assertIn(
            b'"boxes":[{"x1":10,"y1":10,"x2":30,"y2":30,"authorized":false}]',
            response.body,
        )
        # Whitelist matching is off by default, so no face is authorized to skip
        # anonymization and the browser still blurs every box.
        self.assertEqual(response.headers["x-whitelist-status"], "off")
        self.assertEqual(response.headers["x-faces-authorized"], "0")
        self.assertNotIn(b'"image"', response.body)
        self.assertNotIn(b'"confidence"', response.body)
        self.assertNotIn(b'"landmarks"', response.body)

    @patch("projectblur.web.app.get_detector")
    def test_detect_route_applies_min_confidence(self, get_detector: Mock) -> None:
        detector = Mock()
        detector.detect.return_value = [
            {
                "confidence": 0.6,
                "bbox": {"x1": 10, "y1": 10, "x2": 30, "y2": 30},
                "landmarks": {},
            }
        ]
        get_detector.return_value = detector

        response = detect_browser_frame(self.content, min_confidence=0.8)

        self.assertEqual(response.headers["x-faces-detected"], "0")
        self.assertIn(b'"boxes":[]', response.body)
        # The score is used for filtering only; it is never sent to the browser.
        self.assertNotIn(b'"confidence"', response.body)

    @patch("projectblur.web.app.get_whitelist_policy")
    @patch("projectblur.web.app.get_detector")
    def test_detect_route_authorizes_matched_faces_when_whitelist_on(
        self, get_detector: Mock, get_policy: Mock
    ) -> None:
        detector = Mock()
        detector.detect.return_value = [
            {
                "confidence": 0.99,
                "bbox": {"x1": 10, "y1": 10, "x2": 30, "y2": 30},
                "landmarks": {},
            }
        ]
        get_detector.return_value = detector
        embedder = Mock()
        embedder.model_version = "sface-2021dec"
        embedder.embed.return_value = np.ones(4, dtype=np.float32)
        store = Mock()
        store.identities.return_value = [Mock()]
        store.match.return_value = ("Alice", 0.9)
        from projectblur.web.processing import WhitelistPolicy

        get_policy.return_value = WhitelistPolicy(embedder=embedder, store=store)

        response = detect_browser_frame(self.content, whitelist_enabled=True)

        self.assertEqual(response.headers["x-whitelist-status"], "on")
        self.assertEqual(response.headers["x-faces-authorized"], "1")
        self.assertIn(b'"authorized":true', response.body)

    def test_index_serves_an_html_app_shell(self) -> None:
        # Phase 5: the backend serves the built Svelte SPA shell (or, in a
        # source checkout without a build, the legacy single-file page). Either
        # way it is a ProjectBlur HTML document. Feature-level UI is now verified
        # by the frontend toolchain (svelte-check), not by backend string checks.
        body = index().body.decode("utf-8")
        self.assertIn("<html", body.lower())
        self.assertIn("ProjectBlur", body)

    def test_web_detector_uses_scrfd_by_default(self) -> None:
        # DEC-011: SCRFD-2.5g is the production default detector.
        get_detector.cache_clear()
        detector = get_detector()
        self.assertIsInstance(detector, SCRFDDetector)
        get_detector.cache_clear()

    def test_health_reports_selected_backend_without_loading_model(self) -> None:
        self.assertEqual(
            health(),
            {
                "status": "ok",
                "detector": "insightface-scrfd",
            },
        )

    def test_yunet_backend_uses_configured_model(self) -> None:
        get_detector.cache_clear()
        with (
            patch("projectblur.web.app.DETECTOR_BACKEND", "yunet"),
            patch("projectblur.web.app.YUNET_MODEL_PATH", "models/test-yunet.onnx"),
        ):
            detector = get_detector()
            self.assertIsInstance(detector, YuNetDetector)
            self.assertEqual(detector.model_path.as_posix(), "models/test-yunet.onnx")
            self.assertEqual(
                health(), {"status": "ok", "detector": "opencv-yunet"}
            )
        get_detector.cache_clear()

    def test_openvino_backend_remains_explicit_rollback(self) -> None:
        get_detector.cache_clear()
        with patch("projectblur.web.app.DETECTOR_BACKEND", "openvino"):
            detector = get_detector()
            self.assertIsInstance(detector, OpenVinoRetinaFaceDetector)
            self.assertEqual(detector.device, "AUTO")
            self.assertEqual(
                health(),
                {
                    "status": "ok",
                    "detector": "retinaface-openvino",
                    "device": "AUTO",
                },
            )
        get_detector.cache_clear()


class WhitelistRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile
        from pathlib import Path

        self._dir = tempfile.TemporaryDirectory()
        self.store = JsonWhitelistStore(Path(self._dir.name) / "whitelist.json")
        self.embedder = Mock()
        self.embedder.model_version = "sface-2021dec"
        self.embedder.embed.return_value = np.ones(4, dtype=np.float32)
        image = np.full((40, 40, 3), 120, dtype=np.uint8)
        encoded, buffer = cv2.imencode(".png", image)
        self.assertTrue(encoded)
        self.content = buffer.tobytes()

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _detector(self, faces: int) -> Mock:
        detector = Mock()
        detector.detect.return_value = [
            {
                "confidence": 0.99,
                "bbox": {"x1": 10, "y1": 10, "x2": 30, "y2": 30},
                "landmarks": {},
            }
            for _ in range(faces)
        ]
        return detector

    def test_list_starts_empty_and_reports_threshold(self) -> None:
        with patch("projectblur.web.app.get_whitelist_store", return_value=self.store):
            result = list_whitelist()
        self.assertEqual(result["identities"], [])
        self.assertIn("threshold", result)

    def test_enroll_returns_identity_without_the_image(self) -> None:
        with (
            patch("projectblur.web.app.get_detector", return_value=self._detector(1)),
            patch("projectblur.web.app.get_embedder", return_value=self.embedder),
            patch("projectblur.web.app.get_whitelist_store", return_value=self.store),
        ):
            result = enroll_whitelist_face(self.content, "Alice", "staff", "2026-08-26")
        identity = result["identity"]
        self.assertEqual(identity["label"], "Alice")
        self.assertEqual(identity["reference_count"], 1)
        self.assertNotIn("embedding", identity)

    def test_enroll_rejects_a_photo_without_exactly_one_face(self) -> None:
        with (
            patch("projectblur.web.app.get_detector", return_value=self._detector(0)),
            patch("projectblur.web.app.get_embedder", return_value=self.embedder),
            patch("projectblur.web.app.get_whitelist_store", return_value=self.store),
        ):
            with self.assertRaises(HTTPException) as caught:
                enroll_whitelist_face(self.content, "Alice")
        self.assertEqual(caught.exception.status_code, 400)

    def test_disable_then_remove(self) -> None:
        with (
            patch("projectblur.web.app.get_detector", return_value=self._detector(1)),
            patch("projectblur.web.app.get_embedder", return_value=self.embedder),
            patch("projectblur.web.app.get_whitelist_store", return_value=self.store),
        ):
            enroll_whitelist_face(self.content, "Alice")
        with patch("projectblur.web.app.get_whitelist_store", return_value=self.store):
            updated = update_whitelist_person("Alice", enabled=False)
            self.assertFalse(updated["identity"]["enabled"])
            self.assertEqual(remove_whitelist_face("Alice"), {"removed_references": 1})
            with self.assertRaises(HTTPException) as caught:
                remove_whitelist_face("Alice")
        self.assertEqual(caught.exception.status_code, 404)

    def test_update_unknown_label_is_not_found(self) -> None:
        with patch("projectblur.web.app.get_whitelist_store", return_value=self.store):
            with self.assertRaises(HTTPException) as caught:
                update_whitelist_person("Ghost", enabled=False)
        self.assertEqual(caught.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
