"""ProjectBlur-owned whitelist identity, entry, and decision schema."""

from __future__ import annotations

from dataclasses import dataclass

from projectblur.detection.schema import Detection

MATCHED = "matched"
BELOW_THRESHOLD = "below-threshold"
EMPTY_WHITELIST = "empty-whitelist"
DISABLED = "whitelist-disabled"
UNUSABLE_LANDMARKS = "unusable-landmarks"
EMBEDDING_FAILED = "embedding-failed"
WHITELIST_UNAVAILABLE = "whitelist-unavailable"

#: Every reason other than :data:`MATCHED` keeps anonymization applied.
DECISION_REASONS = (
    MATCHED,
    BELOW_THRESHOLD,
    EMPTY_WHITELIST,
    DISABLED,
    UNUSABLE_LANDMARKS,
    EMBEDDING_FAILED,
    WHITELIST_UNAVAILABLE,
)


@dataclass(frozen=True)
class WhitelistEntry:
    """One enrolled reference embedding for a person who must stay visible.

    The reference photograph the embedding was derived from is never part of
    this record. ``model_version`` pins the embedder that produced
    ``embedding``; an entry produced by a different embedder is not comparable
    and must not be matched against.
    """

    id: str
    label: str
    model_version: str
    embedding: tuple[float, ...]
    enrolled_at: str


@dataclass(frozen=True)
class Person:
    """Operator-supplied details about one enrolled person.

    These fields exist to manage the whitelist and to record consent. They must
    not grow into a contact or identification record: the project stores the
    minimum needed to decide whether to anonymize a face, and a richer profile
    would make a leaked whitelist far more damaging than it already is.
    """

    note: str = ""
    consent_recorded_at: str = ""
    enabled: bool = True


@dataclass(frozen=True)
class Identity:
    """Operator-facing summary of one enrolled person.

    This is the only whitelist shape that may leave the process. It carries a
    label, operator notes, and counts, never an embedding.
    """

    label: str
    reference_count: int
    enrolled_at: str
    note: str = ""
    consent_recorded_at: str = ""
    enabled: bool = True

    def as_dict(self) -> dict[str, object]:
        """Return the JSON-serializable summary sent to an API client."""
        return {
            "label": self.label,
            "reference_count": self.reference_count,
            "enrolled_at": self.enrolled_at,
            "note": self.note,
            "consent_recorded_at": self.consent_recorded_at,
            "enabled": self.enabled,
        }


@dataclass(frozen=True)
class FaceDecision:
    """Domain-level anonymization decision for one detection.

    ``authorized`` is true only when a whitelist match cleared the configured
    threshold. Every other outcome, including any failure, leaves it false so
    the detection is still anonymized.
    """

    detection: Detection
    authorized: bool
    reason: str
    label: str | None = None
    similarity: float | None = None
