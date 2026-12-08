"""Fail-closed whitelist decisions for detected faces.

Every path in this module resolves to "anonymize this face" unless a whitelist
match cleared the configured threshold. Detection, alignment, embedding, store,
and model-version failures are all treated as unauthorized, because leaving an
unauthorized face visible is the privacy-critical failure and mistakenly
anonymizing an authorized face is not.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
import logging
from typing import Any

from numpy.typing import NDArray

from projectblur.detection.schema import Detection
from projectblur.whitelist.embedding import FaceEmbedder
from projectblur.whitelist.schema import (
    BELOW_THRESHOLD,
    EMBEDDING_FAILED,
    EMPTY_WHITELIST,
    MATCHED,
    UNUSABLE_LANDMARKS,
    WHITELIST_UNAVAILABLE,
    FaceDecision,
    Identity,
)
from projectblur.whitelist.store import WhitelistStore

logger = logging.getLogger(__name__)

#: Cosine similarity required to treat a face as enrolled.
#:
#: This is the value published upstream for the SFace model, not a ProjectBlur
#: measurement. `EXP-002` must report false-authorization and false-rejection
#: rates on authorized inputs before this is treated as calibrated, and the
#: calibration must favour false rejection over false authorization.
DEFAULT_SIMILARITY_THRESHOLD = 0.363


@dataclass(frozen=True)
class WhitelistPolicy:
    """The components needed to keep enrolled faces visible.

    Passing this is what enables whitelist matching. When it is absent, every
    detection is anonymized, which is the behavior of a capture path without a
    whitelist. It lives here rather than in a delivery layer so every capture
    path -- the browser, an offline clip, or the virtual camera -- names the
    same bundle without depending on the web package.
    """

    embedder: FaceEmbedder
    store: WhitelistStore
    threshold: float = DEFAULT_SIMILARITY_THRESHOLD


def decide_faces(
    image: NDArray[Any],
    detections: Sequence[Detection],
    *,
    embedder: FaceEmbedder,
    store: WhitelistStore,
    threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
) -> list[FaceDecision]:
    """Return one anonymization decision per detection, defaulting to anonymize."""
    validate_threshold(threshold)
    if not detections:
        return []

    try:
        enrolled = store.identities()
    except (OSError, RuntimeError, ValueError):
        logger.exception("The whitelist store is unavailable; anonymizing every face")
        return [_unauthorized(detection, WHITELIST_UNAVAILABLE) for detection in detections]

    if not enrolled:
        return [_unauthorized(detection, EMPTY_WHITELIST) for detection in detections]

    decisions: list[FaceDecision] = []
    embedder_unavailable = False
    for detection in detections:
        if embedder_unavailable:
            decisions.append(_unauthorized(detection, WHITELIST_UNAVAILABLE))
            continue
        try:
            embedding = embedder.embed(image, detection)
        except ValueError:
            decisions.append(_unauthorized(detection, UNUSABLE_LANDMARKS))
            continue
        except RuntimeError:
            # A model or backend failure applies to every face in this frame, so
            # stop retrying it per detection and anonymize the remainder.
            logger.exception("The whitelist embedder is unavailable; anonymizing every face")
            embedder_unavailable = True
            decisions.append(_unauthorized(detection, WHITELIST_UNAVAILABLE))
            continue

        try:
            match = store.match(embedding, embedder.model_version, threshold)
        except (OSError, RuntimeError, ValueError):
            logger.exception("The whitelist store failed to match; anonymizing this face")
            decisions.append(_unauthorized(detection, WHITELIST_UNAVAILABLE))
            continue

        if match is None:
            decisions.append(_unauthorized(detection, BELOW_THRESHOLD))
            continue

        label, similarity = match
        decisions.append(
            FaceDecision(
                detection=detection,
                authorized=True,
                reason=MATCHED,
                label=label,
                similarity=similarity,
            )
        )
    return decisions


def detections_to_anonymize(decisions: Iterable[FaceDecision]) -> list[Detection]:
    """Return the detections that must still be anonymized."""
    return [decision.detection for decision in decisions if not decision.authorized]


def enroll_face(
    image: NDArray[Any],
    detections: Sequence[Detection],
    *,
    label: str,
    embedder: FaceEmbedder,
    store: WhitelistStore,
    note: str | None = None,
    consent_recorded_at: str | None = None,
) -> Identity:
    """Enroll the single face in a reference photograph.

    Requires exactly one detection: a photograph with no face cannot be
    enrolled, and one with several gives no unambiguous way to choose the
    subject. Guessing would silently authorize the wrong person.
    """
    if not detections:
        raise ValueError("No face was detected in the reference photo")
    if len(detections) > 1:
        raise ValueError(
            f"The reference photo contains {len(detections)} faces; use a photo of one person"
        )

    embedding = embedder.embed(image, detections[0])
    return store.enroll(
        label,
        embedding,
        embedder.model_version,
        note=note,
        consent_recorded_at=consent_recorded_at,
    )


def validate_threshold(threshold: float) -> float:
    """Raise when ``threshold`` is not a usable cosine similarity."""
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
        raise TypeError("threshold must be a number")
    if not -1 <= threshold <= 1:
        raise ValueError("threshold must be a cosine similarity between -1 and 1")
    return float(threshold)


def _unauthorized(detection: Detection, reason: str) -> FaceDecision:
    return FaceDecision(detection=detection, authorized=False, reason=reason)
