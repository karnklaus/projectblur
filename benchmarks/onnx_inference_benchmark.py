"""Measure raw ONNX Runtime inference latency across execution providers.

This is the Phase 2 speed harness for `EXP-006` / `DEC-010`. It times a model's
forward pass through ONNX Runtime with a chosen execution provider (CPU or
DirectML GPU) and a locked thread count, so candidate detectors can be compared
on the same executor under the same conditions. It measures the ONNX session
only — not a detector adapter's decode/NMS — so the numbers are comparable across
models regardless of their post-processing.

The synthetic input is random pixels of the model's own input shape; inference
latency depends on shape, not on content, so no real face image is created,
loaded, or stored (repository privacy rule). Results are written as immutable,
timestamped JSON under `artifacts/benchmarks/`.

Run::

    $env:PYTHONPATH = "src"
    .\.venv\Scripts\python.exe benchmarks/onnx_inference_benchmark.py `
        --model models/opencv/yunet/face_detection_yunet_2026may.onnx `
        --input-shape 1,3,640,640 --provider auto --threads 4 --label yunet
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from time import perf_counter

import numpy as np

from projectblur.benchmarking import (
    create_benchmark_metadata,
    file_evidence,
    save_benchmark_record,
)
from projectblur.inference.execution_providers import CPU_PROVIDER, resolve_providers

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# ONNX tensor element type -> NumPy dtype for the common detector/embedder cases.
_ORT_DTYPES: dict[str, type] = {
    "tensor(float)": np.float32,
    "tensor(float16)": np.float16,
    "tensor(double)": np.float64,
    "tensor(uint8)": np.uint8,
    "tensor(int64)": np.int64,
    "tensor(int32)": np.int32,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python benchmarks/onnx_inference_benchmark.py",
        description=(
            "Time a model's ONNX Runtime forward pass on a chosen execution "
            "provider with a locked thread count."
        ),
    )
    parser.add_argument("--model", type=Path, required=True, help="path to a .onnx model")
    parser.add_argument(
        "--provider",
        choices=("auto", "cpu", "gpu"),
        default="auto",
        help="execution-provider preference (DEC-010); gpu prefers DirectML",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=4,
        help=(
            "intra-op thread count to lock for a fair cross-model comparison; "
            "inter-op is fixed at 1. Use the same value for every candidate."
        ),
    )
    parser.add_argument(
        "--input-shape",
        help=(
            "override the model input shape as comma-separated ints, e.g. "
            "'1,3,640,640'. Required when the model has dynamic dimensions."
        ),
    )
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--iterations", type=int, default=50)
    parser.add_argument(
        "--label",
        default="model",
        help="short name used in the saved filename, e.g. 'yunet'",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help=(
            "optional exact JSON path. By default a unique record is saved under "
            "artifacts/benchmarks/. Existing files are never overwritten."
        ),
    )
    args = parser.parse_args()
    if args.threads <= 0:
        parser.error("--threads must be greater than zero")
    if args.warmup < 0 or args.iterations <= 0:
        parser.error("--warmup must be non-negative and --iterations positive")
    if not args.model.is_file():
        parser.error(f"model not found: {args.model}")
    return args


def summarize(timings: list[float]) -> dict[str, float]:
    """Return latency statistics in milliseconds plus mean FPS."""
    ordered = sorted(timings)
    mean = statistics.fmean(ordered)
    p95 = ordered[max(0, int(0.95 * len(ordered)) - 1)]
    return {
        "mean_ms": round(mean * 1000, 4),
        "median_ms": round(statistics.median(ordered) * 1000, 4),
        "p95_ms": round(p95 * 1000, 4),
        "std_ms": round((statistics.pstdev(ordered) if len(ordered) > 1 else 0.0) * 1000, 4),
        "min_ms": round(ordered[0] * 1000, 4),
        "max_ms": round(ordered[-1] * 1000, 4),
        "mean_fps": round(1.0 / mean, 3) if mean > 0 else 0.0,
    }


def resolve_input_shape(declared: list[object], override: str | None) -> list[int]:
    """Turn a possibly dynamic ONNX input shape into a concrete one.

    A batch dimension of ``None`` or a symbolic name defaults to 1; any other
    dynamic dimension requires an explicit ``--input-shape`` so the benchmark
    never guesses a spatial size.
    """
    if override is not None:
        try:
            shape = [int(part.strip()) for part in override.split(",")]
        except ValueError as error:
            raise SystemExit(f"invalid --input-shape: {override}") from error
        if any(dim <= 0 for dim in shape):
            raise SystemExit("--input-shape dimensions must be positive")
        if len(shape) != len(declared):
            raise SystemExit(
                f"--input-shape has {len(shape)} dims but the model expects "
                f"{len(declared)}"
            )
        return shape

    concrete: list[int] = []
    for index, dim in enumerate(declared):
        if isinstance(dim, int) and dim > 0:
            concrete.append(dim)
        elif index == 0:
            concrete.append(1)  # batch
        else:
            raise SystemExit(
                "the model has a dynamic input dimension; pass --input-shape, "
                f"e.g. --input-shape 1,3,640,640 (declared shape: {declared})"
            )
    return concrete


def create_session(model_path: Path, preference: str, threads: int):
    """Create a thread-locked ORT session, falling back to CPU on GPU failure."""
    import onnxruntime as ort

    ort.set_default_logger_severity(3)  # quiet the initializer-in-inputs warnings
    options = ort.SessionOptions()
    options.log_severity_level = 3
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1

    providers = resolve_providers(preference)
    try:
        return ort.InferenceSession(str(model_path), sess_options=options, providers=providers)
    except Exception:
        if providers == [CPU_PROVIDER]:
            raise
        print(
            f"providers {providers} failed to initialise; falling back to CPU",
            file=sys.stderr,
        )
        return ort.InferenceSession(
            str(model_path), sess_options=options, providers=[CPU_PROVIDER]
        )


def main() -> None:
    args = parse_args()
    metadata = create_benchmark_metadata(
        PROJECT_ROOT, packages=("numpy", "onnxruntime", "onnxruntime-directml")
    )

    session = create_session(args.model, args.provider, args.threads)
    model_input = session.get_inputs()[0]
    shape = resolve_input_shape(list(model_input.shape), args.input_shape)
    dtype = _ORT_DTYPES.get(model_input.type, np.float32)

    rng = np.random.default_rng(20260916)
    if np.issubdtype(dtype, np.integer):
        tensor = rng.integers(0, 256, size=shape).astype(dtype)
    else:
        tensor = rng.random(size=shape).astype(dtype)
    feeds = {model_input.name: tensor}

    started = perf_counter()
    session.run(None, feeds)
    cold_seconds = perf_counter() - started
    for _ in range(args.warmup):
        session.run(None, feeds)

    timings: list[float] = []
    for _ in range(args.iterations):
        started = perf_counter()
        session.run(None, feeds)
        timings.append(perf_counter() - started)

    active_provider = session.get_providers()[0]
    record = {
        "schema_version": 1,
        "benchmark": "projectblur_onnx_inference_latency",
        **metadata,
        "model_label": args.label,
        "provider_preference": args.provider,
        "resolved_providers": resolve_providers(args.provider),
        "active_provider": active_provider,
        "intra_op_threads": args.threads,
        "inter_op_threads": 1,
        "input_name": model_input.name,
        "input_shape": shape,
        "input_dtype": str(np.dtype(dtype)),
        "input": "random synthetic tensor of the model's input shape",
        "warmup_iterations": args.warmup,
        "measured_iterations": args.iterations,
        "cold_seconds": round(cold_seconds, 6),
        **summarize(timings),
        "model": {"files": [file_evidence(args.model, project_root=PROJECT_ROOT)]},
        "limitations": [
            "Random synthetic input contains no faces; this measures the ONNX "
            "forward pass only, not detector decode/NMS, accuracy, or privacy safety.",
            "CPU and memory utilization are not measured by this script.",
            "Thread count is locked to the given value for cross-model fairness; "
            "it may differ from the deployed configuration.",
        ],
    }

    rendered = json.dumps(record, indent=2, sort_keys=True)
    output_path = save_benchmark_record(
        record,
        project_root=PROJECT_ROOT,
        filename_prefix=f"projectblur_onnx_{args.label}_{active_provider.lower()}",
        output=args.output,
    )
    print(rendered)
    print(f"Saved benchmark record: {output_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
