"""Command-line publisher for the ProjectBlur virtual camera.

Reads a physical camera or the screen, anonymizes every detected face, and
publishes the result into a system virtual camera so a streaming application
such as OBS Studio can select it as an ordinary webcam and broadcast it.
ProjectBlur never connects to a streaming platform itself: the stream URL and
stream key stay in the streaming application.

Run with::

    python -m projectblur.virtual_camera_cli --source screen
"""

from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
from threading import Event
from typing import Any

from projectblur.anonymization import (
    ANONYMIZATION_METHODS,
    DEFAULT_PIXEL_BLOCKS,
    GAUSSIAN_METHOD,
    MAX_PIXEL_BLOCKS,
    MIN_PIXEL_BLOCKS,
)
from projectblur.pipeline import (
    DEFAULT_OUTPUT_HEIGHT,
    DEFAULT_OUTPUT_WIDTH,
    DEFAULT_TARGET_FPS,
    AnonymizationSettings,
    PyVirtualCamSink,
    publish_anonymized_stream,
)
from projectblur.whitelist import (
    DEFAULT_SIMILARITY_THRESHOLD,
    JsonWhitelistStore,
    SFaceEmbedder,
    WhitelistPolicy,
)

logger = logging.getLogger("projectblur.virtual_camera")


def create_detector(backend: str) -> Any:
    """Create the requested detector backend using the project's env settings."""
    if backend == "scrfd":
        from projectblur.detection import SCRFDDetector
        from projectblur.detection.scrfd_detector import (
            default_model_path,
            recommended_input_size,
        )
        from projectblur.inference.execution_providers import default_preference

        preference = default_preference()
        intra_threads = os.getenv("PROJECTBLUR_SCRFD_INTRA_THREADS")
        return SCRFDDetector(
            os.getenv("PROJECTBLUR_SCRFD_MODEL") or str(default_model_path()),
            confidence_threshold=float(os.getenv("PROJECTBLUR_SCRFD_CONFIDENCE", "0.5")),
            input_size=int(
                os.getenv("PROJECTBLUR_SCRFD_INPUT_SIZE")
                or recommended_input_size(preference)
            ),
            provider=preference,
            intra_op_threads=int(intra_threads) if intra_threads else None,
        )
    if backend == "yunet":
        from projectblur.detection import YuNetDetector

        return YuNetDetector(
            os.getenv("PROJECTBLUR_YUNET_MODEL"),
            confidence_threshold=0.6,
        )
    if backend == "openvino":
        from projectblur.detection import OpenVinoRetinaFaceDetector

        return OpenVinoRetinaFaceDetector(
            os.getenv("PROJECTBLUR_OPENVINO_MODEL"),
            confidence_threshold=0.5,
            device=os.getenv("PROJECTBLUR_OPENVINO_DEVICE", "AUTO").strip().upper(),
        )
    if backend == "tensorflow":
        from projectblur.detection import RetinaFaceDetector

        return RetinaFaceDetector(confidence_threshold=0.9, allow_upscaling=False)
    raise ValueError("detector must be 'scrfd', 'yunet', 'openvino', or 'tensorflow'")


def create_source(args: argparse.Namespace) -> Any:
    """Create the ingestion adapter selected on the command line."""
    if args.source == "camera":
        from projectblur.ingestion import CameraSource

        return CameraSource(
            args.device,
            width=args.capture_width or DEFAULT_OUTPUT_WIDTH,
            height=args.capture_height or DEFAULT_OUTPUT_HEIGHT,
            fps=args.fps,
        )
    from projectblur.ingestion import ScreenSource

    return ScreenSource(
        args.monitor,
        region=parse_region(args.region) if args.region else None,
        backend=args.screen_backend,
    )


def create_whitelist_policy() -> WhitelistPolicy:
    """Build the whitelist policy from the project's environment settings.

    The same environment variables the web prototype reads are used here, so
    one enrolled person is recognized identically by both capture paths.
    """
    threshold = float(
        os.getenv("PROJECTBLUR_WHITELIST_THRESHOLD", str(DEFAULT_SIMILARITY_THRESHOLD))
    )
    return WhitelistPolicy(
        embedder=SFaceEmbedder(os.getenv("PROJECTBLUR_SFACE_MODEL")),
        store=JsonWhitelistStore(os.getenv("PROJECTBLUR_WHITELIST_PATH")),
        threshold=threshold,
    )


