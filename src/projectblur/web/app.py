"""FastAPI prototype for detector-powered browser input blurring."""

from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Path as PathParam
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from projectblur.anonymization import (
    ANONYMIZATION_METHODS,
    DEFAULT_PIXEL_BLOCKS,
    GAUSSIAN_METHOD,
    MAX_PIXEL_BLOCKS,
    MIN_PIXEL_BLOCKS,
)
from projectblur.web.processing import (
    FaceDetector,
    WhitelistPolicy,
    anonymize_image_bytes,
    detect_image_bytes,
    enroll_image_bytes,
    parse_hex_color,
)
from projectblur.pipeline.session import (
    STREAM_SOURCES,
    StreamConfig,
    VirtualCameraSession,
    create_frame_source,
)
from projectblur.pipeline.virtual_camera import (
    DEFAULT_OUTPUT_HEIGHT,
    DEFAULT_OUTPUT_WIDTH,
    DEFAULT_TARGET_FPS,
)
from projectblur.web.video import (
    DEFAULT_OUTPUT_FORMAT,
    VIDEO_INPUT_FORMATS,
    VIDEO_OUTPUT_FORMATS,
    anonymize_video_bytes,
)
from projectblur.whitelist import (
    DEFAULT_SIMILARITY_THRESHOLD,
    JsonWhitelistStore,
    SFaceEmbedder,
)
from projectblur.inference import describe as describe_execution_providers

APP_TITLE = "ProjectBlur Prototype"
STATIC_DIRECTORY = Path(__file__).with_name("static")
# The built Svelte SPA (Phase 5). Served when present; otherwise the legacy
# single-file prototype in STATIC_DIRECTORY is served so a source checkout that
# has not run `npm --prefix frontend run build` still works. A packaged build can
# point PROJECTBLUR_FRONTEND_DIST at the bundled copy.
FRONTEND_DIST = Path(
    os.getenv("PROJECTBLUR_FRONTEND_DIST")
    or Path(__file__).resolve().parents[3] / "frontend" / "dist"
)
INFERENCE_LOCK = Lock()
DETECTOR_BACKEND = os.getenv("PROJECTBLUR_DETECTOR", "scrfd").strip().lower()
OPENVINO_DEVICE = os.getenv("PROJECTBLUR_OPENVINO_DEVICE", "AUTO").strip().upper()
OPENVINO_MODEL_PATH = os.getenv("PROJECTBLUR_OPENVINO_MODEL")
YUNET_MODEL_PATH = os.getenv("PROJECTBLUR_YUNET_MODEL")
SCRFD_MODEL_PATH = os.getenv("PROJECTBLUR_SCRFD_MODEL")
SCRFD_CONFIDENCE = float(os.getenv("PROJECTBLUR_SCRFD_CONFIDENCE", "0.5"))
SFACE_MODEL_PATH = os.getenv("PROJECTBLUR_SFACE_MODEL")
WHITELIST_STORE_PATH = os.getenv("PROJECTBLUR_WHITELIST_PATH")
WHITELIST_THRESHOLD = float(
    os.getenv("PROJECTBLUR_WHITELIST_THRESHOLD", str(DEFAULT_SIMILARITY_THRESHOLD))
)

app = FastAPI(
    title=APP_TITLE,
    description="In-memory face detection and selectable face anonymization for browser inputs.",
    version="0.2.0",
)


def build_detector() -> FaceDetector:
    """Create a new instance of the configured face-detector backend.

    Each caller gets its own instance. The request path shares one cached
    detector behind :data:`INFERENCE_LOCK`; the virtual-camera thread takes a
    separate instance instead, because sharing one detector across threads has
    not been validated.
    """
    if DETECTOR_BACKEND == "scrfd":
        from projectblur.detection import SCRFDDetector
        from projectblur.detection.scrfd_detector import (
            default_model_path,
            recommended_input_size,
        )
        from projectblur.inference.execution_providers import default_preference

        preference = default_preference()
        model_path = SCRFD_MODEL_PATH or str(default_model_path())
        input_size = int(
            os.getenv("PROJECTBLUR_SCRFD_INPUT_SIZE")
            or recommended_input_size(preference)
        )
        intra_threads = os.getenv("PROJECTBLUR_SCRFD_INTRA_THREADS")
        return SCRFDDetector(
            model_path,
            confidence_threshold=SCRFD_CONFIDENCE,
            input_size=input_size,
            provider=preference,
            intra_op_threads=int(intra_threads) if intra_threads else None,
        )
    if DETECTOR_BACKEND == "openvino":
        from projectblur.detection import OpenVinoRetinaFaceDetector

        return OpenVinoRetinaFaceDetector(
            OPENVINO_MODEL_PATH,
            confidence_threshold=0.5,
            device=OPENVINO_DEVICE,
        )
    if DETECTOR_BACKEND == "tensorflow":
        from projectblur.detection import RetinaFaceDetector

        return RetinaFaceDetector(confidence_threshold=0.9, allow_upscaling=False)
    if DETECTOR_BACKEND == "yunet":
        from projectblur.detection import YuNetDetector

        return YuNetDetector(YUNET_MODEL_PATH, confidence_threshold=0.6)
    raise RuntimeError(
        "PROJECTBLUR_DETECTOR must be 'scrfd', 'openvino', 'tensorflow', or 'yunet'"
    )


