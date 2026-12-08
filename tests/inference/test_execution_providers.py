"""Offline tests for ONNX Runtime execution-provider resolution (DEC-010).

These never import onnxruntime or load a model: the available-provider list is
mocked so the fail-safe resolution logic is exercised in isolation.
"""

from __future__ import annotations

import unittest
from unittest.mock import patch

from projectblur.inference import execution_providers as ep

DML = "DmlExecutionProvider"
CUDA = "CUDAExecutionProvider"
CPU = ep.CPU_PROVIDER


def _with_available(providers):
    return patch.object(ep, "available_providers", return_value=list(providers))


class ResolveProvidersTests(unittest.TestCase):
    def test_cpu_preference_forces_cpu_even_with_gpu(self):
        with _with_available([DML, CPU]):
            self.assertEqual(ep.resolve_providers("cpu"), [CPU])

    def test_gpu_preference_uses_directml_first(self):
        with _with_available([DML, CPU]):
            self.assertEqual(ep.resolve_providers("gpu"), [DML, CPU])

    def test_gpu_preference_falls_back_to_cpu_when_absent(self):
        with _with_available([CPU]):
            self.assertEqual(ep.resolve_providers("gpu"), [CPU])

    def test_auto_prefers_gpu_when_available(self):
        with _with_available([DML, CPU]):
            self.assertEqual(ep.resolve_providers("auto"), [DML, CPU])

    def test_auto_uses_cpu_when_no_gpu(self):
        with _with_available([CPU]):
            self.assertEqual(ep.resolve_providers("auto"), [CPU])

    def test_cuda_accepted_when_present_without_directml(self):
        with _with_available([CUDA, CPU]):
            self.assertEqual(ep.resolve_providers("gpu"), [CUDA, CPU])

    def test_directml_wins_over_cuda(self):
        with _with_available([CUDA, DML, CPU]):
            self.assertEqual(ep.resolve_providers("gpu"), [DML, CPU])

    def test_unknown_preference_is_treated_as_auto(self):
        with _with_available([DML, CPU]):
            self.assertEqual(ep.resolve_providers("banana"), [DML, CPU])

    def test_missing_onnxruntime_yields_cpu_sentinel(self):
        with _with_available([]):
            self.assertEqual(ep.resolve_providers("gpu"), [CPU])

    def test_resolution_always_ends_in_cpu(self):
        for available in ([DML, CPU], [CUDA, CPU], [CPU], []):
            with _with_available(available):
                for pref in ("auto", "cpu", "gpu"):
                    self.assertEqual(ep.resolve_providers(pref)[-1], CPU)


class DescribeTests(unittest.TestCase):
    def test_describe_reports_available_and_active(self):
        with _with_available([DML, CPU]):
            summary = ep.describe("auto")
        self.assertEqual(summary["preference"], "auto")
        self.assertEqual(summary["available"], [DML, CPU])
        self.assertEqual(summary["resolved"], [DML, CPU])
        self.assertEqual(summary["active"], DML)
        self.assertTrue(summary["gpu_available"])
        self.assertTrue(summary["onnxruntime_present"])

    def test_describe_without_onnxruntime(self):
        with _with_available([]):
            summary = ep.describe("gpu")
        self.assertFalse(summary["onnxruntime_present"])
        self.assertFalse(summary["gpu_available"])
        self.assertEqual(summary["active"], CPU)


if __name__ == "__main__":
    unittest.main()
