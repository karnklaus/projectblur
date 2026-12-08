"""Gaussian face anonymization for ProjectBlur detection results."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import cv2
from numpy.typing import NDArray

from projectblur.anonymization._regions import (
    MAX_PADDING_RATIO,
    iter_face_regions,
    validate_image,
    validate_padding_ratio,
)
from projectblur.detection.schema import Detection

MIN_BLUR_STRENGTH = 3
MAX_BLUR_STRENGTH = 99

__all__ = [
    "MAX_BLUR_STRENGTH",
    "MAX_PADDING_RATIO",
    "MIN_BLUR_STRENGTH",
    "gaussian_blur_faces",
]


def gaussian_blur_faces(
    image: NDArray[Any],
    detections: Iterable[Detection],
    *,
    blur_strength: int = 45,
    padding_ratio: float = 0.15,
) -> NDArray[Any]:
    """Return a copy of ``image`` with every detected face blurred.

    Bounding boxes are padded and clipped to the image. Invalid or empty boxes
    are skipped because a malformed detection must not corrupt other regions.

    A Gaussian blur is a low-pass filter, not an erasure: the blurred pixels
    stay statistically correlated with the original face, and published work has
    recovered identities from blurred regions. Use
    :func:`projectblur.anonymization.solid_fill_faces` when the region must not
    be recoverable.
    """
    validate_image(image)
    _validate_blur_strength(blur_strength)
    validate_padding_ratio(padding_ratio)

    output = image.copy()

    for face in iter_face_regions(output, detections, padding_ratio):
        region = output[face.top : face.bottom, face.left : face.right]
        kernel_size = _fit_kernel(blur_strength, region.shape[0], region.shape[1])
        if kernel_size is None:
            continue
        output[face.top : face.bottom, face.left : face.right] = cv2.GaussianBlur(
            region,
            (kernel_size, kernel_size),
            sigmaX=0,
        )

    return output


def _validate_blur_strength(blur_strength: int) -> None:
    if isinstance(blur_strength, bool) or not isinstance(blur_strength, int):
        raise TypeError("blur_strength must be an odd integer")
    if not MIN_BLUR_STRENGTH <= blur_strength <= MAX_BLUR_STRENGTH:
        raise ValueError(
            f"blur_strength must be between {MIN_BLUR_STRENGTH} and "
            f"{MAX_BLUR_STRENGTH}"
        )
    if blur_strength % 2 == 0:
        raise ValueError("blur_strength must be odd")


def _fit_kernel(requested: int, height: int, width: int) -> int | None:
    largest = min(requested, height, width)
    if largest % 2 == 0:
        largest -= 1
    return largest if largest >= MIN_BLUR_STRENGTH else None