@lru_cache(maxsize=1)
def get_detector() -> FaceDetector:
    """Return the cached detector shared by the in-request processing paths."""
    return build_detector()


@lru_cache(maxsize=1)
def get_embedder() -> SFaceEmbedder:
    """Create the cached face embedder used for whitelist enrollment and matching."""
    return SFaceEmbedder(SFACE_MODEL_PATH)


@lru_cache(maxsize=1)
def get_whitelist_store() -> JsonWhitelistStore:
    """Create the cached local whitelist store."""
    return JsonWhitelistStore(WHITELIST_STORE_PATH)


def get_whitelist_policy() -> WhitelistPolicy:
    """Bundle the components that keep enrolled faces visible."""
    return WhitelistPolicy(
        embedder=get_embedder(),
        store=get_whitelist_store(),
        threshold=WHITELIST_THRESHOLD,
    )


def stream_detector_factory() -> FaceDetector:
    """Return the detector the virtual-camera thread should use.

    SCRFD runs on ONNX Runtime, whose ``session.run`` is thread-safe, so the
    stream shares the cached request-path detector: one ONNX (DirectML) session
    instead of two. That halves model memory and, importantly, avoids two
    concurrent DirectML sessions, which was a GPU-crash trigger. Other backends
    are not validated for cross-thread sharing, so they still get their own
    instance.
    """
    if DETECTOR_BACKEND == "scrfd":
        return get_detector()
    return build_detector()


VIRTUAL_CAMERA = VirtualCameraSession(
    detector_factory=stream_detector_factory,
    source_factory=create_frame_source,
    whitelist_factory=get_whitelist_policy,
)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index() -> HTMLResponse:
    """Serve the built Svelte SPA, falling back to the legacy prototype page.

    The SPA references hashed assets under ``/assets`` (mounted below) and its own
    ``/favicon.svg``; the HTML shell itself is never cached so a new build is
    picked up immediately.
    """
    spa_index = FRONTEND_DIST / "index.html"
    source = spa_index if spa_index.is_file() else STATIC_DIRECTORY / "index.html"
    return HTMLResponse(
        source.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/favicon.svg", include_in_schema=False)
def favicon() -> Response:
    """Serve the SPA favicon when a build is present."""
    icon = FRONTEND_DIST / "favicon.svg"
    if icon.is_file():
        return FileResponse(icon, media_type="image/svg+xml")
    raise HTTPException(status_code=404, detail="favicon not found")


@app.get("/health")
def health() -> dict[str, str]:
    """Return process health without loading model weights."""
    detector_name = {
        "scrfd": "insightface-scrfd",
        "yunet": "opencv-yunet",
        "openvino": "retinaface-openvino",
        "tensorflow": "retinaface-tensorflow",
    }.get(DETECTOR_BACKEND, DETECTOR_BACKEND)
    result = {"status": "ok", "detector": detector_name}
    if DETECTOR_BACKEND == "openvino":
        result["device"] = OPENVINO_DEVICE
    return result


@app.post("/api/blur", response_class=Response)
def blur_uploaded_image(
    image: Annotated[bytes, File(description="JPEG, PNG, or WebP image")],
    # The original positional order is preserved; method selection and its
    # options are appended so existing callers keep working unchanged.
    blur_strength: Annotated[int, Form(ge=3, le=99)] = 45,
    padding_ratio: Annotated[float, Form(ge=0, le=0.5)] = 0.15,
    method: Annotated[
        str, Form(description=f"One of: {', '.join(ANONYMIZATION_METHODS)}")
    ] = GAUSSIAN_METHOD,
    pixel_blocks: Annotated[
        int, Form(ge=MIN_PIXEL_BLOCKS, le=MAX_PIXEL_BLOCKS)
    ] = DEFAULT_PIXEL_BLOCKS,
    fill_color: Annotated[
        str, Form(description="Solid-fill colour as #RRGGBB")
    ] = "#000000",
) -> Response:
    """Anonymize all face detections without retaining the uploaded image."""
    try:
        colour = parse_hex_color(fill_color)
        with INFERENCE_LOCK:
            result = anonymize_image_bytes(
                image,
                get_detector(),
                method=method,
                blur_strength=blur_strength,
                pixel_blocks=pixel_blocks,
                fill_color=colour,
                padding_ratio=padding_ratio,
            )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    return Response(
        content=result.content,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Faces-Detected": str(result.faces_detected),
            "X-Anonymization-Method": method,
            "X-Detection-Milliseconds": f"{result.timings.detection_seconds * 1000:.3f}",
            "X-Server-Milliseconds": f"{result.timings.total_seconds * 1000:.3f}",
            "Server-Timing": (
                f"decode;dur={result.timings.decode_seconds * 1000:.3f}, "
                f"detect;dur={result.timings.detection_seconds * 1000:.3f}, "
                f"blur;dur={result.timings.blur_seconds * 1000:.3f}, "
                f"encode;dur={result.timings.encode_seconds * 1000:.3f}, "
                f"total;dur={result.timings.total_seconds * 1000:.3f}"
            ),
        },
    )


