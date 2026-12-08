"""In-memory-first video-file anonymization for the prototype web application.

A whole uploaded clip is decoded frame by frame, every detected face is
anonymized with the same operations the image path uses, and the frames are
re-encoded into a selectable container. OpenCV drives both decoding and
encoding, so this reuses the detector and anonymization code without adding a
dependency. Audio is never decoded, so the exported clip carries no sound.

The upload and the intermediate frames live only for the duration of one call.
The input and output are staged in temporary files because OpenCV's video I/O
needs real paths, and both files are always removed before this returns.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from os import close as os_close, unlink
from tempfile import mkstemp
from time import perf_counter

import cv2
import numpy as np

from projectblur.anonymization import (
    ANONYMIZATION_METHODS,
    DEFAULT_FILL_COLOR,
    DEFAULT_PIXEL_BLOCKS,
    GAUSSIAN_METHOD,
    anonymize_faces,
)
from projectblur.web.processing import FaceDetector, WhitelistPolicy
from projectblur.whitelist import decide_faces, detections_to_anonymize

# Video files are far larger than the single images the JPEG path accepts, so
# they get their own, larger ceiling. It is still bounded to keep one request
# from exhausting memory and temporary disk. Override with a whole number of
# megabytes via PROJECTBLUR_MAX_VIDEO_BYTES.
_DEFAULT_MAX_VIDEO_MB = 200


def _resolve_max_video_bytes() -> int:
    raw = os.getenv("PROJECTBLUR_MAX_VIDEO_BYTES", "").strip()
    megabytes = _DEFAULT_MAX_VIDEO_MB
    if raw:
        try:
            parsed = int(raw)
        except ValueError:
            parsed = 0
        if parsed > 0:
            megabytes = parsed
    return megabytes * 1024 * 1024


MAX_VIDEO_BYTES = _resolve_max_video_bytes()

# Containers the browser may hand us to decode. OpenCV delegates to its bundled
# FFmpeg, which reads these widely; the suffix only tells FFmpeg which demuxer
# to try, so the set stays permissive.
VIDEO_INPUT_FORMATS = (
    "mp4",
    "mov",
    "m4v",
    "avi",
    "mkv",
    "webm",
    "mpeg",
    "mpg",
    "wmv",
    "flv",
)

# Containers we can reliably write, each paired with a FourCC codec that the
# opencv-python wheel's FFmpeg build encodes without extra system libraries.
# ``mp4v`` (MPEG-4 Part 2) and ``MJPG`` (Motion JPEG) are the dependable ones;
# both play in common browsers and players.
VIDEO_OUTPUT_FORMATS: dict[str, tuple[str, str]] = {
    "mp4": ("mp4v", "video/mp4"),
    "mkv": ("mp4v", "video/x-matroska"),
    "mov": ("mp4v", "video/quicktime"),
    "avi": ("MJPG", "video/x-msvideo"),
}

DEFAULT_OUTPUT_FORMAT = "mp4"
DEFAULT_FRAME_RATE = 25.0


@dataclass(frozen=True)
class VideoTimings:
    """Measured server stages for one processed clip, in seconds."""

    detection_seconds: float
    blur_seconds: float
    total_seconds: float


@dataclass(frozen=True)
class ProcessedVideo:
    """An encoded, anonymized clip and the counts describing the run."""

    content: bytes
    output_format: str
    media_type: str
    frames: int
    faces_detected: int
    width: int
    height: int
    frame_rate: float
    timings: VideoTimings


def _normalize_format(value: str, *, allowed, label: str) -> str:
    """Lower-case, strip a leading dot, and validate one container name."""
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a container name such as mp4")
    text = value.strip().lower().lstrip(".")
    if text not in allowed:
        raise ValueError(
            f"{label} must be one of {', '.join(sorted(allowed))}"
        )
    return text


def anonymize_video_bytes(
    content: bytes,
    detector: FaceDetector,
    *,
    input_format: str = DEFAULT_OUTPUT_FORMAT,
    output_format: str = DEFAULT_OUTPUT_FORMAT,
    method: str = GAUSSIAN_METHOD,
    blur_strength: int = 45,
    pixel_blocks: int = DEFAULT_PIXEL_BLOCKS,
    fill_color: tuple[int, int, int] = DEFAULT_FILL_COLOR,
    padding_ratio: float = 0.15,
    whitelist: WhitelistPolicy | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> ProcessedVideo:
    """Decode a clip, anonymize every face per frame, and re-encode it.

    ``input_format`` and ``output_format`` are container names such as ``mp4``;
    the input value only selects the temporary suffix so FFmpeg picks the right
    demuxer. When ``whitelist`` is given, faces that match an enrolled person
    stay visible and every other face is anonymized, exactly as the live path
    decides per frame. ``progress`` is called with ``(processed, total)`` after
    each frame so a caller can report progress; ``total`` is ``0`` when the
    source does not report a reliable frame count.
    """
    if method not in ANONYMIZATION_METHODS:
        raise ValueError(f"method must be one of {', '.join(ANONYMIZATION_METHODS)}")
    if not content:
        raise ValueError("The uploaded video is empty")
    if len(content) > MAX_VIDEO_BYTES:
        limit_mb = MAX_VIDEO_BYTES // (1024 * 1024)
        raise ValueError(f"The uploaded video exceeds the {limit_mb} MB limit")

    input_format = _normalize_format(
        input_format, allowed=VIDEO_INPUT_FORMATS, label="input_format"
    )
    output_format = _normalize_format(
        output_format, allowed=VIDEO_OUTPUT_FORMATS, label="output_format"
    )
    fourcc_name, media_type = VIDEO_OUTPUT_FORMATS[output_format]

    input_path = _write_temp(content, suffix=f".{input_format}")
    output_path = _reserve_temp(suffix=f".{output_format}")
    try:
        return _process(
            input_path,
            output_path,
            detector,
            output_format=output_format,
            fourcc_name=fourcc_name,
            media_type=media_type,
            method=method,
            blur_strength=blur_strength,
            pixel_blocks=pixel_blocks,
            fill_color=fill_color,
            padding_ratio=padding_ratio,
            whitelist=whitelist,
            progress=progress,
        )
    finally:
        _remove(input_path)
        _remove(output_path)


def _process(
    input_path: str,
    output_path: str,
    detector: FaceDetector,
    *,
    output_format: str,
    fourcc_name: str,
    media_type: str,
    method: str,
    blur_strength: int,
    pixel_blocks: int,
    fill_color: tuple[int, int, int],
    padding_ratio: float,
    whitelist: WhitelistPolicy | None,
    progress: Callable[[int, int], None] | None,
) -> ProcessedVideo:
    total_started = perf_counter()
    capture = cv2.VideoCapture(input_path)
    if not capture.isOpened():
        raise ValueError("The uploaded file is not a supported or readable video")

    frame_rate = capture.get(cv2.CAP_PROP_FPS)
    if not frame_rate or frame_rate != frame_rate or frame_rate <= 0:
        # A missing or NaN rate is common for some containers; fall back to a
        # sane default so playback speed stays reasonable.
        frame_rate = DEFAULT_FRAME_RATE
    total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    total_frames = max(total_frames, 0)

    writer: cv2.VideoWriter | None = None
    detection_seconds = 0.0
    blur_seconds = 0.0
    faces_detected = 0
    processed = 0
    width = 0
    height = 0
    try:
        while True:
            read, frame = capture.read()
            if not read:
                break
            if writer is None:
                height, width = frame.shape[:2]
                writer = _open_writer(
                    output_path, fourcc_name, frame_rate, width, height
                )

            stage_started = perf_counter()
            detections = detector.detect(frame)
            detection_seconds += perf_counter() - stage_started

            targets = detections
            if whitelist is not None and detections:
                decisions = decide_faces(
                    frame,
                    detections,
                    embedder=whitelist.embedder,
                    store=whitelist.store,
                    threshold=whitelist.threshold,
                )
                targets = detections_to_anonymize(decisions)
            faces_detected += len(targets)

            stage_started = perf_counter()
            blurred = anonymize_faces(
                frame,
                targets,
                method=method,
                blur_strength=blur_strength,
                pixel_blocks=pixel_blocks,
                fill_color=fill_color,
                padding_ratio=padding_ratio,
            )
            blur_seconds += perf_counter() - stage_started

            writer.write(blurred)
            processed += 1
            if progress is not None:
                progress(processed, total_frames)
    finally:
        capture.release()
        if writer is not None:
            writer.release()

    if processed == 0:
        raise ValueError("The uploaded video contains no readable frames")

    with open(output_path, "rb") as handle:
        content = handle.read()
    if not content:
        raise RuntimeError("Unable to encode the anonymized video")

    return ProcessedVideo(
        content=content,
        output_format=output_format,
        media_type=media_type,
        frames=processed,
        faces_detected=faces_detected,
        width=width,
        height=height,
        frame_rate=frame_rate,
        timings=VideoTimings(
            detection_seconds=detection_seconds,
            blur_seconds=blur_seconds,
            total_seconds=perf_counter() - total_started,
        ),
    )


def _open_writer(
    output_path: str,
    fourcc_name: str,
    frame_rate: float,
    width: int,
    height: int,
) -> cv2.VideoWriter:
    fourcc = cv2.VideoWriter_fourcc(*fourcc_name)
    writer = cv2.VideoWriter(output_path, fourcc, frame_rate, (width, height))
    if not writer.isOpened():
        writer.release()
        raise RuntimeError(
            "This build of OpenCV cannot encode the selected output format on "
            "this machine; try another format such as mp4 or avi"
        )
    return writer


def _write_temp(content: bytes, *, suffix: str) -> str:
    handle, path = mkstemp(suffix=suffix)
    try:
        with open(handle, "wb") as file:
            file.write(content)
    except BaseException:
        _remove(path)
        raise
    return path


def _reserve_temp(*, suffix: str) -> str:
    # OpenCV opens the output path itself, so we only need the name; close the
    # descriptor immediately to avoid holding a Windows file lock on it.
    handle, path = mkstemp(suffix=suffix)
    os_close(handle)
    return path


def _remove(path: str) -> None:
    try:
        unlink(path)
    except OSError:
        pass
