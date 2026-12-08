"""Unit tests for selectable face-anonymization methods."""

from __future__ import annotations

import unittest

import numpy as np

from projectblur.anonymization import (
    ANONYMIZATION_METHODS,
    anonymize_faces,
    pixelate_faces,
    solid_fill_faces,
)


def _detection(x1: int, y1: int, x2: int, y2: int) -> dict:
    return {
        "confidence": 0.99,
        "bbox": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
        "landmarks": {},
    }


class SolidFillFacesTests(unittest.TestCase):
    def setUp(self) -> None:
        checker = np.indices((40, 40)).sum(axis=0) % 2
        self.image = np.repeat((checker * 255).astype(np.uint8)[:, :, None], 3, axis=2)

    def test_fills_region_with_a_single_constant_colour(self) -> None:
        result = solid_fill_faces(
            self.image,
            [_detection(10, 10, 30, 30)],
            fill_color=(0, 0, 0),
            padding_ratio=0,
        )
        region = result[10:30, 10:30]
        self.assertTrue(np.all(region == 0))
        self.assertEqual(len(np.unique(region.reshape(-1, 3), axis=0)), 1)

    def test_retains_no_information_from_the_original_region(self) -> None:
        other = self.image.copy()
        other[10:30, 10:30] = 123

        first = solid_fill_faces(self.image, [_detection(10, 10, 30, 30)], padding_ratio=0)
        second = solid_fill_faces(other, [_detection(10, 10, 30, 30)], padding_ratio=0)

        self.assertTrue(np.array_equal(first[10:30, 10:30], second[10:30, 10:30]))

    def test_leaves_pixels_outside_the_region_untouched(self) -> None:
        result = solid_fill_faces(
            self.image,
            [_detection(10, 10, 30, 30)],
            padding_ratio=0,
        )
        self.assertTrue(np.array_equal(result[:10], self.image[:10]))
        self.assertTrue(np.array_equal(result[30:], self.image[30:]))

    def test_applies_the_requested_bgr_colour(self) -> None:
        result = solid_fill_faces(
            self.image,
            [_detection(10, 10, 30, 30)],
            fill_color=(255, 0, 0),
            padding_ratio=0,
        )
        self.assertTrue(np.all(result[10:30, 10:30, 0] == 255))
        self.assertTrue(np.all(result[10:30, 10:30, 1] == 0))
        self.assertTrue(np.all(result[10:30, 10:30, 2] == 0))

    def test_rejects_out_of_range_channels(self) -> None:
        with self.assertRaises(ValueError):
            solid_fill_faces(self.image, [], fill_color=(0, 0, 300))

    def test_rejects_malformed_colour(self) -> None:
        with self.assertRaises(ValueError):
            solid_fill_faces(self.image, [], fill_color=(0, 0))
        with self.assertRaises(TypeError):
            solid_fill_faces(self.image, [], fill_color="#000000")

    def test_returns_copy_when_no_faces_are_detected(self) -> None:
        result = solid_fill_faces(self.image, [])
        self.assertTrue(np.array_equal(result, self.image))
        self.assertIsNot(result, self.image)


class PixelateFacesTests(unittest.TestCase):
    def setUp(self) -> None:
        checker = np.indices((40, 40)).sum(axis=0) % 2
        self.image = np.repeat((checker * 255).astype(np.uint8)[:, :, None], 3, axis=2)

    def test_reduces_the_region_to_the_requested_block_count(self) -> None:
        result = pixelate_faces(
            self.image,
            [_detection(10, 10, 30, 30)],
            pixel_blocks=2,
            padding_ratio=0,
        )
        region = result[10:30, 10:30]
        self.assertLessEqual(len(np.unique(region.reshape(-1, 3), axis=0)), 4)
        self.assertFalse(np.array_equal(region, self.image[10:30, 10:30]))

    def test_leaves_pixels_outside_the_region_untouched(self) -> None:
        result = pixelate_faces(
            self.image,
            [_detection(10, 10, 30, 30)],
            pixel_blocks=4,
            padding_ratio=0,
        )
        self.assertTrue(np.array_equal(result[:10], self.image[:10]))

    def test_never_upscales_beyond_the_region_pixel_count(self) -> None:
        result = pixelate_faces(
            self.image,
            [_detection(0, 0, 3, 3)],
            pixel_blocks=64,
            padding_ratio=0,
        )
        self.assertEqual(result.shape, self.image.shape)

    def test_rejects_out_of_range_block_counts(self) -> None:
        with self.assertRaises(ValueError):
            pixelate_faces(self.image, [], pixel_blocks=0)
        with self.assertRaises(ValueError):
            pixelate_faces(self.image, [], pixel_blocks=65)

    def test_rejects_non_integer_block_counts(self) -> None:
        with self.assertRaises(TypeError):
            pixelate_faces(self.image, [], pixel_blocks=8.5)


class AnonymizeFacesDispatchTests(unittest.TestCase):
    def setUp(self) -> None:
        checker = np.indices((40, 40)).sum(axis=0) % 2
        self.image = np.repeat((checker * 255).astype(np.uint8)[:, :, None], 3, axis=2)
        self.detections = [_detection(10, 10, 30, 30)]

    def test_exposes_the_three_supported_methods(self) -> None:
        self.assertEqual(ANONYMIZATION_METHODS, ("gaussian", "pixelate", "solid"))

    def test_solid_method_matches_the_direct_call(self) -> None:
        dispatched = anonymize_faces(
            self.image,
            self.detections,
            method="solid",
            fill_color=(10, 20, 30),
            padding_ratio=0,
        )
        direct = solid_fill_faces(
            self.image,
            self.detections,
            fill_color=(10, 20, 30),
            padding_ratio=0,
        )
        self.assertTrue(np.array_equal(dispatched, direct))

    def test_pixelate_method_matches_the_direct_call(self) -> None:
        dispatched = anonymize_faces(
            self.image,
            self.detections,
            method="pixelate",
            pixel_blocks=3,
            padding_ratio=0,
        )
        direct = pixelate_faces(
            self.image,
            self.detections,
            pixel_blocks=3,
            padding_ratio=0,
        )
        self.assertTrue(np.array_equal(dispatched, direct))

    def test_each_method_produces_a_different_result(self) -> None:
        results = [
            anonymize_faces(self.image, self.detections, method=method, padding_ratio=0)
            for method in ANONYMIZATION_METHODS
        ]
        self.assertFalse(np.array_equal(results[0], results[1]))
        self.assertFalse(np.array_equal(results[1], results[2]))
        self.assertFalse(np.array_equal(results[0], results[2]))

    def test_defaults_to_gaussian_blur(self) -> None:
        self.assertTrue(
            np.array_equal(
                anonymize_faces(self.image, self.detections, padding_ratio=0),
                anonymize_faces(
                    self.image,
                    self.detections,
                    method="gaussian",
                    padding_ratio=0,
                ),
            )
        )

    def test_rejects_an_unknown_method(self) -> None:
        with self.assertRaisesRegex(ValueError, "method must be one of"):
            anonymize_faces(self.image, self.detections, method="melt")


if __name__ == "__main__":
    unittest.main()
