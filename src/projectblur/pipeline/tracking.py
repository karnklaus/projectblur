"""Lightweight IOU face tracker for the live pipeline (Phase 6).

Associates detections across frames by intersection-over-union so callers can
give a persistent identity to each face. It carries no appearance model and does
no motion prediction: it exists to let the whitelist decision cache reuse a
per-face decision instead of re-embedding every face on every detection frame.
Pure and deterministic, so it is fully unit-testable offline.
"""

from __future__ import annotations

from dataclasses import dataclass

from projectblur.detection.schema import BoundingBox


def iou(a: BoundingBox, b: BoundingBox) -> float:
    """Intersection-over-union of two integer bounding boxes (0.0..1.0)."""
    ix1 = max(a["x1"], b["x1"])
    iy1 = max(a["y1"], b["y1"])
    ix2 = min(a["x2"], b["x2"])
    iy2 = min(a["y2"], b["y2"])
    inter_w = max(0, ix2 - ix1)
    inter_h = max(0, iy2 - iy1)
    intersection = inter_w * inter_h
    if intersection == 0:
        return 0.0
    area_a = max(0, a["x2"] - a["x1"]) * max(0, a["y2"] - a["y1"])
    area_b = max(0, b["x2"] - b["x1"]) * max(0, b["y2"] - b["y1"])
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0.0


@dataclass
class _Track:
    track_id: int
    bbox: BoundingBox
    age: int = 0  # detection frames since this track was last matched


class IouTracker:
    """Assign stable integer ids to boxes across successive frames.

    ``iou_threshold`` is the minimum overlap to consider a box the continuation
    of an existing track. A track that goes unmatched for more than ``max_age``
    updates is dropped, so its id is never silently reused by a different face.
    """

    def __init__(self, *, iou_threshold: float = 0.3, max_age: int = 30) -> None:
        if not 0 < iou_threshold <= 1:
            raise ValueError("iou_threshold must be between 0 (exclusive) and 1")
        if isinstance(max_age, bool) or not isinstance(max_age, int) or max_age < 0:
            raise ValueError("max_age must be a non-negative integer")
        self.iou_threshold = float(iou_threshold)
        self.max_age = max_age
        self._tracks: list[_Track] = []
        self._next_id = 0

    def update(self, boxes: list[BoundingBox]) -> list[int]:
        """Return a track id per input box (aligned to ``boxes``).

        Greedy highest-overlap matching assigns each box to at most one existing
        track. Unmatched boxes start new tracks; unmatched tracks age and are
        dropped past ``max_age``.
        """
        existing = self._tracks
        assigned: list[int] = [-1] * len(boxes)

        pairs: list[tuple[float, int, int]] = []
        for bi, box in enumerate(boxes):
            for ti, track in enumerate(existing):
                score = iou(box, track.bbox)
                if score >= self.iou_threshold:
                    pairs.append((score, bi, ti))
        pairs.sort(key=lambda pair: pair[0], reverse=True)

        matched_boxes: set[int] = set()
        matched_tracks: set[int] = set()
        for _score, bi, ti in pairs:
            if bi in matched_boxes or ti in matched_tracks:
                continue
            track = existing[ti]
            track.bbox = boxes[bi]
            track.age = 0
            assigned[bi] = track.track_id
            matched_boxes.add(bi)
            matched_tracks.add(ti)

        new_tracks: list[_Track] = []
        for bi, box in enumerate(boxes):
            if assigned[bi] != -1:
                continue
            track = _Track(self._next_id, box)
            self._next_id += 1
            assigned[bi] = track.track_id
            new_tracks.append(track)

        survivors: list[_Track] = []
        for ti, track in enumerate(existing):
            if ti in matched_tracks:
                survivors.append(track)
                continue
            track.age += 1
            if track.age <= self.max_age:
                survivors.append(track)
        survivors.extend(new_tracks)
        self._tracks = survivors
        return assigned

    def live_ids(self) -> set[int]:
        """Ids of tracks currently retained (matched or still within max_age)."""
        return {track.track_id for track in self._tracks}
