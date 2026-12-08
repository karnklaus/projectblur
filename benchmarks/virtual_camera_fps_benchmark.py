"""Measure end-to-end virtual-camera (OBS) throughput of the anonymizing publisher.

Runs the production :func:`publish_anonymized_stream` loop for a fixed time and
reports what a consumer such as OBS actually receives:

* ``unique_fps`` - newly anonymized frames per second (the real video rate),
* ``send_fps`` and send-interval jitter - how steadily frames reach the device,
* per-frame processing time, dropped source frames, and process CPU use.

No camera, screen, or face image is used (repository privacy rule). The source
is a synthetic moving pattern paced at ``--source-fps``. The detector is the
real SCRFD model, so detection cost is real; ``--faces`` synthetic boxes are then
appended to its result so the anonymization stage does real work on regions of
``--face-size`` pixels. Results are written as immutable, timestamped JSON under
``artifacts/benchmarks/``.

Run::

    $env:PYTHONPATH = "src"
    .\\.venv\\Scripts\\python.exe benchmarks/virtual_camera_fps_benchmark.py `
        --provider cpu --method gaussian --faces 1 --seconds 20 --sink obs
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from threading import Event, Thread
from time import perf_counter, process_time, sleep
from typing import Any

import numpy as np
from numpy.typing import NDArray

from projectblur.benchmarking import create_benchmark_metadata, save_benchmark_record
from projectblur.detection.schema import Detection
from projectblur.pipeline.virtual_camera import (
    AnonymizationSettings,
    PublishStatistics,
    PyVirtualCamSink,
    publish_anonymized_stream,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class SyntheticSource:
    """A moving-bar BGR pattern delivered at a fixed rate, like a camera."""

    def __init__(self, width: int, height: int, fps: int) -> None:
        self._period = 1.0 / fps
        self._next = perf_counter()
        self._frame_index = 0
        rng = np.random.default_rng(0)
        self._base = rng.integers(0, 255, (height, width, 3), dtype=np.uint8)
        self.description = f"synthetic {width}x{height}@{fps}"

    def read(self) -> NDArray[Any]:
        delay = self._next - perf_counter()
        if delay > 0:
            sleep(delay)
        self._next = max(self._next + self._period, perf_counter() - self._period)
        frame = self._base.copy()
        column = (self._frame_index * 16) % frame.shape[1]
        frame[:, column : column + 16] = 255
        self._frame_index += 1
        return frame

    def close(self) -> None:
        """Nothing to release."""


class SyntheticFacesDetector:
    """Run a real detector for its cost, then add fixed synthetic face boxes."""

    def __init__(self, inner: Any, faces: int, face_size: int, output_width: int) -> None:
        self._inner = inner
        self._faces = faces
        self._face_size = face_size
        self._output_width = output_width

    def detect(self, image: NDArray[Any]) -> list[Detection]:
        found = list(self._inner.detect(image)) if self._inner is not None else []
        # Boxes are defined in output pixels and scaled into the detection frame,
        # so the publisher maps them back to --face-size regions.
        scale = image.shape[1] / self._output_width
        size = self._face_size * scale
        for index in range(self._faces):
            x1 = (40 + index * (self._face_size + 40)) * scale
            y1 = 80 * scale
            found.append(
                {
                    "confidence": 0.99,
                    "bbox": {
                        "x1": int(x1),
                        "y1": int(y1),
                        "x2": int(x1 + size),
                        "y2": int(y1 + size),
                    },
                    "landmarks": {},
                }
            )
        return found


class TimingSink:
    """Wrap a sink and record the wall-clock time of every send."""

    def __init__(self, inner: Any | None, width: int, height: int) -> None:
        self._inner = inner
        self.size = (width, height)
        self.send_times: list[float] = []
        self.send_cost_ms: list[float] = []

    @property
    def device(self) -> str:
        return self._inner.device if self._inner is not None else "null"

    def send(self, frame: NDArray[Any]) -> None:
        started = perf_counter()
        if self._inner is not None:
            self._inner.send(frame)
        self.send_cost_ms.append((perf_counter() - started) * 1000)
        self.send_times.append(started)

    def close(self) -> None:
        if self._inner is not None:
            self._inner.close()


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, int(fraction * len(ordered)) - 1)] if ordered else 0.0


def _parse_size(text: str) -> tuple[int, int]:
    width, height = text.lower().split("x")
    return int(width), int(height)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--provider", choices=("cpu", "gpu", "none"), default="cpu",
                        help="SCRFD execution provider; 'none' skips detection")
    parser.add_argument("--input-size", type=int, default=None,
                        help="SCRFD input size (default: DEC-011 per provider)")
    parser.add_argument("--source", default="1920x1080")
    parser.add_argument("--source-fps", type=int, default=30)
    parser.add_argument("--output", default="1280x720")
    parser.add_argument("--fps", type=int, default=30, help="target send FPS")
    parser.add_argument("--method", default="gaussian")
    parser.add_argument("--faces", type=int, default=1)
    parser.add_argument("--face-size", type=int, default=200)
    parser.add_argument("--interval", type=int, default=1, help="detection interval")
    parser.add_argument("--seconds", type=float, default=20.0)
    parser.add_argument("--warmup", type=float, default=3.0)
    parser.add_argument("--sink", choices=("obs", "null"), default="obs")
    parser.add_argument("--label", default="run")
    parser.add_argument("--no-save", action="store_true")
    args = parser.parse_args()

    source_w, source_h = _parse_size(args.source)
    out_w, out_h = _parse_size(args.output)
    metadata = create_benchmark_metadata(
        PROJECT_ROOT, packages=("numpy", "opencv-python", "onnxruntime-directml", "pyvirtualcam")
    )

    inner_detector = None
    if args.provider != "none":
        from projectblur.detection import SCRFDDetector
        from projectblur.detection.scrfd_detector import (
            default_model_path,
            recommended_input_size,
        )

        input_size = args.input_size or recommended_input_size(args.provider)
        inner_detector = SCRFDDetector(
            str(default_model_path()), input_size=input_size, provider=args.provider
        )
        inner_detector.detect(np.zeros((360, 640, 3), dtype=np.uint8))  # load + warm
    detector = SyntheticFacesDetector(inner_detector, args.faces, args.face_size, out_w)

    real_sink = (
        PyVirtualCamSink(width=out_w, height=out_h, fps=args.fps)
        if args.sink == "obs"
        else None
    )
    sink = TimingSink(real_sink, out_w, out_h)
    stats = PublishStatistics()
    stop = Event()

    worker = Thread(
        target=publish_anonymized_stream,
        args=(SyntheticSource(source_w, source_h, args.source_fps), detector, sink),
        kwargs={
            "output_width": out_w,
            "output_height": out_h,
            "settings": AnonymizationSettings(method=args.method),
            "target_fps": args.fps,
            "detection_interval": args.interval,
            "stop_event": stop,
            "statistics": stats,
        },
        daemon=True,
    )
    worker.start()
    sleep(args.warmup)
    base_published, base_repeated = stats.published_frames, stats.repeated_frames
    base_dropped = stats.dropped_source_frames
    base_sends = len(sink.send_times)
    stats.processing_ms.clear()
    cpu_start, wall_start = process_time(), perf_counter()
    sleep(args.seconds)
    cpu_used, wall = process_time() - cpu_start, perf_counter() - wall_start
    published = stats.published_frames - base_published
    repeated = stats.repeated_frames - base_repeated
    dropped = stats.dropped_source_frames - base_dropped
    times = sink.send_times[base_sends:]
    costs = sink.send_cost_ms[base_sends:]
    processing = list(stats.processing_ms)
    stop.set()
    worker.join(timeout=5)
    sink.close()

    intervals = [(b - a) * 1000 for a, b in zip(times, times[1:])]
    result = {
        "unique_fps": round(published / wall, 2),
        "send_fps": round(len(times) / wall, 2),
        "repeated_share": round(repeated / max(1, published + repeated), 3),
        "send_interval_ms_mean": round(statistics.mean(intervals), 2) if intervals else 0,
        "send_interval_ms_p95": round(_percentile(intervals, 0.95), 2),
        "send_interval_ms_max": round(max(intervals), 2) if intervals else 0,
        "send_cost_ms_mean": round(statistics.mean(costs), 2) if costs else 0,
        "processing_ms_mean": round(statistics.mean(processing), 2) if processing else 0,
        "processing_ms_p95": round(_percentile(processing, 0.95), 2),
        "dropped_source_frames_per_s": round(dropped / wall, 2),
        "process_cpu_cores": round(cpu_used / wall, 2),
    }
    config = {key: value for key, value in vars(args).items() if key != "no_save"}
    record = {**metadata, "benchmark": "virtual_camera_fps", "config": config, "result": result}
    print(json.dumps({"label": args.label, **config, **result}))
    if not args.no_save:
        save_benchmark_record(
            record, project_root=PROJECT_ROOT, filename_prefix=f"projectblur_vcam_fps_{args.label}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
