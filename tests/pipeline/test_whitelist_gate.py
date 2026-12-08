"""Offline tests for the track-aware whitelist decision cache (Phase 6).

``decide_faces`` (the SFace embedding path) is patched so no model is loaded;
the tests assert how often it is invoked to prove the cache reuses per-track
decisions and re-verifies within the bounded window, and that it stays
fail-closed.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from projectblur.pipeline import whitelist_gate as wg
from projectblur.whitelist.schema import FaceDecision

FRAME = np.zeros((4, 4, 3), dtype=np.uint8)
AUTHORIZED_X1 = 100  # faces at this x1 are "enrolled" in the fake matcher


def detection(x1: int, y1: int = 0, x2: int | None = None, y2: int = 10):
    return {
        "confidence": 0.9,
        "bbox": {"x1": x1, "y1": y1, "x2": x1 + 10 if x2 is None else x2, "y2": y2},
        "landmarks": {},
    }


def _policy():
    return SimpleNamespace(embedder=object(), store=object(), threshold=0.5)


class _FakeDecider:
    """Stand-in for decide_faces that records how many faces it embedded."""

    def __init__(self):
        self.embedded = 0
        self.calls = 0

    def __call__(self, image, detections, *, embedder, store, threshold):
        self.calls += 1
        self.embedded += len(detections)
        return [
            FaceDecision(
                detection=d,
                authorized=d["bbox"]["x1"] == AUTHORIZED_X1,
                reason="test",
            )
            for d in detections
        ]


class TrackedWhitelistGateTests(unittest.TestCase):
    def test_persistent_face_embedded_once_within_window(self):
        fake = _FakeDecider()
        with patch.object(wg, "decide_faces", fake):
            gate = wg.TrackedWhitelistGate(_policy(), reverify_interval=5)
            for _ in range(5):
                gate.decide(FRAME, [detection(0)])
        self.assertEqual(fake.embedded, 1)
        self.assertEqual(gate.embeddings_performed, 1)

    def test_reverify_after_interval(self):
        fake = _FakeDecider()
        with patch.object(wg, "decide_faces", fake):
            gate = wg.TrackedWhitelistGate(_policy(), reverify_interval=2)
            # f1 embed, f2/f3 reuse, f4 re-embed.
            for _ in range(4):
                gate.decide(FRAME, [detection(0)])
        self.assertEqual(gate.embeddings_performed, 2)

    def test_unauthorized_face_is_always_a_target(self):
        fake = _FakeDecider()
        with patch.object(wg, "decide_faces", fake):
            gate = wg.TrackedWhitelistGate(_policy(), reverify_interval=5)
            first = gate.decide(FRAME, [detection(0)])
            second = gate.decide(FRAME, [detection(0)])
        self.assertEqual(len(first), 1)
        self.assertEqual(len(second), 1)  # reused decision still anonymizes

    def test_authorized_face_stays_visible_via_cache(self):
        fake = _FakeDecider()
        with patch.object(wg, "decide_faces", fake):
            gate = wg.TrackedWhitelistGate(_policy(), reverify_interval=5)
            first = gate.decide(FRAME, [detection(AUTHORIZED_X1)])
            second = gate.decide(FRAME, [detection(AUTHORIZED_X1)])
        self.assertEqual(first, [])  # authorized -> not anonymized
        self.assertEqual(second, [])
        self.assertEqual(gate.embeddings_performed, 1)  # cached on the second frame

    def test_new_face_is_embedded_persistent_one_is_not(self):
        fake = _FakeDecider()
        with patch.object(wg, "decide_faces", fake):
            gate = wg.TrackedWhitelistGate(_policy(), reverify_interval=10)
            gate.decide(FRAME, [detection(0)])  # embed face A
            # Face A persists (same box) + a new face B appears far away.
            gate.decide(FRAME, [detection(0), detection(200)])
        # Only A (frame 1) and B (frame 2) embedded; A not re-embedded.
        self.assertEqual(gate.embeddings_performed, 2)

    def test_fail_closed_when_decider_returns_unauthorized(self):
        def deny(image, detections, *, embedder, store, threshold):
            return [FaceDecision(detection=d, authorized=False, reason="failure") for d in detections]

        with patch.object(wg, "decide_faces", deny):
            gate = wg.TrackedWhitelistGate(_policy(), reverify_interval=5)
            targets = gate.decide(FRAME, [detection(AUTHORIZED_X1)])
        self.assertEqual(len(targets), 1)  # anonymized despite being "enrolled"

    def test_empty_detections_returns_empty(self):
        fake = _FakeDecider()
        with patch.object(wg, "decide_faces", fake):
            gate = wg.TrackedWhitelistGate(_policy(), reverify_interval=5)
            self.assertEqual(gate.decide(FRAME, []), [])
        self.assertEqual(fake.calls, 0)

    def test_invalid_reverify_interval_rejected(self):
        with self.assertRaises(ValueError):
            wg.TrackedWhitelistGate(_policy(), reverify_interval=0)


if __name__ == "__main__":
    unittest.main()
