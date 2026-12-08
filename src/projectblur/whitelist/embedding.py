"""Face-embedding adapters for whitelist enrollment and matching.

The embedder is kept behind a protocol so the model can be replaced after
`EXP-002` without changing the store, the matcher, or the stored record shape.
Only the SFace adapter is implemented; it reuses the OpenCV dependency the
project already installs rather than adding an embedding framework.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Protocol

import cv2
import numpy as np
from numpy.typing import NDArray

from projectblur.detection.schema import Detection
from projectblur.whitelist.alignment import face_box_row, normalize_embedding

logger = logging.getLogger(__name__)

DEFAULT_MODEL_RELATIVE_PATH = Path(
    "models/opencv/sface/face_recognition_sface_2021dec.onnx"
)

#: Identifies the embedder that produced a stored embedding. Change this
#: whenever the model or the alignment it depends on changes, so entries
#: enrolled by an older embedder stop being compared against new ones.
SFACE_MODEL_VERSION = "sface-2021dec"


def default_model_path() -> Path:
    """Return the repository-local, git-ignored SFace model path."""
    return Path(__file__).resolve().parents[3] / DEFAULT_MODEL_RELATIVE_PATH


class FaceEmbedder(Protocol):
    """Embedding interface required by whitelist enrollment and matching."""

    @property
    def model_version(self) -> str:
        """Return the identifier stored beside every embedding this produces."""

    def embed(self, image: NDArray[Any], detection: Detection) -> NDArray[np.float32]:
        """Return an L2-normalized embedding for one detected face."""


class SFaceEmbedder:
    """Embed aligned faces with OpenCV's ``FaceRecognizerSF`` interface.

    Alignment uses the five landmarks every ProjectBlur detector adapter
    returns, so this embedder works with the YuNet, OpenVINO, and TensorFlow
    backends without a separate landmark model.
    """

    def __init__(self, model_path: str | Path | None = None) -> None:
        self.model_path = Path(model_path) if model_path is not None else default_model_path()
        self._recognizer: Any | None = None

    @property
    def model_version(self) -> str:
        """Return the SFace model identifier stored with each embedding."""
        return SFACE_MODEL_VERSION

    def embed(self, image: NDArray[Any], detection: Detection) -> NDArray[np.float32]:
        """Align ``detection`` within ``image`` and return its embedding.

        Raises :class:`ValueError` when the detection cannot be aligned and
        :class:`RuntimeError` when the model is missing or inference fails. The
        caller must treat either as an unauthorized face.
        """
        if not isinstance(image, np.ndarray) or image.ndim != 3 or image.shape[2] != 3:
            raise ValueError("image must be a non-empty HxWx3 BGR array")

        row = face_box_row(detection)
        self._ensure_loaded()
        try:
            aligned = self._recognizer.alignCrop(image, row)
            feature = self._recognizer.feature(aligned)
        except cv2.error as error:
            raise RuntimeError("SFace failed to embed a detected face") from error
        return normalize_embedding(feature)

    def _ensure_loaded(self) -> None:
        if self._recognizer is not None:
            return
        if not self.model_path.is_file():
            raise RuntimeError(
                "SFace model is missing. Prepare the official OpenCV Zoo model at: "
                f"{self.model_path}"
            )
        if not hasattr(cv2, "FaceRecognizerSF"):
            raise RuntimeError(
                "This OpenCV build does not provide FaceRecognizerSF. Install the "
                "project's compatible OpenCV dependency."
            )
        try:
            self._recognizer = cv2.FaceRecognizerSF.create(str(self.model_path), "")
        except cv2.error as error:
            raise RuntimeError(
                f"Unable to load the SFace model at: {self.model_path}"
            ) from error
        logger.info("Loaded the whitelist embedder: %s", SFACE_MODEL_VERSION)
