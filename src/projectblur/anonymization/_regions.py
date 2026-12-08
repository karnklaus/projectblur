"""Shared face-region geometry and validation for anonymization methods."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any, NamedTuple

import numpy as np
from numpy.typing import NDArray

from projectblur.detection.schema import Detection

MAX_PADDING_RATIO = 0.5


class FaceRegion(NamedTuple):
    """Padded, image-clipped pixel bounds for one detected face."""

    top: int
    bottom: int
    left: int
    right: int


def validate_image(image: NDArray[Any]) -> None:
    """Raise when ``image`` is not a non-empty OpenCV BGR array."""
    if not isinstance(image, np.ndarray):
        raise TypeError("image must be a NumPy array")
    if image.size == 0 or image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("image must be a non-empty HxWx3 BGR array")


def validate_padding_ratio(padding_ratio: float) -> None:
    """Raise when ``padding_ratio`` is not a supported ratio."""
    if isinstance(padding_ratio, bool) or not isinstance(padding_ratio, (int, float)):
        raise TypeError("padding_ratio must be a number")
    if not 0 <= padding_ratio <= MAX_PADDING_RATIO:
        raise ValueError(f"padding_ratio must be between 0 and {MAX_PADDING_RATIO}")


def iter_face_regions(
    image: NDArray[Any],
    detections: Iterable[Detection],
    padding_ratio: float,
) -> Iterator[FaceRegion]:
    """Yield the padded, clipped region of every usable detection.

    Invalid or empty boxes are skipped because a malformed detection must not
    corrupt other regions.
    """
    image_height, image_width = image.shape[:2]

    for detection in detections:
        bbox = detection["bbox"]
        x1, y1 = int(bbox["x1"]), int(bbox["y1"])
        x2, y2 = int(bbox["x2"]), int(bbox["y2"])
        box_width, box_height = x2 - x1, y2 - y1
        if box_width <= 0 or box_height <= 0:
            continue

        padding = round(max(box_width, box_height) * padding_ratio)
        left = max(0, x1 - padding)
        top = max(0, y1 - padding)
        right = min(image_width, x2 + padding)
        bottom = min(image_height, y2 + padding)
        if left >= right or top >= bottom:
            continue

        yield FaceRegion(top=top, bottom=bottom, left=left, right=right)
