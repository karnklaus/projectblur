"""Detect on reduced frames while anonymizing the full-resolution source."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

import cv2
import numpy as np
from numpy.typing import NDArray

from projectblur.anonymization import (
    DEFAULT_FILL_COLOR,
    DEFAULT_PIXEL_BLOCKS,
    GAUSSIAN_METHOD,
    anonymize_faces,
)
from projectblur.detection.schema import Detection
from projectblur.whitelist import (
    WhitelistPolicy,
    decide_faces,
    detections_to_anonymize,
)


class FaceDetector(Protocol):
    """Detector contract required by the high-resolution frame processor."""

    def detect(self, image: NDArray[Any]) -> list[Detection]:
        """Return detections in the supplied image coordinate space."""


class WhitelistGate(Protocol):
    """Stateful whitelist decider that returns the detections to anonymize.

    Implemented by :class:`projectblur.pipeline.whitelist_gate.TrackedWhitelistGate`,
    which caches per-track decisions. Structural typing keeps this module free of
    a hard dependency on the gate implementation.
    """

    def decide(
        self, frame: NDArray[Any], detections: list[Detection]
    ) -> list[Detection]:
        """Return the subset of ``detections`` that must be anonymized."""


@dataclass(frozen=True)
class HighResolutionResult:
    """Full-resolution anonymized frame and its scaled detections.

    ``detections`` lists every face found in the source coordinate space.
    ``anonymized_detections`` lists the subset that was actually obscured, so
    the two differ only when a whitelist left an enrolled face visible.
    """

    frame: NDArray[Any]
    detections: list[Detection]
    detection_width: int
    detection_height: int
    anonymized_detections: list[Detection] = field(default_factory=list)


def anonymize_high_resolution_frame(
    frame: NDArray[Any],
    detector: FaceDetector,
    *,
    detection_max_edge: int = 640,
    method: str = GAUSSIAN_METHOD,
    blur_strength: int = 45,
    pixel_blocks: int = DEFAULT_PIXEL_BLOCKS,
    fill_color: Sequence[int] = DEFAULT_FILL_COLOR,
    padding_ratio: float = 0.15,
    whitelist: WhitelistPolicy | None = None,
    whitelist_gate: WhitelistGate | None = None,
    reuse_targets: list[Detection] | None = None,
) -> HighResolutionResult:
    """Detect on a reduced copy and anonymize matching regions on ``frame``.

    The detector never receives an upscaled image. Detection boxes and
    landmarks are mapped back into the original coordinate space before the
    anonymizer runs, so pixels outside anonymized regions retain their source
    resolution and are not JPEG re-encoded by this operation.

    ``method`` selects the anonymization operation and defaults to Gaussian
    blur. Only the options belonging to the selected method are used.

    When ``whitelist`` is given, each detection is matched against the enrolled
    people at source resolution and a match is left visible. Matching is
    fail-closed: any face the whitelist stage cannot evaluate is anonymized.
    Without ``whitelist`` every detected face is anonymized.

    ``reuse_targets`` skips both detection and whitelist matching and anonymizes
    exactly the supplied regions instead. This is the frame-skip fast path: a
    caller detects every N frames and reuses the previous frame's targets in
    between. Every frame is still anonymized; only the detector (and any
    whitelist embedding) is skipped. Passing ``[]`` reuses "no faces"; passing
    ``None`` (the default) detects normally. Because the reused boxes are stale,
    a face that moves between detections can drift out from under its box, so
    reuse trades detection freshness for throughput and should use a small
    interval and generous ``padding_ratio``.
    """
    _validate_frame(frame)
    if isinstance(detection_max_edge, bool) or not isinstance(detection_max_edge, int):
        raise TypeError("detection_max_edge must be an integer")
    if detection_max_edge <= 0:
        raise ValueError("detection_max_edge must be greater than zero")

    source_height, source_width = frame.shape[:2]

    if reuse_targets is not None:
        anonymized = anonymize_faces(
            frame,
            reuse_targets,
            method=method,
            blur_strength=blur_strength,
            pixel_blocks=pixel_blocks,
            fill_color=fill_color,
            padding_ratio=padding_ratio,
        )
        return HighResolutionResult(
            frame=anonymized,
            detections=reuse_targets,
            detection_width=source_width,
            detection_height=source_height,
            anonymized_detections=reuse_targets,
        )
    scale = min(1.0, detection_max_edge / max(source_width, source_height))
    detection_width = max(1, round(source_width * scale))
    detection_height = max(1, round(source_height * scale))
    detection_frame = (
        frame
        if (detection_width, detection_height) == (source_width, source_height)
        else cv2.resize(
            frame,
            (detection_width, detection_height),
            interpolation=cv2.INTER_AREA,
        )
    )

    reduced_detections = detector.detect(detection_frame)
    detections = _scale_detections(
        reduced_detections,
        source_width=source_width,
        source_height=source_height,
        detection_width=detection_width,
        detection_height=detection_height,
    )
    targets = detections
    if detections and whitelist_gate is not None:
        # Track-aware fast path: reuse per-face decisions, embedding only the
        # faces whose cached decision is stale (see TrackedWhitelistGate).
        targets = whitelist_gate.decide(frame, detections)
    elif whitelist is not None and detections:
        decisions = decide_faces(
            frame,
            detections,
            embedder=whitelist.embedder,
            store=whitelist.store,
            threshold=whitelist.threshold,
        )
        targets = detections_to_anonymize(decisions)
    anonymized = anonymize_faces(
        frame,
        targets,
        method=method,
        blur_strength=blur_strength,
        pixel_blocks=pixel_blocks,
        fill_color=fill_color,
        padding_ratio=padding_ratio,
    )
    return HighResolutionResult(
        frame=anonymized,
        detections=detections,
        detection_width=detection_width,
        detection_height=detection_height,
        anonymized_detections=targets,
    )


def _scale_detections(
    detections: list[Detection],
    *,
    source_width: int,
    source_height: int,
    detection_width: int,
    detection_height: int,
) -> list[Detection]:
    scale_x = source_width / detection_width
    scale_y = source_height / detection_height
    scaled: list[Detection] = []
    for detection in detections:
        bbox = detection["bbox"]
        scaled.append(
            {
                "confidence": detection["confidence"],
                "bbox": {
                    "x1": _clip(round(bbox["x1"] * scale_x), source_width),
                    "y1": _clip(round(bbox["y1"] * scale_y), source_height),
                    "x2": _clip(round(bbox["x2"] * scale_x), source_width),
                    "y2": _clip(round(bbox["y2"] * scale_y), source_height),
                },
                "landmarks": {
                    name: [point[0] * scale_x, point[1] * scale_y]
                    for name, point in detection["landmarks"].items()
                },
            }
        )
    return scaled


def _clip(value: int, limit: int) -> int:
    return min(max(value, 0), limit)


def _validate_frame(frame: NDArray[Any]) -> None:
    if not isinstance(frame, np.ndarray):
        raise TypeError("frame must be a NumPy array")
    if frame.size == 0 or frame.ndim != 3 or frame.shape[2] != 3:
        raise ValueError("frame must be a non-empty HxWx3 BGR array")
