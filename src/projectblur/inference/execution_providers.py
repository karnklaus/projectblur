"""ONNX Runtime execution-provider selection (DEC-010).

The single decision this module encodes: given a user preference of ``auto``,
``cpu``, or ``gpu``, produce an ONNX Runtime provider list. GPU means DirectML
first (works on any Windows GPU vendor without a CUDA install); CUDA is accepted
only if it happens to be present. Resolution is **fail-safe**: an unavailable or
unknown choice degrades to CPU rather than raising, matching the project's
fail-closed philosophy (a stalled detector must never stop anonymization).
"""

from __future__ import annotations

import logging
import os
from typing import Literal

logger = logging.getLogger(__name__)

ExecutionPreference = Literal["auto", "cpu", "gpu"]

CPU_PROVIDER = "CPUExecutionProvider"
# GPU providers in priority order. DirectML is the primary GPU path (DEC-010):
# it runs on NVIDIA, AMD, and Intel GPUs on Windows without a CUDA toolkit.
_GPU_PROVIDERS: tuple[str, ...] = ("DmlExecutionProvider", "CUDAExecutionProvider")

_VALID_PREFERENCES: tuple[str, ...] = ("auto", "cpu", "gpu")


def default_preference() -> str:
    """Read the process-wide default preference from the environment."""
    value = os.getenv("PROJECTBLUR_EXECUTION_PROVIDER", "auto").strip().lower()
    return value if value in _VALID_PREFERENCES else "auto"


def available_providers() -> list[str]:
    """Return ONNX Runtime's available providers, or ``[]`` if ORT is absent.

    Never raises: a missing or broken onnxruntime yields an empty list so the
    caller can decide how to degrade.
    """
    try:
        import onnxruntime as ort
    except Exception:  # pragma: no cover - import failure path
        return []
    try:
        return list(ort.get_available_providers())
    except Exception:  # pragma: no cover - defensive
        return []


def _first_available_gpu(available: list[str]) -> str | None:
    for provider in _GPU_PROVIDERS:
        if provider in available:
            return provider
    return None


def resolve_providers(preference: str | None = None) -> list[str]:
    """Resolve a preference to an ONNX Runtime provider list, ending in CPU.

    ``auto`` uses a GPU provider when one is available, otherwise CPU. ``gpu``
    requests a GPU provider but still falls back to CPU (and logs) when none is
    present. ``cpu`` forces CPU. The returned list always contains CPU last so a
    GPU node that fails to place still runs.
    """
    pref = (preference or default_preference()).strip().lower()
    if pref not in _VALID_PREFERENCES:
        pref = "auto"

    available = available_providers()
    if not available:
        # onnxruntime is not importable; a CPU sentinel keeps callers total.
        return [CPU_PROVIDER]

    gpu = _first_available_gpu(available)

    if pref == "cpu":
        return [CPU_PROVIDER]
    if pref == "gpu":
        if gpu is not None:
            return [gpu, CPU_PROVIDER]
        logger.warning(
            "GPU execution provider requested but none is available; using CPU"
        )
        return [CPU_PROVIDER]
    # auto
    return [gpu, CPU_PROVIDER] if gpu is not None else [CPU_PROVIDER]


def describe(preference: str | None = None) -> dict[str, object]:
    """Summarise EP state for the API/UI: available, resolved, and active."""
    pref = (preference or default_preference()).strip().lower()
    if pref not in _VALID_PREFERENCES:
        pref = "auto"
    available = available_providers()
    resolved = resolve_providers(pref)
    return {
        "preference": pref,
        "available": available,
        "resolved": resolved,
        "active": resolved[0] if resolved else CPU_PROVIDER,
        "gpu_available": _first_available_gpu(available) is not None,
        "onnxruntime_present": bool(available),
    }


def create_session(
    model_path: str,
    preference: str | None = None,
    *,
    intra_op_threads: int | None = None,
):
    """Create an ``onnxruntime.InferenceSession`` on the resolved providers.

    If the resolved (GPU) providers fail to initialise, retry on CPU so a broken
    GPU environment degrades to a working detector instead of crashing. Requires
    onnxruntime to be installed; raises ``RuntimeError`` if it is not.

    ``intra_op_threads`` caps the operator thread pool. Leaving it ``None`` uses
    ONNX Runtime's default (all cores); a smaller value leaves cores free for the
    capture and sender threads in the virtual-camera pipeline, reducing
    oversubscription when detection runs alongside them.
    """
    try:
        import onnxruntime as ort
    except Exception as error:  # pragma: no cover - import failure path
        raise RuntimeError(
            "onnxruntime is required for ONNX Runtime inference. Install "
            "onnxruntime-directml (Windows) or onnxruntime."
        ) from error

    options: object | None = None
    if intra_op_threads is not None and intra_op_threads > 0:
        options = ort.SessionOptions()
        options.intra_op_num_threads = intra_op_threads
        options.inter_op_num_threads = 1

    providers = resolve_providers(preference)
    try:
        return ort.InferenceSession(
            str(model_path), sess_options=options, providers=providers
        )
    except Exception:
        if providers == [CPU_PROVIDER]:
            raise
        logger.warning(
            "Failed to initialise providers %s; falling back to CPU",
            providers,
            exc_info=True,
        )
        return ort.InferenceSession(
            str(model_path), sess_options=options, providers=[CPU_PROVIDER]
        )
