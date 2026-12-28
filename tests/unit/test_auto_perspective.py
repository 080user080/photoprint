"""Тести чистого модуля auto_perspective (пошук кутів + bbox-рамка)."""

import os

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
        # Зображення відповідає повернутим кутам: перевірка доказом країв
        # не має підстав замінювати або відхиляти результат детектора.
        image = np.full((80, 100, 3), 30, dtype=np.uint8)
        image[10:70, 10:90] = (230, 230, 230)
        unordered = np.array([[90, 70], [10, 10], [10, 70], [90, 10]], dtype=np.float32)
        monkeypatch.setattr(
            auto_perspective.perspective, "auto_detect_corners",
            lambda image, filename=None: unordered,
        )
        result = auto_perspective.find_perspective_corners(image)
        # Порядок перевіряється; уточнення у повній розд. здатності може
        # зсунути кут на десяті частки px від грубої точки детектора.
        np.testing.assert_allclose(result, [[10, 10], [90, 10], [90, 70], [10, 70]], atol=1.0)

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

    def test_flat_image_skips_detection(self, monkeypatch):
        def boom(image, filename=None):
            raise AssertionError("детектор не повинен запускатись на рівному кадрі")

        monkeypatch.setattr(auto_perspective.perspective, "auto_detect_corners", boom)
        assert auto_perspective.find_perspective_corners(
            np.full((200, 300, 3), 255, dtype=np.uint8)) is None

    def test_horizon_frame_with_border_sides_accepted(self):
        # Кадр, що впирається у край фото, не можна оскаржити за сторони,
        # які виходять за межі зображення: контур приймається.
        image = np.zeros((400, 600, 3), dtype=np.uint8)
        image[:180] = (200, 180, 150)
        image[180:] = (60, 90, 40)
        assert auto_perspective.find_perspective_corners(image) is not None

    def test_interior_weak_sides_rejected(self, monkeypatch):
        # Квадрилатер усередині кадру з майже нульовим контрастом сторін —
        # це не межа документа: відкидаємо, кандидатів поруч немає.
        monkeypatch.setattr(auto_perspective, "_find_by_side_evidence", lambda gray, scale: None)
        gray = np.full((400, 600), 128, dtype=np.uint8)
        interior = np.array([[100, 100], [500, 100], [500, 300], [100, 300]], np.float32)
        assert auto_perspective._choose_corners(gray, 1.0, interior) is None

    def test_closeup_low_contrast_document_accepted(self, monkeypatch):
        # Документ великим планом на фоні подібного відтінку: дві сторони
        # вперті в край кадру, вимірювані слабкі, але nonzero — приймаємо.
        monkeypatch.setattr(auto_perspective, "_find_by_side_evidence", lambda gray, scale: None)
        gray = np.full((400, 600), 128, dtype=np.uint8)
        gray[40:360, :] = 133  # документ на 5 рівнів світліший за фон
        closeup = np.array([[0, 40], [600, 40], [600, 360], [0, 360]], np.float32)
        result = auto_perspective._choose_corners(gray, 1.0, closeup)
        np.testing.assert_allclose(result, closeup)

    def test_low_contrast_document_found(self):
        # Папір 225 на білому тлі 250: контраст сторін 25 — достатньо.
        image = np.full((400, 600, 3), 250, dtype=np.uint8)
        image[80:320, 120:480] = (225, 225, 225)
        result = auto_perspective.find_perspective_corners(image)
        assert result is not None
        assert np.max(np.abs(result - np.array(
            [[120, 80], [480, 80], [480, 320], [120, 320]], dtype=np.float32))) < 6.0

    def test_evidence_fallback_when_primary_fails(self, monkeypatch):
        monkeypatch.setattr(
            auto_perspective.perspective, "auto_detect_corners",
            lambda image, filename=None: None,
        )
        result = auto_perspective.find_perspective_corners(_doc_image())
        assert result is not None
        assert np.max(np.abs(result - np.array(
            [[120, 90], [680, 90], [680, 510], [120, 510]], dtype=np.float32))) < 8.0

    def test_perspective_trapezoid_not_rectangle(self):
        # Сильно перспективна зйомка: верхня межа коротша за нижню.
        # Детектор за скорингом із штрафом за не-90° кути брав би
        # прямокутну «рамку» — результат має наближатись до трапеції.
        bg_h, bg_w = 600, 800
        doc = np.full((420, 520, 3), 245, dtype=np.uint8)
        for y in range(30, 400, 45):
            doc[y:y + 6, 40:400] = (45, 45, 45)
        quad = np.array([[200, 60], [600, 60], [700, 540], [100, 540]], np.float32)
        src = np.array([[0, 0], [519, 0], [519, 419], [0, 419]], np.float32)
        transform = cv2.getPerspectiveTransform(src, quad)
        image = np.full((bg_h, bg_w, 3), 40, dtype=np.uint8)
        warped = cv2.warpPerspective(doc, transform, (bg_w, bg_h))
        mask = cv2.warpPerspective(
            np.full((420, 520), 255, np.uint8), transform, (bg_w, bg_h)) > 127
        image[mask] = warped[mask]
        result = auto_perspective.find_perspective_corners(image)
        assert result is not None
        err = np.linalg.norm(result - quad, axis=1)
        assert err.max() < 30.0
        # Верхня сторона значно коротша за нижню — це трапеція, не рамка.
        assert np.linalg.norm(result[1] - result[0]) < 0.8 * np.linalg.norm(result[3] - result[2])

    def test_real_closeup_document_found(self):
        # Реальне фото: документ майже на весь кадр, верхня й нижня межі
        # слабкого контрасту — пошук має знаходити, а не відкидати.
        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "test_images", "009.jpg")
        image = cv2.imread(path)
        result = auto_perspective.find_perspective_corners(image)
        assert result is not None
        area = float(cv2.contourArea(result)) / float(image.shape[0] * image.shape[1])
        assert area > 0.5

    def test_real_page_not_ghost_found(self):
        # Реальне фото: сторінка з печаткою. Дрібний контур навколо
        # печатки — «привид»; великий контур сторінки має бути більшим.
        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "test_images", "011.jpg")
        image = cv2.imread(path)
        result = auto_perspective.find_perspective_corners(image)
        assert result is not None
        area = float(cv2.contourArea(result)) / float(image.shape[0] * image.shape[1])
        assert area > 0.5

    def test_white_on_white_document_found_after_enhancement(self):
        # Реальне фото: білий документ на білому тлі — межі видимі лише
        # після підсилення контрасту. Пошук має знаходити їх і в сирому кадрі.
        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "test_images", "020.jpg")
        image = cv2.imread(path)
        result = auto_perspective.find_perspective_corners(image)
        assert result is not None
        area = float(cv2.contourArea(result)) / float(image.shape[0] * image.shape[1])
        assert area > 0.4

    def test_pure_noise_not_found_even_after_enhancement(self):
        # Шум: підсилення може «намалювати» межі, але два різні підсилення
        # не погодяться на одному контурі — пошук лишається порожнім.
        rng = np.random.default_rng(11)
        image = rng.integers(0, 255, (400, 600, 3), dtype=np.uint8)
        assert auto_perspective.find_perspective_corners(image) is None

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


