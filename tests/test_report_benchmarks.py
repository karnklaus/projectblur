"""Offline integrity checks for report extraction; no plotting or inference."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import tempfile
import unittest

from scripts.generate_report_benchmarks import ROOT, load_data, number


class ReportEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for folder in ("artifacts/benchmarks", "artifacts/charts"):
            shutil.copytree(ROOT / folder, self.root / folder)

    def change_record(self, pattern: str, key: str, value: object) -> None:
        path = next((self.root / "artifacts/benchmarks").glob(pattern))
        record = json.loads(path.read_text(encoding="utf-8"))
        record[key] = value
        path.write_text(json.dumps(record), encoding="utf-8")

    def test_rejects_model_hash_mismatch(self) -> None:
        self.change_record("*onnx_yunet_cpuexecutionprovider_*093*.json", "model",
                           {"files": [{"sha256": "wrong-model"}]})
        with self.assertRaisesRegex(ValueError, "Model identity mismatch"):
            load_data(self.root)

    def test_rejects_provider_fallback_in_dml_comparison(self) -> None:
        self.change_record("*onnx_yunet_dmlexecutionprovider_*093*.json",
                           "active_provider", "CPUExecutionProvider")
        with self.assertRaisesRegex(ValueError, "Unexpected active provider"):
            load_data(self.root)

    def test_rejects_chart_csv_disagreement(self) -> None:
        path = self.root / "artifacts/charts/detector_pareto_recall_vs_latency.csv"
        path.write_text(path.read_text().replace("0.4221", "0.9999"))
        with self.assertRaisesRegex(ValueError, "CSV disagrees"):
            load_data(self.root)

    def test_rejects_ambiguous_cohort(self) -> None:
        path = next((self.root / "artifacts/benchmarks").glob("*onnx_yunet_cpuexecutionprovider_*093*.json"))
        shutil.copyfile(path, path.with_name(path.stem + "_duplicate.json"))
        with self.assertRaisesRegex(ValueError, "Expected one source"):
            load_data(self.root)

    def test_rejects_missing_or_nonfinite_numbers(self) -> None:
        for value in (None, True, float("nan"), float("inf"), "12.0"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                number(value)


if __name__ == "__main__":
    unittest.main()