def parse_fill_color(value: str) -> tuple[int, int, int]:
    """Parse a ``B,G,R`` triple of 0-255 channel values."""
    parts = value.split(",")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError(
            "fill-color must be three comma-separated values"
        )
    channels = []
    for part in parts:
        try:
            channel = int(part.strip())
        except ValueError as error:
            raise argparse.ArgumentTypeError(
                "fill-color channels must be integers"
            ) from error
        if not 0 <= channel <= 255:
            raise argparse.ArgumentTypeError("fill-color channels must be 0-255")
        channels.append(channel)
    return channels[0], channels[1], channels[2]


def parse_region(value: str) -> dict[str, int]:
    """Parse a ``left,top,width,height`` screen region of pixel values."""
    parts = value.split(",")
    if len(parts) != 4:
        raise argparse.ArgumentTypeError(
            "region must be four comma-separated values: left,top,width,height"
        )
    try:
        left, top, width, height = (int(part.strip()) for part in parts)
    except ValueError as error:
        raise argparse.ArgumentTypeError("region values must be integers") from error
    if width <= 0 or height <= 0:
        raise argparse.ArgumentTypeError("region width and height must be positive")
    if left < 0 or top < 0:
        raise argparse.ArgumentTypeError("region left and top must not be negative")
    return {"left": left, "top": top, "width": width, "height": height}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse and validate command-line options."""
    parser = argparse.ArgumentParser(
        prog="python -m projectblur.virtual_camera_cli",
        description=(
            "Anonymize a camera or screen and publish it into a system virtual "
            "camera for OBS Studio or a conferencing application."
        ),
    )
    parser.add_argument("--source", choices=("camera", "screen"), default="screen")
    parser.add_argument("--device", type=int, default=0, help="camera device index")
    parser.add_argument(
        "--monitor",
        type=int,
        default=1,
        help="monitor index for screen capture; 0 captures all monitors",
    )
    parser.add_argument(
        "--region",
        default=None,
        help=(
            "capture only a screen region: 'left,top,width,height' in pixels. "
            "A smaller region is captured and processed faster."
        ),
    )
    parser.add_argument(
        "--screen-backend",
        choices=("auto", "dxcam", "mss"),
        default="auto",
        help=(
            "screen-capture backend; 'auto' prefers the fast dxcam (DXGI) "
            "backend and falls back to mss"
        ),
    )
    parser.add_argument("--capture-width", type=int, help="requested camera width")
    parser.add_argument("--capture-height", type=int, help="requested camera height")
    parser.add_argument("--width", type=int, default=DEFAULT_OUTPUT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_OUTPUT_HEIGHT)
    parser.add_argument("--fps", type=int, default=DEFAULT_TARGET_FPS)
    parser.add_argument(
        "--detector",
        choices=("scrfd", "yunet", "openvino", "tensorflow"),
        default=os.getenv("PROJECTBLUR_DETECTOR", "scrfd").strip().lower(),
    )
    parser.add_argument("--detection-max-edge", type=int, default=640)
    parser.add_argument(
        "--detection-interval",
        type=int,
        default=1,
        help=(
            "detect on one of every N frames and reuse the previous frame's "
            "faces in between; 1 detects every frame. Higher values raise FPS "
            "but can briefly leave a moving face uncovered, so keep N small."
        ),
    )
    parser.add_argument(
        "--method", choices=ANONYMIZATION_METHODS, default=GAUSSIAN_METHOD
    )
    parser.add_argument("--blur-strength", type=int, default=45)
    parser.add_argument("--pixel-blocks", type=int, default=DEFAULT_PIXEL_BLOCKS)
    parser.add_argument("--fill-color", type=parse_fill_color, default=(0, 0, 0))
    parser.add_argument("--padding-ratio", type=float, default=0.15)
    parser.add_argument(
        "--whitelist",
        action="store_true",
        help=(
            "keep enrolled faces visible; off by default, so every detected "
            "face is anonymized unless this is passed"
        ),
    )
    parser.add_argument(
        "--whitelist-reverify-interval",
        type=int,
        default=0,
        help=(
            "with --whitelist, re-embed each tracked face at most every N "
            "detection frames and reuse the decision in between (0 = embed every "
            "face every detection frame). Trades a bounded staleness window for "
            "much lower SFace cost when faces persist."
        ),
    )
    parser.add_argument(
        "--camera-backend",
        default=None,
        help="pyvirtualcam backend override, for example 'obs' or 'v4l2loopback'",
    )
    parser.add_argument(
        "--camera-device",
        default=None,
        help="virtual-camera device name override",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
    )
    args = parser.parse_args(argv)

    if args.width <= 0 or args.height <= 0:
        parser.error("--width and --height must be greater than zero")
    if args.fps <= 0:
        parser.error("--fps must be greater than zero")
    if args.detection_max_edge <= 0:
        parser.error("--detection-max-edge must be greater than zero")
    if args.detection_interval <= 0:
        parser.error("--detection-interval must be greater than zero")
    if args.whitelist_reverify_interval < 0:
        parser.error("--whitelist-reverify-interval must not be negative")
    if not MIN_PIXEL_BLOCKS <= args.pixel_blocks <= MAX_PIXEL_BLOCKS:
        parser.error(
            f"--pixel-blocks must be between {MIN_PIXEL_BLOCKS} and {MAX_PIXEL_BLOCKS}"
        )
    if not 0 <= args.padding_ratio <= 0.5:
        parser.error("--padding-ratio must be between 0 and 0.5")
    return args


def main(argv: list[str] | None = None) -> int:
    """Run the virtual-camera publisher until interrupted."""
    args = parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    # Open the output first: a missing virtual-camera driver is the most common
    # setup failure, and reporting it before a model loads or a camera light
    # turns on keeps the failure cheap and unambiguous.
    try:
        sink = PyVirtualCamSink(
            width=args.width,
            height=args.height,
            fps=args.fps,
            backend=args.camera_backend,
            device=args.camera_device,
        )
    except (RuntimeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2

    whitelist: WhitelistPolicy | None = None
    try:
        if args.whitelist:
            whitelist = create_whitelist_policy()
        detector = create_detector(args.detector)
    except (RuntimeError, ValueError) as error:
        sink.close()
        stage = "Whitelist" if whitelist is None and args.whitelist else "Detector"
        print(f"{stage} is unavailable: {error}", file=sys.stderr)
        return 2

    try:
        source = create_source(args)
    except (RuntimeError, TypeError, ValueError) as error:
        sink.close()
        print(f"Video source is unavailable: {error}", file=sys.stderr)
        return 2

    stop = Event()

    def request_stop(*_args: object) -> None:
        stop.set()

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)

    print(f"Virtual camera: {sink.device} ({sink.backend}) {args.width}x{args.height}")
    print(
        "Select that camera in OBS Studio (Sources > Video Capture Device) or "
        "in any conferencing application, then start your stream there."
    )
    if not args.whitelist:
        print("Whitelist is off: every detected face is anonymized.")
    print(f"Publishing {source.description}. Press Ctrl+C to stop.")

    try:
        statistics = publish_anonymized_stream(
            source,
            detector,
            sink,
            output_width=args.width,
            output_height=args.height,
            target_fps=args.fps,
            detection_interval=args.detection_interval,
            stop_event=stop,
            whitelist=whitelist,
            settings=AnonymizationSettings(
                method=args.method,
                blur_strength=args.blur_strength,
                pixel_blocks=args.pixel_blocks,
                fill_color=args.fill_color,
                padding_ratio=args.padding_ratio,
                detection_max_edge=args.detection_max_edge,
                whitelist_reverify_interval=args.whitelist_reverify_interval,
            ),
        )
    except RuntimeError as error:
        print(f"Publishing stopped: {error}", file=sys.stderr)
        return 1
    finally:
        # The publisher's capture thread owns and closes the source; a screen
        # handle is bound to the thread that opened it.
        sink.close()

    summary = statistics.summary()
    print("Run summary:")
    for key, value in summary.items():
        print(f"  {key}={value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
