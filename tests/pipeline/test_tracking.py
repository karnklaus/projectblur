"""Offline tests for the IOU face tracker (Phase 6)."""

from __future__ import annotations

import unittest

from projectblur.pipeline.tracking import IouTracker, iou


def box(x1: int, y1: int, x2: int, y2: int):
    return {"x1": x1, "y1": y1, "x2": x2, "y2": y2}


class IouTests(unittest.TestCase):
    def test_identical_boxes_have_iou_one(self):
        self.assertAlmostEqual(iou(box(0, 0, 10, 10), box(0, 0, 10, 10)), 1.0)

    def test_disjoint_boxes_have_iou_zero(self):
        self.assertEqual(iou(box(0, 0, 10, 10), box(20, 20, 30, 30)), 0.0)

    def test_half_overlap(self):
        # 10x10 and 10x10 sharing a 5x10 column -> inter 50, union 150.
        self.assertAlmostEqual(iou(box(0, 0, 10, 10), box(5, 0, 15, 10)), 50 / 150)


class IouTrackerTests(unittest.TestCase):
    def test_new_boxes_get_incrementing_ids(self):
        tracker = IouTracker()
        ids = tracker.update([box(0, 0, 10, 10), box(50, 50, 60, 60)])
        self.assertEqual(ids, [0, 1])

    def test_overlapping_box_keeps_its_id(self):
        tracker = IouTracker(iou_threshold=0.3)
        first = tracker.update([box(0, 0, 10, 10)])
        # Slight drift, still strongly overlapping.
        second = tracker.update([box(1, 1, 11, 11)])
        self.assertEqual(first, [0])
        self.assertEqual(second, [0])

    def test_non_overlapping_box_starts_new_track(self):
        tracker = IouTracker()
        tracker.update([box(0, 0, 10, 10)])
        ids = tracker.update([box(100, 100, 110, 110)])
        self.assertEqual(ids, [1])

    def test_dropped_track_does_not_reuse_id(self):
        tracker = IouTracker(max_age=1)
        tracker.update([box(0, 0, 10, 10)])  # id 0
        tracker.update([])  # age 1 (still alive)
        tracker.update([])  # age 2 (> max_age -> dropped)
        # The same location reappears; it must be a fresh id, never 0.
        ids = tracker.update([box(0, 0, 10, 10)])
        self.assertEqual(ids, [1])

    def test_two_faces_keep_distinct_stable_ids(self):
        tracker = IouTracker()
        a = tracker.update([box(0, 0, 10, 10), box(100, 0, 110, 10)])
        b = tracker.update([box(2, 0, 12, 10), box(102, 0, 112, 10)])
        self.assertEqual(a, [0, 1])
        self.assertEqual(b, [0, 1])

    def test_live_ids_tracks_membership(self):
        tracker = IouTracker(max_age=0)
        tracker.update([box(0, 0, 10, 10)])
        self.assertEqual(tracker.live_ids(), {0})
        tracker.update([])  # unmatched, max_age 0 -> dropped immediately
        self.assertEqual(tracker.live_ids(), set())


if __name__ == "__main__":
    unittest.main()
