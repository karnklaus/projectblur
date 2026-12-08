"""Offline unit tests asserting that whitelist decisions fail closed.

Every failure mode must leave a face anonymized. These tests use fake embedders
and stores so no model is loaded and no face image is required.
"""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from projectblur.whitelist.matcher import (
    DEFAULT_SIMILARITY_THRESHOLD,
    decide_faces,
    detections_to_anonymize,
    enroll_face,
    validate_threshold,
)
from projectblur.whitelist.schema import (
    BELOW_THRESHOLD,
    EMPTY_WHITELIST,
    MATCHED,
    UNUSABLE_LANDMARKS,
    WHITELIST_UNAVAILABLE,
    Identity,
)
from projectblur.whitelist.store import JsonWhitelistStore

IMAGE = np.zeros((120, 120, 3), dtype=np.uint8)
MODEL = "fake-embedder-v1"


def detection(x1: int = 10) -> dict:
    return {
        "confidence": 0.9,
        "bbox": {"x1": x1, "y1": 20, "x2": x1 + 50, "y2": 90},
        "landmarks": {
            "right_eye": [x1 + 12.0, 40.0],
            "left_eye": [x1 + 38.0, 40.0],
            "nose": [x1 + 25.0, 55.0],
            "mouth_right": [x1 + 15.0, 72.0],
            "mouth_left": [x1 + 35.0, 72.0],
        },
    }


class FakeEmbedder:
    """Return a queued embedding or raise a queued error, one call at a time."""

    def __init__(self, *results: object) -> None:
        self.results = list(results)
        self.calls = 0

    @property
    def model_version(self) -> str:
        return MODEL

    def embed(self, image: np.ndarray, detection: dict) -> np.ndarray:
        self.calls += 1
        result = self.results.pop(0) if self.results else np.asarray([1.0, 0.0], np.float32)
        if isinstance(result, Exception):
            raise result
        return result


class FakeStore:
    """A store whose identity listing and matching can each be made to fail."""

    def __init__(self, match_result: object = None, identities: object = None) -> None:
        self.match_result = match_result
        self._identities = (
            identities if identities is not None else [Identity("Ada", 1, "2026-08-06")]
        )

    def identities(self) -> list[Identity]:
        if isinstance(self._identities, Exception):
            raise self._identities
        return list(self._identities)

    def match(self, embedding: np.ndarray, model_version: str, threshold: float):
        if isinstance(self.match_result, Exception):
            raise self.match_result
        return self.match_result


