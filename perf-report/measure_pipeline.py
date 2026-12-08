"""Per-stage performance measurement for the virtual-camera publish loop.

This mirrors the work ``publish_anonymized_stream`` does for every frame and
times each stage independently, so the dominant cost is visible instead of the
single lumped ``processing_ms`` the runtime reports. It uses only synthetic
frames and synthetic face boxes: no real face image is created, loaded, or
stored, per the repository's privacy rules. YuNet's forward pass cost depends on
input size, not on how many faces exist, so a synthetic frame measures detection
time faithfully; blur and embedding cost depend on face size and count, which
the synthetic boxes control explicitly.

Run:
    $env:PYTHONPATH = "src"
    .\.venv\Scripts\python.exe perf-report/measure_pipeline.py
"""

from __future__ import annotations

import json
import platform
import statistics
import subprocess
import sys
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Callable

import cv2
import numpy as np

from projectblur.anonymization import GAUSSIAN_METHOD, PIXELATE_METHOD, anonymize_faces
from projectblur.detection import YuNetDetector
from projectblur.detection.schema import Detection
from projectblur.pipeline.virtual_camera import fit_to_output
from projectblur.whitelist import SFaceEmbedder

WARMUP = 5
ITERATIONS = 60
SEED = 20260915


def _rng_frame(width: int, height: int) -> np.ndarray:
    """Return a deterministic synthetic BGR frame (no face content)."""
    rng = np.random.default_rng(SEED + width * height)
    return rng.integers(0, 256, size=(height, width, 3), dtype=np.uint8)


def _synthetic_faces(width: int, height: int, count: int, box: int) -> list[Detection]:
    """Return ``count`` fixed synthetic face boxes of ``box`` px, with landmarks.

    Landmarks are placed at anatomically plausible offsets so SFace alignCrop
    accepts them; their exact values do not affect timing.
    """
    faces: list[Detection] = []
    for index in range(count):
        left = 40 + index * (box + 40)
        top = 40
        if left + box > width or top + box > height:
            break
        cx, cy = left + box / 2, top + box / 2
        faces.append(
            {
                "confidence": 0.99,
                "bbox": {"x1": left, "y1": top, "x2": left + box, "y2": top + box},
                "landmarks": {
                    "right_eye": [cx - box * 0.2, cy - box * 0.15],
                    "left_eye": [cx + box * 0.2, cy - box * 0.15],
                    "nose": [cx, cy],
                    "mouth_right": [cx - box * 0.15, cy + box * 0.2],
                    "mouth_left": [cx + box * 0.15, cy + box * 0.2],
                },
            }
        )
    return faces


@dataclass
class Timing:
    label: str
    samples: list[float]

    def summary(self) -> dict[str, float]:
        data = sorted(self.samples)
        mean = statistics.fmean(data)
        p95 = data[max(0, int(0.95 * len(data)) - 1)]
        return {
            "label": self.label,
            "mean_ms": round(mean * 1000, 3),
            "p95_ms": round(p95 * 1000, 3),
            "min_ms": round(data[0] * 1000, 3),
            "max_ms": round(data[-1] * 1000, 3),
        }


def _time(label: str, fn: Callable[[], Any]) -> Timing:
    for _ in range(WARMUP):
        fn()
    samples: list[float] = []
    for _ in range(ITERATIONS):
        start = perf_counter()
        fn()
        samples.append(perf_counter() - start)
    return Timing(label, samples)


def _git_rev() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
        return out.stdout.strip()
    except Exception:
        return "unknown"


def _detect_monitor_size() -> tuple[int, int]:
    """Return the primary monitor size, or a 1080p fallback when unavailable."""
    try:
        import mss

        factory = getattr(mss, "MSS", None) or mss.mss
        with factory() as capture:
            monitor = capture.monitors[1]
            return int(monitor["width"]), int(monitor["height"])
    except Exception:
        return 1920, 1080


def measure_grab(monitor_w: int, monitor_h: int) -> Timing | None:
    """Time a real screen grab + BGRA->BGR, exactly as ScreenSource.read does."""
    try:
        import mss
    except Exception:
        return None
    factory = getattr(mss, "MSS", None) or mss.mss
    try:
        capture = factory()
        monitor = capture.monitors[1]

        def grab() -> Any:
            raw = capture.grab(monitor)
            pixels = np.asarray(raw, dtype=np.uint8)
            return cv2.cvtColor(pixels, cv2.COLOR_BGRA2BGR)

        timing = _time(f"grab+cvt {monitor_w}x{monitor_h}", grab)
        capture.close()
        return timing
    except Exception as error:  # pragma: no cover - environment dependent
        print(f"screen grab unavailable: {error}", file=sys.stderr)
        return None


