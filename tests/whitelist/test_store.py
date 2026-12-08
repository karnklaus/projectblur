"""Offline unit tests for the local whitelist store using synthetic vectors.

No test here uses a face image or a real embedding. The store is deliberately
model-free so it can be exercised with arbitrary vectors.
"""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from projectblur.whitelist.store import JsonWhitelistStore, validate_label

MODEL = "test-embedder-v1"


def unit(*values: float) -> np.ndarray:
    vector = np.asarray(values, dtype=np.float32)
    return vector / np.linalg.norm(vector)


class JsonWhitelistStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.path = Path(self._directory.name) / "nested" / "whitelist.json"
        self.store = JsonWhitelistStore(self.path)

    def test_enroll_creates_the_file_and_summarizes_the_identity(self) -> None:
        identity = self.store.enroll("Ada", unit(1, 0, 0), MODEL)

        self.assertEqual(identity.label, "Ada")
        self.assertEqual(identity.reference_count, 1)
        self.assertTrue(self.path.is_file())

    def test_stores_embeddings_and_labels_but_no_image_data(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)
        document = json.loads(self.path.read_text(encoding="utf-8"))

        self.assertEqual(set(document["entries"][0]), {
            "id",
            "label",
            "model_version",
            "embedding",
            "enrolled_at",
        })

    def test_multiple_references_group_into_one_identity(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)
        self.store.enroll("Ada", unit(0.9, 0.1, 0), MODEL)
        self.store.enroll("Grace", unit(0, 1, 0), MODEL)

        identities = self.store.identities()

        self.assertEqual([identity.label for identity in identities], ["Ada", "Grace"])
        self.assertEqual(identities[0].reference_count, 2)

    def test_identities_never_expose_embeddings(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)

        identity = self.store.identities()[0]

        self.assertNotIn("embedding", identity.as_dict())
        self.assertFalse(hasattr(identity, "embedding"))

    def test_match_returns_the_closest_label_above_the_threshold(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)
        self.store.enroll("Grace", unit(0, 1, 0), MODEL)

        match = self.store.match(unit(0.99, 0.14, 0), MODEL, 0.5)

        self.assertIsNotNone(match)
        self.assertEqual(match[0], "Ada")
        self.assertGreater(match[1], 0.9)

    def test_match_rejects_a_similarity_below_the_threshold(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)

        self.assertIsNone(self.store.match(unit(0, 1, 0), MODEL, 0.5))

    def test_match_skips_entries_from_a_different_model_version(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)

        self.assertIsNone(self.store.match(unit(1, 0, 0), "other-embedder-v9", 0.5))

    def test_match_skips_entries_of_a_different_dimension(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)

        self.assertIsNone(self.store.match(unit(1, 0, 0, 0), MODEL, 0.5))

    def test_match_on_an_empty_store_returns_none(self) -> None:
        self.assertIsNone(self.store.match(unit(1, 0, 0), MODEL, 0.5))

    def test_remove_deletes_every_reference_for_one_label(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)
        self.store.enroll("Ada", unit(0.9, 0.1, 0), MODEL)
        self.store.enroll("Grace", unit(0, 1, 0), MODEL)

        removed = self.store.remove("Ada")

        self.assertEqual(removed, 2)
        self.assertEqual([identity.label for identity in self.store.identities()], ["Grace"])
        self.assertIsNone(self.store.match(unit(1, 0, 0), MODEL, 0.5))

    def test_remove_reports_zero_for_an_unknown_label(self) -> None:
        self.assertEqual(self.store.remove("Nobody"), 0)

    def test_entries_persist_across_store_instances(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)

        reopened = JsonWhitelistStore(self.path)

        self.assertEqual(reopened.identities()[0].label, "Ada")
        self.assertIsNotNone(reopened.match(unit(1, 0, 0), MODEL, 0.5))

    def test_a_malformed_file_fails_loudly_instead_of_matching(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text('{"entries": [{"label": "Ada"}]}', encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "malformed"):
            JsonWhitelistStore(self.path).identities()

    def test_unreadable_json_fails_loudly(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("not json", encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "unreadable or malformed"):
            JsonWhitelistStore(self.path).identities()

    def test_enroll_rejects_an_unusable_embedding(self) -> None:
        with self.assertRaises(ValueError):
            self.store.enroll("Ada", np.asarray([], dtype=np.float32), MODEL)
        with self.assertRaises(ValueError):
            self.store.enroll("Ada", np.asarray([np.nan, 1.0], dtype=np.float32), MODEL)

    def test_a_failed_write_leaves_no_temporary_file_behind(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)

        leftovers = list(self.path.parent.glob("*.tmp"))

        self.assertEqual(leftovers, [])


class PersonDetailTests(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.path = Path(self._directory.name) / "whitelist.json"
        self.store = JsonWhitelistStore(self.path)

    def test_enroll_records_a_note_and_consent_date(self) -> None:
        identity = self.store.enroll(
            "Ada", unit(1, 0, 0), MODEL, note="Presenter", consent_recorded_at="2026-08-06"
        )

        self.assertEqual(identity.note, "Presenter")
        self.assertEqual(identity.consent_recorded_at, "2026-08-06")
        self.assertTrue(identity.enabled)

    def test_a_second_photo_keeps_the_existing_details(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL, note="Presenter")

        identity = self.store.enroll("Ada", unit(0, 1, 0), MODEL)

        self.assertEqual(identity.reference_count, 2)
        self.assertEqual(identity.note, "Presenter")

    def test_suspending_a_person_stops_them_matching(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)
        self.assertIsNotNone(self.store.match(unit(1, 0, 0), MODEL, 0.5))

        self.store.update_person("Ada", enabled=False)

        self.assertIsNone(self.store.match(unit(1, 0, 0), MODEL, 0.5))

    def test_suspending_keeps_the_references_for_later(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)
        self.store.update_person("Ada", enabled=False)

        identity = self.store.identities()[0]
        self.assertEqual(identity.reference_count, 1)
        self.assertFalse(identity.enabled)

        self.store.update_person("Ada", enabled=True)
        self.assertIsNotNone(self.store.match(unit(1, 0, 0), MODEL, 0.5))

    def test_a_suspended_person_does_not_shadow_an_active_one(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)
        self.store.enroll("Grace", unit(0.99, 0.14, 0), MODEL)
        self.store.update_person("Ada", enabled=False)

        match = self.store.match(unit(1, 0, 0), MODEL, 0.5)

        self.assertIsNotNone(match)
        self.assertEqual(match[0], "Grace")

    def test_update_rejects_an_unknown_label(self) -> None:
        with self.assertRaises(KeyError):
            self.store.update_person("Nobody", enabled=False)

    def test_details_survive_a_reopened_store(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL, note="Presenter")
        self.store.update_person("Ada", enabled=False)

        identity = JsonWhitelistStore(self.path).identities()[0]

        self.assertEqual(identity.note, "Presenter")
        self.assertFalse(identity.enabled)

    def test_removing_a_person_drops_their_details(self) -> None:
        self.store.enroll("Ada", unit(1, 0, 0), MODEL, note="Presenter")
        self.store.remove("Ada")
        self.store.enroll("Ada", unit(1, 0, 0), MODEL)

        self.assertEqual(self.store.identities()[0].note, "")

    def test_a_schema_v1_file_loads_with_default_details(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "entries": [
                        {
                            "id": "abc",
                            "label": "Ada",
                            "model_version": MODEL,
                            "embedding": [1.0, 0.0, 0.0],
                            "enrolled_at": "2026-08-05T00:00:00+00:00",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

        identity = JsonWhitelistStore(self.path).identities()[0]

        self.assertEqual(identity.label, "Ada")
        self.assertTrue(identity.enabled)
        self.assertEqual(identity.note, "")

    def test_rejects_a_malformed_consent_date_and_overlong_note(self) -> None:
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            self.store.enroll("Ada", unit(1, 0, 0), MODEL, consent_recorded_at="06/08/2026")
        with self.assertRaises(ValueError):
            self.store.enroll("Ada", unit(1, 0, 0), MODEL, note="x" * 201)


class LabelValidationTests(unittest.TestCase):
    def test_trims_surrounding_whitespace(self) -> None:
        self.assertEqual(validate_label("  Ada  "), "Ada")

    def test_rejects_empty_overlong_and_control_labels(self) -> None:
        with self.assertRaises(ValueError):
            validate_label("   ")
        with self.assertRaises(ValueError):
            validate_label("A" * 65)
        with self.assertRaises(ValueError):
            validate_label("Ada\nGrace")
        with self.assertRaises(TypeError):
            validate_label(None)


if __name__ == "__main__":
    unittest.main()
