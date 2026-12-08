"""Local whitelist storage holding embeddings only, never reference images.

This module deliberately depends on neither OpenCV nor an embedding framework:
it stores and compares plain vectors, so it can be tested with synthetic values
and cannot accidentally acquire a path that writes image data.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from threading import RLock
from typing import Any, Protocol
from uuid import uuid4

import numpy as np
from numpy.typing import NDArray

from projectblur.whitelist.schema import Identity, Person, WhitelistEntry

logger = logging.getLogger(__name__)

DEFAULT_STORE_RELATIVE_PATH = Path("data/whitelists/whitelist.json")

#: Version 1 stored entries only. Version 2 adds a per-person record holding
#: an operator note, a consent date, and an enabled flag. Version 1 files load
#: unchanged and gain default person records.
STORE_SCHEMA_VERSION = 2
MAX_LABEL_LENGTH = 64
MAX_NOTE_LENGTH = 200
MAX_ENTRIES = 500


def default_store_path() -> Path:
    """Return the repository-local, git-ignored whitelist file path."""
    return Path(__file__).resolve().parents[3] / DEFAULT_STORE_RELATIVE_PATH


class WhitelistStore(Protocol):
    """Storage interface required by whitelist enrollment and matching."""

    def enroll(
        self,
        label: str,
        embedding: NDArray[np.float32],
        model_version: str,
        *,
        note: str | None = None,
        consent_recorded_at: str | None = None,
    ) -> Identity:
        """Persist one reference embedding for ``label`` and return its summary."""

    def identities(self) -> list[Identity]:
        """Return enrolled people as labels and counts, never embeddings."""

    def remove(self, label: str) -> int:
        """Remove every reference for ``label`` and return how many were removed."""

    def match(
        self,
        embedding: NDArray[np.float32],
        model_version: str,
        threshold: float,
    ) -> tuple[str, float] | None:
        """Return the best ``(label, similarity)`` above ``threshold``, else None."""


class JsonWhitelistStore:
    """A whitelist persisted as one local JSON file.

    Matching is a brute-force scan. A prototype whitelist holds a handful of
    people, so an index structure is not adopted until a benchmark shows the
    scan is a bottleneck.
    """

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_store_path()
        self._lock = RLock()
        self._entries: list[WhitelistEntry] | None = None
        self._people: dict[str, Person] = {}

    def enroll(
        self,
        label: str,
        embedding: NDArray[np.float32],
        model_version: str,
        *,
        note: str | None = None,
        consent_recorded_at: str | None = None,
    ) -> Identity:
        """Persist one reference embedding and return the updated identity.

        ``note`` and ``consent_recorded_at`` replace the stored values when
        given, so re-importing a photo can also correct them. Omitting them
        keeps whatever the person already has.
        """
        clean_label = validate_label(label)
        vector = _validate_embedding(embedding)
        if not isinstance(model_version, str) or not model_version.strip():
            raise ValueError("model_version must be a non-empty string")
        clean_note = validate_note(note) if note is not None else None
        clean_date = (
            validate_consent_date(consent_recorded_at)
            if consent_recorded_at is not None
            else None
        )

        with self._lock:
            entries = self._load()
            if len(entries) >= MAX_ENTRIES:
                raise ValueError(
                    f"The whitelist already holds the maximum of {MAX_ENTRIES} references"
                )
            entries.append(
                WhitelistEntry(
                    id=uuid4().hex,
                    label=clean_label,
                    model_version=model_version,
                    embedding=tuple(float(value) for value in vector),
                    enrolled_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                )
            )
            existing = self._people.get(clean_label, Person())
            self._people[clean_label] = Person(
                note=existing.note if clean_note is None else clean_note,
                consent_recorded_at=(
                    existing.consent_recorded_at if clean_date is None else clean_date
                ),
                enabled=existing.enabled,
            )
            self._save(entries)
            logger.info("Enrolled a whitelist reference; total references: %d", len(entries))
            return _summarize(clean_label, entries, self._people)

    def update_person(
        self,
        label: str,
        *,
        note: str | None = None,
        enabled: bool | None = None,
        consent_recorded_at: str | None = None,
    ) -> Identity:
        """Update one person's operator details without touching their embeddings.

        Disabling keeps the references but stops them matching, so an operator
        can suspend someone without discarding the enrollment work.
        """
        clean_label = validate_label(label)
        with self._lock:
            entries = self._load()
            if not any(entry.label == clean_label for entry in entries):
                raise KeyError(clean_label)
            existing = self._people.get(clean_label, Person())
            self._people[clean_label] = Person(
                note=existing.note if note is None else validate_note(note),
                consent_recorded_at=(
                    existing.consent_recorded_at
                    if consent_recorded_at is None
                    else validate_consent_date(consent_recorded_at)
                ),
                enabled=existing.enabled if enabled is None else bool(enabled),
            )
            self._save(entries)
            return _summarize(clean_label, entries, self._people)

    def identities(self) -> list[Identity]:
        """Return one summary per enrolled label, ordered by label."""
        with self._lock:
            entries = self._load()
            people = dict(self._people)
        labels = {entry.label for entry in entries}
        return sorted(
            (_summarize(label, entries, people) for label in labels),
            key=lambda identity: identity.label.lower(),
        )

    def remove(self, label: str) -> int:
        """Remove every reference stored for ``label``."""
        clean_label = validate_label(label)
        with self._lock:
            entries = self._load()
            remaining = [entry for entry in entries if entry.label != clean_label]
            removed = len(entries) - len(remaining)
            if removed:
                self._people.pop(clean_label, None)
                self._save(remaining)
                logger.info("Removed %d whitelist reference(s)", removed)
            return removed

    def match(
        self,
        embedding: NDArray[np.float32],
        model_version: str,
        threshold: float,
    ) -> tuple[str, float] | None:
        """Return the closest label above ``threshold`` for a live embedding.

        Entries stored by a different ``model_version`` are skipped rather than
        compared, because embeddings from different models are not comparable
        and a cross-model distance is meaningless, not merely inaccurate.
        References belonging to a disabled person are skipped for the same
        reason a removed person is: they must not authorize a face.
        """
        vector = _validate_embedding(embedding)
        with self._lock:
            entries = self._load()
            people = dict(self._people)

        best_label: str | None = None
        best_similarity = -1.0
        for entry in entries:
            if entry.model_version != model_version:
                continue
            if not people.get(entry.label, Person()).enabled:
                continue
            candidate = np.asarray(entry.embedding, dtype=np.float32)
            if candidate.shape != vector.shape:
                continue
            similarity = float(np.dot(vector, candidate))
            if similarity > best_similarity:
                best_similarity, best_label = similarity, entry.label

        if best_label is None or best_similarity < threshold:
            return None
        return best_label, best_similarity

    def _load(self) -> list[WhitelistEntry]:
        if self._entries is not None:
            return list(self._entries)
        if not self.path.is_file():
            self._entries = []
            self._people = {}
            return []
        try:
            document = json.loads(self.path.read_text(encoding="utf-8"))
            records = document["entries"]
            people = document.get("people", {})
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise RuntimeError(
                f"The whitelist file is unreadable or malformed: {self.path}"
            ) from error

        entries: list[WhitelistEntry] = []
        for record in records:
            try:
                entries.append(
                    WhitelistEntry(
                        id=str(record["id"]),
                        label=str(record["label"]),
                        model_version=str(record["model_version"]),
                        embedding=tuple(float(value) for value in record["embedding"]),
                        enrolled_at=str(record["enrolled_at"]),
                    )
                )
            except (KeyError, TypeError, ValueError) as error:
                raise RuntimeError(
                    f"The whitelist file contains a malformed entry: {self.path}"
                ) from error

        loaded_people: dict[str, Person] = {}
        try:
            for label, details in people.items():
                loaded_people[str(label)] = Person(
                    note=str(details.get("note", "")),
                    consent_recorded_at=str(details.get("consent_recorded_at", "")),
                    enabled=bool(details.get("enabled", True)),
                )
        except (AttributeError, TypeError, ValueError) as error:
            raise RuntimeError(
                f"The whitelist file contains a malformed person record: {self.path}"
            ) from error

        self._entries = entries
        self._people = loaded_people
        return list(entries)

    def _save(self, entries: list[WhitelistEntry]) -> None:
        labels = {entry.label for entry in entries}
        people = {
            label: details for label, details in self._people.items() if label in labels
        }
        document = {
            "schema_version": STORE_SCHEMA_VERSION,
            "note": (
                "Face embeddings, names, and operator notes only. No reference image is "
                "stored. Treat this file as biometric data: keep it local and out of "
                "version control."
            ),
            "people": {
                label: {
                    "note": details.note,
                    "consent_recorded_at": details.consent_recorded_at,
                    "enabled": details.enabled,
                }
                for label, details in sorted(people.items())
            },
            "entries": [
                {
                    "id": entry.id,
                    "label": entry.label,
                    "model_version": entry.model_version,
                    "embedding": list(entry.embedding),
                    "enrolled_at": entry.enrolled_at,
                }
                for entry in entries
            ],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name(f"{self.path.name}.{uuid4().hex}.tmp")
        try:
            temporary.write_text(json.dumps(document, indent=2), encoding="utf-8")
            temporary.replace(self.path)
        finally:
            temporary.unlink(missing_ok=True)
        self._entries = list(entries)
        self._people = people


def validate_label(label: str) -> str:
    """Return a trimmed, storable label or raise :class:`ValueError`."""
    if not isinstance(label, str):
        raise TypeError("label must be a string")
    clean = label.strip()
    if not clean:
        raise ValueError("label must not be empty")
    if len(clean) > MAX_LABEL_LENGTH:
        raise ValueError(f"label must be at most {MAX_LABEL_LENGTH} characters")
    if any(character < " " or character == "\x7f" for character in clean):
        raise ValueError("label must not contain control characters")
    return clean


def validate_note(note: str) -> str:
    """Return a trimmed operator note, which may be empty."""
    if not isinstance(note, str):
        raise TypeError("note must be a string")
    clean = note.strip()
    if len(clean) > MAX_NOTE_LENGTH:
        raise ValueError(f"note must be at most {MAX_NOTE_LENGTH} characters")
    if any(character < " " or character == "\x7f" for character in clean):
        raise ValueError("note must not contain control characters")
    return clean


def validate_consent_date(value: str) -> str:
    """Return a ``YYYY-MM-DD`` consent date, which may be empty."""
    if not isinstance(value, str):
        raise TypeError("consent_recorded_at must be a string")
    clean = value.strip()
    if not clean:
        return ""
    try:
        datetime.strptime(clean, "%Y-%m-%d")
    except ValueError as error:
        raise ValueError("consent_recorded_at must be a YYYY-MM-DD date") from error
    return clean


def _validate_embedding(embedding: NDArray[np.float32]) -> NDArray[np.float32]:
    vector = np.asarray(embedding, dtype=np.float32).reshape(-1)
    if vector.size == 0:
        raise ValueError("embedding must not be empty")
    if not np.all(np.isfinite(vector)):
        raise ValueError("embedding contains non-finite values")
    return vector


def _summarize(
    label: str,
    entries: list[WhitelistEntry],
    people: dict[str, Person],
) -> Identity:
    owned = [entry for entry in entries if entry.label == label]
    details = people.get(label, Person())
    return Identity(
        label=label,
        reference_count=len(owned),
        enrolled_at=min((entry.enrolled_at for entry in owned), default=""),
        note=details.note,
        consent_recorded_at=details.consent_recorded_at,
        enabled=details.enabled,
    )
