"""In-memory image processing for the prototype web application."""

from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter
from typing import Protocol

import cv2
import numpy as np

from projectblur.anonymization import (
    ANONYMIZATION_METHODS,
    DEFAULT_FILL_COLOR,
    DEFAULT_PIXEL_BLOCKS,
    GAUSSIAN_METHOD,
    anonymize_faces,
)
from projectblur.detection.schema import Detection
from projectblur.whitelist import (
    FaceEmbedder,
    Identity,
    WhitelistPolicy,
    WhitelistStore,
    decide_faces,
    enroll_face,
)
from projectblur.whitelist.schema import MATCHED, WHITELIST_UNAVAILABLE

MAX_UPLOAD_BYTES = 10 * 1024 * 1024


class FaceDetector(Protocol):
    """Detector interface required by the web image processor."""

    def detect(self, image: np.ndarray) -> list[Detection]:
        """Return normalized face detections for an OpenCV BGR image."""


@dataclass(frozen=True)
class ProcessingTimings:
    """Measured server-side processing stages in seconds."""

    decode_seconds: float
    detection_seconds: float
    blur_seconds: float
    encode_seconds: float
    total_seconds: float


@dataclass(frozen=True)
class ProcessedImage:
    """Encoded anonymized image and its detection count."""

    content: bytes
    faces_detected: int
    timings: ProcessingTimings


@dataclass(frozen=True)
class DetectionTimings:
    """Measured server stages for detection-only browser requests."""

    decode_seconds: float
    detection_seconds: float
    recognition_seconds: float
    total_seconds: float


@dataclass(frozen=True)
class DetectedImage:
    """Detections and source dimensions for a decoded browser frame.

    ``authorized`` is parallel to ``detections``: entry ``i`` is true only when
    the whitelist matched detection ``i`` above the threshold. Without a
    whitelist it is all false, so the browser blurs every box, unchanged.
    ``whitelist_available`` is false when the whitelist stage could not run and
    the frame therefore fell back to anonymizing every face.
    """

    detections: list[Detection]
    width: int
    height: int
    timings: DetectionTimings
    authorized: list[bool] = field(default_factory=list)
    faces_authorized: int = 0
    whitelist_available: bool = True


def detect_image_bytes(
    content: bytes,
    detector: FaceDetector,
    *,
    whitelist: WhitelistPolicy | None = None,
    min_confidence: float = 0.0,
) -> DetectedImage:
    """Decode a reduced browser frame and return detections without rendering.

    ``min_confidence`` drops detections scored below it before whitelist
    matching. It can only make filtering stricter than the detector's own
    threshold; the default ``0.0`` keeps every detection the detector returns.

    When ``whitelist`` is given, each detection is embedded and matched, and its
    ``authorized`` flag reports whether it may stay visible. Any failure in the
    whitelist stage leaves the affected detections unauthorized, so the browser
    still blurs them.
    """
    total_started = perf_counter()
    stage_started = perf_counter()
    image = decode_image(content)
    decode_seconds = perf_counter() - stage_started

    stage_started = perf_counter()
    detections = detector.detect(image)
    if min_confidence > 0.0:
        detections = [
            detection
            for detection in detections
            if detection["confidence"] >= min_confidence
        ]
    detection_seconds = perf_counter() - stage_started

    stage_started = perf_counter()
    authorized = [False] * len(detections)
    faces_authorized = 0
    whitelist_available = True
    if whitelist is not None and detections:
        decisions = decide_faces(
            image,
            detections,
            embedder=whitelist.embedder,
            store=whitelist.store,
            threshold=whitelist.threshold,
        )
        authorized = [decision.authorized for decision in decisions]
        faces_authorized = sum(
            1 for decision in decisions if decision.reason == MATCHED
        )
        whitelist_available = not any(
            decision.reason == WHITELIST_UNAVAILABLE for decision in decisions
        )
    recognition_seconds = perf_counter() - stage_started

    height, width = image.shape[:2]
    return DetectedImage(
        detections=detections,
        width=width,
        height=height,
        authorized=authorized,
        faces_authorized=faces_authorized,
        whitelist_available=whitelist_available,
        timings=DetectionTimings(
            decode_seconds=decode_seconds,
            detection_seconds=detection_seconds,
            recognition_seconds=recognition_seconds,
            total_seconds=perf_counter() - total_started,
        ),
    )


