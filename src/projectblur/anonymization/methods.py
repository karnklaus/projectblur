"""Selectable face-anonymization methods for ProjectBlur detection results."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

import cv2
from numpy.typing import NDArray

from projectblur.anonymization._regions import (
    iter_face_regions,
    validate_image,
    validate_padding_ratio,
)
from projectblur.anonymization.face_blur import gaussian_blur_faces
from projectblur.detection.schema import Detection

GAUSSIAN_METHOD = "gaussian"
PIXELATE_METHOD = "pixelate"
SOLID_METHOD = "solid"
ANONYMIZATION_METHODS = (GAUSSIAN_METHOD, PIXELATE_METHOD, SOLID_METHOD)

MIN_PIXEL_BLOCKS = 1
MAX_PIXEL_BLOCKS = 64
DEFAULT_PIXEL_BLOCKS = 12
DEFAULT_FILL_COLOR = (0, 0, 0)

__all__ = [
    "ANONYMIZATION_METHODS",
    "DEFAULT_FILL_COLOR",
    "DEFAULT_PIXEL_BLOCKS",
    "GAUSSIAN_METHOD",
    "MAX_PIXEL_BLOCKS",
    "MIN_PIXEL_BLOCKS",
    "PIXELATE_METHOD",
    "SOLID_METHOD",
    "anonymize_faces",
    "pixelate_faces",
    "solid_fill_faces",
]


def pixelate_faces(
    image: NDArray[Any],
    detections: Iterable[Detection],
    *,
    pixel_blocks: int = DEFAULT_PIXEL_BLOCKS,
    padding_ratio: float = 0.15,
) -> NDArray[Any]:
    """Return a copy of ``image`` with every detected face reduced to a mosaic.

    ``pixel_blocks`` is the mosaic resolution along each axis of the region;
    fewer blocks discard more detail. A region is never upscaled beyond its own
    pixel count, so small faces keep at most one block per pixel.

    Pixelation is a downsampling operation, not an erasure: the remaining block
    averages stay correlated with the original face and published research has
    recovered identities from pixelated regions. Use :func:`solid_fill_faces`
    when the region must not be recoverable.
    """
    validate_image(image)
    _validate_pixel_blocks(pixel_blocks)
    validate_padding_ratio(padding_ratio)

    output = image.copy()

    for region in iter_face_regions(output, detections, padding_ratio):
        patch = output[region.top : region.bottom, region.left : region.right]
        height, width = patch.shape[:2]
        columns = max(1, min(pixel_blocks, width))
        rows = max(1, min(pixel_blocks, height))
        mosaic = cv2.resize(patch, (columns, rows), interpolation=cv2.INTER_AREA)
        output[region.top : region.bottom, region.left : region.right] = cv2.resize(
            mosaic,
            (width, height),
            interpolation=cv2.INTER_NEAREST,
        )

    return output


def solid_fill_faces(
    image: NDArray[Any],
    detections: Iterable[Detection],
    *,
    fill_color: Sequence[int] = DEFAULT_FILL_COLOR,
    padding_ratio: float = 0.15,
) -> NDArray[Any]:
    """Return a copy of ``image`` with every detected face replaced by one colour.

    ``fill_color`` is an OpenCV ``(blue, green, red)`` triple. Every pixel in the
    region is overwritten with that constant, so the output carries no
    information from the covered pixels and they cannot be reconstructed by
    deconvolution or by a learned model.

    The guarantee applies only to pixels this function actually covers. Faces the
    detector misses, and face area outside the padded bounding box, are not
    protected at all, so detector recall and ``padding_ratio`` determine the
    safety of the result.
    """
    validate_image(image)
    colour = _validate_fill_color(fill_color)
    validate_padding_ratio(padding_ratio)

    output = image.copy()

    for region in iter_face_regions(output, detections, padding_ratio):
        output[region.top : region.bottom, region.left : region.right] = colour

    return output


def anonymize_faces(
    image: NDArray[Any],
    detections: Iterable[Detection],
    *,
    method: str = GAUSSIAN_METHOD,
    blur_strength: int = 45,
    pixel_blocks: int = DEFAULT_PIXEL_BLOCKS,
    fill_color: Sequence[int] = DEFAULT_FILL_COLOR,
    padding_ratio: float = 0.15,
) -> NDArray[Any]:
    """Apply the requested anonymization ``method`` to every detection.

    Only the options belonging to the selected method are used; the others are
    ignored so a caller can carry one settings object across methods.
    """
    if method == GAUSSIAN_METHOD:
        return gaussian_blur_faces(
            image,
            detections,
            blur_strength=blur_strength,
            padding_ratio=padding_ratio,
        )
    if method == PIXELATE_METHOD:
        return pixelate_faces(
            image,
            detections,
            pixel_blocks=pixel_blocks,
            padding_ratio=padding_ratio,
        )
    if method == SOLID_METHOD:
        return solid_fill_faces(
            image,
            detections,
            fill_color=fill_color,
            padding_ratio=padding_ratio,
        )
    raise ValueError(f"method must be one of {', '.join(ANONYMIZATION_METHODS)}")


def _validate_pixel_blocks(pixel_blocks: int) -> None:
    if isinstance(pixel_blocks, bool) or not isinstance(pixel_blocks, int):
        raise TypeError("pixel_blocks must be an integer")
    if not MIN_PIXEL_BLOCKS <= pixel_blocks <= MAX_PIXEL_BLOCKS:
        raise ValueError(
            f"pixel_blocks must be between {MIN_PIXEL_BLOCKS} and {MAX_PIXEL_BLOCKS}"
        )


def _validate_fill_color(fill_color: Sequence[int]) -> tuple[int, int, int]:
    if isinstance(fill_color, (str, bytes)) or not isinstance(fill_color, Sequence):
        raise TypeError("fill_color must be a (blue, green, red) sequence")
    if len(fill_color) != 3:
        raise ValueError("fill_color must contain exactly three channel values")

    channels: list[int] = []
    for channel in fill_color:
        if isinstance(channel, bool) or not isinstance(channel, int):
            raise TypeError("fill_color channels must be integers")
        if not 0 <= channel <= 255:
            raise ValueError("fill_color channels must be between 0 and 255")
        channels.append(channel)

    return channels[0], channels[1], channels[2]
