"""Тести чистого модуля auto_perspective (пошук кутів + bbox-рамка)."""

import numpy as np
import pytest

from processing import auto_perspective


class TestCornersToBoundingCropRect:
    def test_bbox_around_trapezoid(self):
        corners = np.array([[10, 20], [90, 15], [80, 70], [20, 80]], dtype=np.float32)
        bbox = auto_perspective.corners_to_bounding_crop_rect(corners, (100, 100))
        np.testing.assert_allclose(bbox, [[10, 15], [90, 15], [90, 80], [10, 80]])

    def test_bbox_preserves_points_slightly_outside_image(self):
        corners = np.array([[-5, -3], [50, -3], [50, 40], [-5, 40]], dtype=np.float32)
        bbox = auto_perspective.corners_to_bounding_crop_rect(corners, (100, 100))
        np.testing.assert_allclose(bbox, [[-5, -3], [50, -3], [50, 40], [-5, 40]])

    def test_wrong_shape_raises(self):
        with pytest.raises(ValueError, match="4 точки"):
            auto_perspective.corners_to_bounding_crop_rect(
                np.zeros((3, 2), dtype=np.float32), (100, 100))
        with pytest.raises(ValueError, match="4 точки"):
            auto_perspective.corners_to_bounding_crop_rect(
                np.zeros((4, 3), dtype=np.float32), (100, 100))


class TestFindPerspectiveCorners:
    def test_none_and_empty_return_none(self):
        assert auto_perspective.find_perspective_corners(None) is None
        assert auto_perspective.find_perspective_corners(
            np.zeros((0, 0, 3), dtype=np.uint8)) is None

    def test_orders_detected_corners(self, monkeypatch):
        unordered = np.array([[90, 70], [10, 10], [10, 70], [90, 10]], dtype=np.float32)
        monkeypatch.setattr(
            auto_perspective.perspective, "auto_detect_corners",
            lambda image, filename=None: unordered,
        )
        result = auto_perspective.find_perspective_corners(np.zeros((80, 100, 3), dtype=np.uint8))
        np.testing.assert_allclose(result, [[10, 10], [90, 10], [90, 70], [10, 70]])

    def test_not_found_returns_none(self, monkeypatch):
        monkeypatch.setattr(
            auto_perspective.perspective, "auto_detect_corners",
            lambda image, filename=None: None,
        )
        assert auto_perspective.find_perspective_corners(
            np.zeros((80, 100, 3), dtype=np.uint8)) is None

    def test_finds_document_on_synthetic_image(self):
        image = np.full((100, 140, 3), 255, dtype=np.uint8)
        image[20:80, 30:110] = 30
        result = auto_perspective.find_perspective_corners(image)
        assert result is not None
        assert result.shape == (4, 2)
        # TL праворуч від лівого краю, BR ліворуч від правого краю кадру
        assert 20 <= result[0, 0] <= 40
        assert 100 <= result[2, 0] <= 120
