"""Tests for the SCRFD adapter's fail-safe GPU-to-CPU degradation.

These do not load a real ONNX model. They verify only the runtime fail-safe:
`create_session` guards GPU failure at init, and `_session_run` must also guard
it mid-run (a GPU can be removed or suspended during inference), degrading to CPU
rather than letting a detected face go unprocessed (DEC-010 fail-closed).
"""

from __future__ import annotations

import unittest
from unittest.mock import patch

import numpy as np

from projectblur.detection.scrfd_detector import SCRFDDetector
from projectblur.inference.execution_providers import CPU_PROVIDER


class _FakeInput:
    name = "input.1"


class _FakeSession:
    """Minimal onnxruntime.InferenceSession stand-in."""

    def __init__(self, providers: list[str], *, raises: bool, outputs=None) -> None:
        self._providers = providers
        self._raises = raises
        self._outputs = outputs if outputs is not None else ["ok"]
        self.run_calls = 0

    def get_providers(self) -> list[str]:
        return self._providers

    def get_inputs(self):
        return [_FakeInput()]

    def run(self, output_names, feeds):
        self.run_calls += 1
        if self._raises:
            raise RuntimeError("The GPU device instance has been suspended")
        return self._outputs


class SCRFDDecodeTests(unittest.TestCase):
    def test_decode_maps_a_passing_anchor_to_its_box(self) -> None:
        # A single stride-8 anchor at grid cell (0,0) passes the threshold; the
        # distance-bbox must decode to (cx-l, cy-t, cx+r, cy+b) * stride.
        det = SCRFDDetector("unused.onnx", confidence_threshold=0.5, input_size=32)
        det._output_groups = {
            "score": ["s8", "s16", "s32"],
            "bbox": ["b8", "b16", "b32"],
            "kps": ["k8", "k16", "k32"],
        }
        # input_size 32 / stride 8 -> 4x4 grid x2 anchors = 32 rows.
        s8 = np.zeros((32, 1), np.float32); s8[0, 0] = 0.9
        b8 = np.zeros((32, 4), np.float32); b8[0] = [1, 1, 2, 2]  # *8 -> 8,8,16,16
        k8 = np.zeros((32, 10), np.float32)
        zeros = lambda n, c: np.zeros((n, c), np.float32)  # noqa: E731
        by_name = {
            "s8": s8, "b8": b8, "k8": k8,
            "s16": zeros(8, 1), "b16": zeros(8, 4), "k16": zeros(8, 10),
            "s32": zeros(2, 1), "b32": zeros(2, 4), "k32": zeros(2, 10),
        }
        boxes, scores, _ = det._decode(by_name)
        self.assertEqual(boxes.shape, (1, 4))
        self.assertAlmostEqual(float(scores[0]), 0.9, places=5)
        # anchor centre (0,0): x1=0-8, y1=0-8, x2=0+16, y2=0+16
        np.testing.assert_allclose(boxes[0], [-8, -8, 16, 16], atol=1e-4)

    def test_decode_returns_empty_when_nothing_passes(self) -> None:
        det = SCRFDDetector("unused.onnx", confidence_threshold=0.5, input_size=32)
        det._output_groups = {
            "score": ["s8", "s16", "s32"],
            "bbox": ["b8", "b16", "b32"],
            "kps": ["k8", "k16", "k32"],
        }
        by_name = {
            "s8": np.zeros((32, 1), np.float32), "b8": np.zeros((32, 4), np.float32), "k8": np.zeros((32, 10), np.float32),
            "s16": np.zeros((8, 1), np.float32), "b16": np.zeros((8, 4), np.float32), "k16": np.zeros((8, 10), np.float32),
            "s32": np.zeros((2, 1), np.float32), "b32": np.zeros((2, 4), np.float32), "k32": np.zeros((2, 10), np.float32),
        }
        boxes, scores, kps = det._decode(by_name)
        self.assertEqual(boxes.shape, (0, 4))
        self.assertEqual(scores.shape, (0,))


class SCRFDFailSafeTests(unittest.TestCase):
    def _detector(self) -> SCRFDDetector:
        # model_path is never read because we inject the session directly.
        return SCRFDDetector("models/insightface/det_2.5g.onnx")

    def test_gpu_run_failure_rebuilds_on_cpu_and_retries(self) -> None:
        detector = self._detector()
        gpu = _FakeSession(["DmlExecutionProvider", CPU_PROVIDER], raises=True)
        cpu = _FakeSession([CPU_PROVIDER], raises=False, outputs=["cpu-result"])
        detector._session = gpu

        with patch(
            "projectblur.detection.scrfd_detector.create_session", return_value=cpu
        ) as create:
            result = detector._session_run({"input.1": np.zeros((1, 3, 8, 8), np.float32)})

        self.assertEqual(result, ["cpu-result"])
        create.assert_called_once()
        # The forced-CPU rebuild must request the CPU preference explicitly.
        self.assertEqual(create.call_args.args[1], "cpu")
        self.assertIs(detector._session, cpu)
        self.assertEqual(gpu.run_calls, 1)
        self.assertEqual(cpu.run_calls, 1)

    def test_cpu_run_failure_is_reraised_not_looped(self) -> None:
        detector = self._detector()
        cpu = _FakeSession([CPU_PROVIDER], raises=True)
        detector._session = cpu

        with patch(
            "projectblur.detection.scrfd_detector.create_session"
        ) as create:
            with self.assertRaises(RuntimeError):
                detector._session_run({"input.1": np.zeros((1, 3, 8, 8), np.float32)})

        # Already on CPU: no rebuild, no retry storm.
        create.assert_not_called()
        self.assertEqual(cpu.run_calls, 1)


if __name__ == "__main__":
    unittest.main()