@app.post("/api/blur-video", response_class=Response)
def blur_uploaded_video(
    video: Annotated[bytes, File(description="Video file in a supported container")],
    input_format: Annotated[
        str,
        Form(description=f"Source container: {', '.join(VIDEO_INPUT_FORMATS)}"),
    ] = DEFAULT_OUTPUT_FORMAT,
    output_format: Annotated[
        str,
        Form(description=f"Export container: {', '.join(VIDEO_OUTPUT_FORMATS)}"),
    ] = DEFAULT_OUTPUT_FORMAT,
    blur_strength: Annotated[int, Form(ge=3, le=99)] = 45,
    padding_ratio: Annotated[float, Form(ge=0, le=0.5)] = 0.15,
    method: Annotated[
        str, Form(description=f"One of: {', '.join(ANONYMIZATION_METHODS)}")
    ] = GAUSSIAN_METHOD,
    pixel_blocks: Annotated[
        int, Form(ge=MIN_PIXEL_BLOCKS, le=MAX_PIXEL_BLOCKS)
    ] = DEFAULT_PIXEL_BLOCKS,
    fill_color: Annotated[
        str, Form(description="Solid-fill colour as #RRGGBB")
    ] = "#000000",
    whitelist_enabled: Annotated[
        bool, Form(description="Keep enrolled faces visible")
    ] = False,
) -> Response:
    """Anonymize every face in an uploaded clip and return a re-encoded video.

    The clip is processed entirely in memory apart from two temporary files the
    OpenCV video reader and writer require; both are deleted before this
    returns. Audio is never decoded, so the exported file is silent. With
    ``whitelist_enabled`` each frame keeps enrolled faces visible and blurs the
    rest, matching the live path.
    """
    policy = get_whitelist_policy() if whitelist_enabled else None
    try:
        colour = parse_hex_color(fill_color)
        with INFERENCE_LOCK:
            result = anonymize_video_bytes(
                video,
                get_detector(),
                input_format=input_format,
                output_format=output_format,
                method=method,
                blur_strength=blur_strength,
                pixel_blocks=pixel_blocks,
                fill_color=colour,
                padding_ratio=padding_ratio,
                whitelist=policy,
            )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    filename = f"projectblur-anonymized.{result.output_format}"
    return Response(
        content=result.content,
        media_type=result.media_type,
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Frames-Processed": str(result.frames),
            "X-Faces-Detected": str(result.faces_detected),
            "X-Anonymization-Method": method,
            "X-Frame-Rate": f"{result.frame_rate:.3f}",
            "X-Detection-Milliseconds": (
                f"{result.timings.detection_seconds * 1000:.3f}"
            ),
            "X-Server-Milliseconds": f"{result.timings.total_seconds * 1000:.3f}",
            "Server-Timing": (
                f"detect;dur={result.timings.detection_seconds * 1000:.3f}, "
                f"blur;dur={result.timings.blur_seconds * 1000:.3f}, "
                f"total;dur={result.timings.total_seconds * 1000:.3f}"
            ),
        },
    )