class TestSideContrasts:
    def test_true_rectangle_all_sides_strong(self):
        gray = cv2.cvtColor(_doc_image(), cv2.COLOR_BGR2GRAY)
        contrasts = auto_perspective._side_contrasts(
            gray, np.array([[120, 90], [680, 90], [680, 510], [120, 510]], np.float32))
        assert len(contrasts) == 4
        assert all(ok for _, ok, _ in contrasts)
        assert min(value for value, _, _ in contrasts) > 150.0
        assert min(ratio for _, ok, ratio in contrasts if ok) > 0.8

    def test_noise_sides_have_low_step_ratio(self):
        # Шумовий «контур»: стрибка вздовж сторони немає — лише розкид.
        rng = np.random.default_rng(3)
        gray = rng.integers(0, 255, (400, 600), dtype=np.uint8)
        contrasts = auto_perspective._side_contrasts(
            gray, np.array([[50, 50], [550, 50], [550, 350], [50, 350]], np.float32))
        assert max(ratio for _, ok, ratio in contrasts if ok) < 0.5

    def test_frame_shifted_into_background_has_weak_sides(self):
        # «Рамка» ширша за документ: бічні сторони лежать у тлі.
        gray = cv2.cvtColor(_doc_image(), cv2.COLOR_BGR2GRAY)
        contrasts = auto_perspective._side_contrasts(
            gray, np.array([[20, 90], [780, 90], [780, 510], [20, 510]], np.float32))
        assert min(value for value, _, _ in contrasts) < 30.0

    def test_side_touching_image_border_not_measurable(self):
        # Сторона, що впирається в край кадру: зовнішня пара точок поза
        # зображенням — сторону не виміряно (її не можна оскаржити).
        gray = cv2.cvtColor(_doc_image(), cv2.COLOR_BGR2GRAY)
        contrasts = auto_perspective._side_contrasts(
            gray, np.array([[100, 0], [700, 0], [700, 600], [100, 600]], np.float32))
        assert not contrasts[0][1]  # верхня сторона: зовні — за кадром
        assert not contrasts[2][1]  # нижня сторона
        assert contrasts[1][1] and contrasts[3][1]  # бічні — усередині
