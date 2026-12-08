"""Measure face-detector recall on WIDER FACE, stratified by face size.

This is the Phase 2 accuracy harness for `EXP-006`. Recall is the privacy-critical
metric for ProjectBlur: a missed face is an unblurred face. The harness runs a
detector on each validation image at the pipeline's detection resolution
(``--max-edge``, mirroring ``anonymize_high_resolution_frame``), matches
detections to ground-truth boxes by IoU, and reports recall and precision
overall and by ground-truth face size, across one or more confidence thresholds.

It reads a real, licence-restricted dataset (WIDER FACE, non-commercial research
use) that is git-ignored and never committed. The record it writes contains only
aggregate counts — no image paths, crops, or identities — per the repository's
privacy rules.

Scope: this computes a size-stratified recall/precision protocol, NOT the
official WIDER FACE Easy/Medium/Hard Average Precision, which requires the
dataset's ``.mat`` subset lists and the official evaluation toolkit. Face-size
buckets are a defensible proxy for difficulty and directly expose the small-face
recall that matters for privacy.

Run::

    $env:PYTHONPATH = "src"
    .\.venv\Scripts\python.exe benchmarks/widerface_accuracy_benchmark.py `
        --detector yunet `
        --gt models/widerface/wider_face_split/wider_face_val_bbx_gt.txt `
        --images models/widerface/WIDER_val/images
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from projectblur.benchmarking import (
    create_benchmark_metadata,
    file_evidence,
    save_benchmark_record,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Ground-truth face-size buckets by box height in source pixels. Small faces are
# the privacy-critical case: they are the first to be missed as resolution drops.
SIZE_BUCKETS = (("small", 0, 32), ("medium", 32, 96), ("large", 96, 10**9))


@dataclass
class GtImage:
    path: str
    boxes: list[tuple[int, int, int, int]] = field(default_factory=list)  # x1,y1,x2,y2


def parse_gt(gt_path: Path) -> list[GtImage]:
    """Parse a WIDER FACE ``*_bbx_gt.txt`` file into per-image valid GT boxes.

    Faces flagged ``invalid`` (attribute index 6) or with a non-positive size are
    dropped. The known ``count == 0`` quirk (one placeholder line of zeros) is
    handled by skipping exactly one line.
    """
    lines = gt_path.read_text(encoding="utf-8").splitlines()
    images: list[GtImage] = []
    i = 0
    n = len(lines)
    while i < n:
        rel = lines[i].strip()
        i += 1
        if not rel:
            continue
        if i >= n:
            break
        count = int(lines[i].strip())
        i += 1
        record = GtImage(path=rel)
        rows = count if count > 0 else 1
        for _ in range(rows):
            if i >= n:
                break
            parts = lines[i].split()
            i += 1
            if count == 0 or len(parts) < 10:
                continue
            x, y, w, h = (int(float(p)) for p in parts[:4])
            invalid = int(parts[6])
            if invalid == 1 or w <= 0 or h <= 0:
                continue
            record.boxes.append((x, y, x + w, y + h))
        images.append(record)
    return images


def bucket_of(height: int) -> str:
    for name, low, high in SIZE_BUCKETS:
        if low <= height < high:
            return name
    return "large"


def iou(a: tuple[int, int, int, int], b: tuple[float, float, float, float]) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def create_detector(name: str, confidence: float, model: Path | None, input_size: int | None):
    """Create a detector exposing ``detect(image) -> list[Detection]``.

    YuNet uses the OpenCV adapter; SCRFD uses the ONNX Runtime adapter and needs
    ``--model`` (e.g. models/insightface/det_2.5g.onnx). ``input_size`` sets
    SCRFD's square inference resolution (the knob that trades recall for speed);
    pair a large ``--max-edge`` with it so the harness does not pre-downscale.
    RetinaFace still needs an ONNX decode adapter before it can be evaluated here.
    """
    if name == "yunet":
        from projectblur.detection import YuNetDetector

        return YuNetDetector(confidence_threshold=confidence)
    if name == "scrfd":
        from projectblur.detection import SCRFDDetector

        if model is None:
            raise SystemExit("--model is required for detector 'scrfd'")
        kwargs = {"confidence_threshold": confidence, "provider": "cpu"}
        if input_size is not None:
            kwargs["input_size"] = input_size
        return SCRFDDetector(model, **kwargs)
    raise SystemExit(
        f"detector '{name}' is not available yet; use 'yunet' or 'scrfd'. "
        "RetinaFace needs an ONNX decode adapter first."
    )


def detect_scaled(
    detector, image: np.ndarray, max_edge: int
) -> list[tuple[float, tuple[float, float, float, float]]]:
    """Detect on a reduced copy and map boxes back to source coordinates.

    Mirrors ``anonymize_high_resolution_frame`` so recall reflects the resolution
    the live pipeline actually detects at. Returns ``(score, (x1,y1,x2,y2))``.
    """
    h, w = image.shape[:2]
    scale = min(1.0, max_edge / max(w, h))
    if scale < 1.0:
        dw, dh = max(1, round(w * scale)), max(1, round(h * scale))
        reduced = cv2.resize(image, (dw, dh), interpolation=cv2.INTER_AREA)
        sx, sy = w / dw, h / dh
    else:
        reduced, sx, sy = image, 1.0, 1.0
    out: list[tuple[float, tuple[float, float, float, float]]] = []
    for det in detector.detect(reduced):
        b = det["bbox"]
        out.append(
            (
                float(det["confidence"]),
                (b["x1"] * sx, b["y1"] * sy, b["x2"] * sx, b["y2"] * sy),
            )
        )
    return out


def evaluate_at(
    per_image: list[tuple[list[tuple[int, int, int, int]], list]],
    confidence: float,
    iou_thr: float,
) -> dict:
    """Greedy IoU matching at one confidence, returning stratified recall."""
    tp = fp = 0
    gt_total = {name: 0 for name, _, _ in SIZE_BUCKETS}
    gt_hit = {name: 0 for name, _, _ in SIZE_BUCKETS}

    for gts, dets in per_image:
        for x1, y1, x2, y2 in gts:
            gt_total[bucket_of(y2 - y1)] += 1
        matched = [False] * len(gts)
        kept = sorted((d for d in dets if d[0] >= confidence), key=lambda d: -d[0])
        for _score, box in kept:
            best_iou, best_j = 0.0, -1
            for j, gt in enumerate(gts):
                if matched[j]:
                    continue
                cur = iou(gt, box)
                if cur > best_iou:
                    best_iou, best_j = cur, j
            if best_j >= 0 and best_iou >= iou_thr:
                matched[best_j] = True
                tp += 1
                gx1, gy1, gx2, gy2 = gts[best_j]
                gt_hit[bucket_of(gy2 - gy1)] += 1
            else:
                fp += 1

    gt_all = sum(gt_total.values())
    hit_all = sum(gt_hit.values())
    return {
        "confidence": confidence,
        "recall": round(hit_all / gt_all, 4) if gt_all else 0.0,
        "precision": round(tp / (tp + fp), 4) if (tp + fp) else 0.0,
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": gt_all - hit_all,
        "recall_by_size": {
            name: {
                "recall": round(gt_hit[name] / gt_total[name], 4) if gt_total[name] else 0.0,
                "gt_faces": gt_total[name],
                "detected": gt_hit[name],
            }
            for name, _, _ in SIZE_BUCKETS
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python benchmarks/widerface_accuracy_benchmark.py",
        description="WIDER FACE size-stratified recall/precision for a detector.",
    )
    parser.add_argument("--detector", default="yunet", help="detector name (yunet, scrfd)")
    parser.add_argument("--model", type=Path, help="ONNX model path (required for scrfd)")
    parser.add_argument(
        "--model-input-size",
        type=int,
        help="SCRFD square inference size (e.g. 320/480/640); pair with a large --max-edge",
    )
    parser.add_argument("--gt", type=Path, required=True, help="wider_face_val_bbx_gt.txt")
    parser.add_argument("--images", type=Path, required=True, help="WIDER_val/images dir")
    parser.add_argument("--max-edge", type=int, default=640, help="detection input longest edge")
    parser.add_argument("--iou", type=float, default=0.5, help="IoU match threshold")
    parser.add_argument(
        "--min-score",
        type=float,
        default=0.05,
        help="detector score floor for candidate collection; metrics threshold above this",
    )
    parser.add_argument(
        "--eval-confidences",
        default="0.3,0.5,0.7",
        help="comma-separated confidences to report metrics at",
    )
    parser.add_argument("--max-images", type=int, default=0, help="0 = all val images")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.gt.is_file():
        parser.error(f"GT file not found: {args.gt}")
    if not args.images.is_dir():
        parser.error(f"images dir not found: {args.images}")
    return args


def main() -> None:
    args = parse_args()
    eval_confs = [float(c) for c in args.eval_confidences.split(",")]
    if any(c < args.min_score for c in eval_confs):
        raise SystemExit("every --eval-confidences value must be >= --min-score")

    metadata = create_benchmark_metadata(PROJECT_ROOT, packages=("numpy", "opencv-python"))
    detector = create_detector(
        args.detector, args.min_score, args.model, args.model_input_size
    )
    gt_images = parse_gt(args.gt)
    if args.max_images > 0:
        gt_images = gt_images[: args.max_images]

    per_image: list[tuple[list[tuple[int, int, int, int]], list]] = []
    evaluated = missing = 0
    started = perf_counter()
    for record in gt_images:
        image_path = args.images / record.path
        if not image_path.is_file():
            missing += 1
            continue
        image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        if image is None or image.size == 0:
            missing += 1
            continue
        dets = detect_scaled(detector, image, args.max_edge)
        per_image.append((record.boxes, dets))
        evaluated += 1
    elapsed = perf_counter() - started

    results = [evaluate_at(per_image, c, args.iou) for c in eval_confs]
    total_gt = sum(len(g) for g, _ in per_image)

    record = {
        "schema_version": 1,
        "benchmark": "projectblur_widerface_recall",
        **metadata,
        "detector": args.detector,
        "model_input_size": args.model_input_size,
        "max_edge": args.max_edge,
        "iou_threshold": args.iou,
        "min_score": args.min_score,
        "images_evaluated": evaluated,
        "images_missing": missing,
        "valid_gt_faces": total_gt,
        "seconds": round(elapsed, 3),
        "results_by_confidence": results,
        "size_buckets_px_height": {name: [low, high] for name, low, high in SIZE_BUCKETS},
        "model": {"files": []},
        "limitations": [
            "Size-stratified recall/precision, NOT official WIDER Easy/Medium/Hard AP "
            "(that needs the .mat subset lists and the official toolkit).",
            "Detection runs at --max-edge to mirror the live pipeline, so recall "
            "reflects that resolution, not native/multi-scale evaluation.",
            "Only faces flagged valid in the ground truth are counted.",
            "WIDER FACE is non-commercial research data; images are never committed.",
        ],
    }
    try:
        record["model"]["files"].append(
            file_evidence(Path(detector.model_path), project_root=PROJECT_ROOT)
        )
    except Exception:
        pass

    rendered = json.dumps(record, indent=2, sort_keys=True)
    output_path = save_benchmark_record(
        record,
        project_root=PROJECT_ROOT,
        filename_prefix=(
            f"projectblur_widerface_{args.detector}"
            + (f"_{args.model.stem}" if args.model else "")
            + (f"_in{args.model_input_size}" if args.model_input_size else "")
            + f"_edge{args.max_edge}"
        ),
        output=args.output,
    )
    print(rendered)
    print(f"Saved benchmark record: {output_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
