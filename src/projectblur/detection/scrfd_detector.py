"""SCRFD (InsightFace) face-detector adapter over ONNX Runtime.

SCRFD is an anchor-based detector whose ONNX graph emits, per FPN stride
(8, 16, 32), a score tensor ``(N, 1)``, a distance-bbox tensor ``(N, 4)``, and a
landmark tensor ``(N, 10)``. This adapter reproduces the standard InsightFace
pre-processing and decode and maps results into ProjectBlur's detection schema,
so SCRFD can be compared against YuNet through the same ``detect`` contract.

Inference goes through ONNX Runtime with the project's execution-provider
selection (`DEC-010`), so the same adapter runs on CPU or a DirectML GPU.

Only the bounding box is used by the accuracy benchmark; the five landmarks are
filled best-effort in YuNet's ordering and their per-point identity is not
verified here (they are not used for recall).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from numpy.typing import NDArray

from projectblur.inference.execution_providers import (
    CPU_PROVIDER,
    create_session,
    resolve_providers,
)

from .schema import Detection

logger = logging.getLogger(__name__)

DEFAULT_MODEL_RELATIVE_PATH = Path("models/insightface/det_2.5g.onnx")

# Per-tier default inference sizes chosen by EXP-006's recall-vs-resolution sweep
# (DEC-011): the CPU baseline uses 480 (the largest that clears 30 FPS on Tier B),
# a GPU uses 640 for the best small-face recall. 320 was rejected (recall
# collapses on small faces).
CPU_INPUT_SIZE = 480
GPU_INPUT_SIZE = 640


def default_model_path() -> Path:
    """Return the repository-local, git-ignored SCRFD-2.5g model path."""
    return Path(__file__).resolve().parents[3] / DEFAULT_MODEL_RELATIVE_PATH


def recommended_input_size(preference: str | None = None) -> int:
    """Return the DEC-011 default inference size for the resolved provider.

    640 when a GPU provider resolves (DirectML/CUDA), else 480 for the CPU
    baseline, so the same model stays within the CPU FPS budget yet uses the
    higher-recall size when a GPU is present.
    """
    providers = resolve_providers(preference)
    return GPU_INPUT_SIZE if providers and providers[0] != CPU_PROVIDER else CPU_INPUT_SIZE

# InsightFace SCRFD pre-processing constants: BGR->RGB, subtract 127.5, /128.
_INPUT_MEAN = 127.5
_INPUT_SCALE = 1.0 / 128.0
_STRIDES = (8, 16, 32)
_NUM_ANCHORS = 2
_LANDMARK_NAMES = ("right_eye", "left_eye", "nose", "mouth_right", "mouth_left")


class SCRFDDetector:
    """Detect faces with an InsightFace SCRFD ONNX model through ONNX Runtime."""

    def __init__(
        self,
        model_path: str | Path,
        *,
        confidence_threshold: float = 0.5,
        nms_threshold: float = 0.4,
        input_size: int = 640,
        provider: str | None = None,
        intra_op_threads: int | None = None,
    ) -> None:
        if not 0 <= confidence_threshold <= 1:
            raise ValueError("confidence_threshold must be between 0 and 1")
        if not 0 <= nms_threshold <= 1:
            raise ValueError("nms_threshold must be between 0 and 1")
        if isinstance(input_size, bool) or not isinstance(input_size, int) or input_size <= 0:
            raise ValueError("input_size must be a positive integer")
        if input_size % max(_STRIDES) != 0:
            raise ValueError(f"input_size must be a multiple of {max(_STRIDES)}")

        self.model_path = Path(model_path)
        self.confidence_threshold = float(confidence_threshold)
        self.nms_threshold = float(nms_threshold)
        self.input_size = int(input_size)
        self.provider = provider
        self.intra_op_threads = intra_op_threads
        self._session: Any | None = None
        self._input_name: str = ""
        self._output_groups: dict[str, list[str]] = {}
        self._anchor_cache: dict[int, NDArray[np.float32]] = {}

    def detect(self, image: str | NDArray[Any]) -> list[Detection]:
        """Detect faces in a BGR array (or image path) in that image's coords."""
        validated = self._validate_image(image)
        self._ensure_loaded()

        det_img, scale = self._resize_pad(validated)
        blob = cv2.dnn.blobFromImage(
            det_img,
            _INPUT_SCALE,
            (self.input_size, self.input_size),
            (_INPUT_MEAN, _INPUT_MEAN, _INPUT_MEAN),
            swapRB=True,
        )
        outputs = self._session_run({self._input_name: blob})
        by_name = dict(zip((o.name for o in self._session.get_outputs()), outputs))

        boxes, scores, landmarks = self._decode(by_name)
        if len(boxes) == 0:
            return []

        keep = _nms(boxes, scores, self.nms_threshold)
        boxes, scores, landmarks = boxes[keep], scores[keep], landmarks[keep]
        boxes /= scale
        landmarks /= scale

        h, w = validated.shape[:2]
        detections: list[Detection] = []
        for box, score, kps in zip(boxes, scores, landmarks):
            x1 = int(np.clip(box[0], 0, w - 1))
            y1 = int(np.clip(box[1], 0, h - 1))
            x2 = int(np.clip(box[2], 0, w))
            y2 = int(np.clip(box[3], 0, h))
            if x2 <= x1 or y2 <= y1:
                continue
            detections.append(
                {
                    "confidence": float(score),
                    "bbox": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
                    "landmarks": {
                        name: [
                            float(np.clip(kps[i * 2], 0, w - 1)),
                            float(np.clip(kps[i * 2 + 1], 0, h - 1)),
                        ]
                        for i, name in enumerate(_LANDMARK_NAMES)
                    },
                }
            )
        return detections

    def _decode(
        self, by_name: dict[str, NDArray[Any]]
    ) -> tuple[NDArray[np.float32], NDArray[np.float32], NDArray[np.float32]]:
        boxes_all: list[NDArray[np.float32]] = []
        scores_all: list[NDArray[np.float32]] = []
        kps_all: list[NDArray[np.float32]] = []

        for index, stride in enumerate(_STRIDES):
            score = by_name[self._output_groups["score"][index]].reshape(-1)
            # Threshold first, then decode only the survivors. A stride-8 map has
            # ~12800 anchors but usually a handful pass, so masking before the
            # per-anchor arithmetic (multiply, add, stack) avoids most of the work.
            mask = score >= self.confidence_threshold
            if not mask.any():
                continue
            anchors = self._anchors(stride)[mask]
            score = score[mask]
            bbox = by_name[self._output_groups["bbox"][index]].reshape(-1, 4)[mask] * stride
            kps = by_name[self._output_groups["kps"][index]].reshape(-1, 10)[mask] * stride

            x1 = anchors[:, 0] - bbox[:, 0]
            y1 = anchors[:, 1] - bbox[:, 1]
            x2 = anchors[:, 0] + bbox[:, 2]
            y2 = anchors[:, 1] + bbox[:, 3]
            boxes_all.append(np.stack([x1, y1, x2, y2], axis=1))
            scores_all.append(score)
            points = np.empty_like(kps)
            points[:, 0::2] = anchors[:, 0:1] + kps[:, 0::2]
            points[:, 1::2] = anchors[:, 1:2] + kps[:, 1::2]
            kps_all.append(points)

        if not boxes_all:
            empty = np.empty((0,), dtype=np.float32)
            return np.empty((0, 4), np.float32), empty, np.empty((0, 10), np.float32)
        return (
            np.concatenate(boxes_all).astype(np.float32),
            np.concatenate(scores_all).astype(np.float32),
            np.concatenate(kps_all).astype(np.float32),
        )

    def _anchors(self, stride: int) -> NDArray[np.float32]:
        cached = self._anchor_cache.get(stride)
        if cached is not None:
            return cached
        size = self.input_size // stride
        # Grid of (x, y) centres, one row per feature cell, scaled by the stride.
        ys, xs = np.mgrid[:size, :size]
        centres = np.stack([xs.ravel(), ys.ravel()], axis=1).astype(np.float32) * stride
        if _NUM_ANCHORS > 1:
            centres = np.repeat(centres, _NUM_ANCHORS, axis=0)
        self._anchor_cache[stride] = centres
        return centres

    def _resize_pad(self, image: NDArray[Any]) -> tuple[NDArray[Any], float]:
        """Resize keeping aspect ratio, top-left pad to a square input.

        Returns the padded image and the scale applied, so decoded boxes divide
        by ``scale`` to return to the input image's coordinate space.
        """
        h, w = image.shape[:2]
        target = self.input_size
        scale = min(target / w, target / h)
        new_w, new_h = max(1, round(w * scale)), max(1, round(h * scale))
        resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        canvas = np.zeros((target, target, 3), dtype=np.uint8)
        canvas[:new_h, :new_w] = resized
        return canvas, scale

    def _ensure_loaded(self) -> None:
        if self._session is not None:
            return
        if not self.model_path.is_file():
            raise RuntimeError(f"SCRFD model is missing at: {self.model_path}")
        self._session = create_session(
            str(self.model_path), self.provider, intra_op_threads=self.intra_op_threads
        )
        self._input_name = self._session.get_inputs()[0].name
        # Group the nine outputs by last dimension (1=score, 4=bbox, 10=kps) and
        # order each group by anchor count so index i maps to strides (8, 16, 32).
        outs = self._session.get_outputs()
        groups: dict[int, list[tuple[int, str]]] = {1: [], 4: [], 10: []}
        # anchor count per output is only known at run time, so infer stride
        # order from the declared feature size where static, else from run.
        # Robust approach: rank by the model's own output order within each
        # last-dim group is not guaranteed; resolve sizes with a probe run.
        probe = np.zeros(
            (1, 3, self.input_size, self.input_size), dtype=np.float32
        )
        probe_out = dict(
            zip((o.name for o in outs), self._session_run({self._input_name: probe}))
        )
        for o in outs:
            last = o.shape[-1]
            if last in groups:
                groups[last].append((probe_out[o.name].shape[0], o.name))
        self._output_groups = {
            "score": [name for _, name in sorted(groups[1], reverse=True)],
            "bbox": [name for _, name in sorted(groups[4], reverse=True)],
            "kps": [name for _, name in sorted(groups[10], reverse=True)],
        }

    def _session_run(self, feeds: dict[str, NDArray[Any]]) -> list[NDArray[Any]]:
        """Run inference, degrading to CPU if a GPU provider fails at run time.

        ``create_session`` only guards GPU failure at initialisation. A GPU can
        also be removed or suspended mid-run (e.g. driver TDR, power state,
        DXGI device-removed), which onnxruntime raises from ``run``. Fail-safe
        (DEC-010): rebuild the session on CPU once and retry, so a detected face
        is never left unprocessed because the GPU dropped out. Subsequent frames
        stay on CPU, avoiding a per-frame retry storm.
        """
        try:
            return self._session.run(None, feeds)
        except Exception as error:  # noqa: BLE001 - any provider failure degrades
            if self._session.get_providers()[0] == CPU_PROVIDER:
                raise
            logger.warning(
                "SCRFD inference failed on the GPU provider (%s); "
                "rebuilding on CPU and retrying",
                error,
            )
            self._session = create_session(
                str(self.model_path), "cpu", intra_op_threads=self.intra_op_threads
            )
            self._input_name = self._session.get_inputs()[0].name
            return self._session.run(None, feeds)

    @staticmethod
    def _validate_image(image: str | NDArray[Any]) -> NDArray[Any]:
        if isinstance(image, str):
            path = Path(image)
            if not path.is_file():
                raise FileNotFoundError(f"Image file does not exist: {image}")
            decoded = cv2.imread(str(path), cv2.IMREAD_COLOR)
            if decoded is None or decoded.size == 0:
                raise ValueError(f"Unable to decode image: {image}")
            return decoded
        if isinstance(image, np.ndarray):
            if image.size == 0 or image.ndim != 3 or image.shape[2] != 3:
                raise ValueError("NumPy image must be a non-empty HxWx3 BGR array")
            return image
        raise TypeError("image must be a file path string or NumPy array")


def _nms(boxes: NDArray[np.float32], scores: NDArray[np.float32], threshold: float) -> list[int]:
    """Greedy non-maximum suppression, returning kept indices by score."""
    if len(boxes) == 0:
        return []
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = (x2 - x1) * (y2 - y1)
    order = scores.argsort()[::-1]
    keep: list[int] = []
    while order.size > 0:
        i = order[0]
        keep.append(int(i))
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        w = np.maximum(0.0, xx2 - xx1)
        h = np.maximum(0.0, yy2 - yy1)
        inter = w * h
        iou = inter / (areas[i] + areas[order[1:]] - inter + 1e-9)
        order = order[1:][iou <= threshold]
    return keep
