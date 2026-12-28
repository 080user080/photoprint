"""Тести чистого модуля auto_perspective (пошук кутів + bbox-рамка)."""

import cv2
import numpy as np
import pytest

from processing import auto_perspective


def _doc_image(h=600, w=800, bg=30, doc=230, box=(120, 90, 680, 510)):
    """Світлий прямокутник-документ на темному тлі; box = (x0, y0, x1, y1)."""
    img = np.full((h, w, 3), bg, dtype=np.uint8)
    x0, y0, x1, y1 = box
    img[y0:y1, x0:x1] = (doc, doc, doc)
    return img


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

    def test_refines_corners_tight_on_clean_document(self):
        # Повний шлях (детекція + уточнення у повній розд. здатності) дає
        # щільні кути: на чистому контрастному документі помилка < 3 px.
        image = np.full((600, 800, 3), 30, dtype=np.uint8)
        image[90:510, 120:680] = (230, 230, 230)
        true = np.array([[120, 90], [680, 90], [680, 510], [120, 510]], np.float32)
        result = auto_perspective.find_perspective_corners(image)
        assert result is not None
        err = np.linalg.norm(np.asarray(result) - true, axis=1)
        assert err.max() < 3.0


class TestRefineCornersFullRes:
    """Уточнення кутів у повній роздільній здатності (_refine_corners_full_res)."""

    TRUE = np.array([[120, 90], [680, 90], [680, 510], [120, 510]], dtype=np.float32)

    def _coarse(self):
        # грубі кути: зсунуті на 6 px всередині документа (~8.5 px від істини)
        return self.TRUE + np.array([[6, 6], [-6, 6], [-6, -6], [6, -6]], np.float32)

    def test_snaps_corners_to_document_edge(self):
        img = _doc_image()
        coarse = self._coarse()
        refined = auto_perspective._refine_corners_full_res(img, coarse)
        d_refined = np.linalg.norm(refined - self.TRUE, axis=1)
        d_coarse = np.linalg.norm(coarse - self.TRUE, axis=1)
        # кожен кут став значно точнішим і сів майже на істинну межу
        assert np.all(d_refined < d_coarse)
        assert np.all(d_refined < 2.0)

    def test_result_shape_and_dtype(self):
        img = _doc_image()
        refined = auto_perspective._refine_corners_full_res(img, self._coarse())
        assert refined.shape == (4, 2)
        assert refined.dtype == np.float32

    def test_clamp_reverts_excessive_movement(self, monkeypatch):
        # «уточнення» зіпсувалось: кут стрибнув далі за вікно → повертаємо грубий
        img = _doc_image()
        coarse = self._coarse()

        def fake_subpix(gray, pts, win, zero_zone, criteria):
            out = pts.copy()
            out[:, 0, 0] += 10 * win[0]  # величезний зсув по x
            return out

        monkeypatch.setattr(cv2, "cornerSubPix", fake_subpix)
        result = auto_perspective._refine_corners_full_res(img, coarse)
        np.testing.assert_allclose(result, coarse)

    def test_cv_error_returns_coarse(self, monkeypatch):
        img = _doc_image()
        coarse = self._coarse()

        def boom(*args, **kwargs):
            raise cv2.error("тестова помилка OpenCV")

        monkeypatch.setattr(cv2, "cornerSubPix", boom)
        result = auto_perspective._refine_corners_full_res(img, coarse)
        np.testing.assert_allclose(result, coarse)

    def test_grayscale_input_accepted(self):
        img = _doc_image()
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        refined = auto_perspective._refine_corners_full_res(gray, self._coarse())
        assert refined.shape == (4, 2)
        assert np.all(np.linalg.norm(refined - self.TRUE, axis=1) < 2.0)