@app.post("/api/detect", response_class=JSONResponse)
def detect_browser_frame(
    image: Annotated[bytes, File(description="Reduced JPEG browser frame")],
    whitelist_enabled: Annotated[
        bool, Form(description="Keep enrolled faces visible")
    ] = False,
    min_confidence: Annotated[
        float,
        Form(
            ge=0.0,
            le=1.0,
            description="Drop faces scored below this; 0 keeps the detector default",
        ),
    ] = 0.0,
) -> JSONResponse:
    """Return face coordinates so the browser can render at source resolution.

    With ``whitelist_enabled`` each returned box carries an ``authorized`` flag;
    the browser leaves authorized boxes unblurred. Off by default, so the
    prototype still anonymizes every face and pays no recognition cost.
    """
    policy = get_whitelist_policy() if whitelist_enabled else None
    try:
        with INFERENCE_LOCK:
            result = detect_image_bytes(
                image,
                get_detector(),
                whitelist=policy,
                min_confidence=min_confidence,
            )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    if not whitelist_enabled:
        whitelist_status = "off"
    elif result.whitelist_available:
        whitelist_status = "on"
    else:
        whitelist_status = "unavailable"

    boxes = [
        {**detection["bbox"], "authorized": authorized}
        for detection, authorized in zip(result.detections, result.authorized)
    ]
    return JSONResponse(
        content={
            "width": result.width,
            "height": result.height,
            "faces_detected": len(result.detections),
            "faces_authorized": result.faces_authorized,
            "whitelist_status": whitelist_status,
            "boxes": boxes,
        },
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Faces-Detected": str(len(result.detections)),
            "X-Faces-Authorized": str(result.faces_authorized),
            "X-Whitelist-Status": whitelist_status,
            "X-Detection-Milliseconds": (
                f"{result.timings.detection_seconds * 1000:.3f}"
            ),
            "X-Server-Milliseconds": f"{result.timings.total_seconds * 1000:.3f}",
            "Server-Timing": (
                f"decode;dur={result.timings.decode_seconds * 1000:.3f}, "
                f"detect;dur={result.timings.detection_seconds * 1000:.3f}, "
                f"recognize;dur={result.timings.recognition_seconds * 1000:.3f}, "
                f"total;dur={result.timings.total_seconds * 1000:.3f}"
            ),
        },
    )


@app.get("/api/stream")
def stream_status() -> dict[str, object]:
    """Return the current virtual-camera run's status and counters."""
    return VIRTUAL_CAMERA.status().as_dict()


