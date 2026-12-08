"""Whitelist enrollment and fail-closed matching for authorized faces."""

from .embedding import SFACE_MODEL_VERSION, FaceEmbedder, SFaceEmbedder
from .matcher import (
    DEFAULT_SIMILARITY_THRESHOLD,
    WhitelistPolicy,
    decide_faces,
    detections_to_anonymize,
    enroll_face,
)
from .schema import FaceDecision, Identity, Person, WhitelistEntry
from .store import JsonWhitelistStore, WhitelistStore

__all__ = [
    "DEFAULT_SIMILARITY_THRESHOLD",
    "SFACE_MODEL_VERSION",
    "FaceDecision",
    "FaceEmbedder",
    "Identity",
    "JsonWhitelistStore",
    "Person",
    "SFaceEmbedder",
    "WhitelistEntry",
    "WhitelistPolicy",
    "WhitelistStore",
    "decide_faces",
    "detections_to_anonymize",
    "enroll_face",
]
