"""Frame-processing and output primitives for live ProjectBlur streams."""

from .high_resolution import HighResolutionResult, anonymize_high_resolution_frame
from .virtual_camera import (
    DEFAULT_OUTPUT_HEIGHT,
    DEFAULT_OUTPUT_WIDTH,
    DEFAULT_TARGET_FPS,
    AnonymizationSettings,
    LatestFrameCapture,
    PublishStatistics,
    PyVirtualCamSink,
    VirtualCameraSink,
    fit_to_output,
    publish_anonymized_stream,
)

__all__ = [
    "DEFAULT_OUTPUT_HEIGHT",
    "DEFAULT_OUTPUT_WIDTH",
    "DEFAULT_TARGET_FPS",
    "AnonymizationSettings",
    "HighResolutionResult",
    "LatestFrameCapture",
    "PublishStatistics",
    "PyVirtualCamSink",
    "VirtualCameraSink",
    "anonymize_high_resolution_frame",
    "fit_to_output",
    "publish_anonymized_stream",
]