class DecideFacesTests(unittest.TestCase):
    def test_authorizes_a_face_that_matches_an_enrolled_reference(self) -> None:
        decisions = decide_faces(
            IMAGE,
            [detection()],
            embedder=FakeEmbedder(),
            store=FakeStore(match_result=("Ada", 0.81)),
        )

        self.assertEqual(len(decisions), 1)
        self.assertTrue(decisions[0].authorized)
        self.assertEqual(decisions[0].reason, MATCHED)
        self.assertEqual(decisions[0].label, "Ada")
        self.assertEqual(detections_to_anonymize(decisions), [])

    def test_anonymizes_a_face_below_the_threshold(self) -> None:
        decisions = decide_faces(
            IMAGE,
            [detection()],
            embedder=FakeEmbedder(),
            store=FakeStore(match_result=None),
        )

        self.assertFalse(decisions[0].authorized)
        self.assertEqual(decisions[0].reason, BELOW_THRESHOLD)
        self.assertEqual(len(detections_to_anonymize(decisions)), 1)

    def test_anonymizes_every_face_when_no_one_is_enrolled(self) -> None:
        decisions = decide_faces(
            IMAGE,
            [detection(), detection(60)],
            embedder=FakeEmbedder(),
            store=FakeStore(identities=[]),
        )

        self.assertEqual([decision.reason for decision in decisions], [EMPTY_WHITELIST] * 2)
        self.assertEqual(len(detections_to_anonymize(decisions)), 2)

    def test_anonymizes_a_face_that_cannot_be_aligned(self) -> None:
        embedder = FakeEmbedder(ValueError("no landmarks"))

        decisions = decide_faces(
            IMAGE,
            [detection()],
            embedder=embedder,
            store=FakeStore(match_result=("Ada", 0.99)),
        )

        self.assertFalse(decisions[0].authorized)
        self.assertEqual(decisions[0].reason, UNUSABLE_LANDMARKS)

    def test_a_missing_model_anonymizes_every_face_without_retrying(self) -> None:
        embedder = FakeEmbedder(RuntimeError("SFace model is missing"))

        with self.assertLogs("projectblur.whitelist.matcher", level="ERROR"):
            decisions = decide_faces(
                IMAGE,
                [detection(), detection(60), detection(110)],
                embedder=embedder,
                store=FakeStore(match_result=("Ada", 0.99)),
            )

        self.assertEqual(
            [decision.reason for decision in decisions], [WHITELIST_UNAVAILABLE] * 3
        )
        self.assertEqual(len(detections_to_anonymize(decisions)), 3)
        self.assertEqual(embedder.calls, 1)

    def test_an_unreadable_store_anonymizes_every_face(self) -> None:
        with self.assertLogs("projectblur.whitelist.matcher", level="ERROR"):
            decisions = decide_faces(
                IMAGE,
                [detection()],
                embedder=FakeEmbedder(),
                store=FakeStore(identities=RuntimeError("whitelist file is malformed")),
            )

        self.assertFalse(decisions[0].authorized)
        self.assertEqual(decisions[0].reason, WHITELIST_UNAVAILABLE)

    def test_a_failing_match_anonymizes_that_face(self) -> None:
        with self.assertLogs("projectblur.whitelist.matcher", level="ERROR"):
            decisions = decide_faces(
                IMAGE,
                [detection()],
                embedder=FakeEmbedder(),
                store=FakeStore(match_result=RuntimeError("store failure")),
            )

        self.assertFalse(decisions[0].authorized)
        self.assertEqual(decisions[0].reason, WHITELIST_UNAVAILABLE)

    def test_one_unusable_face_does_not_authorize_or_block_the_others(self) -> None:
        embedder = FakeEmbedder(
            np.asarray([1.0, 0.0], np.float32),
            ValueError("no landmarks"),
            np.asarray([1.0, 0.0], np.float32),
        )

        decisions = decide_faces(
            IMAGE,
            [detection(), detection(60), detection(110)],
            embedder=embedder,
            store=FakeStore(match_result=("Ada", 0.99)),
        )

        self.assertEqual(
            [decision.reason for decision in decisions],
            [MATCHED, UNUSABLE_LANDMARKS, MATCHED],
        )
        self.assertEqual(len(detections_to_anonymize(decisions)), 1)

    def test_no_detections_produce_no_decisions(self) -> None:
        self.assertEqual(
            decide_faces(IMAGE, [], embedder=FakeEmbedder(), store=FakeStore()), []
        )

    def test_rejects_an_out_of_range_threshold(self) -> None:
        with self.assertRaises(ValueError):
            decide_faces(
                IMAGE, [detection()], embedder=FakeEmbedder(), store=FakeStore(), threshold=1.5
            )
        with self.assertRaises(TypeError):
            validate_threshold("high")

    def test_the_default_threshold_is_a_valid_cosine_similarity(self) -> None:
        self.assertEqual(validate_threshold(DEFAULT_SIMILARITY_THRESHOLD), 0.363)


class EnrollFaceTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = JsonWhitelistStore(Path(directory.name) / "whitelist.json")

    def test_enrolls_the_single_face_in_a_reference_photo(self) -> None:
        identity = enroll_face(
            IMAGE,
            [detection()],
            label="Ada",
            embedder=FakeEmbedder(),
            store=self.store,
        )

        self.assertEqual(identity.label, "Ada")
        self.assertEqual(identity.reference_count, 1)

    def test_rejects_a_photo_with_no_face(self) -> None:
        with self.assertRaisesRegex(ValueError, "No face"):
            enroll_face(IMAGE, [], label="Ada", embedder=FakeEmbedder(), store=self.store)

    def test_rejects_a_photo_with_several_faces_instead_of_guessing(self) -> None:
        with self.assertRaisesRegex(ValueError, "2 faces"):
            enroll_face(
                IMAGE,
                [detection(), detection(60)],
                label="Ada",
                embedder=FakeEmbedder(),
                store=self.store,
            )

    def test_a_missing_model_prevents_enrollment(self) -> None:
        with self.assertRaises(RuntimeError):
            enroll_face(
                IMAGE,
                [detection()],
                label="Ada",
                embedder=FakeEmbedder(RuntimeError("SFace model is missing")),
                store=self.store,
            )
        self.assertEqual(self.store.identities(), [])


if __name__ == "__main__":
    unittest.main()
