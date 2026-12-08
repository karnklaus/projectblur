"""Offline unit tests for the SFace embedding adapter.

The model is mocked; these tests never download weights or run inference.
"""

from __future__ import annotations

from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import numpy as np

from projectblur.whitelist.embedding import SFACE_MODEL_VERSION, SFaceEmbedder

IMAGE = np.zeros((120, 120, 3), dtype=np.uint8)


def detection() -> dict:
    return {
        "confidence": 0.9,
        "bbox": {"x1": 10, "y1": 20, "x2": 60, "y2": 90},
        "landmarks": {
            "right_eye": [22.0, 40.0],
            "left_eye": [48.0, 40.0],
            "nose": [35.0, 55.0],
            "mouth_right": [25.0, 72.0],
            "mouth_left": [45.0, 72.0],
        },
    }


class SFaceEmbedderTests(unittest.TestCase):
    def test_aligns_then_embeds_and_returns_a_unit_vector(self) -> None:
        backend = Mock()
        backend.alignCrop.return_value = np.zeros((112, 112, 3), dtype=np.uint8)
        backend.feature.return_value = np.asarray([[3.0, 4.0]], dtype=np.float32)

        with (
            patch.object(Path, "is_file", return_value=True),
            patch(
                "projectblur.whitelist.embedding.cv2.FaceRecognizerSF.create",
                return_value=backend,
            ) as create,
        ):
            embedder = SFaceEmbedder(Path("models/sface-test.onnx"))
            vector = embedder.embed(IMAGE, detection())

        create.assert_called_once_with(str(Path("models/sface-test.onnx")), "")
        backend.alignCrop.assert_called_once()
        self.assertAlmostEqual(float(np.linalg.norm(vector)), 1.0, places=6)
        self.assertEqual(vector.shape, (2,))

    def test_passes_the_detection_row_to_align_crop(self) -> None:
        backend = Mock()
        backend.alignCrop.return_value = np.zeros((112, 112, 3), dtype=np.uint8)
        backend.feature.return_value = np.asarray([[1.0, 0.0]], dtype=np.float32)

        with (
            patch.object(Path, "is_file", return_value=True),
            patch(
                "projectblur.whitelist.embedding.cv2.FaceRecognizerSF.create",
                return_value=backend,
            ),
        ):
            SFaceEmbedder(Path("models/sface-test.onnx")).embed(IMAGE, detection())

        row = backend.alignCrop.call_args.args[1]
        self.assertEqual(row.shape, (1, 15))
        self.assertEqual(list(row[0][:4]), [10.0, 20.0, 50.0, 70.0])

    def test_reports_a_missing_model_before_backend_creation(self) -> None:
        embedder = SFaceEmbedder(Path("missing-sface.onnx"))

        with self.assertRaisesRegex(RuntimeError, "model is missing"):
            embedder.embed(IMAGE, detection())

    def test_rejects_an_unalignable_detection_before_loading_the_model(self) -> None:
        embedder = SFaceEmbedder(Path("missing-sface.onnx"))

        with self.assertRaises(ValueError):
            embedder.embed(IMAGE, {"bbox": {"x1": 0, "y1": 0, "x2": 10, "y2": 10}})

    def test_rejects_a_non_image_input(self) -> None:
        embedder = SFaceEmbedder(Path("missing-sface.onnx"))

        with self.assertRaisesRegex(ValueError, "BGR array"):
            embedder.embed(np.zeros((10, 10), dtype=np.uint8), detection())

    def test_exposes_a_model_version_for_stored_embeddings(self) -> None:
        self.assertEqual(SFaceEmbedder().model_version, SFACE_MODEL_VERSION)


if __name__ == "__main__":
    unittest.main()
