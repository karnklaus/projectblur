"""Detector-agnostic face-box rows for OpenCV's aligned-crop interface.

Every ProjectBlur detector adapter returns the same five landmark names, so a
detection can be converted into the row layout OpenCV's face recognizer expects
without depending on which backend produced it. Keeping the conversion here
means alignment can be tested without loading an embedding model.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray

from projectblur.detection.schema import Detection

#: Landmark order used by OpenCV's aligned-crop reference template. The names
#: match the keys every ProjectBlur detector adapter emits, and the order is
#: positional: the first eye is the one nearer the left image edge.
LANDMARK_ORDER = ("right_eye", "left_eye", "nose", "mouth_right", "mouth_left")

#: Columns in an OpenCV face row: box (4), landmarks (10), confidence (1).
FACE_ROW_COLUMNS = 15


def face_box_row(detection: Detection) -> NDArray[np.float32]:
    """Return one detection as OpenCV's ``[x, y, w, h, *landmarks, score]`` row.

    Raises :class:`ValueError` when the detection cannot be aligned, because a
    face that cannot be aligned consistently must not be compared against
    enrolled references.
    """
    bbox = detection.get("bbox")
    if not isinstance(bbox, dict):
        raise ValueError("detection is missing a bounding box")

    try:
        x1, y1 = float(bbox["x1"]), float(bbox["y1"])
        x2, y2 = float(bbox["x2"]), float(bbox["y2"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("detection bounding box is malformed") from error

    width, height = x2 - x1, y2 - y1
    if width <= 0 or height <= 0:
        raise ValueError("detection bounding box has no area")

    landmarks = detection.get("landmarks")
    if not isinstance(landmarks, dict):
        raise ValueError("detection is missing landmarks")

    row: list[float] = [x1, y1, width, height]
    for name in LANDMARK_ORDER:
        point = landmarks.get(name)
        if not isinstance(point, (list, tuple)) or len(point) != 2:
            raise ValueError(f"detection is missing the {name} landmark")
        try:
            row.extend((float(point[0]), float(point[1])))
        except (TypeError, ValueError) as error:
            raise ValueError(f"the {name} landmark is not a coordinate pair") from error

    row.append(float(detection.get("confidence", 1.0)))
    return np.asarray([row], dtype=np.float32)


def is_alignable(detection: Detection) -> bool:
    """Return whether ``detection`` carries the geometry needed for alignment."""
    try:
        face_box_row(detection)
    except ValueError:
        return False
    return True


def normalize_embedding(embedding: NDArray[Any]) -> NDArray[np.float32]:
    """Return ``embedding`` as a flat, L2-normalized float32 vector.

    Normalizing once, at extraction time, lets stored and live embeddings be
    compared with a plain dot product, so the store needs no model library.
    """
    vector = np.asarray(embedding, dtype=np.float32).reshape(-1)
    if vector.size == 0:
        raise ValueError("embedding is empty")
    if not np.all(np.isfinite(vector)):
        raise ValueError("embedding contains non-finite values")

    magnitude = float(np.linalg.norm(vector))
    if magnitude == 0.0:
        raise ValueError("embedding has zero magnitude")
    return (vector / magnitude).astype(np.float32)