@app.post("/api/stream")
def start_stream(
    source: Annotated[
        str, Form(description=f"One of: {', '.join(STREAM_SOURCES)}")
    ] = "screen",
    monitor: Annotated[int, Form(ge=0, description="Monitor index; 0 is all")] = 1,
    device: Annotated[int, Form(ge=0, description="Camera device index")] = 0,
    width: Annotated[int, Form(ge=16, le=3840)] = DEFAULT_OUTPUT_WIDTH,
    height: Annotated[int, Form(ge=16, le=3840)] = DEFAULT_OUTPUT_HEIGHT,
    fps: Annotated[int, Form(ge=1, le=60)] = DEFAULT_TARGET_FPS,
    method: Annotated[
        str, Form(description=f"One of: {', '.join(ANONYMIZATION_METHODS)}")
    ] = GAUSSIAN_METHOD,
    blur_strength: Annotated[int, Form(ge=3, le=99)] = 45,
    pixel_blocks: Annotated[
        int, Form(ge=MIN_PIXEL_BLOCKS, le=MAX_PIXEL_BLOCKS)
    ] = DEFAULT_PIXEL_BLOCKS,
    fill_color: Annotated[str, Form(description="Solid-fill colour as #RRGGBB")] = "#000000",
    padding_ratio: Annotated[float, Form(ge=0, le=0.5)] = 0.15,
    detection_max_edge: Annotated[int, Form(ge=160, le=1920)] = 640,
    whitelist_enabled: Annotated[
        bool, Form(description="Keep enrolled faces visible")
    ] = False,
    whitelist_reverify_interval: Annotated[
        int,
        Form(ge=0, description="Re-embed each tracked face every N detection frames (0 = every frame)"),
    ] = 0,
) -> dict[str, object]:
    """Publish an anonymized camera or screen into the system virtual camera.

    The published frames are anonymized before they leave this process, so a
    streaming or conferencing application selecting the virtual camera receives
    no unprocessed face. ProjectBlur never connects to a streaming platform:
    the stream URL and stream key stay in that application.
    """
    try:
        colour = parse_hex_color(fill_color)
        status = VIRTUAL_CAMERA.start(
            StreamConfig(
                source=source,
                monitor=monitor,
                device=device,
                width=width,
                height=height,
                fps=fps,
                method=method,
                blur_strength=blur_strength,
                pixel_blocks=pixel_blocks,
                fill_color=colour,
                padding_ratio=padding_ratio,
                detection_max_edge=detection_max_edge,
                whitelist_enabled=whitelist_enabled,
                whitelist_reverify_interval=whitelist_reverify_interval,
            )
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        # A busy virtual camera, a camera in use elsewhere, or a missing model
        # are all "the service cannot run right now", not a bad request.
        raise HTTPException(status_code=503, detail=str(error)) from error
    return status.as_dict()


@app.delete("/api/stream")
def stop_stream() -> dict[str, object]:
    """Stop the active virtual-camera run and release its devices."""
    return VIRTUAL_CAMERA.stop().as_dict()


@app.get("/api/whitelist")
def list_whitelist() -> dict[str, object]:
    """List enrolled people as labels and counts, never embeddings or images."""
    try:
        identities = get_whitelist_store().identities()
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {
        "identities": [identity.as_dict() for identity in identities],
        "threshold": WHITELIST_THRESHOLD,
    }


@app.post("/api/whitelist", status_code=201)
def enroll_whitelist_face(
    image: Annotated[bytes, File(description="Reference photo of one person")],
    label: Annotated[str, Form(description="Name for this person", max_length=64)],
    note: Annotated[str, Form(description="Operator note, such as a role")] = "",
    consent_recorded_at: Annotated[
        str, Form(description="YYYY-MM-DD date consent was recorded")
    ] = "",
) -> dict[str, object]:
    """Enroll one reference photo and keep only the embedding it produces.

    The photo is decoded in memory, reduced to an embedding, and discarded
    before this returns. It is never stored, echoed back, or logged. Importing
    a further photo under the same name adds a reference to that person, which
    is how additional poses and lighting conditions are covered.
    """
    try:
        with INFERENCE_LOCK:
            identity = enroll_image_bytes(
                image,
                get_detector(),
                label=label,
                embedder=get_embedder(),
                store=get_whitelist_store(),
                note=note,
                consent_recorded_at=consent_recorded_at,
            )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    return {"identity": identity.as_dict()}


@app.patch("/api/whitelist/{label}")
def update_whitelist_person(
    label: Annotated[str, PathParam(description="Enrolled name to update")],
    note: Annotated[str | None, Form(description="Operator note")] = None,
    enabled: Annotated[
        bool | None, Form(description="Whether this person may stay visible")
    ] = None,
    consent_recorded_at: Annotated[
        str | None, Form(description="YYYY-MM-DD date consent was recorded")
    ] = None,
) -> dict[str, object]:
    """Update one person's details without touching their stored embeddings.

    Disabling suspends a person without discarding their references, so the
    enrollment work survives a temporary withdrawal of consent.
    """
    try:
        identity = get_whitelist_store().update_person(
            label,
            note=note,
            enabled=enabled,
            consent_recorded_at=consent_recorded_at,
        )
    except KeyError as error:
        raise HTTPException(status_code=404, detail="That name is not enrolled") from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    return {"identity": identity.as_dict()}


@app.delete("/api/whitelist/{label}")
def remove_whitelist_face(
    label: Annotated[str, PathParam(description="Enrolled name to remove")],
) -> dict[str, object]:
    """Remove every reference stored for one person."""
    try:
        removed = get_whitelist_store().remove(label)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    if not removed:
        raise HTTPException(status_code=404, detail="That name is not enrolled")
    return {"removed_references": removed}


@app.get("/api/execution-providers")
def execution_providers(preference: str | None = None) -> dict[str, object]:
    """Report ONNX Runtime execution providers (DEC-010).

    Returns the providers ONNX Runtime detects on this machine, and how a
    preference (``auto`` | ``cpu`` | ``gpu``) resolves — GPU meaning DirectML
    first, always with a CPU fallback. With no ``preference`` the process
    default (``PROJECTBLUR_EXECUTION_PROVIDER``) is used. This is advisory: it
    reports capability without changing the running detector.
    """
    return describe_execution_providers(preference)


# Serve the built SPA's hashed asset bundle when a frontend build is present.
# Mounted after the API routes so it never shadows them.
if (FRONTEND_DIST / "assets").is_dir():
    app.mount(
        "/assets",
        StaticFiles(directory=str(FRONTEND_DIST / "assets")),
        name="assets",
    )
