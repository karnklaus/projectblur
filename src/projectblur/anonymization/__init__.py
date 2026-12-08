"""Privacy-preserving image anonymization operations."""

from .face_blur import gaussian_blur_faces
from .methods import (
    ANONYMIZATION_METHODS,
    DEFAULT_FILL_COLOR,
    DEFAULT_PIXEL_BLOCKS,
    GAUSSIAN_METHOD,
    MAX_PIXEL_BLOCKS,
    MIN_PIXEL_BLOCKS,
    PIXELATE_METHOD,
    SOLID_METHOD,
    anonymize_faces,
    pixelate_faces,
    solid_fill_faces,
)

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
    "gaussian_blur_faces",
    "pixelate_faces",
    "solid_fill_faces",
]