def main() -> int:
    monitor_w, monitor_h = _detect_monitor_size()
    detector = YuNetDetector(confidence_threshold=0.6)
    embedder = SFaceEmbedder()

    results: dict[str, Any] = {
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "processor": platform.processor(),
            "cpu_count": __import__("os").cpu_count(),
            "opencv": cv2.__version__,
            "cv2_num_threads": cv2.getNumThreads(),
            "numpy": np.__version__,
            "git_rev": _git_rev(),
            "monitor": f"{monitor_w}x{monitor_h}",
            "warmup": WARMUP,
            "iterations": ITERATIONS,
        },
        "stages": [],
        "scenarios": [],
    }

    # --- Stage: screen grab (real capture) -------------------------------
    grab = measure_grab(monitor_w, monitor_h)
    if grab is not None:
        results["stages"].append(grab.summary())

    # --- Stage: fit_to_output (resize monitor -> output) -----------------
    monitor_frame = _rng_frame(monitor_w, monitor_h)
    for out_w, out_h in ((1280, 720), (960, 540)):
        results["stages"].append(
            _time(
                f"fit_to_output {monitor_w}x{monitor_h}->{out_w}x{out_h}",
                lambda w=out_w, h=out_h: fit_to_output(monitor_frame, w, h),
            ).summary()
        )

    # --- Stage: detect at each detection_max_edge ------------------------
    out_frame_720 = _rng_frame(1280, 720)
    for max_edge in (640, 480, 320):
        scale = min(1.0, max_edge / 1280)
        dw, dh = round(1280 * scale), round(720 * scale)
        det_frame = cv2.resize(out_frame_720, (dw, dh), interpolation=cv2.INTER_AREA)
        results["stages"].append(
            _time(
                f"detect YuNet {dw}x{dh} (max_edge={max_edge})",
                lambda f=det_frame: detector.detect(f),
            ).summary()
        )

    # --- Stage: blur / pixelate at output res, 2 faces of 220px ----------
    faces_720 = _synthetic_faces(1280, 720, count=2, box=220)
    results["stages"].append(
        _time(
            "blur gaussian(45) 1280x720 x2 faces",
            lambda: anonymize_faces(
                out_frame_720, faces_720, method=GAUSSIAN_METHOD, blur_strength=45
            ),
        ).summary()
    )
    results["stages"].append(
        _time(
            "blur pixelate 1280x720 x2 faces",
            lambda: anonymize_faces(
                out_frame_720, faces_720, method=PIXELATE_METHOD
            ),
        ).summary()
    )

    # --- Stage: SFace embed (whitelist cost) per face --------------------
    one_face = _synthetic_faces(1280, 720, count=1, box=220)[0]
    results["stages"].append(
        _time(
            "sface embed 1 face (whitelist)",
            lambda: embedder.embed(out_frame_720, one_face),
        ).summary()
    )

    # --- End-to-end scenarios (implied FPS ceiling, single thread) -------
    def e2e(out_w: int, out_h: int, max_edge: int, method: str, whitelist: bool) -> Timing:
        src = monitor_frame
        faces = _synthetic_faces(out_w, out_h, count=2, box=min(220, out_h - 100))

        def run() -> Any:
            fitted = fit_to_output(src, out_w, out_h)
            scale = min(1.0, max_edge / max(out_w, out_h))
            dw, dh = max(1, round(out_w * scale)), max(1, round(out_h * scale))
            det_frame = (
                fitted
                if (dw, dh) == (out_w, out_h)
                else cv2.resize(fitted, (dw, dh), interpolation=cv2.INTER_AREA)
            )
            detector.detect(det_frame)
            if whitelist:
                for face in faces:
                    embedder.embed(fitted, face)
            return anonymize_faces(fitted, faces, method=method, blur_strength=45)

        label = (
            f"{out_w}x{out_h} edge={max_edge} {method}"
            f"{' +whitelist' if whitelist else ''}"
        )
        return _time(label, run)

    scenarios = [
        (1280, 720, 640, GAUSSIAN_METHOD, False),
        (1280, 720, 640, GAUSSIAN_METHOD, True),
        (1280, 720, 480, GAUSSIAN_METHOD, False),
        (960, 540, 480, GAUSSIAN_METHOD, False),
        (960, 540, 320, PIXELATE_METHOD, False),
    ]
    for args in scenarios:
        summary = e2e(*args).summary()
        summary["implied_fps_mean"] = round(1000 / summary["mean_ms"], 1)
        summary["implied_fps_p95"] = round(1000 / summary["p95_ms"], 1)
        results["scenarios"].append(summary)

    print(json.dumps(results, indent=2))

    out_path = __import__("pathlib").Path(__file__).resolve().parent / "results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nWrote {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
