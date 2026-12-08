"""Offline unit tests for detector-agnostic whitelist alignment."""

from __future__ import annotations

import unittest

import numpy as np

from projectblur.whitelist.alignment import (
    FACE_ROW_COLUMNS,
    LANDMARK_ORDER,
    face_box_row,
    is_alignable,
    normalize_embedding,
)


def detection(**overrides: object) -> dict:
    base = {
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
    base.update(overrides)
    return base


class FaceBoxRowTests(unittest.TestCase):
    def test_builds_the_opencv_row_layout(self) -> None:
        row = face_box_row(detection())

        self.assertEqual(row.shape, (1, FACE_ROW_COLUMNS))
        self.assertEqual(row.dtype, np.float32)
        self.assertEqual(list(row[0][:4]), [10.0, 20.0, 50.0, 70.0])
        self.assertAlmostEqual(float(row[0][14]), 0.9, places=5)

    def test_orders_landmarks_for_the_alignment_template(self) -> None:
        row = face_box_row(detection())
        landmarks = detection()["landmarks"]

        for index, name in enumerate(LANDMARK_ORDER):
            expected = landmarks[name]
            self.assertEqual(float(row[0][4 + index * 2]), expected[0])
            self.assertEqual(float(row[0][5 + index * 2]), expected[1])

    def test_rejects_a_detection_without_landmarks(self) -> None:
        with self.assertRaisesRegex(ValueError, "left_eye"):
            face_box_row(detection(landmarks={"right_eye": [1.0, 2.0]}))

    def test_rejects_a_box_without_area(self) -> None:
        with self.assertRaisesRegex(ValueError, "no area"):
            face_box_row(detection(bbox={"x1": 10, "y1": 10, "x2": 10, "y2": 40}))

    def test_rejects_a_malformed_landmark_point(self) -> None:
        landmarks = dict(detection()["landmarks"])
        landmarks["nose"] = [1.0]
        with self.assertRaisesRegex(ValueError, "nose"):
            face_box_row(detection(landmarks=landmarks))

    def test_is_alignable_reports_usability_without_raising(self) -> None:
        self.assertTrue(is_alignable(detection()))
        self.assertFalse(is_alignable(detection(landmarks={})))


class NormalizeEmbeddingTests(unittest.TestCase):
    def test_returns_a_unit_vector(self) -> None:
        vector = normalize_embedding(np.asarray([[3.0, 4.0]], dtype=np.float32))

        self.assertEqual(vector.shape, (2,))
        self.assertAlmostEqual(float(np.linalg.norm(vector)), 1.0, places=6)

    def test_rejects_unusable_embeddings(self) -> None:
        with self.assertRaises(ValueError):
            normalize_embedding(np.zeros((1, 4), dtype=np.float32))
        with self.assertRaises(ValueError):
            normalize_embedding(np.asarray([np.nan, 1.0], dtype=np.float32))
        with self.assertRaises(ValueError):
            normalize_embedding(np.asarray([], dtype=np.float32))


if __name__ == "__main__":
    unittest.main()