def enroll_image_bytes(
    content: bytes,
    detector: FaceDetector,
    *,
    label: str,
    embedder: FaceEmbedder,
    store: WhitelistStore,
    note: str | None = None,
    consent_recorded_at: str | None = None,
) -> Identity:
    """Derive one embedding from a reference photo and discard the photo.

    The decoded image and the aligned crop exist only for this call. Nothing but
    the embedding, its model version, ``label``, and the operator details is
    persisted; the image is never written to disk, returned, or logged.
    """
    image = decode_image(content)
    detections = detector.detect(image)
    return enroll_face(
        image,
        detections,
        label=label,
        embedder=embedder,
        store=store,
        note=note,
        consent_recorded_at=consent_recorded_at,
    )


def parse_hex_color(value: str) -> tuple[int, int, int]:
    """Convert a ``#RRGGBB`` or ``RRGGBB`` string to an OpenCV BGR triple.

    Hex is the colour form a browser colour input submits; the anonymization
    library works in OpenCV BGR order, so the swap happens once, here.
    """
    if not isinstance(value, str):
        raise ValueError("fill_color must be a hex colour string")
    text = value.strip().lstrip("#")
    if len(text) != 6:
        raise ValueError("fill_color must be a six-digit hex colour, for example #000000")
    try:
        red = int(text[0:2], 16)
        green = int(text[2:4], 16)
        blue = int(text[4:6], 16)
    except ValueError as error:
        raise ValueError(
            "fill_color must be a six-digit hex colour, for example #000000"
        ) from error
    return (blue, green, red)


def anonymize_image_bytes(
    content: bytes,
    detector: FaceDetector,
    *,
    method: str = GAUSSIAN_METHOD,
    blur_strength: int = 45,
    pixel_blocks: int = DEFAULT_PIXEL_BLOCKS,
    fill_color: tuple[int, int, int] = DEFAULT_FILL_COLOR,
    padding_ratio: float = 0.15,
) -> ProcessedImage:
    """Decode, detect, anonymize, and JPEG-encode an uploaded image in memory."""
    if method not in ANONYMIZATION_METHODS:
        raise ValueError(
            f"method must be one of {', '.join(ANONYMIZATION_METHODS)}"
        )
    total_started = perf_counter()
    stage_started = perf_counter()
    image = decode_image(content)
    decode_seconds = perf_counter() - stage_started

    stage_started = perf_counter()
    detections = detector.detect(image)
    detection_seconds = perf_counter() - stage_started

    stage_started = perf_counter()
    blurred = anonymize_faces(
        image,
        detections,
        method=method,
        blur_strength=blur_strength,
        pixel_blocks=pixel_blocks,
        fill_color=fill_color,
        padding_ratio=padding_ratio,
    )
    blur_seconds = perf_counter() - stage_started

    stage_started = perf_counter()
    encoded, buffer = cv2.imencode(".jpg", blurred, [cv2.IMWRITE_JPEG_QUALITY, 92])
    encode_seconds = perf_counter() - stage_started
    if not encoded:
        raise RuntimeError("Unable to encode the anonymized image")
    return ProcessedImage(
        content=buffer.tobytes(),
        faces_detected=len(detections),
        timings=ProcessingTimings(
            decode_seconds=decode_seconds,
            detection_seconds=detection_seconds,
            blur_seconds=blur_seconds,
            encode_seconds=encode_seconds,
            total_seconds=perf_counter() - total_started,
        ),
    )


def decode_image(content: bytes) -> np.ndarray:
    """Decode a bounded upload into an OpenCV BGR image."""
    if not content:
        raise ValueError("The uploaded image is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("The uploaded image exceeds the 10 MB limit")
    image = cv2.imdecode(np.frombuffer(content, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None or image.size == 0:
        raise ValueError("The uploaded file is not a supported image")
    return image
