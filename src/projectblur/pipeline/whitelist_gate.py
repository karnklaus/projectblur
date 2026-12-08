"""Track-aware whitelist decision cache for the live pipeline (Phase 6).

Whitelist matching embeds every detected face with SFace, the most expensive
per-face cost on the live path. This gate reuses a per-track decision so a face
that persists across frames is embedded only once every ``reverify_interval``
detection frames instead of on every one.

Privacy is bounded, not traded away. A cached "leave visible" (authorized)
decision is re-verified at least every ``reverify_interval`` detection frames,
so a tracking mis-association can keep an unauthorized face visible for at most
that window; and any embedding or store failure still resolves to "anonymize"
via :func:`decide_faces`. The whole gate is opt-in (``reverify_interval`` is only
set when an operator enables it), leaving the default behaviour — embed every
face every detection frame — unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from numpy.typing import NDArray

from projectblur.detection.schema import Detection
from projectblur.pipeline.tracking import IouTracker
from projectblur.whitelist import WhitelistPolicy, decide_faces


@dataclass
class _Decision:
    authorized: bool
    since_verify: int  # detection frames since this decision was embedded


class TrackedWhitelistGate:
    """Decide which detections to anonymize, caching decisions per track."""

    def __init__(
        self,
        policy: WhitelistPolicy,
        *,
        reverify_interval: int = 8,
        iou_threshold: float = 0.3,
        max_age: int = 30,
    ) -> None:
        if isinstance(reverify_interval, bool) or not isinstance(reverify_interval, int):
            raise TypeError("reverify_interval must be an integer")
        if reverify_interval < 1:
            raise ValueError("reverify_interval must be at least 1")
        self._policy = policy
        self._reverify_interval = reverify_interval
        self._tracker = IouTracker(iou_threshold=iou_threshold, max_age=max_age)
        self._cache: dict[int, _Decision] = {}
        #: Total embeddings actually performed; lets callers/tests observe savings.
        self.embeddings_performed = 0

    def decide(
        self, frame: NDArray[Any], detections: list[Detection]
    ) -> list[Detection]:
        """Return the detections that must be anonymized this frame.

        Faces whose track already carries a fresh decision reuse it; the rest are
        embedded now (in a single :func:`decide_faces` call) and cached.
        """
        track_ids = self._tracker.update([detection["bbox"] for detection in detections])
        if not detections:
            self._prune()
            return []

        stale_indexes = [
            index
            for index, track_id in enumerate(track_ids)
            if self._is_stale(track_id)
        ]

        if stale_indexes:
            subset = [detections[index] for index in stale_indexes]
            decisions = decide_faces(
                frame,
                subset,
                embedder=self._policy.embedder,
                store=self._policy.store,
                threshold=self._policy.threshold,
            )
            self.embeddings_performed += len(subset)
            for index, decision in zip(stale_indexes, decisions):
                self._cache[track_ids[index]] = _Decision(
                    authorized=decision.authorized, since_verify=0
                )

        stale = set(stale_indexes)
        targets: list[Detection] = []
        for index, track_id in enumerate(track_ids):
            entry = self._cache[track_id]
            if index not in stale:
                entry.since_verify += 1
            if not entry.authorized:
                targets.append(detections[index])

        self._prune()
        return targets

    def _is_stale(self, track_id: int) -> bool:
        entry = self._cache.get(track_id)
        return entry is None or entry.since_verify >= self._reverify_interval

    def _prune(self) -> None:
        live = self._tracker.live_ids()
        for track_id in list(self._cache):
            if track_id not in live:
                del self._cache[track_id]
